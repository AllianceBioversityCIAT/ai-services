# Requirements: package evidence reprocess

**In one line:** an innovation package SHALL take evidence from its complementary innovations too. A job whose stored item is `no_readable_evidence` (or `failed`) SHALL be processed again. A replacement SHALL be counted on the run that owns the item, so that run's total and its `complete` state do not regress.

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/package-evidence-reprocess` (under `ai-qa-helper/docs/specs/`) |
| Type | Bug (Bug Mode) |
| Depth | Lite |
| Deliverable | software |
| AI Agent | no. Only the link selection and the store's replace rule change. Prompts, model and output stay the same. |
| Approval Mode | gated |
| Judgment | Round 1 (`judgment.md`): FR-2.S6, FR-2.S7 and FR-3 were changed after J-1, J-2 and J-4. FR-3.S2 was split into S2a and S2b after the re-judgment. |
| Source | `proposal.md`, option A (approved by the user, 2026-12-15) |
| Templates | `docs/specs/general-setup/` does not exist in this repository. The format follows `/akili-specify` and the archived `bugfix--innovation-package-evidence`. |

## Glossary

| Term | Meaning |
|---|---|
| Package | A result whose `general.result_type` is control id 10 (`innovation_package`, `app/worker/snapshot.py:41`) |
| Core lists | `ipsr_step_3.core.use_evidences` and `ipsr_step_3.core.readiness_evidences` (`snapshot.py:48`) |
| Complementary entry | One element of the list `ipsr_step_3.complementary_components`. It holds its own `use_evidences` and `readiness_evidences`, made of the same evidence elements as the core lists (prod snapshot 7949, read 2026-12-15). |
| Stored outcome | The item already in the table for (result, snapKey, field, promptVersion): `available`, or `unavailable` with its `unavailableReason` |
| Replaceable | A stored outcome that a new delivery may overwrite: `unavailable/failed` and `unavailable/no_readable_evidence` |
| Run counters | `produced`, `unavailable` and `failed` on `AIRUN#<runId>`. Each one counts the items stored under that `runId` with that outcome. |
| Owning run | The `runId` stored on the item. onecgiar_qa computes a run's `complete` on every read, as `produced + unavailable == expected && failed == 0` (`onecgiar_qa server/src/ingestion/ai-enqueue.service.ts:166-171`). |

## System Context & Scope

- The package path reads only the core lists (`snapshot.py:48`, `:119`). All 8 production packages have empty core lists, and 6 of them have links only in complementary entries (proposal, table of 8; prod read-only, 2026-12-15).
- `lookup` reports any stored item that is not `failed` as `done`, and the job then ends as `duplicate` (`store.py:69`; `process.py:73-74`).
- A replace subtracts the old count on the new message's run and gives the item that run (`store.py:76-93`).
- Prod `load-1` has 145 items, and its counters also total 145 (88 + 57). The worker counts exactly. Test `load-48` is off by +6 unavailable and +6 failed because of the manual deletes on 12-10 (design P-6). `expected` (117 in prod) is written by onecgiar_qa and is out of scope.
- In scope: `app/worker/snapshot.py`, `store.py` and `process.py`, `tests/test_worker.py`, and README › Worker.
- Out of scope: contract, prompts, extractor, onecgiar_qa, and repairing counters already stored.

## Functional Requirements

### Requirement FR-1: A package's evidence includes its complementary innovations

For a package, the system SHALL build the link list in this order:
1. the core lists (use, then readiness), as today;
2. each complementary entry in list order, with that entry's `use_evidences` and then its `readiness_evidences`.

It SHALL apply the existing rules to all of them: the element URL rules, de-duplication at the first position, flagged-first per field (including the package alias `environmental_biodiversity_related`), and at most 5 links.

#### Scenario FR-1.S1: Evidence only in complementary entries (regression)

- GIVEN the 7949 shape: a package with empty core lists and `complementary_components = [{use_evidences: [A], readiness_evidences: [B]}, {use_evidences: [], readiness_evidences: []}]`
- WHEN the worker reads the input of `general.gender_tag`
- THEN the links are `[A, B]` and the scope is `result`
- BUT it must NOT return `[]` with scope `none`

#### Scenario FR-1.S2: Core first, then entries in order, capped

- GIVEN core use `[C1]` and three entries with use/readiness `[E1]/[E2]`, `[E3]/[E1]` and `[E4]/[E5]`
- THEN the links are `[C1, E1, E2, E3, E4]`: E1 appears once, at its first position, and the cap is 5

#### Scenario FR-1.S3: A flag in a complementary entry

- GIVEN empty core lists and an entry whose readiness element R has `environmental_biodiversity_related: true` and whose use element U has no flag
- WHEN the input of `general.environment_tag` is read
- THEN the links are `[R]` with scope `field`
- AND `general.gender_tag` reads `[U, R]` with scope `result`

#### Scenario FR-1.S4: Malformed complementary data

- GIVEN `complementary_components` that is a string, or a list holding `null`, a string, an entry without the two keys, an entry whose `use_evidences` is an object, and one valid entry
- THEN only the valid entry's links are used
- AND IT MUST NOT raise

#### Scenario FR-1.S5: Other result types do not read complementary entries

- GIVEN `general.result_type = 7` with `evidence.items = [X]` and a `complementary_components` list with links
- THEN the links are `[X]` only
- AND every existing snapshot and process test in `tests/test_worker.py` passes unchanged. The only exception is the store tests that pin the old `lookup` strings and replace condition (`:440-460`, `:477-484`), which are updated to the new rule.

### Requirement FR-2: A re-delivery reprocesses replaceable items

When the stored outcome is replaceable, the system SHALL process the job again, without a duplicate skip, and overwrite the item with the new outcome. Any other stored outcome SHALL stay final: the job is a `duplicate`, there is no model call, and no counter changes.

#### Scenario FR-2.S1: no_readable_evidence becomes available (regression)

- GIVEN a stored item `unavailable/no_readable_evidence` from run `load-1`, and the snapshot now gives a readable link
- WHEN the same job is delivered again with `runId load-1`
- THEN the model is called once, the item becomes `available`, and the outcome is `produced`
- BUT it must NOT be reported as `duplicate`

#### Scenario FR-2.S2: Still no evidence leaves the item as it was

- GIVEN a stored item `unavailable/no_readable_evidence`, and the snapshot still gives no readable link
- WHEN the job is delivered again
- THEN there is no model call, the stored item is unchanged (same `runId` and `createdAt`), and no counter moves

#### Scenario FR-2.S3: Final outcomes stay final

- GIVEN a stored item that is `available`, or `unavailable` with `no_supporting_quote`, `private_link`, `invalid_output`, `model_declined`, `out_of_scope_funding` or `no_criteria_for_field`
- WHEN the job is delivered again
- THEN the outcome is `duplicate`, the model and the extractor are not called, and no counter moves

#### Scenario FR-2.S4: failed keeps today's behavior

- GIVEN a stored item `unavailable/failed` from run `load-1`
- WHEN the job succeeds on a re-delivery
- THEN the item is replaced, and `load-1` has `failed −1` and `produced +1` (`test_a_failed_job_can_be_replaced_and_counters_move` passes unchanged)
- AND a new `failed` on a stored `failed` still writes nothing

#### Scenario FR-2.S5: Concurrent replacement

- GIVEN two deliveries of the same replaceable job
- WHEN both reach the write
- THEN exactly one write succeeds, and the other reports `duplicate` and counts nothing
- AND IT MUST NOT overwrite an item whose `unavailableReason` or `runId` changed after it was read

#### Scenario FR-2.S6: A transient failure does not downgrade a settled item

- GIVEN a stored item `unavailable/no_readable_evidence`
- WHEN a re-delivery ends as `failed` (last attempt, or `record_failure` after an unexpected error)
- THEN nothing is written: the item stays `no_readable_evidence` and no counter moves
- BUT it must NOT turn the item into `failed`

#### Scenario FR-2.S7: record_failure on a final item

- GIVEN a stored item that is `available`
- WHEN `record_failure` runs for that job
- THEN nothing is written, as today

### Requirement FR-3: A replacement is counted on the run that owns the item

When an item is replaced, the system SHALL count the change on the item's stored `runId`: the old outcome's counter goes down by 1 and the new outcome's counter goes up by 1 on that same run. The item SHALL keep that `runId`. The owning run's total (`produced + unavailable + failed`) SHALL NOT change. The message's run SHALL NOT be counted for a replacement.

#### Scenario FR-3.S1: Same run

- GIVEN `load-1` with `unavailable = 1`, for a stored `no_readable_evidence` item
- WHEN a delivery with `runId load-1` produces a suggestion
- THEN `load-1` has `produced +1` and `unavailable −1`, and its total is unchanged

#### Scenario FR-3.S2a: Delivery under another run, no_readable_evidence (regression for RC-3)

- GIVEN an item stored as `no_readable_evidence` by `load-1`, with `load-1` complete (`produced + unavailable == expected`, `failed == 0`)
- WHEN a delivery with `runId load-2` produces a suggestion
- THEN `load-1` has `produced +1` and `unavailable −1`, and it is still complete. The item's `runId` stays `load-1`.
- BUT it must NOT add or subtract on `load-2`

#### Scenario FR-3.S2b: Delivery under another run, failed

- GIVEN an item stored as `failed` by `load-1` (so `load-1` has `failed ≥ 1`)
- WHEN a delivery with `runId load-2` produces a suggestion
- THEN `load-1` has `produced +1` and `failed −1`, and it becomes complete when `failed` reaches 0
- BUT it must NOT add or subtract on `load-2`

#### Scenario FR-3.S3: Owning run item missing

- GIVEN a replaceable item whose `AIRUN#<runId>` was deleted by hand
- WHEN the item is replaced
- THEN the run item is created with its identity fields (`__edb_e__`, `__edb_v__`, `runId`) together with the moved counters. The old counter can then read −1, which is accepted (design, store.py). onecgiar_qa reads the missing `expected` as 0, so the run is not complete.
- BUT it must NOT be created without identity

#### Scenario FR-3.S4: Same counter

- GIVEN a stored `no_readable_evidence` item whose re-delivery ends as `private_link` (both are `unavailable`)
- WHEN the item is replaced
- THEN no counter moves
- AND IT MUST NOT name the same counter twice in one update expression

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-1 | No change to `contract/` (schemas, examples, `UnavailableReason`) or to `prompts/` |
| NFR-2 | One DynamoDB transaction per write, as today. Each lookup is still one consistent `GetItem`. |
| NFR-3 | The model is called again only when a replaceable item now has readable evidence, or when a `failed` item is retried |

## Defect Classes and Gates

| Defect class | Gate |
|---|---|
| A package misses complementary evidence (RC-1) | FR-1.S1 unit test: red on current code, green after |
| Wrong order, duplicates or cap; a flag or alias ignored in entries | FR-1.S2 and FR-1.S3 unit tests |
| Malformed data raises | FR-1.S4 |
| Non-package regression | FR-1.S5 plus the full suite (`pytest tests`) |
| A replaceable item is skipped (RC-2) | FR-2.S1 unit test: red on current code, green after |
| A final outcome is reprocessed (cost) | FR-2.S3, with an extractor and model call count of 0 |
| A count moves on the wrong run (RC-3) | FR-3.S2a and FR-3.S2b against a FakeStore that models the stored run, plus a store unit test on the transaction items (Update key = stored run): red on current code |
| A transient failure downgrades a settled item | FR-2.S6 and FR-2.S7 |
| A transaction touches the same item twice, or one expression names one path twice, or `status` is projected raw (DynamoDB rejects all three at runtime, and fakes cannot) | Store unit tests that check the `transact_write_items` and `get_item` arguments: exactly two transaction items with the Put at index 0, one ADD per path, and the projection `unavailableReason, runId` |
| A missing run item is recreated without identity | FR-3.S3 store unit test (identity `SET if_not_exists` present on the replace Update) |
| The real snapshot shape or real DynamoDB behaves differently | **No local gate.** At the HITL pause, after the user-authorized qatest deploy: re-enqueue a package with complementary evidence. Its items get replaced, and the owning run's total does not change (counted with a read-only scan before and after). The test also checks P-8 and P-13 on real DynamoDB, because the replace transaction succeeds. |
| Zip built with CRLF breaks the prompt hashes (KZ-…-1) | Before each upload, check that the hashes in `prompts/manifest.json` match the prompts inside the built zip |

## Requirement ID Index

| ID | Title | Scenarios |
|---|---|---|
| FR-1 | A package's evidence includes its complementary innovations | S1 (regression), S2, S3, S4, S5 |
| FR-2 | A re-delivery reprocesses replaceable items | S1 (regression), S2, S3, S4, S5, S6, S7 |
| FR-3 | A replacement is counted on the run that owns the item | S1, S2a (regression), S2b, S3, S4 |
| NFR-1 | No contract or prompt change | none |
| NFR-2 | One transaction per write | none |
| NFR-3 | No model call without new evidence | none |
