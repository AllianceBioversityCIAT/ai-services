# Judgment Day — design of bugfix/package-evidence-reprocess

## Transaction

| Field | Value |
|---|---|
| Target | `design.md`, with `requirements.md` and `proposal.md`, against code at `f13157a` |
| Mode | judgment_day, two blind read-only judges (Sonnet; the author was Opus) |
| Round | 1 |
| Skills passed to both | none (Python, project conventions) |
| Date | 2026-12-15 |

## Frozen ledger (round 1)

| ID | Judges | Severity | Finding | Status |
|---|---|---|---|---|
| J-1 | A-1, B-2 | **severe** (confirmed) | Moving an item to another run takes the count from the old run. onecgiar_qa computes `complete` live (`D:\onecgiar_qa\server\src\ingestion\ai-enqueue.service.ts:166-171`), so a run that was complete stops being complete. Reversion challenge (b) says the opposite, and there is no consumer row for the `complete` formula. | open |
| J-2 | A-3, B-7 | **severe** (confirmed) | The stored-run Update is undefined when `AIRUN#<oldRun>` is missing or at 0. A bare ADD −1 would create a run item with a negative counter and no identity. | open |
| J-3 | B-1 (severe), A-8 (suggestion) | **severe** (confirmed: the citation does not reproduce) | P-4 and P-7 cite `app/handlers/worker.py:23` and `:40`, which are import lines. The calls are at `:80` and `:94`, and the store is built at `:46`. | open |
| J-4 | A-4, B-5 | warning (confirmed) | A new `failed` would overwrite a stored `no_readable_evidence`: unavailable −1 and failed +1, so the run cannot complete. Nothing in the spec says whether this is wanted. | info |
| J-5 | A-5, B-4 | warning (confirmed) | The existing store tests pin the old condition, the old `lookup` strings and `replaces_failed` (`tests/test_worker.py:440-460`, `:477-484`). FR-1.S5 and FR-2.S4 say "passes unchanged". The new `write` signature and how the old counter is derived are not given. | info |
| J-6 | A-10, B-7 | suggestion (confirmed) | One expression must not ADD the same attribute twice. The same-counter case needs one ADD or none. Keep the Put as transaction item 0, because the cancellation check reads `reasons[0]`. | info |
| J-7 | A-2 | severe (**suspect**, one judge) | `status` is a DynamoDB reserved word. A raw projection of `status` fails, and `status` is not needed, because a missing `unavailableReason` means `available`. | suspect |
| J-8 | B-3 | severe (**suspect**, one judge) | The Data Model says the invariant "held in both environments", but P-6 itself shows that test `load-48` is off by +6 unavailable and +6 failed | suspect |
| J-9 | A-5 | warning (suspect) | The proposal R-2 condition (`unavailableReason IN (...)`) differs from DD-5 (the reason and the `runId` that were read) | suspect |
| J-10 | A-6 | warning (suspect) | P-9's grep covers 2 files. `ai-suggestion.entity.ts:25,27` define `runId` and `createdAt`. The indexes were not checked. | suspect |
| J-11 | A-7 | warning (suspect) | No row says which run a re-enqueue uses (`aiRunIdOf(load.id)`, `ai-enqueue.service.ts:156,221`), and T3 tests only the same run | suspect |
| J-12 | B-8, A-9 | suggestion | P-8 can be settled now. Judge A quoted the AWS `TransactWriteItems` page: "no two actions can target the same item". | info |
| J-13 | B-9 | suggestion | The budget arithmetic is wrong (2 + 1 = 3). The comment at `app/handlers/worker.py:16-18` and README step 6 are missing from the files to change. | info |
| J-14 | B-10 | suggestion | FakeStore has to model the stored run, or the FR-3 tests are empty | info |

Ledger rows confirmed by both judges: P-1, P-2 (all 8 for A), P-3, P-5, P-6 (as data), P-10, P-11. Not re-run: the proposal's `git log -S` and the Slack agreement.

## Round 1: correction

The user chose "Fix and Re-judge" (2026-12-15). The fixes cover J-1 to J-14:
- J-1 and J-2: DD-4 now counts on the owning run. The item keeps its `runId`, and the identity `SET if_not_exists` stays on every Update.
- J-3: citations corrected.
- J-4: the no-write rule (DD-3, FR-2.S6, FR-2.S7).
- J-5: the new `write` signature, and the tests to update are named.
- J-6: DD-6 (one ADD per path, Put at index 0).
- J-7: projection `unavailableReason, runId` (P-13).
- J-8: the Data Model.
- J-9: the proposal R-2.
- J-10: P-9 widened to the entity's indexes.
- J-11: P-15 and the trade-off.
- J-12: P-8 settled.
- J-13: budget 3, handler docstring and README step 6.
- J-14: FakeStore models the stored run.

## Round 1: scoped re-judgment

| Judge | J-1..J-14 | New severe | New warnings / suggestions |
|---|---|---|---|
| A | 13 resolved, J-11 partial (its justification was inaccurate) | 0 | N-A-1..N-A-7 |
| B | 14 resolved (J-2 with an accepted residue) | 0 | N-B-1..N-B-8 |

Findings both judges raised, all non-severe and corrected as editorial changes:
- `proposal.md:129` said the item takes the new `runId` (N-A-2, N-B-1).
- The trade-off's "not new" was false for `failed` (N-A-3, N-B-2).
- FR-3.S2's GIVEN contradicted itself for `failed`, so it was split into S2a and S2b (N-A-4, N-B-6).
- The proposal's R-1 was stale (N-A-5, N-B-8).
- P-7 now cites `:72`, and P-12 cites `:164,168-171` (N-A-1, N-B-7).

Single-judge suggestions also applied:
- N-A-6: the DD-3 report outcome.
- N-B-3: the proposal success criterion now uses the run total.
- N-B-4: the `lookup` absence rule.
- N-B-5 and N-A-7: the FR-3.S3 residue.

Recorded only: N-B-4's note that a `pk` projection is no longer needed.

JUDGMENT: APPROVED ✅
