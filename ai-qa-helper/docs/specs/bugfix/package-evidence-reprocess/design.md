# Design: package evidence reprocess

**In one line:** this changes three worker modules and no contract.
- `snapshot.py` adds the complementary entries to the package link list.
- `store.py` makes `lookup` return the stored reason and `runId`, and adds a replace write that is counted on **the run that owns the item**.
- `process.py` treats `failed` and `no_readable_evidence` as replaceable. It writes nothing when the new outcome adds no information (the same reason, or `failed`).

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/package-evidence-reprocess` (under `ai-qa-helper/docs/specs/`) |
| Depth | Lite (Bug Mode) |
| Requirements | `requirements.md` (approved by the user 2026-12-15; amended by judgment round 1) |
| Base | `origin/dev-ai-qa-helper` @ `f13157a` |
| Stack | Python 3.13, boto3, pytest (`pyproject.toml`). No packaged stack skill: none, project conventions. |
| Judgment | `judgment.md`. Round 1 found J-1, J-2 and J-3 (severe, confirmed by both judges). The fixes are in this version. |
| Status | Approved by judgment (round 1 fixed and re-judged, 2026-12-15) |

## Architecture Overview

The flow does not change: SQS → `app/handlers/worker.py:80` `process_job` (`:94` `record_failure` after an unexpected error on the last attempt) → `SnapshotReader` / `EvidenceExtractor` / `LlmProvider` → `SuggestionStore.write`.

| Point | Today | After |
|---|---|---|
| `evidence_links`, package branch | Core lists only | Core lists, then each complementary entry (use, readiness) |
| `lookup` | `absent` / `failed` / `done` | absent, or the stored state: `unavailableReason` (none means available) and `runId` |
| Replace write | Only over `failed`. The −1 goes on the message's run, and the item takes the message's `runId`. | Over `failed` or `no_readable_evidence`. The condition is "still the reason and run I read". The old and new counters move on **the stored run**, and the item **keeps its `runId`**. |

## Extended Directory Structure

| Path | Change |
|---|---|
| `app/worker/snapshot.py` | Complementary entries in the package branch of `evidence_links`, and the module docstring |
| `app/worker/store.py` | `StoredState`, `lookup`, the replace write, and the module docstring |
| `app/worker/process.py` | Replaceable set, the no-write rule, and the docstring |
| `app/handlers/worker.py:31-32` | Module docstring ("a failed item can be replaced") |
| `tests/test_worker.py` | `FakeStore` rewritten to the new rule. The store tests that pin the old API are **updated**: `:440-460` (condition and ADD prefix) and `:477-484` (`lookup` strings). New tests are added. |
| `README.md` › Worker | Steps 1, 3 and 6, and the paragraph at `:130-131` |

## Data Model

There are no new attributes and no schema change.
- A replaced item keeps `pk`, `sk`, `suggestionId` and **`runId`**. It takes a new `createdAt` and the new outcome's fields.
- `AIRUN#<runId>`: each counter counts items stored under that `runId`, by outcome.
  - That holds in prod `load-1`: 145 items, 88 + 57.
  - It does not hold in test `load-48`: +6 unavailable and +6 failed, from the manual deletes of 12-10 (P-6).
  - This design keeps the invariant from now on. It does not repair past values.
- A replace keeps the owning run's total (`produced + unavailable + failed`), so the run's `complete` (P-12) stays where it was. A recovered `failed` lowers `failed` on its own run, so that run can become complete.

## API Design

n/a. No route and no message contract change (`AiJobMessage` stays the same).

## Backend Module Design

**snapshot.py (FR-1).**
- The package branch collects the core lists as today.
- Then, if `ipsr_step_3.complementary_components` is a list, it appends for each dict entry that entry's `use_evidences` and then its `readiness_evidences`.
- Anything that is not a list or a dict is skipped, at every level.
- What follows is the existing code, unchanged: URL rules, the flag alias, flagged-first, de-duplication and the cap of 5.

**store.py (FR-2, FR-3).**
- **`StoredState`:** a small value with `reason` (the stored `unavailableReason`, or none for `available`) and `run_id`.
- **`lookup`:** it decides absence from a missing or empty `Item`, as today (`store.py:66-67`). `runId` is required on every suggestion item (`ai-suggestion.entity.ts:25`), so a present item always returns it.
  - returns `None` when the item is absent, otherwise a `StoredState`;
  - still one consistent `GetItem`;
  - projects `unavailableReason` and `runId` only. It must not project `status`, which is a DynamoDB reserved word (P-13).
- **`write(item, counter, replaces: StoredState | None = None)`** replaces the `replaces_failed` flag.
  - **Insert** (`replaces` is none): the same as today. Put with `attribute_not_exists(pk)`, then an Update on `item.runId`: `ADD #c :one` plus the identity `SET … if_not_exists`.
  - **Replace** (`replaces` is set):
    - The item's `runId` is set to `replaces.run_id` before the Put.
    - Put condition: `unavailableReason = :oldReason AND runId = :oldRun`.
    - One Update on `AIRUN#<replaces.run_id>`. The old counter comes from the stored reason (`failed` → `failed`, anything else → `unavailable`).
  - Replace counter cases:

| Old counter vs new counter | Update expression on the stored run |
|---|---|
| Different (for example `unavailable` → `produced`) | `ADD #new :one, #old :minus` plus the identity `SET if_not_exists` |
| Same (for example `no_readable_evidence` → `private_link`) | Identity `SET if_not_exists` only. No ADD, because a single ADD of 0 or two ADDs on one path are not used. |

- The identity `SET if_not_exists` (`__edb_e__`, `__edb_v__`, `runId`) is kept on every Update. A run item that was deleted by hand is then recreated with its identity, not as a bare counter (J-2). A replace never makes the stored run's total negative, because its total does not change. One counter can still go below 0 only if that run item had been edited by hand. That is an accepted risk, and nothing guards against it.
- Every transaction has exactly two items: the Put at **index 0**, then the Update. `ConditionalCheckFailed` on `reasons[0]` stays the "duplicate" signal (`store.py:100-103`, the `CancellationReasons` check).

**process.py (FR-2).**
- `REPLACEABLE = {failed, no_readable_evidence}`.
- Stored state:
  - absent → process as today;
  - `available`, or a reason outside `REPLACEABLE` → `duplicate` (no extractor or model call, as today);
  - replaceable → process the job.
- **No-write rule (DD-3).** Over a replaceable stored item, a new `unavailable` outcome writes nothing and reports its reason when:
  - its reason equals the stored one; or
  - its reason is `failed` (it adds no information over `no_readable_evidence` or `failed`).
- Every other outcome replaces, passing the stored state.
- `record_failure` reads the state:
  - over an absent item → insert `failed`, as today;
  - over a replaceable item → no write (the rule above);
  - over a final item → the insert condition fails → `duplicate`, as today (`process.py:111`).

## Frontend / UX Component Architecture

n/a. The Review page reads the same item shape (P-9).

## Shared Contracts or Package Extensions

None. `contract/` and `prompts/` stay byte-identical (NFR-1).

## Design Decisions

| # | Decision | Why | Requirement |
|---|---|---|---|
| DD-1 | Order: core use, core readiness, then each entry's use, then readiness | Keeps the 12-10 order for core, with one "use first" rule for every entry. Flagged-first still comes before position. | FR-1 |
| DD-2 | Replaceable = `failed` + `no_readable_evidence` only | `no_readable_evidence` is the only reason a worker change can turn into another result on the same snapshot. The other reasons depend on the model or on a link, so rerunning them only costs money (option A, NFR-3). | FR-2 |
| DD-3 | No write when the new outcome is the same reason, or `failed`, over a replaceable item. The report is that outcome (`unavailable` with its reason, or `failed`), never `duplicate`. | Nothing new to store. A transient error on a re-enqueue must not turn a settled `no_readable_evidence` into `failed`, because that blocks `complete` (J-4). This generalizes `process.py:179-180`. | FR-2.S2, FR-2.S4, FR-2.S6 |
| DD-4 | **A replace is counted on the run that owns the item, and the item keeps its `runId`** | onecgiar_qa computes each run's `complete` live, as `produced + unavailable == expected && failed == 0` (P-12). Moving a count to another run would break a complete old run (J-1). Counting in place keeps its total, and lets a recovered `failed` complete its run. | FR-3 |
| DD-5 | Replace condition = the reason and the `runId` that were read | A concurrent writer that changed either one makes this write a `duplicate`, so a count never moves twice | FR-2.S5 |
| DD-6 | One Update per transaction, with old and new counters in one expression, or no ADD when they are the same | DynamoDB rejects two actions on one item in a transaction (P-8) and two ADDs on one path (P-14) | FR-3 |

**Trade-off accepted with DD-4.** A re-enqueue under a **different** load (a new `runId`) adds the job to that run's `expected`. The worker does not count the replaced item there, so that run will not reach `complete`. For `no_readable_evidence` this is the same as today, because those jobs are `duplicate` in a new run. For `failed` it is new: today a `failed` replaced under another load is counted on that load. This is accepted because the route re-enqueues on one load per run (P-15). The 8-package reprocess uses the route on the same load (`load-1`, P-15), which keeps everything in one run.

**Reversion challenge (Step 2.3).** DD-2 removes the guard "every non-`failed` outcome is final". The question was what removing it breaks.
- (a) Cost. Each re-enqueue fetches the links of `no_readable_evidence` items again. These are HTTP fetches through the extractor, with no model call. When they still fail, nothing is written (DD-3).
- (b) Run completeness. After round 1, a replace keeps the owning run's total, so `complete` does not regress (DD-4). The round-0 claim that `complete` "was already decided" was false (J-1) and is withdrawn.
- (c) Readers. onecgiar_qa reads the item by key only, and `runId` no longer changes (P-9).
- (d) The README and the handler docstring promise "only `failed` is replaceable". Both are updated in the same change.

No concrete break is left unaddressed.

## Premise Ledger

Count: 15 verified, 0 `UNVERIFIED`.

Blast-radius triggers:
- `live-path`: a re-enqueue is the user action.
- `shared-state`: `lookup` and `write` have several callers.
- `consumer`: onecgiar_qa reads the item and the `AIRUN` counters.

| # | Claim | Class | Citation (as run) | Verified at | If false | Settled by |
|---|---|---|---|---|---|---|
| P-1 | A complementary entry holds `use_evidences` and `readiness_evidences` lists whose elements have `link`/`file_url` and the `*_related` flags, including `environmental_biodiversity_related` | data-env | Prod `RESULT#7949` `SNAP#2026#000001#00000002#0000000001`, `aws dynamodb get-item` (us-east-1), 2026-12-15. 9 entries. Entry and element keys listed. Re-run by both judges. | f13157a | DD-1 and FR-1 read the wrong keys (High) | — |
| P-2 | All 8 packages have 0 core links. 6 have complementary links. 28871 and 28889 have none. | data-env | Prod get-item of the 8 snapshots, counting elements with `link`/`file_url`, 2026-12-15. Re-run by judge A for all 8. | f13157a | The expected outcome after the re-enqueue changes (Low) | — |
| P-3 | The package branch reads only `PACKAGE_EVIDENCE_KEYS` | location | `app/worker/snapshot.py:48`, `:115-121` | f13157a | RC-1 is wrong (High) | — |
| P-4 | Any stored item other than `failed` makes the job a `duplicate` | live-path | SQS → `app/handlers/worker.py:80` (`process_job`) → `process.py:72` → `store.lookup` (`store.py:59-69`) → `existing == "done"` → `duplicate` (`process.py:73-74`) | f13157a | RC-2 is wrong (High) | — |
| P-5 | A replace today moves the −1 on `item.runId` | location | `store.py:76` (`:r` = `item.runId`), `:81` (ADD `#f :minus`), `:93` (Key `run_pk(item.runId)`) | f13157a | RC-3 is wrong (Low) | — |
| P-6 | Counters equal the stored items per run in prod. Test `load-48` is off by +6 unavailable and +6 failed. | data-env | Read-only scans, filter `runId = <run> AND begins_with(sk,"AI#")`. Prod `load-1`: 145 items (88 available, 55 NRE, 2 no_supporting_quote) against counters 88/57. Test `load-48`: 765 items (120 available, 630 NRE, 14 private_link, 1 no_supporting_quote) against counters 120/651/6. 2026-12-15, re-run by both judges. | f13157a | The invariant in DD-4 is not the current behavior (High) | — |
| P-7 | `lookup`, `write` and `replaces_failed` are used only by `process.py` and the tests | shared-state | `grep -rn "lookup\|Existing\|replaces_failed" --include=*.py app eval scripts tests` → `app/worker/store.py`; `app/worker/process.py:72,75,111,144,155,179-182`; `tests/test_worker.py:50-68,440-460,477-484`. The store is built at `app/handlers/worker.py:46` (`build_deps`). | f13157a | A sibling keeps the old rule (High) | — |
| P-8 | A DynamoDB transaction cannot hold two actions on the same item | data-env | AWS `TransactWriteItems` API reference, fetched by judge A on 2026-12-15: "no two actions can target the same item". `TransactionCanceledException` lists "More than one action … targets the same item". | — (documentation) | DD-6 is extra care only (Low) | — |
| P-9 | onecgiar_qa reads suggestion items by key only. No index uses `runId`. | consumer | `D:\onecgiar_qa`, `grep -rn "runId" server/src --include=*.ts` (without specs). Suggestion hits: `database/dynamodb/entities/ai-suggestion.entity.ts:25` (attribute). The entity `indexes` has only `suggestion` on `pk`/`sk` (`:43-57`). `ai-suggestions-rules.ts` and `models/ai-suggestion.model.ts`: 0 hits. 2026-12-15, working tree. | onecgiar_qa working tree | A reader depends on the item's run (Low) | — |
| P-10 | `evidence_links` and `read_field_input` are used only by `process.py:91` and the tests | consumer | `grep -rn "evidence_links\|read_field_input\|PACKAGE_EVIDENCE_KEYS" --include=*.py app eval scripts tests` | f13157a | Another caller changes behavior (Low) | — |
| P-11 | The README and the handler docstring promise that only `failed` is replaceable | other | `README.md:130-131`, `app/handlers/worker.py:31-32` | f13157a | The docs contradict the code (Low) | — |
| P-12 | onecgiar_qa computes `complete` on each read as `written && produced + unavailable === expected && failed === 0` | consumer | `D:\onecgiar_qa\server\src\ingestion\ai-enqueue.service.ts:164,168-171` | onecgiar_qa working tree | DD-4 is not needed (High) | — |
| P-13 | `status` is a DynamoDB reserved word | data-env | AWS ReservedWords page (lists `STATUS`), judge A, 2026-12-15. The current projection is raw (`store.py:63`). | — (documentation) | A raw projection of `status` would be safe (Low) | — |
| P-14 | One update expression cannot name the same path twice | data-env | AWS UpdateExpression rule ("overlapping document paths"), judges A and B, 2026-12-15 | — (documentation) | The same-counter row could name the counter twice (Low) | — |
| P-15 | A re-enqueue uses `runId = load-<loadId>` of the load named in the route | live-path | `ai-enqueue.service.ts:176` (`requeue`) → `sendFor` → `aiRunIdOf(load.id)` (`:221`); `ai-config.ts` `aiRunIdOf` = `load-${loadId}` | onecgiar_qa working tree | The 8-package reprocess would land on another run (Low) | — |

## Budget

| Item | Expected |
|---|---|
| Tasks | 3 (T1 snapshot, T2 store + process, T3 qatest deploy and HITL) |
| LOC | About 90 in code, about 240 in tests, about 15 in docs |
| Review rounds | 3 (one per code task, plus a margin of 1) |

Depth check: Lite still fits. There are two small code tasks and one HITL task.
