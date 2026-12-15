# Execution: package evidence reprocess

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/package-evidence-reprocess` (under `ai-qa-helper/docs/specs/`) |
| Branch | `fix/ai-qa-helper-package-evidence-reprocess` (base `origin/dev-ai-qa-helper` @ `f13157a`) |
| Approval Mode | gated. On 2026-12-15 the user asked to continue through all tasks ("continua … hasta completar todas las tareas"). That covers routine gates only. HALT, Pivot, budget tripwire, `FATAL_FAIL`, and the T3 deploy and re-enqueue still stop for the user. |
| Leader | Claude Opus 5.5 (Claude Code). Implementer and Reviewer run through the `akili-implementer` and `akili-reviewer` agents. |
| Baseline | `pytest tests`: 174 passed at `a7024bc` (re-run by the Leader on 2026-12-15) |
| Persona drift | `akili doctor --agents`: no blocking drift |

## Task Execution History

### T1: Package links include complementary entries

- **Final status:** PASS
- **Date:** 2026-12-15
- **Attempts:** 1
- **Requirements covered:** FR-1 (S1 regression, S2, S3, S4, S5), NFR-1

**Attempt 1**
- **Files changed:**
  - `app/worker/snapshot.py`: module docstring, `PACKAGE_COMPLEMENTARY_KEY` and `PACKAGE_COMPLEMENTARY_LISTS`, and the complementary loop after the core lists
  - `README.md`: Worker step 3
  - `tests/test_worker.py`: new section "package complementary evidence", with 5 tests that run as 6 cases
- **Implementer verification:** `.venv/Scripts/python.exe -m pytest tests -p no:cacheprovider -q` → 180 passed (174 + 6). `git diff --stat -- contract prompts` → empty.
- **Falsifier (executed):** replaced `entries = values.get(PACKAGE_COMPLEMENTARY_KEY)` with `entries = None`, then ran `pytest tests/test_worker.py -k "complementary or entries_in_order"`:
  - S1: `assert ([], 'none') == (['https://hd...8'], 'result')`
  - S2: `assert (['https://ex...1'], 'result') == (['https://ex...4'], 'result')`. Only C1 was returned; E1..E4 were dropped.
  - S3: `assert ([], 'none') == (['https://ex.../r'], 'field')`
  - S4, list case: `assert ([], 'none') == (['https://hd...0'], 'result')`
  - S5 and the string case of S4 stayed green under the falsifier. That is expected: they assert that nothing is read.
  - The file was restored afterwards, and the full suite is green.
- **Red run:** matches the T1 red at `f13157a` (`FR-1.S1 links: [] scope: none`).
- **Evidence re-run (Leader inline, non-author):** the same pytest command and `git diff --stat -- contract prompts` → green and empty. **VERIFIED.**
- **Reviewer verdict:** PASS, checklist mode at medium effort. FR-1.S1–S5 and DD-1 conform. The three Disqualifiers are met: S1's core lists are empty, E1 appears twice in S2, and U carries no flag in S3. Existing tests are unedited (the test file diff only appends), and NFR-1 holds. No ADVISORY block.
- **Runtime events:** none.

**Spawns:**
- implementer: 14 calls, 86,863 tokens, ended complete
- reviewer: 11 calls, 36,974 tokens, ended complete

**Decisions made:**
- T1 and T2 ran one after the other, not in parallel. Both edit `tests/test_worker.py`, and each task's full-suite verification would pick up the other's in-flight edits.
- Skills given to the Implementer: systematic-debugging and tdd, as the task lists.

**Issues encountered:**
- The Reviewer reported that it loaded `.agents/reviewer.md` from `D:/onecgiar_qa`, the session's working directory, not from `ai-qa-helper/.agents/`. It applied only the generic review contract and ignored that project's NestJS/Angular block. This did not affect the verdict.
- Git warns that the LF line endings of `tests/test_worker.py` will become CRLF (`core.autocrlf`). The working file has no CR characters.

**Budget, running totals:**

| Item | Actual | Budget |
|---|---|---|
| Tasks | 1 of 3 | 3 |
| Code LOC | +15/-1 | about 90 |
| Test LOC | +60 | about 240 |
| Docs LOC | 1 | about 15 |
| Review rounds | 1 | 3 |

No overrun.

**Final verification:** 180 passed. `contract` and `prompts` are unchanged.

### T2: Replace rule and counting on the owning run

- **Final status:** PASS
- **Date:** 2026-12-15
- **Attempts:** 1
- **Requirements covered:** FR-2 (S1 regression, S2–S7), FR-3 (S1, S2a regression, S2b, S3, S4), NFR-2, NFR-3

**Attempt 1**
- **Files changed:**
  - `app/worker/store.py`:
    - `StoredState`.
    - `lookup` returns `None` or a `StoredState`, with projection `unavailableReason, runId`.
    - `write(item, counter, replaces=None)`. A replace is counted on the stored run, with one Update.
    - Module docstring.
  - `app/worker/process.py`:
    - `REPLACEABLE = {failed, no_readable_evidence}`.
    - `_Job.stored` replaces `replaces_failed`.
    - The DD-3 no-write rule.
    - `record_failure` passes the stored state only for a replaceable item.
    - Docstring.
  - `app/handlers/worker.py`: docstring only. The comment at `:16-18` is imports and states no rule.
  - `README.md`: Worker steps 1 and 6, and the paragraph on transient errors.
  - `tests/test_worker.py`:
    - `FakeStore` rewritten. It keeps the stored run and counts there.
    - New process tests for FR-2 and FR-3.
    - Store tests rewritten against a recording client and Stubber.
    - The T1 section is untouched.
- **Implementer verification:**
  - `.venv/Scripts/python.exe -m pytest tests -p no:cacheprovider` → `203 passed in 2.47s` (180 at HEAD).
  - `test_a_failed_job_can_be_replaced_and_counters_move` passes unedited.
  - `git diff --stat -- contract prompts` → empty.
- **Falsifiers (each executed, observed red, then restored):**
  - (a) `REPLACEABLE = frozenset({"failed"})` → 7 tests fail, including `AssertionError: FR-2.S1 second: duplicate llm calls: 0` and `assert 'duplicate' == 'produced'`.
  - (b) Two mutations:
    - The store Update key uses the message's run → the store tests fail with `assert ({'S': 'AIRUN#load-2'} == {'S': 'AIRUN#load-1'}`.
    - `FakeStore` counts on `item.runId` → `FR-3.S2a runs: {'load-1': {'produced': 0, 'unavailable': 1, 'failed': 0}, 'load-2': {'produced': 1, 'unavailable': -1, 'failed': 0}}` and `FR-3.S2b runs: {'load-1': {'produced': 0, 'unavailable': 0, 'failed': 1}, 'load-2': {'produced': 1, 'unavailable': 0, 'failed': -1}} item runId: load-2`. The S2b output matches the red observed at `f13157a`.
  - (c) A new `failed` may overwrite a stored `no_readable_evidence` → `test_a_transient_failure_does_not_downgrade_a_settled_item[True]` and `[False]` fail on the item-unchanged assertion.
  - (d) `if old != counter:` changed to `if True:` → `AssertionError: one path named twice in one expression: ['unavailable', 'unavailable', '__edb_e__', '__edb_v__', 'runId']`.
  - (e) Projection `status, unavailableReason, runId` → `botocore.exceptions.StubAssertionError: Error getting response stub for operation GetItem: Expected parameters:`.
- **Evidence re-run (Leader inline, non-author):**
  - `pytest tests` → `203 passed in 2.65s`.
  - `-k test_a_failed_job_can_be_replaced_and_counters_move` → passed.
  - `git diff -U0 tests/test_worker.py`: 0 lines touch that test.
  - `git diff --stat -- contract prompts` → empty.
  - **VERIFIED.**
- **Reviewer verdicts:** parallel lens mode, because T2 is "full" review on concurrency and shared-state counters.
  - Reliability and resilience lens: **PASS**.
    - The transaction shape (2 items, Put at index 0, one ADD per path, no unused placeholder), owning-run counting, the DD-5 condition (no ABA path, because DD-3 blocks `no_readable_evidence` → `failed`), DD-3 and `record_failure`, NFR-2, P-13 and FR-3.S3 all conform.
    - Both Disqualifiers are cleared.
  - Risk and readability lens: **PASS**.
    - FR-2.S3 asserts extractor and model calls of 0 for `available` and all six final reasons.
    - The docs match the code (P-11 is resolved).
    - No cost risk, and no onecgiar_qa impact (P-9, P-12).
    - Both Disqualifiers are cleared.
- **Runtime events:** none.

**Spawns:**
- implementer: 36 calls, 137,792 tokens, ended complete
- reviewer (reliability and resilience): 10 calls, 62,230 tokens, ended complete
- reviewer (risk and readability): 10 calls, 55,942 tokens, ended complete

**Implementer Not Done / Assumptions (verbatim):** no owed item and no blocker, so no continuation.
- `lookup` indexes `item["runId"]["S"]` directly, since the design says `runId` is required on every suggestion item. A hand-made item without `runId` would raise `KeyError`.
- In `record_failure` over a final item I still attempt the insert, whose condition fails, so it reports `duplicate` as today. The spec says "as today", so I did not short-circuit it. The process-level tests cannot show the transaction (`FakeStore` is not the real store).
- FR-2.S5 is covered two ways. At process level a racing `FakeStore` is used, so the slower delivery ends as `duplicate` and counts nothing. At store level `ConditionalCheckFailed` at `reasons[0]` returns `False`. There is no real DynamoDB gate, as the spec states (T3).
- The `status` reserved-word and same-item-twice DynamoDB rejections are covered only by argument-shape tests.

**ADVISORY (4R, recorded only, does not gate):**
- RESILIENCE: an item without `runId` raises `KeyError` in `lookup`, including from `record_failure`, so the message goes to the DLQ. This is acceptable by design (`runId` is required).
- RELIABILITY: on its last attempt, a stored `failed` job whose fetches all fail falls through to `no_readable_evidence` and replaces the item (`failed −1`, `unavailable +1`). The spec allows this, but the item then reads as settled when the cause was transient. Worth watching in T3.
- RISK: the replace path depends on real DynamoDB behavior (the condition on `runId`, and a deleted run item recreated by ADD). Only T3 tests it. Keep the P-8 and P-13 check there.
- RISK/READABILITY: the log line at `app/handlers/worker.py:79` prints the message's `run=`. On a replace across runs, the count moves on the stored run, which can confuse a reading of the logs during T3.
- TEST QUALITY: the FR-2.S5 test does not assert that the stored item is still the winner's. In process tests, `runId == load-1` partly depends on the fake, but the store test pins `put.Item.runId`.
- READABILITY: two docstring lines in `process.py` are longer than 120 characters. No length rule exists in the repo.
- SCOPE: `test_store_raises_when_the_cancellation_is_not_the_put_condition` is an extra test. It pins behavior that already existed.

**Decisions made:**
- Lens mode: two parallel Reviewers, because the task touches concurrency and overwrites stored items.
- Effort: high. Skills: systematic-debugging, tdd and aws-serverless, as the task lists.
- The brief pointed the workers to `ai-qa-helper/.agents/` for their persona, after the T1 issue.

**Budget, running totals:**

| Item | Actual (T1 + T2) | Budget | Delta |
|---|---|---|---|
| Tasks | 2 of 3 | 3 | — |
| Code LOC | +92 (15 + 77) | about 90 | +2% |
| Test LOC | +307 (60 + 247) | about 240 | **+28%** |
| Docs LOC | 7 | about 15 | — |
| Review rounds | 3 (1 + 2 parallel lenses) | 3 | at the limit |

**BUDGET TRIPWIRE:** test LOC exceeds the budget by 28%.
- Cause: table-driven tests. FR-2.S3 is parametrized over 7 outcomes, and FR-2.S6 over 2 paths. `FakeStore` was rewritten, and each store test asserts the full contents of `TransactItems`. This is the same estimation miss as in the previous spec (kaizen, "Noted").
- Code stays within budget.
- Review rounds reached 3 because the two T2 lenses each count as a verdict.
- The run stops here for the user's decision. This is not logged as auto-approved.

**Final verification:** 203 passed. `contract` and `prompts` are unchanged.
