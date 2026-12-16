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

## Gate after T2 (2026-12-15)

The run stopped for the budget tripwire: test LOC +28%. The user answered "si, apruebo" to the question *"¿Aceptas el exceso de 28% en líneas de test y sigo con T3, empezando por construir el zip, verificar los hashes y subirlo a `qa-ai-worker-test`?"* That approves the overrun, and the T3 build and deploy to `qa-ai-worker-test` only. The re-enqueue (T3 step 5) is not covered by it.

### T3: Deploy to qatest and HITL (in progress)

- **Status:** `[~]`. Deployed. Waiting on the HITL candidate decision.

| Step | Result |
|---|---|
| Live state before | `qa-ai-worker-test` and `qa-ai-worker-prod` both ran `CodeSha256 XatkDjooALDiDd6LPEg00OI7q7uruDbnHIW4phfGVXQ=` (the corrected 12-10 zip). The `qa-ai-suggestions-test` queue held 0 visible and 0 in-flight messages before the deploy. |
| Build | `git -c core.autocrlf=false archive HEAD` (`cd9dfe8`) of `app/`, `prompts/` and `requirements.txt` → `D:\tools\t3-package-evidence-reprocess\`. `uv export --frozen` matches `requirements.txt`. Linux arm64 wheels (`aarch64-manylinux_2_28`, py3.13) were installed with `uv pip --target`. The zip was built with Python `zipfile`, because `zip` is not installed. The `.lock` file left by uv was removed. |
| Zip check (KZ-…-1) | Script `t3_zip_check.py` (session scratchpad): all **16 prompt hashes match** `prompts/manifest.json`, byte-exact, and no CR is present. Compared with the live zip, only `app/handlers/worker.py`, `app/worker/process.py`, `app/worker/snapshot.py` and `app/worker/store.py` differ. The 5679 dependency files are identical in names and bytes. |
| Rollback | The live zip was downloaded to `D:\tools\t3-package-evidence-reprocess\rollback\qa-ai-worker-test-XatkDjoo.zip`. Its sha256 matches the live `CodeSha256`. |
| Deploy (user-approved) | `aws lambda update-function-code --function-name qa-ai-worker-test` → `CodeSha256 kBkvdMn56kIOJnN0yVymftyu6lAbX9yWsSavVY6nIxQ=`, `LastModified 2026-12-15T20:38:48Z`, `LastUpdateStatus Successful` |
| Smoke | `aws lambda invoke` with `{"Records":[]}` → 200, `{"batchItemFailures": []}`, no function error. There was no model call and no write. |
| Not touched | `qa-ai-worker-prod`, `qa-ai-smoke-test`, the configuration, the role, the env vars and the queues |

**HITL candidate (step 4): none in qatest.** A read-only full scan of `cgiar-qa-test` (4700 items, 788 snapshots) with `t3_find_packages.py` found exactly **one** innovation package: `RESULT#10212` (`SNAP#2026#000034#00000057#0000000048`).
- It has **core links = 2**, 1 complementary entry and 2 complementary links.
- Its 6 AI items are all `available` (run `load-48`).

So by the T3 Disqualifier it does not test RC-1, because its core lists are not empty. Its items are also final, so a re-enqueue returns `duplicate` for them. None of the 8 production packages (7949, 28849, 28859, 28866, 28871, 28886, 28889, 28904) exists in `cgiar-qa-test`. For 28904, `query pk = RESULT#28904` returned Count 0, re-checked on 2026-12-15 after review.

The T3 scope assumed that such a package exists in qatest, but no premise backed that assumption. This is a spec gap for the user to decide.

**Blocked by the harness:** a read-only run of the new `read_field_input` against the 8 prod package snapshots (`cgiar-qa-prod`, `get_item` and `query` only) was denied by the auto-mode classifier as unauthorized access. It was not retried another way. It needs the user's permission.

**Options for the user:**
1. Read-only prod check. Run the new link code on the 8 prod snapshots. This shows RC-1 on the real shape, with no write.
2. Re-enqueue `load-48` in qatest (Santiago or Yeck). This tests the replace path (FR-2 and FR-3, P-8 and P-13) on real DynamoDB over about 630 `no_readable_evidence` items.
   - Cost: HTTP fetches, plus a model call for each item that now reads.
   - The `load-48` total must not change.
   - It does not test RC-1.
3. Prod deploy and the re-enqueue of the 8 packages on `load-1`. Both are out of this spec and need separate authorization.

### T3: HITL decision and RC-1 on real data (2026-12-15)

- **User decision:** "haz la lectura en prod y le pido a Santiago re-encolar load-48". This is option 1 plus option 2.
- **RC-1 on the real shape (read-only).** The branch's `evidence_links` ran locally (`cd9dfe8` code) on the prod snapshots of the 8 packages. It used `query` and `get_item` on `cgiar-qa-prod` only: no write, no Lambda, no model. Output: `D:\tools\t3-package-evidence-reprocess\prod-packages-links.txt`.

| Package | Links per tag (gender, climate, nutrition, environment, poverty) | Before (core only) |
|---|---|---|
| 7949 | 5 / result (each tag). 12 complementary links, capped at 5. | 0 / none |
| 28849 | 1 / result | 0 / none |
| 28859 | 3 / result. 8 complementary links, de-duplicated. | 0 / none |
| 28866 | 2 / result. 18 complementary links, de-duplicated. | 0 / none |
| 28871 | 0 / none (no complementary links, P-2) | 0 / none |
| 28886 | 1 / result | 0 / none |
| 28889 | 0 / none (no complementary links, P-2) | 0 / none |
| 28904 | 5 / result. 6 complementary links, capped at 5. | 0 / none |

  This matches P-2: 6 of 8 packages now get links. 28871 and 28889 stay without evidence, which is correct.
- **Before snapshot of `load-48` (qatest, read-only, 2026-12-15T20:42:58Z):**
  - `AIRUN#load-48` counters: produced 120, unavailable 651, failed 6, expected 765. The counter total is **777**.
  - Items with `runId = load-48`: 765 in total (available 120, no_readable_evidence 630, private_link 14, no_supporting_quote 1).
  - The +12 gap between the counters and the items is the known skew from the 12-10 manual deletes (P-6).
  - Saved to `D:\tools\t3-package-evidence-reprocess\load-48-before.txt`.
- **Pass criteria after Santiago's re-enqueue of `load-48`:**
  - The `load-48` counter total stays **777**.
  - Final items stay unchanged: 120 available, 14 private_link and 1 no_supporting_quote, all as `duplicate`.
  - Any `no_readable_evidence` item that changes moves `unavailable` → `produced` on `load-48` (or stays `unavailable` under another reason).
  - The `qa-ai-worker-test` logs show no `ValidationException` and no `TransactionCanceledException` other than a condition failure.
- **Pending:** Santiago re-enqueues `load-48`. Then come the after-scan, the comparison and the user's HITL approval.

### T3: load-48 re-enqueue result (2026-12-15)

- **Re-enqueue (Santiago, qatest, timeline 57, 15:59 COT = 20:59Z).** The API answered expected 753, sent 753, failed 0. onecgiar_qa rewrote `expected` from 765 to 753. 12 items of `load-48` were not in this enqueue.
- **Worker logs** (`/aws/lambda/qa-ai-worker-test`, from 20:55Z, saved to `D:\tools\t3-package-evidence-reprocess\load-48-joblogs.txt`):
  - 753 `job:` lines, all `run=load-48`.
  - 618 `unavailable/no_readable_evidence` are the replaceable items. They were reprocessed (no `duplicate`), still had no readable evidence, and were not written (DD-3).
  - 135 `duplicate` are exactly the final items: 120 available + 14 private_link + 1 no_supporting_quote.
  - **0 model calls.**
  - 0 matches for `ValidationException`, `TransactionCanceled`, `ERROR`, `Traceback` and `Task timed out`.
  - 10212 (6 fields) and 10211 (8 fields) are all `duplicate`, because their items are `available` (final).
- **Queues after:** `qa-ai-suggestions-test` holds 0 visible and 0 in-flight messages. The DLQ holds 0.
- **Counters after:** `AIRUN#load-48` reads produced 120, unavailable 651, failed 6. The total is **777**, unchanged. `expected` is 753.
- **Items after:** 765 in total (available 120, no_readable_evidence 630, private_link 14, no_supporting_quote 1). This is identical to the before scan. The newest `createdAt` is `2026-12-10T17:41:38Z`, so nothing was written.
- **Pass criteria:** all met. The total is unchanged, final items stayed `duplicate`, nothing errored, and NFR-3 held (no model call without new evidence).
- **Limits, stated plainly:**
  - **The replace transaction did not run on real DynamoDB.** None of the 618 items had new readable evidence, so no write happened. P-13 is confirmed live: the `lookup` projection without `status` ran 753 times with no `ValidationException`. P-8 and the `runId` condition on the Put are **not** confirmed live. They are covered only by the store unit tests.
  - RC-1 was not exercised in qatest, because the only package has core links. It is confirmed on the real prod shape by the read-only check above.
  - The first live replace will be the prod re-enqueue of the 6 packages with complementary links. That step needs separate authorization.
  - `expected` 753 against a counter total of 777 is the skew from 12-10 (P-6) together with onecgiar_qa's new `expected`. This spec does not repair stored counters.
- **Status:** awaiting the user's HITL approval.

### T3: seeded replace test on 10212 (2026-12-15, user-approved)

- **Why:** the `load-48` re-enqueue did not exercise the replace transaction on real DynamoDB, because no item gained readable evidence. The user approved this request: "si, prepara los 6 items de 10212".
- **Backup:** the 6 `AI#` items of `RESULT#10212` (all `available`, `runId load-48`) were saved to `D:\tools\t3-package-evidence-reprocess\backup-10212-available-items-2026-12-15.json`.
- **Seed (one `TransactWriteItems`, 7 actions on 7 distinct items):**
  - 6 Puts rewrite each item as `unavailable/no_readable_evidence`, in the shape of a worker-written NRE item. They keep `pk`, `sk`, `suggestionId`, the identity, `promptVersion`, `snapKey`, `createdAt`, `fieldKey`, `resultCode`, `runId` and `reportedValue`. Each Put is conditional on `status = available AND runId = load-48 AND attribute_not_exists(unavailableReason)`.
  - 1 Update on `AIRUN#load-48`: `ADD produced -6, unavailable +6`, conditional on `produced = 120 AND unavailable = 651 AND failed = 6`.
  - The qatest queue was empty before the write.
- **State after the seed:** `AIRUN#load-48` reads produced 114, unavailable 657, failed 6, expected 753. The total is still 777. All 6 items of 10212 read `unavailable/no_readable_evidence`, run `load-48`.
- **Expected after Santiago's next `load-48` re-enqueue:**
  - The 6 jobs of 10212 are reprocessed, with about 6 model calls. Each item is replaced in place, keeping `runId load-48`.
  - Each `available` outcome moves `unavailable −1, produced +1` on `load-48`. If all 6 come back `available`, the counters return to exactly 120/651/6.
  - The total stays 777 in every case.
  - No `ValidationException` and no `TransactionCanceledException` other than a condition failure.
  - The other 747 jobs behave as in the first re-enqueue.
- **Rollback, if the test fails:** restore the 6 items from the backup file with conditional Puts, and apply `ADD produced +6, unavailable -6` on `AIRUN#load-48`.

### T3: seeded replace test result (2026-12-15)

- **Re-enqueue:** Santiago re-enqueued `load-48` in qatest around 21:13Z. The queue was drained by 21:15:31Z.
- **10212 (the seeded package):**
  - All 6 jobs came back `outcome=produced`, with `calls=1` each.
  - Signals: gender amber, result_type indicative, climate green, environment red, nutrition amber, poverty amber.
  - The 6 items now read `available`, with new `createdAt` values from 21:13:54Z to 21:14:26Z. **`runId` stays `load-48`.**
  - The replace transaction ran on real DynamoDB six times with no error.
    - **DD-6 transaction shape accepted** (one Put plus one Update on distinct items), which is consistent with P-8.
    - **The DD-5 condition** (`unavailableReason` and `runId`) is valid on real DynamoDB and passes on the correct state.
    - Its **reject path** (a reason or `runId` changed concurrently) did not run live. Only the store unit tests cover it (FR-2.S5).
- **All 753 jobs** (`load-48-joblogs-run2.json`):
  - all `run=load-48`;
  - 618 `unavailable/no_readable_evidence`, which were not written;
  - 129 `duplicate`, the final items (135 minus the 6 items of 10212 that were replaceable this time);
  - 6 `produced`;
  - **6 model calls in total.**
- **Errors**, counted over every log page from 21:05Z: `ValidationException` 0, `TransactionCanceled` 0, `ConditionalCheckFailed` 0, `ERROR` 0, `Traceback` 0, `Task timed out` 0. The DLQ holds 0.
- **Counters:** `AIRUN#load-48` reads produced 120, unavailable 651, failed 6, expected 753.
  - This is exactly the pre-seed state. The 6 replaces moved `unavailable −6, produced +6` on the owning run.
  - **The total stayed 777.** During the seed this holds by construction, because the Leader wrote that counter update to keep the total. The evidence is the worker's replace step: 114/657 → 120/651, total unchanged (FR-3.S1, DD-4).
- **Items after run 2** (read-only scan, `load-48-after-run2.txt`): 765 in total (available 120, no_readable_evidence 630, private_link 14, no_supporting_quote 1). This is identical to the before scan of run 1, so the loop is closed.
- **Pass criteria:** all met.
  - FR-2.S1: an NRE item becomes available, not `duplicate`.
  - FR-3.S1: the change is counted on the same run, and the total is unchanged.
  - NFR-3: the model was called only where evidence is readable, 6 of 753 jobs.
  - P-13 holds live: the projection has no `status`.
  - The DD-6 shape is accepted live, consistent with P-8.
- **Monitor issue (Leader):** the first wait loop broke, because `aws logs … --output text` prints one count per page (`571\n0`). The error recounts above sum every page.
- **Still not exercised in qatest:**
  - RC-1 with a complementary-only package: no such package exists in qatest. It is covered by the read-only prod check.
  - FR-3.S2a and S2b (a delivery under a different run): by design, the route re-enqueues on the same load (P-15).
  - The DD-5 reject path, a concurrent change: covered by the store unit tests only.
  - **The complementary shape read by the deployed code:**
    - 10212 has 2 core links and 2 complementary links. The log does not show which of them fed its jobs.
    - The complementary shape was read only by the local prod check, which used the same commit as the deployed code.
- **Status:** see "T3: review and HITL approval" below.

### T3: review and HITL approval (2026-12-15)

- **HITL approval.** Santiago, relayed by the user: "Confirmado en pantalla Cris: el 10212 muestra sus 6 tarjetas de 'AI suggestion' y ninguna dice 'Suggestion not available'. Reprocesamiento validado en qatest."
  - In the same message, the user asked to proceed, in these exact words: "Dale con prod; cuando esté desplegado me avisas y re-encolamos los 8 paquetes (7949, 28849, 28859, 28866, 28871, 28886, 28889, 28904) con el OK de Yeck. Con esto, despleguemos en prod, y generemos el pr".
- **Prod steps, proposed as separate authorizations (T3 Done, second bullet).** Both are outside this spec (proposal Non-Goals).
  1. **Deploy to `qa-ai-worker-prod`.** Authorized by the user in the message above. It uses the same verified zip (`kBkvdMn5…`), with a prod rollback copy and an empty queue checked first.
  2. **Re-enqueue `load-1` in prod** for the 8 packages. Santiago runs it, with Yeck's OK. Before running it, check that all 8 packages are in the enqueued set: in qatest, onecgiar_qa re-enqueued 753 of 765 items and rewrote `expected`.
- **Attempt 1: Reviewer FAIL.** Checklist mode with override (c), because T3 produces derived evidence. A condensed version of its report follows; the full text was passed unchanged to attempt 2.
  > STATUS: FAIL. The T3 evidence holds up and the counts agree with each other (765, 777, 753 = 618 + 135 and 618 + 129 + 6, and the seed went 114/657 back to 120/651). The KZ-…-1 row is met. The deviation stays inside what the task meant, so no Pivot was needed. Three record defects block marking T3 Done.
  > 1. One claim goes further than the evidence. "DD-5 condition … confirmed live" and "P-8 and P-13 now hold on real DynamoDB": only the branch where the condition is true ran live. Rule: T3 Verification and override (c). Fix: reword it, and list the reject path as not exercised.
  > 2. A count in the record contradicts itself. "None of the 8 production packages" lists only 7 IDs, and 28904 is missing. Fix: add 28904 and confirm it is also absent from qatest.
  > 3. The record does not meet T3 Done. The HITL outcome and the separate prod proposals are not recorded. Fix: add a HITL approval entry, then set T3 `[x]`.
  > ADVISORY: the 777 total during the seed holds by construction; run 2 has no item after-scan; nothing shows which links 10212 used; check that all 8 packages are in the prod enqueued set; tasks.md T3 step 4 assumed a qatest candidate without a premise, so it needs a Kaizen note.
- **Attempt 2: record fixes (Leader; T3 has no code).**
  - Issue 1: the seed-result section is reworded. DD-6 shape accepted, consistent with P-8. The DD-5 condition passes on the correct state, and its reject path is unit-test only.
  - Issue 2: 28904 is added. `query RESULT#28904` on `cgiar-qa-test` returned Count 0.
  - Issue 3: this entry.
  - Advisory items applied:
    - the 777-by-construction note;
    - the run 2 item after-scan, which reads 765 = 120/630/14/1, identical to before;
    - the note on which links 10212 used;
    - the enqueued-set check in prod step 2.
  - **Kaizen candidate:** T3 step 4 assumed that a qatest package with empty core lists existed, but no premise verified it. `/akili-archive` should record this as a lesson.
- **Runtime events:** none.
- **Attempt 2: Reviewer PASS.** All three issues are fixed and nothing new is over-claimed. The record counts agree with the `load-48-after-run2.txt` artifact.
  - ADVISORY items applied: "verbatim" was changed to "condensed", and the user quote now holds the exact words only.
  - ADVISORY items carried to the prod steps: record the full prod `CodeSha256` and compare it with qatest; watch the prod logs for `ConditionalCheckFailed` and `TransactionCanceled` during the re-enqueue.
- **Final status: PASS** (2 Reviewer attempts, 1 FAIL on the record only). HITL was approved by the user.

**Spawns (T3):**
- reviewer, attempt 1: 10 calls, 41,441 tokens, ended complete
- reviewer, attempt 2: 6 calls, 33,983 tokens, ended complete

**Budget, final totals:**

| Item | Actual | Budget |
|---|---|---|
| Tasks | 3 of 3 | 3 |
| Code LOC | +92 | about 90 |
| Test LOC | +307 (overrun approved by the user at the T2 gate) | about 240 |
| Docs LOC | 7 | about 15 |
| Review rounds | 5: T1 1, T2 2 parallel lenses, T3 2 | 3 |

**Review rounds also exceeded the budget, 5 against 3.**
- Cause: T2's lens pair counted 2 rounds, and T3's record-only FAIL added 1 more.
- It surfaced only at this final gate, because the T3 rework was a records fix. The user is told in the closing summary. It is not logged as auto-approved.

## Summary

All 3 tasks are `[x]`.
- **T1** reads package evidence from complementary innovations.
- **T2** reprocesses `no_readable_evidence` items and counts replaces on the owning run.
- **T3** was validated in qatest:
  - the `load-48` re-enqueue;
  - a seeded replace on 10212, on real DynamoDB, with the total unchanged;
  - a read-only prod check showing that 6 of the 8 packages now get links.
- Follow-ups outside this spec: the prod deploy, the `load-1` re-enqueue of the 8 packages, and `/akili-archive`, which needs a Kaizen note on the T3 premise gap.

## Prod deploy (2026-12-15, user-authorized, outside this spec)

| Step | Result |
|---|---|
| Authorization | The user: "Con esto, despleguemos en prod, y generemos el pr" |
| Before | `qa-ai-worker-prod` ran `CodeSha256 XatkDjooALDiDd6LPEg00OI7q7uruDbnHIW4phfGVXQ=` (`LastModified 2026-12-10T17:46:46Z`). `qa-ai-suggestions-prod` held 0 visible and 0 in-flight messages, and the prod DLQ held 0. Both were re-checked immediately before the update. |
| Rollback copy | `D:\tools\t3-package-evidence-reprocess\rollback-prod\qa-ai-worker-prod-XatkDjoo.zip`. Its sha256 matches the live `CodeSha256`. |
| Deploy | `update-function-code` with the same file deployed to qatest → `CodeSha256 kBkvdMn56kIOJnN0yVymftyu6lAbX9yWsSavVY6nIxQ=`. That is identical to qatest's value, so it is the same build. `LastModified 2026-12-15T21:32:40Z`, `LastUpdateStatus Successful`. |
| Smoke | `invoke` with `{"Records":[]}` → 200, `{"batchItemFailures": []}`. There was no model call and no write. |
| Not touched | Configuration, role, env vars, queues, `qa-ai-smoke-prod`. Terraform was not run. |

- **`load-1` baseline (prod, read-only, 21:29:58Z)** for the re-enqueue:
  - `AIRUN#load-1` reads produced 88, unavailable 57 and no `failed` attribute. The counter total is 145, and `expected` is 117.
  - Items with `runId = load-1`: 145 in total (available 88, no_readable_evidence 55, no_supporting_quote 2).
  - Each of the 8 packages has 6 items, all `no_readable_evidence`, run `load-1`.
  - Saved to `D:\tools\t3-package-evidence-reprocess\load-1-prod-before.txt`.
- **Expected after the re-enqueue (Santiago, with Yeck's OK):**
  - The packages with links (7949, 28849, 28859, 28866, 28886, 28904) move from `no_readable_evidence` to suggestions, where their links are readable.
  - 28871 and 28889 stay unchanged.
  - The `load-1` total stays 145.
  - No `ConditionalCheckFailed` or `TransactionCanceled` appears in `/aws/lambda/qa-ai-worker-prod`.
- **Terraform follow-up for the maintainer:** rebuild the zip from `dev-ai-qa-helper` after the merge, before the next `terraform apply`, so that an older local zip does not replace this code.

### Prod `load-1` re-enqueue (2026-12-16 02:16 UTC): the 8 packages were not sent

- **Launched by:** Santiago, with Yeck's OK, timeline 2 ("December testing batch"). The API answered expected 13 / sent 13 / failed 0.
- **What the worker received:** 13 jobs, all for results 31595 (6) and 31598 (7). Every one came out `duplicate`. 0 model calls, 0 errors in `/aws/lambda/qa-ai-worker-prod`, prod queue and DLQ empty afterwards.
- **The 8 packages:** no job reached the worker. Each still holds 6 `no_readable_evidence` items on `load-1`, last written 2026-12-03.
- **Cause (read-only, onecgiar_qa `server/src/ingestion`):** the re-enqueue route sends only the load's memberships with `status = 'pending'` and no `endedAt` (`loads.store.ts` `listAiJobMemberships`). On load 1 only 31595 and 31598 are still pending; the packages are not, so the route cannot reach them. This is the route's documented behavior (FR-3 of the enqueue spec), not a defect of this fix.
- **Side effect:** the re-enqueue rewrote `AIRUN#load-1.expected` from 117 to 13. `produced` 88 and `unavailable` 57 did not change.
- **Status:** the prod check of the replace path is still pending. Reaching the 8 packages needs a different way to enqueue them, which is a decision for the user and Yeck.

### Prod: the 8 packages sent straight to the worker queue (2026-12-16 02:41 UTC)

- **Approval:** the user, with Yeck's approval, asked for the 48 jobs to be sent directly to `qa-ai-suggestions-prod`, because the QA re-enqueue route only reaches `pending` memberships (previous entry).
- **Messages:** 48 jobs (8 packages × 6 fields), built from the stored prod items on `load-1`. Each has the shape the QA API sends (`runId`, `resultCode`, `snapKey`, `fieldKey`, `promptVersion`; `ai-enqueue.service.ts`), and each matched its item `sk`. File: `D:\tools\t3-package-evidence-reprocess\prod-8-packages-jobs.json`. SQS answered sent 48 / failed 0. `expected` was not touched.
- **Worker result (02:41–02:45 UTC):** 48 jobs, 36 model calls, 0 errors (no `ConditionalCheckFailed`, `TransactionCanceled`, exceptions or timeouts). Queue and DLQ empty afterwards.

  | Package | Outcome |
  |---|---|
  | 7949, 28849, 28859, 28866, 28886, 28904 | 6 of 6 `produced` (replaced `no_readable_evidence` with a suggestion) |
  | 28871, 28889 | 6 of 6 `no_readable_evidence` again, no write |

- **Counters `AIRUN#load-1`:** produced 88 → 124 and unavailable 57 → 21. The total stays 145, so the replace path moved the counts on the stored run, live in prod, 36 times. `expected` stays 13 (from the earlier route re-enqueue).
- **Status:** the fix is confirmed in prod for the complementary-evidence reading (T1) and the replace path (T2).
