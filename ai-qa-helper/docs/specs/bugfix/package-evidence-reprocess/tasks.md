# Tasks: package evidence reprocess

**In one line:** T1 changes how package links are read. T2 changes how a replaced item is written and counted. T3 deploys to qatest and runs the HITL check. T1 and T2 are independent, and T3 needs both. Prod deploy and the re-enqueue are not tasks of this spec: each needs its own authorization (proposal Non-Goals).

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/package-evidence-reprocess` (under `ai-qa-helper/docs/specs/`) |
| Depth | Lite (Bug Mode) |
| Design | `design.md` (JUDGMENT: APPROVED, 2026-12-15) |
| Baseline | `origin/dev-ai-qa-helper` @ `f13157a`. `.venv/Scripts/python.exe -m pytest tests -p no:cacheprovider` reports **174 passed**, and `tests/test_worker.py` reports 61 passed (2026-12-15). |
| Red runs | Observed on `f13157a` with `D:\claude-temp\claude\s\367602212613\scratchpad\red\baseline.py` (outside the repo, using the real `tests/test_worker.py` fakes), on 2026-12-15 |

## T1: Package links include complementary entries

- **Status:** [x]
- **Size:** S (about 15 LOC of code, about 90 of tests)
- **Depends on:** none
- **Requirements:** FR-1 (S1 regression, S2, S3, S4, S5), NFR-1
- **Design:** Backend Module Design › snapshot.py; DD-1; P-1, P-3, P-10
- **Scope:**
  - `app/worker/snapshot.py`, package branch of `evidence_links` (`:115-121`): after the core lists, take each dict entry of `ipsr_step_3.complementary_components` and append its `use_evidences` and then its `readiness_evidences`.
  - Skip anything that is not a list or a dict.
  - Update the module docstring (`:12-13`).
  - README › Worker step 3.
  - Backend route: none, project conventions.
- **Tests (new, in `tests/test_worker.py`):**
  - FR-1.S1: the 7949 shape gives `[A, B]` with scope `result`.
  - FR-1.S2: `[C1, E1, E2, E3, E4]`.
  - FR-1.S3: `environment_tag` gives `[R]` with scope `field`, and `gender_tag` gives `[U, R]` with scope `result`.
  - FR-1.S4: malformed shapes do not raise and give only the valid entry's links.
  - FR-1.S5: type 7 with `evidence.items` plus `complementary_components` gives `[X]`.
- **Verification:**
  - `.venv/Scripts/python.exe -m pytest tests -p no:cacheprovider` passes with 174 + the new tests.
  - `git diff --stat -- contract prompts` is empty.
- **Falsifier:** remove the complementary loop. FR-1.S1 then reads `[]`/`none`, and FR-1.S2 drops E1..E4.
- **Red run:** observed at `f13157a`: `FR-1.S1 links: [] scope: none`.
- **Disqualifier:**
  - FR-1.S1 is not evidence if its fixture has a non-empty core list, because then the old code would also pass.
  - FR-1.S2 is not evidence if E1 does not appear in two places.
  - FR-1.S3 is not evidence if U also carries the flag.
- **Consumers:** `app/worker/process.py:91` (`read_field_input`). Existing snapshot tests: `tests/test_worker.py:117-141`, `:489-498`, `:534`, `:595`. These must pass unchanged.
- **Review:** checklist. This is a small pure function with table tests.
- **Done:**
  - The FR-1 tests are green.
  - The red was observed by reverting the loop, and it is quoted in `execution.md`.
  - The full suite is green.
  - README step 3 is updated.
- **Skills:** systematic-debugging, tdd

## T2: Replace rule and counting on the owning run

- **Status:** [x]
- **Size:** M (about 75 LOC of code, about 150 of tests)
- **Depends on:** none (parallel-safe with T1: no shared file except `tests/test_worker.py`, in separate sections)
- **Requirements:** FR-2 (S1 regression, S2–S7), FR-3 (S1, S2a regression, S2b, S3, S4), NFR-2, NFR-3
- **Design:** store.py and process.py sections; DD-2 to DD-6; P-4 to P-9, P-12 to P-15
- **Scope:**
  - `app/worker/store.py`:
    - `StoredState(reason, run_id)`.
    - `lookup` returns `None` or a `StoredState`, with projection `unavailableReason, runId`, and absence decided from the `Item` as today.
    - `write(item, counter, replaces: StoredState | None = None)`.
    - Replace mode:
      - The item's `runId` is set to `replaces.run_id`.
      - Put condition `unavailableReason = :oldReason AND runId = :oldRun`.
      - One Update on the stored run, with `ADD #new :one, #old :minus` (or no ADD when the old and new counters are the same).
      - The identity `SET if_not_exists` stays on every Update.
      - The Put stays at index 0.
    - Update the module docstring.
  - `app/worker/process.py`:
    - `REPLACEABLE = {failed, no_readable_evidence}`.
    - Final stored item → `duplicate`, with no extractor or model call.
    - The no-write rule (DD-3): the report is the outcome, never `duplicate`.
    - `_suggest`, `_Job.unavailable` and `record_failure` pass the stored state.
  - `app/handlers/worker.py:30-32`: the docstring.
  - `tests/test_worker.py`:
    - Rewrite `FakeStore` (`:45-71`) so it keeps the stored run and counts there.
    - Update the store tests at `:440-460` and `:477-484` to the new API.
  - README › Worker steps 1 and 6, and `:130-131`.
  - Backend route: none, project conventions.
- **Tests (new or updated):**
  - Process tests: FR-2.S1, S2 (item unchanged: same `runId` and `createdAt`), S3 (each final reason, with extractor and model calls = 0), S4, S6, S7, and FR-3.S1, S2a, S2b, S4.
  - Store tests against a recording client:
    - `get_item` uses the projection `unavailableReason, runId`, with no `status` (P-13).
    - Replace makes exactly 2 transaction items, with the Put at index 0.
    - The Put condition holds the old reason and the old run.
    - The Update key is the **stored** run.
    - Different counters give `ADD` with both counters.
    - Same counter gives no `ADD`, and no expression names one path twice (P-14).
    - Identity `if_not_exists` is present (FR-3.S3).
    - Insert mode is unchanged.
    - A concurrent write (`ConditionalCheckFailed` at `reasons[0]`) returns False, which covers FR-2.S5.
- **Verification:**
  - `.venv/Scripts/python.exe -m pytest tests -p no:cacheprovider` is green.
  - `test_a_failed_job_can_be_replaced_and_counters_move` passes without being edited.
  - `git diff --stat -- contract prompts` is empty.
- **Falsifiers:**
  - (a) Restore `lookup` returning `done` for `no_readable_evidence`. FR-2.S1 → `duplicate`.
  - (b) Put the Update on `item.runId` of the message. FR-3.S2a/S2b then count on `load-2`.
  - (c) Let `failed` overwrite `no_readable_evidence`. FR-2.S6 then writes.
  - (d) Use `ADD #c :one, #c :minus` for the same counter. The store test rejects the duplicate path.
  - (e) Project `status`. The store test fails.
- **Red run:** observed at `f13157a`:
  - `FR-2.S1 second: duplicate llm calls: 0`.
  - `FR-3.S2b runs: {'load-1': {'produced': 0, 'unavailable': 0, 'failed': 1}, 'load-2': {'produced': 1, 'unavailable': 0, 'failed': -1}} item runId: load-2`.
- **Disqualifier:**
  - A green FR-3.S2a/S2b is not evidence if `FakeStore` still counts on `item.runId` of the message. The Reviewer checks that the fake reads the stored run.
  - A store test that only checks that a call happened, and not the `TransactItems` contents and keys, is not evidence for DD-5/DD-6.
- **Consumers:**
  - Code: `app/handlers/worker.py:46` (builds the store), `:80`, `:94`.
  - Tests: `tests/test_worker.py:45-71` (`FakeStore`), `:166`, `:340-359`, `:394-409`, `:431-484`.
  - Outside the repo: onecgiar_qa reads the items by key and the run counters (P-9, P-12). Nothing there changes.
- **Review:** full. This changes concurrency and counter semantics on shared state.
- **Done:**
  - All FR-2 and FR-3 tests are green.
  - Falsifiers (a)–(e) were each executed and observed red, and are quoted in `execution.md`.
  - The full suite is green.
  - The docs are updated.
- **Skills:** systematic-debugging, tdd, aws-serverless

## T3: Deploy to qatest and HITL

- **Status:** [ ]
- **Size:** S (no code)
- **Depends on:** T1, T2 (merged into the task branch and reviewed)
- **Requirements:** the "real snapshot or DynamoDB" defect class; FR-1.S1, FR-2.S1 and FR-3 on real data; P-8 and P-13 on real DynamoDB
- **Design:** Budget; P-8, P-13, P-15; KZ-bugfix--innovation-package-evidence-1 and -2
- **Scope:**
  1. Build the Lambda zip from the branch with `core.autocrlf=false`. Check every hash in `prompts/manifest.json` against the zip contents. The build goes in a folder on D:.
  2. Keep a rollback copy of the live `qa-ai-worker-test` zip on D:.
  3. **With the user's explicit OK**, run `update-function-code` on `qa-ai-worker-test` only.
  4. Pick a qatest package with empty core lists and complementary links whose items are `no_readable_evidence`, with a read-only query.
  5. **With the user's OK and Santiago or Yeck for the route**, re-enqueue its load.
  6. Read-only checks before and after:
     - The package items change to `available` (or to another reason).
     - The owning run's `produced + unavailable + failed` does not change.
     - Final items stay as they were.
     - No `ValidationException` appears in the `qa-ai-worker-test` logs.
- **Verification:**
  - Read-only scans and queries, before and after, recorded in `execution.md`.
  - The CloudWatch log lines `job:` for the package.
- **Falsifier:** if the re-enqueue returns only `duplicate` for the package, T2 is not deployed (or the item is final). If the run total changes, DD-4 fails on real DynamoDB.
- **Red run:** n/a. This is a HITL check on deployed code. The pre-fix behavior is already in prod (proposal Reproduction).
- **Disqualifier:** a package whose core lists are not empty does not test RC-1. A run that also received a new sync between the two scans makes the total comparison worthless: report it instead.
- **Consumers:** n/a.
- **Review:** checklist. The HITL is judged by the user at the pause.
- **Done:**
  - The user approves at the HITL pause.
  - The prod deploy and the re-enqueue of the 8 packages are proposed to the user as separate, authorized steps.
- **Skills:** aws-serverless

## Coverage

| Clause | Task |
|---|---|
| FR-1.S1–S5 (including the S1 BUT and the S4 AND IT MUST) | T1 |
| FR-2.S1–S7 (including the S1 BUT, the S5 AND IT MUST and the S6 BUT) | T2 |
| FR-3.S1, S2a, S2b (both BUTs), S3 (BUT), S4 (AND IT MUST) | T2 |
| NFR-1 | T1 and T2 (`git diff --stat -- contract prompts` empty) |
| NFR-2 | T2 (store tests: one transaction, one `get_item`) |
| NFR-3 | T2 (FR-2.S2 and S3: extractor and model call counts) |
| Real data and real DynamoDB | T3 |

Skip-eligible tasks: none.
