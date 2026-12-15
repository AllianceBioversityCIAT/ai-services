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
