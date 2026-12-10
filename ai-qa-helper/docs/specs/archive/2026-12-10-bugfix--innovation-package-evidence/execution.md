# Execution: innovation package evidence

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` |
| Branch | `fix/ai-qa-helper-innovation-package-evidence` (based on `dev-ai-qa-helper` @ 787ae1f) |
| Approval Mode | gated (the user asked on 2026-12-10 to follow every methodology step up to the PR) |
| Personas | `ai-qa-helper/.agents/` (AKILI v2.48.0 templates, minimal constitution of 2026-12-10, not committed). Claude Code wrappers in `.claude/agents/`: Leader opus, Implementer sonnet, Reviewer opus (read-only `Read, Grep, Glob`) |
| Environment | `uv` at `D:\tools\uv\bin\uv.exe`, with `UV_CACHE_DIR`, `UV_PYTHON_INSTALL_DIR` and `UV_TOOL_DIR` under `D:\tools\uv\` (C: has no free space). The WindowsApps `py.exe` gives "Access is denied". |

## Task Execution History

### T1: Package evidence source, with regression tests

| Field | Value |
|---|---|
| Final status | PASS |
| Date | 2026-12-10 |
| Attempts | 1 |
| Requirements covered | FR-1 (S1 to S8), FR-2 (S1 to S3), FR-3 (S1, S2), NFR-1, NFR-2 |
| Skills | `tdd`, `systematic-debugging` (as in the task). Effort `high` instead of the `medium` default, because the task is a shared parse refactor on the live path of every AI field. |

**Attempt 1**

- **Files changed:**
  - `ai-qa-helper/app/worker/snapshot.py` (+34/−7): `RESULT_TYPE_KEY`, `PACKAGE_EVIDENCE_KEYS`, `PACKAGE_FLAG_ALIASES`; the `_control_id` helper shared with `reported_value`; the source choice at the top of `evidence_links`, with a local `flag`; one module-docstring paragraph.
  - `ai-qa-helper/tests/test_worker.py` (+167): 25 new tests. No existing test was edited.
  - `ai-qa-helper/app/contract/fields.py` (+3/−3): docstrings at lines 16 and 36 (JD-8).
  - `ai-qa-helper/README.md` (+1/−1): one sentence at line 123.
- **Baseline** (untouched tree): `149 passed in 5.13s`. `pyproject.toml` sets `addopts = "-q"`, so `pytest -q` prints no summary line; the count was read with `-v`.
- **Red run, FR-1.S1, on the unchanged `snapshot.py`** (an assertion failure, not an import or setup error):
  ```
  >       assert links_of(package(use=[pkg_element(PKG_A)])) == ([PKG_A], "result")
  E       AssertionError: assert ([], 'none') == (['https://hd...0'], 'result')
  E         At index 0 diff: [] != ['https://hdl.handle.net/10568/183220']
  tests\test_worker.py:539: AssertionError
  ```
  Full suite before the fix: 14 failed, 158 passed (172 tests). The 158 are the 149 existing tests plus 9 new tests that already passed (FR-2.S1, the FR-1.S6 negative forms and FR-3). The `42` and `True` cases of the FR-2.S3 test were added after this red run, so that falsifier (d) can raise. That brings the final count to 174.
- **Implementer verification:**
  - `uv run pytest -q` → `174 passed` (149 + 25).
  - `uv run pytest -q tests/test_worker.py -k "package or result_type"` → `26 passed, 35 deselected`.
  - `git diff --stat -- ai-qa-helper/contract ai-qa-helper/app/contract/items.py ai-qa-helper/app/worker/process.py` → empty.
- **Falsifiers.** Each mutation was run against the post-change code and then reverted; `cmp` confirmed after each revert that `snapshot.py` was byte-identical to the post-change copy.
  - (a) Source choice off → 16 red, among them `test_package_links_come_from_use_evidences` (`assert ([], 'none') == (['https://hd...0'], 'result')`), plus the S4, S7 and S8 tests. The job-level test fails with `'unavailable' == 'produced'`.
  - (b) Alias applied to every source → `test_package_10212_shape_uses_the_environment_flag_alias_only_for_package_elements`: `assert (['https://ex.../x'], 'field') == (['https://ex...y'], 'result')`.
  - (c) `scalar(...) == 10` instead of the shared helper → `test_result_type_forms_decide_package_with_the_same_parse_as_the_reported_category[10-True1]` (the `"10"` case): `assert ['https://example.org/items'] == ['https://hdl...10568/183220']`.
  - (d) Non-list guard dropped → `test_package_malformed_lists_add_nothing_and_do_not_raise[42]`: `TypeError: 'int' object is not iterable`.
- **Evidence re-run** (non-author, Leader inline, same D: environment): VERIFIED. `174 passed in 2.50s`; targeted `26 passed, 35 deselected in 1.78s`; contract diff empty.
- **Reviewer:** PASS (checklist mode, opus). Summary: "The T1 diff meets the spec. Every row of the T1 test table is present and tests its scenario, including the BUT and AND IT MUST NOT clauses. DD-1 to DD-6 are followed, and nothing changed outside the named files." The Reviewer noted that its persona puts the parallel-lens threshold at 200 diff lines (this diff has 293) and that the Leader asked for checklist mode; the command selects the mode by effort, and `high` means checklist.
- **runtime events:** one. The user's "D: only" instruction arrived after the first `uv` install had already used C:; the Implementer redid the install on D: and rebuilt `.venv`. No attempt was consumed.
- **spawns:** Implementer 49 calls, 119199 tokens, ended complete. Reviewer 11 calls, 46805 tokens, ended complete.

**Not Done / Assumptions** (Implementer, verbatim in substance; assumptions only, nothing owed):
- `42` and `True` were added to the FR-2.S3 non-list cases. Without them, "drop the guard" would not fail: `extend("str")` or `extend(dict)` silently adds nothing. Only a non-iterable value makes falsifier (d) raise, as the spec says.
- For JD-9, `FakeExtractor` takes the index from the `EvidenceSource` built in the test. The test asserts that the extractor is called with the merged `[A, B]` list and that `evidenceSourceIndex == 1` for the readiness-only link. It does not recompute the index from the real extractor.
- The FR-1.S6 parametrize ids are generated automatically (`10-True0`, `10-True1`, `raw2-True`).

**ADVISORY** (4R, recorded only, never gating):
- READABILITY: `tests/test_worker.py:193` already defines `CATEGORY = "general.result_type"`; the new block adds `RESULT_TYPE` with the same value.
- READABILITY: the new docstring line in `app/contract/fields.py` (about line 25) runs to roughly 180 characters; the lines around it wrap at about 100.
- RELIABILITY: a package with no list at all reaches `[]`/`none` through an empty loop rather than the `not isinstance(items, list)` guard the design's "Merge" row mentions. The behavior is the same and FR-2.S1 tests it.
- RISK: package elements have no `innovation_readiness_related` flag, so IRL on a package always uses scope `result` with all links (P-12, moot). T2 confirms this on real data.

**Decisions made:** effort set to `high` (reason above). No spec edits during execution.

**Issues encountered:**
- The first `uv` install, before the D: instruction arrived, left these on C:: `C:\Users\cgamboaa\.local\bin\uv*.exe`, `C:\Users\cgamboaa\AppData\Local\uv\` (cache, about 96 MB) and `C:\Users\cgamboaa\AppData\Roaming\uv\python\` (about 62 MB). It may also have added `.local\bin` to the user PATH. Not deleted; the user decides.
- The Consumers sweep (`evidence_links|read_field_input|reported_value|evidence_flag`) found new hits only at `snapshot.py:116` (`flag = spec.evidence_flag`) and in the two new `read_field_input` calls in the tests (lines 534 and 595). Existing hits are unchanged; the `eval/` hits refer to a dataset column named `reported_value`, not the function.

**Final verification:** 174 passed; contract drift empty.

**Budget (running totals vs `design.md` → Budget):**

| Measure | Budget | Actual after T1 | Delta |
|---|---|---|---|
| Tasks | 2 | 1 done, 1 pending (T2 runs after the deploy) | on budget |
| Production LOC | about 30 | 37 changed (+34/−7 in `snapshot.py`, +3/−3 docstrings in `fields.py`) | about +23% |
| Test LOC | about 110 | 167 | **about +52%: TRIPWIRE** |
| Docs | 3 lines | README 1; `fields.py` docstrings +3/−3 (inside the production count); `snapshot.py` module docstring +2 (blank line plus one sentence wrapped over two lines) | on budget |
| Review rounds | 1 | 1 | on budget |

**Budget tripwire (2026-12-10).** Test LOC came to 167 against an estimate of about 110. The cause is the 14-row test table implemented with parametrized cases (FR-1.S6 has 7 forms, FR-2.S1 has 3, FR-2.S3 has 4) plus the fixture helpers (`pkg_element`, `package`, `links_of`). This is scope already approved in the table; nothing beyond the task was added. Per `/akili-execute`, the run stops here for the user's decision. This is not logged as auto-approved.

**Tripwire decision (2026-12-10):** the user accepted the test-LOC overrun ("si, acepta y sigue con validate y el PR") and asked to continue with `/akili-validate` and the PR. T2 stays pending until the deploy.

**Validation follow-up (2026-12-10):** `/akili-validate` returned PASS with warnings (55 PASS, 8 WARN, 0 FAIL; see `validation-report.md`). The Leader applied the documentation fixes R-1 to R-4: this file (the red-run count and the docs row), `tasks.md:61`, `design.md:15` and `proposal.md:17`. R-5 (a lint gate) is out of scope and left as a recommendation.

## Deploy to qatest before merge (2026-12-10, user request)

The user asked to deploy the branch to qatest before merging PR #57, so that T2 runs on it. Only the Lambda code changed; Terraform was not run, because its state is local to the maintainer's machine.

| Step | Result |
|---|---|
| Live state before | `qa-ai-worker-test` and `qa-ai-worker-prod` both ran code identical to `787ae1f` (the deployed `app/` and `prompts/` were downloaded and diffed). Tags: `managed_by = terraform`. |
| Build | Same steps as `scripts/build.sh` (uv export, Linux arm64 wheels, `app/` and `prompts/` from `git archive 013f7e3`), zipped with Windows `tar.exe` because `zip` is not installed. `requirements.txt` was in sync. |
| Zip check | Compared with the deployed zip, only `app/worker/snapshot.py` and `app/contract/fields.py` differ. |
| Deploy | `aws lambda update-function-code --function-name qa-ai-worker-test` → `CodeSha256 ELxuMtoQ0KhArTWg+Yc4NOmX1e3uQ2EN++pQ2Pm2qa8=`, `LastModified 2026-12-10T17:19:35Z`, `LastUpdateStatus Successful`. The SQS queue was empty before the deploy. |
| Smoke | `aws lambda invoke` with `{"Records":[]}` → status 200, `{"batchItemFailures": []}`, no function error (no model call, no write). |
| Rollback | The previous zip (`CodeSha256 igXIpZCRNMQrzqqUtjpglTCPZohHt3KKElVikyNMJAI=`) is kept outside the repo; rolling back is one `update-function-code` with it. |
| Not touched | `qa-ai-worker-prod`, `qa-ai-smoke-test`, the configuration, the role, the environment variables and the queue. |

Terraform follow-up for the maintainer: rebuild the zip from `dev-ai-qa-helper` after the merge before the next `terraform apply`, so that an older local zip does not replace this code.

## T2 attempt and deploy defect (2026-12-10)

- **First run (user, `load-48`), not evidence:** the run reused `runId load-48`, created at 16:02Z, before the deploy. 765 of its 770 jobs came back `duplicate`, including the 6 jobs of 10212 and the 8 of 10211; this is the T2 Disqualifier case. **P-12 settled:** 6 fields are enqueued for 10212 (5 Impact Areas plus `general.result_type`), as the user stated. The pre-fix state was confirmed: all 6 stored items of 10212 were `no_readable_evidence`.
- **Cleanup (user-approved, option 2):** the 6 `AI#` items of `RESULT#10212` in `cgiar-qa-test` were backed up to `D:\tools\backup-10212-ai-items-2026-12-10.json` and then deleted, each with the condition `unavailableReason = no_readable_evidence`.
- **Direct invoke (17:33Z):** the Leader invoked `qa-ai-worker-test` with the 6 jobs of 10212 (`runId load-48`). The user's message "solo llega hasta el punto de limpiar dynamo; la parte de encolar se la pediremos a Santiago" arrived after this invoke had already run. Result: 6 × `failed` / `error_PromptIntegrityError`, with `calls=0` (no model call). The 6 failed items are now stored for 10212, and the `load-48` counters went up by 6.
- **Root cause, a Leader build defect:** the zip of 17:19Z was built from `git archive` with `core.autocrlf=true`, so the prompt files were converted to CRLF and their sha256 no longer matched `prompts/manifest.json`. Since 17:19Z every non-duplicate job on `qa-ai-worker-test` fails this way; the logs show that only 10212 was affected. The earlier zip check had used `diff --strip-trailing-cr`, which hid the line endings: a byte-exact check is required.
- **Corrected zip built, not yet deployed:** `git -c core.autocrlf=false archive`. All 16 prompt hashes match the manifest, and `app/` and `prompts/` are byte-identical to the previously deployed code except `snapshot.py` and `fields.py`.
- **Corrected deploy (user-approved, 17:37Z):** `update-function-code` with the corrected zip → `CodeSha256 XatkDjooALDiDd6LPEg00OI7q7uruDbnHIW4phfGVXQ=`, `LastUpdateStatus Successful`. The live code was downloaded again: all 16 prompt hashes match the manifest.
- **Second cleanup (user-approved):** the 6 `failed` items of `RESULT#10212` were backed up to `D:\tools\backup-10212-failed-items-2026-12-10.json` and deleted, each with the condition `unavailableReason = failed`. `RESULT#10212` now has 0 `AI#` items. No invoke and no enqueue after this point.
- **T2 status:** pending. Santiago enqueues the 10212 jobs; the Leader then checks the stored items read-only. Leftovers for the run owner: the `load-48` counters are 6 above `expected`, from the failed invoke.
- **Build lesson (for the maintainer and for `/akili-archive` kaizen):** on Windows, build the Lambda package from `git -c core.autocrlf=false archive` (or a checkout with `core.autocrlf=false`) and check the prompt hashes against `prompts/manifest.json` before deploying. A comparison that ignores line endings is not a valid zip check.

### T2: Real run in qatest (HITL), result of 2026-12-10

Santiago enqueued the 10212 jobs again under `runId load-48`, on `qa-ai-worker-test` with the corrected deploy (`CodeSha256 XatkDjoo…`). Every value below was read-only, from `cgiar-qa-test` and the CloudWatch logs of `qa-ai-worker-test` between 17:41:13Z and 17:41:38Z; the items were saved to the scratchpad as `after-10212.json`.

| Check (`tasks.md` T2) | Expected | Observed | Result |
|---|---|---|---|
| 10212, every enqueued field | `available` or a legitimate reason; never `no_readable_evidence` | 6/6 `available` (`createdAt` 17:41:13–17:41:38Z, after the deploy, not `duplicate`) | PASS |
| 10212 nutrition / environment `evidenceSource` | `…/186778` | both `https://hdl.handle.net/10568/186778`, index 0; worker log `evidence={'text': 1}` (scope `field`) | PASS |
| 10212 other fields `evidenceSource` | `…/183220` or `…/186778` | climate and poverty `…/186778`, index 1 (position in the merged list `[183220, 186778]`, JD-9); gender has no `evidenceSource` (level 0, empty quote); `result_type` is indicative with no source by design. Log `evidence={'text': 2}` for gender, climate, poverty and result_type (both links read, scope `result`) | PASS |
| Model calls | one per field | `calls=1` for each of the 6 jobs, outcome `produced` | PASS |
| 10211 | same outcome as before the change | Not re-evaluated: its 8 jobs came back `duplicate`, so its stored items are unchanged from before the deploy. Non-package behavior is covered locally by FR-3 (unit tests), not on real data | WARN |
| Run item `AIRUN#load-48` | `failed = 0`, `complete = true` | `expected 765`, `produced 120`, `unavailable 651`, `failed 6`, `complete` not set. The 6 `failed` are from the Leader's PromptIntegrityError invoke (see above), not from this run; `load-48` is a reused run, so its counters do not describe a clean run | WARN (artifact) |
| P-12 | job count recorded | 6 jobs for 10212: the 5 Impact Areas plus `general.result_type`. Settled in `design.md` (ledger row and count line) | PASS |

Signals for the record (behavior, not under test): gender amber 0, climate green 0, nutrition red 0, environment red 0, poverty amber 0, result_type "Knowledge Product" (indicative).

**T2 verdict (Leader):** the defect is fixed on real data. The 10212 package reads its ipsr evidence and every field is `available`, with the sources the design predicts. Two WARNs are not attributable to the fix: 10211 was not re-run, and the `load-48` counters carry the earlier failed invoke. Waiting for the user's approval at the HITL pause before T2 is marked done.

**HITL approval (2026-12-10):** the user approved T2 with both WARNs accepted ("si"). Final status of T2: PASS (HITL).

## Production deploy (2026-12-10, user-authorized)

PR #57 was merged into `dev-ai-qa-helper` (`93398aa`, 17:45:21Z). The user reported authorization to deploy to production.

| Step | Result |
|---|---|
| Code identity | `app/` and `prompts/` of `origin/dev-ai-qa-helper` equal those of `013f7e3`, from which the zip validated in qatest was built (`git diff --stat` empty) |
| Rollback copy | The previous prod zip (`CodeSha256 JBHZbzmeQjPOctTV3X5lkiuQDkeerGx3Eu2Sh2PlE+s=`, code `787ae1f`), checked against the live sha before the deploy, is kept at `D:\tools\rollback-qa-ai-worker-prod-787ae1f.zip` |
| Queue before | `qa-ai-suggestions-prod`: 0 visible, 0 in flight |
| Deploy | `update-function-code --function-name qa-ai-worker-prod` with the qatest-validated zip → `CodeSha256 XatkDjooALDiDd6LPEg00OI7q7uruDbnHIW4phfGVXQ=` (same as qatest), `LastModified 2026-12-10T17:46:46Z`, `Successful` |
| Verify | Live code downloaded again: all 16 prompt hashes match the manifest, and `app/` is byte-identical to the build |
| Smoke | `invoke {"Records":[]}` → status 200, `{"batchItemFailures": []}` (no model call, no write) |
| Not touched | Configuration, role, environment (`TABLE_NAME cgiar-qa-prod`), queue, Terraform state |

Maintainer follow-up: Terraform state still holds the old `source_code_hash`. Rebuild the zip from `dev-ai-qa-helper` with `core.autocrlf=false` (and check the prompt hashes) before the next `terraform apply`.
