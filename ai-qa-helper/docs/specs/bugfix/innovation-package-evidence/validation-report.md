# Validation Report — Innovation package evidence

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` (under `ai-qa-helper/docs/specs/`) |
| Type / Depth | Bug (Bug Mode) / Lite; `AI Agent: no` (`requirements.md` Document Control) |
| Command | `/akili-validate bugfix/innovation-package-evidence` |
| Auditor | T3 Auditor (independent; not the author of the code) |
| Date | 2026-12-10 |
| Branch | `fix/ai-qa-helper-innovation-package-evidence` |
| Audited range | `787ae1f` (`dev-ai-qa-helper`) .. `2541793`, plus the uncommitted 2-line append to `execution.md` (tripwire decision) |
| Inputs | `proposal.md`, `requirements.md`, `design.md`, `judgment.md`, `tasks.md`, `execution.md`; no `test-report.md` |
| Constitution | Root `AGENTS.md`, `ai-qa-helper/README.md`. No `docs/prd.md`, `docs/ux-ui/design.md`, `docs/trd/trd.md`, `docs/infrastructure.md` or `docs/specs/general-setup/` |
| Mode | Read-only. The only file written is this report. No AWS, Bedrock or network call; `scripts/e2e_test.py` was not run |

## Summary

**Verdict: PASS_WITH_WARNINGS.** The code meets every functional and non-functional requirement. Every scenario and every BUT / AND IT MUST / AND IT MUST NOT clause has a test that actually asserts it. The suite is green (174 passed), and the auditor independently reproduced the red run and all four falsifiers in a scratch copy. No FAIL. The warnings are documentation drift, a missing lint gate, and T2, which is pending by design. T2 blocks archiving, not the PR.

| Level | Count |
|---|---|
| PASS | 55 |
| WARN | 8 |
| FAIL | 0 |
| BLOCKED | 0 |

Counts cover the rows of the Task, File, Build, Requirement-clause, Design and Constitution tables below. Advisory 4R items are not counted.

## Task Completion

| Task | Status in `tasks.md` | Evidence | Result |
|---|---|---|---|
| T1 Package evidence source, with regression tests | done; all 5 done criteria checked | `execution.md` T1: baseline `149 passed`, FR-1.S1 assertion-level red quoted, 4 falsifiers, Reviewer PASS, non-author re-run `174 passed`. Re-verified by this audit (see Build Integrity and Test Evidence) | PASS |
| T2 Real run in qatest (HITL) | pending (after merge to `dev-ai-qa-helper` and deploy) | None yet, as designed. Needs the paid model and the maintainer's OK. It also settles P-12 (UNVERIFIED) | WARN (expected-pending; **blocks archive**, not the PR) |

## File Existence

Rows from `design.md` → Extended Directory Structure and Backend Module Design.

| Design row | File / element | Found at | Result |
|---|---|---|---|
| Result-type helper shared with `reported_value` | `_control_id` | `app/worker/snapshot.py:104-112`; used at `:96` and `:117` | PASS |
| Two constants for the ipsr keys | `PACKAGE_EVIDENCE_KEYS` (one tuple, ordered) | `app/worker/snapshot.py:48` | PASS |
| Flag alias (DD-6) | `PACKAGE_FLAG_ALIASES` | `app/worker/snapshot.py:51` | PASS |
| Source choice before the loop | `evidence_links` | `app/worker/snapshot.py:115-127` | PASS |
| Module docstring line about packages | docstring | `app/worker/snapshot.py:12-13` | PASS |
| `fields.py` docstrings (JD-8) | lines 16-17, 36 | `app/contract/fields.py:16-17,36` | PASS |
| Package tests (snapshot and job level) | 14 test functions, 25 test cases | `tests/test_worker.py:501-665` | PASS |
| README sentence | §Snapshot step 3 | `README.md:123` | PASS |

## Build Integrity

The repository has no lint or type-check configuration: `pyproject.toml` declares only `pytest` in the dev group, with no `[tool.ruff]`, `[tool.mypy]` or similar section, and the README names no linter.

| Check | Command (from `ai-qa-helper/`, uv at `D:\tools\uv\bin\uv.exe` with the three `UV_*` variables on D:) | Result line (verbatim) | Result |
|---|---|---|---|
| Full suite | `uv run pytest -o addopts=""` | `============================= 174 passed in 3.09s =============================` | PASS |
| Targeted | `uv run pytest -o addopts="" tests/test_worker.py -k "package or result_type"` | `====================== 26 passed, 35 deselected in 2.04s ======================` | PASS |
| Byte-compile | `uv run python -m compileall -q app` | no output, exit 0 | PASS |
| Contract / dependency drift | `git diff --stat 787ae1f..HEAD -- ai-qa-helper/contract ai-qa-helper/app/contract/items.py ai-qa-helper/app/worker/process.py ai-qa-helper/pyproject.toml ai-qa-helper/uv.lock ai-qa-helper/requirements.txt` | empty | PASS |
| Lint / type check | none configured | not run | WARN (gap). Smallest useful additions: `uvx ruff check app tests`, and `uvx mypy app` if typing is to be gated |

Counts: 149 existing + 25 new = 174. Targeted 26 = the 25 new + the existing `test_reported_result_type_maps_catalogued_ids_only`. The existing tests are untouched: the `tests/test_worker.py` diff is one append hunk (`@@ -496,3 +496,170 @@`).

## Requirement Coverage

Test names are in `tests/test_worker.py`; line numbers are the function definitions. Each test was read to confirm that its assertions test the clause, not only that its name matches.

| ID / clause | Clause text | Code evidence | Test (assertion checked) | Result |
|---|---|---|---|---|
| FR-1.S1 THEN | "the links are `["https://hdl.handle.net/10568/183220"]` and the evidence scope is `result`" | `snapshot.py:117-123,140-143` | `test_package_links_come_from_use_evidences` (:538): `== ([PKG_A], "result")` | PASS |
| FR-1.S1 BUT | "it must NOT end as `no_readable_evidence` when that link is readable" | `snapshot.py:117-123` → `process.py:91-93` | `test_package_job_with_readable_use_evidence_is_available_and_indexes_the_merged_list` (:542): `outcome == "produced"`, `status == "available"`, `evidenceSource == PKG_A`; JD-9 part asserts `extractor.calls == [[PKG_A, PKG_B]]` and `evidenceSourceIndex == 1` | PASS |
| FR-1.S2 | "the URL appears once, at its first position (from `use_evidences`)" | `snapshot.py:136-137` (existing dedup) | `test_package_same_url_in_both_lists_is_read_once_at_its_first_position` (:559): `[PKG_A, PKG_B, c]`, extractor called with the same deduplicated list | PASS |
| FR-1.S3 | "the 4 from `use_evidences` followed by the first link from `readiness_evidences` (5 in total)" | `snapshot.py:48,119-122,143` | `test_package_links_are_use_first_then_readiness_capped_at_five` (:567): exact list `u0..u3, r0`, scope `result` | PASS |
| FR-1.S4 | "`use_evidences` is missing or empty … that link is used" | `snapshot.py:120-122` | `test_package_with_only_readiness_evidences_uses_them` (:575): loops over `None` and `[]` | PASS |
| FR-1.S5 THEN | "only the ipsr links are used" | `snapshot.py:117-125` | `test_package_never_reads_evidence_items` (:580): `== ([PKG_A], "result")` with a flagged `evidence.items` present | PASS |
| FR-1.S5 AND IT MUST NOT | "mix `evidence.items` into a package's links" | same | same test, second assertion: empty ipsr lists + `evidence.items` → `([], "none")` | PASS |
| FR-1.S6 THEN | "`10`, `"10"` or `{"value": 10}` … treated as a package" | `snapshot.py:104-112,117` | `test_result_type_forms_decide_package_with_the_same_parse_as_the_reported_category` (:590), 3 positive cases | PASS |
| FR-1.S6 BUT | "must NOT treat `True`, `null`, `"abc"` or a list as a package; those keep the `evidence.items` path" | `snapshot.py:107-112` | same test, 4 negative cases assert the `evidence.items` link | PASS |
| FR-1.S6 AND IT MUST | "use the same parse as the reported category, so both always agree" | `snapshot.py:96,117` (one helper) | same test asserts `(reported == "innovation_package") is is_package` for all 7 forms; existing `test_reported_result_type_maps_catalogued_ids_only` (:487) still green | PASS |
| FR-1.S7 | "only the flagged link is used, with scope `field`" | `snapshot.py:138-141` | `test_package_flagged_element_is_the_only_link_with_field_scope` (:599): `== ([PKG_B], "field")` | PASS |
| FR-1.S8 THEN | "`general.environment_tag` … `["https://hdl.handle.net/10568/186778"]` with scope `field`" | `snapshot.py:51,123,138` | `test_package_10212_shape_uses_the_environment_flag_alias_only_for_package_elements` (:604): ENV and nutrition → `([PKG_B], "field")` | PASS |
| FR-1.S8 AND | "`general.gender_tag` reads both links with scope `result`" | same | same test: `([PKG_A, PKG_B], "result")` | PASS |
| FR-1.S8 BUT | "must NOT read `environmental_biodiversity_related` for `evidence.items` elements, which keep `environment_related`" | `snapshot.py:116,123-125` (alias only in the package branch) | same test (:612-617): type-2 `evidence.items` element with only the package flag name → both links, scope `result` | PASS |
| FR-2 / FR-2.S1 | "the links are `[]`, the scope is `none`, and the job is stored `unavailable / no_readable_evidence` without a model call" | `snapshot.py:126-127,144`; `process.py:95-101` (unchanged) | `test_package_without_a_usable_link_has_no_links_and_no_model_call` (:629), 3 cases (no lists, empty lists, no usable URL): `([], "none")`, `outcome == "unavailable"`, `llm.calls == []`, `unavailableReason == "no_readable_evidence"` | PASS |
| FR-2.S2 THEN | "the job is stored `unavailable / private_link`" | `extractor.py:136,148` (unchanged; the test uses the `private` stub the gate prescribes) | `test_package_private_source_is_private_link_and_is_public_file_is_not_consulted` (:638): `unavailableReason == "private_link"`, no model call | PASS |
| FR-2.S2 BUT | "must NOT decide privacy from `is_public_file`" | `is_public_file` is not read anywhere in `snapshot.py` | same test (:645-649): `is_public_file=False` + readable text → `status == "available"` | PASS |
| FR-2.S3 THEN | "the non-list key adds nothing, the non-dict elements are skipped, and only the valid element's link is used" | `snapshot.py:121,131-132` | `test_package_malformed_lists_add_nothing_and_do_not_raise` (:653), 4 cases (string, object, `42`, `True`) with `readiness = [None, "…str", valid]` → `([PKG_B], "result")` | PASS |
| FR-2.S3 AND IT MUST NOT | "raise" | `snapshot.py:121` | same test (no `pytest.raises` is needed: an exception fails it); mutation (d) shows it raising `TypeError` without the guard | PASS |
| FR-3.S1 THEN | "only the `evidence.items` links are used" | `snapshot.py:124-125` | `test_non_package_type_ignores_the_ipsr_keys` (:658): type 7 → `(["…/items"], "result")` | PASS |
| FR-3.S1 AND | "every existing test in `tests/test_worker.py` passes unchanged" | — | append-only test diff; 149 existing tests pass in the 174 | PASS |
| FR-3.S2 | "the links are `[]`. This is today's behavior, kept on purpose" | `snapshot.py:117,125-127` | `test_without_a_result_type_the_ipsr_keys_are_not_read` (:664): `([], "none")` | PASS |
| NFR-1 | "No change to `contract/` schemas or examples. `evidenceSource` stays the URL, and `evidenceSourceIndex` stays the position in the selected link list." | `contract/`, `items.py`, `process.py` diff empty | JD-9 assertions at :548-556 | PASS |
| NFR-2 | "No new dependency and no new snapshot read: the same `values` dictionary is used" | `pyproject.toml`, `uv.lock`, `requirements.txt` unchanged; `evidence_links(values, spec)` signature unchanged; `process.py` unchanged | full suite | PASS |

Uncovered clauses: none. The real-data defect class (shape drift, P-12) has no local gate by design and is owned by T2.

## Linting & Code Quality

No linter is configured (WARN in Build Integrity). Manual review: the change follows the module's existing style (module constants with docstrings, `scalar`, `isinstance` guards, early return). No unrelated refactor. DD-4 changes the shape of `reported_value` but not its behavior, and the existing `:487` test still passes.

**4R sweep (advisory only, never gating).** Items carried forward from `execution.md`, plus the auditor's own:

| # | R | Item | Source |
|---|---|---|---|
| A-1 | Readability | `tests/test_worker.py:503` `RESULT_TYPE` duplicates `CATEGORY` at `:193` (same value) | execution.md |
| A-2 | Readability | `app/contract/fields.py:17` is 186 characters long; the surrounding docstring wraps at about 100. `:36` is 114 | execution.md; length measured by the auditor |
| A-3 | Reliability | With no package list at all, `[]`/`none` comes from the empty loop (`snapshot.py:144`), not the `isinstance` guard (`:126`) that the design's Merge row describes. Same behavior; FR-2.S1 tests it | execution.md |
| A-4 | Risk | Package elements have no `innovation_readiness_related` flag, so IRL on a package always uses scope `result` (moot if only the 6 `general.*` fields are enqueued; P-12, T2) | execution.md |
| A-5 | Resilience | `PACKAGE_FLAG_ALIASES` is a hand-kept map. If onecgiar_qa renames another flag in the ipsr elements, that field silently falls back to scope `result` (all links) rather than failing. T2 and future snapshots are the only detector | auditor |
| A-6 | Reliability | FR-2.S2 is tested with a `private` stub at the `FakeExtractor` seam, not through the real 401/403/login detection. This matches the defect-class gate, and the extractor code is unchanged | auditor |

## Design Conformance

| Item | Design | Implementation | Result |
|---|---|---|---|
| DD-1 | Source chosen by result type | `snapshot.py:117` | PASS |
| DD-2 | Missing or unparseable type falls back to `evidence.items` | `_control_id` → `None` → `RESULT_TYPE_KEYS.get(None)` is `None` → else branch (`:124-125`); FR-1.S6 and FR-3.S2 tests | PASS |
| DD-3 | `use_evidences` before `readiness_evidences` | tuple order at `:48`; FR-1.S3 test | PASS |
| DD-4 | One shared type parse | `_control_id` used by `reported_value` (`:96`) and `evidence_links` (`:117`); falsifier (c) confirms | PASS |
| DD-5 | Flat dotted keys | `values.get("ipsr_step_3.core.…")` at `:120` | PASS |
| DD-6 | Alias only for package elements; `spec.evidence_flag` not mutated | local `flag` (`:116,123`); `FieldSpec` untouched; falsifier (b) confirms | PASS |
| P-2, P-3, P-10, P-13 (used premises) | ipsr keys and element shape; `general.result_type = 10`; flat keys; Environment flag name | Fixture `pkg_element` (`tests/test_worker.py:511`) copies the 12 element fields listed in P-2; `package()` uses flat keys and a bare `10`. Settled by T0 data, not re-run here (read-only, no AWS) | PASS (data facts taken from the T0 record) |
| Intentional deviations | Must be explained in `execution.md` | Test LOC overrun (tripwire, user-accepted, uncommitted append at `execution.md:86`); `42`/`True` added to FR-2.S3 cases (explained in Not Done / Assumptions). No design deviation | PASS |
| Proposal intent and non-goals | No contract change, no `is_public_file`, no new `FieldSpec` field, no prompt/model change | All hold (diff limited to `snapshot.py`, `fields.py` docstrings, README, tests) | PASS |

### Cross-document figure check

| Figure | Documents | Finding | Result |
|---|---|---|---|
| Premise count | design ("13 premises: 11 confirmed, 1 refuted, 1 UNVERIFIED") vs ledger rows | 13 rows; P-1–P-10 and P-13 confirmed (11), P-11 refuted, P-12 UNVERIFIED | PASS |
| Test table rows | tasks (14 rows) vs execution ("14-row test table") | 14 test functions in the diff | PASS |
| New test count | execution "25 new", "174 passed (149 + 25)" | Auditor counts 25 cases (1+1+1+1+1+1+7+1+1+3+1+4+1+1) and gets `174 passed` | PASS |
| Red-run count | `execution.md:40` "14 failed, 158 passed" (= 172) vs 174 tests | Totals disagree by 2. The auditor ran the base `snapshot.py` against the final tests and got `16 failed, 45 passed` in `test_worker.py`; the extra 2 are FR-2.S3 `[42]`/`[True]`, apparently added after the red run (`execution.md:46` reports "16 red" for falsifier (a)). Not stated in the log | WARN |
| LOC | design/tasks ~30 production / ~110 test; execution +34/−7 `snapshot.py`, +3/−3 `fields.py`, +167 tests | Matches `git diff --stat`. The test overrun (+52%) was raised as a tripwire and accepted by the user | WARN (accepted) |
| Doc lines | tasks.md:61 "The module docstring gets one line"; design "1 README line, 2 docstring lines"; `execution.md:81` "docstrings 2 (inside the `fields.py` count), module docstring 3" | The module docstring adds 2 text lines + 1 blank (`snapshot.py:12-13`); `fields.py` is +3/−3 (3 lines, 2 locations). Small mismatch in how lines are counted | WARN |
| Judgment status | `design.md:15` "scoped re-judgment pending" vs `judgment.md` "Round 2 … APPROVED" and `tasks.md` Document Control "approved in round 2" | `design.md` Document Control is stale | WARN |
| Proposal status | `proposal.md:17` "Status: Proposed" vs `requirements.md` "approved by the user, 2026-12-10" | Stale status | WARN |
| AI field count | P-7 "9 fields in `AI_FIELDS`"; proposal/requirements "6 `general.*`" enqueued for packages; "10211 stays 8/8" | Not contradictory: 9 defined, 6 enqueued for packages (user-stated, P-12), 8 for type 2. Labeled UNVERIFIED and owned by T2 | PASS |
| Environment | `tasks.md:13` "`uv` and `python` are missing; only `py.exe` exists" vs `execution.md` Environment | Historical (true at specify time); execution records the D: setup | PASS (info) |

## Test Evidence Summary

| Evidence | Source | Independently re-run here | Result |
|---|---|---|---|
| Baseline 149 passed | execution.md | Not re-run (base tree not checked out); consistent with 174 − 25 | PASS |
| FR-1.S1 red at assertion level | execution.md:34-38 | Yes: base `snapshot.py` from `787ae1f` against the final tests, in a scratch copy → `16 failed, 45 passed` (test_worker.py), including `test_package_links_come_from_use_evidences` | PASS |
| Falsifier (b) alias everywhere | execution.md:47 | Yes → `1 failed, 60 passed`: `test_package_10212_shape_uses_the_environment_flag_alias_only_for_package_elements` | PASS |
| Falsifier (c) `scalar(...) == 10` | execution.md:48 | Yes → `1 failed, 60 passed`: `…[10-True1]` (the `"10"` case) | PASS |
| Falsifier (d) non-list guard dropped | execution.md:49 | Yes (guard replaced by `is not None`) → `2 failed, 59 passed`: `…[42]`, `…[True]` | PASS |
| Falsifier (a) source choice off | execution.md:46 | Equivalent to the base run above (16 red) | PASS |
| Full / targeted / compile | — | `174 passed in 3.09s`; `26 passed, 35 deselected in 2.04s`; compileall exit 0 | PASS |
| Real-data run (10212, 10211) | T2 | Not run: needs deploy, paid model and maintainer's OK | pending (T2) |

The mutations were run only in `D:\claude-temp\claude\s\548439514245\scratchpad\mut` (a copy of `app/`, `tests/`, `prompts/`, `contract/`, `pyproject.toml`). The working tree was not modified.

## Agent Guide / Constitution Impact

| Item | Finding | Result |
|---|---|---|
| Baseline docs | No `docs/prd.md`, `docs/ux-ui/design.md`, `docs/trd/trd.md`, `docs/infrastructure.md`, `docs/specs/general-setup/` (minimal constitution) | WARN (gap, not a failure) |
| `ai-qa-helper/README.md` | Updated at `:123`, consistent with the code | PASS |
| Nested `ai-qa-helper/AGENTS.md` | Does not exist; nothing to sync. Its absence is the same constitution gap | PASS (n/a) |
| Root `AGENTS.md` | No impact; the change stays inside `ai-qa-helper/` | PASS |
| `ai-qa-helper/.agents/` personas | Present locally, excluded through `.git/info/exclude`, not committed (as `execution.md` states) | PASS (info) |
| UI / design review / impeccable | No UI; backend only | n/a |

## Remediation

None of these blocks the PR. Items 1–4 are documentation touch-ups; item 5 is optional tooling.

| # | Severity | Action | Location |
|---|---|---|---|
| R-1 | WARN | Add one line explaining that the red run had 172 tests and that the FR-2.S3 `42`/`True` cases were added afterwards (which is why falsifier (a) shows 16 red) | `execution.md:40` |
| R-2 | WARN | Update Judgment to "round 2 approved" | `design.md:15` |
| R-3 | WARN | Set the status to Approved (or "Implemented, T2 pending") | `proposal.md:17` |
| R-4 | WARN | Align the doc-line counts (module docstring 2 lines; `fields.py` +3/−3 across 2 locations) | `execution.md:81` (or `tasks.md:61`) |
| R-5 | WARN (gap) | Optional: add a lint gate, smallest form `uvx ruff check app tests` | `pyproject.toml` |
| — | WARN (expected) | Run T2 after merge and deploy; record the run id, the checks and P-12 | `tasks.md` T2, `design.md` P-12 |

Remediation count: 5 actionable items (R-1 to R-5) plus T2.

## Archive Readiness Recommendation

| Gate | State |
|---|---|
| PR from `fix/ai-qa-helper-innovation-package-evidence` to `dev-ai-qa-helper` | **Ready.** Commit the pending `execution.md` append, and this report if wanted, first. R-1 to R-4 can go in the same commit. Check the `.github/workflows/` filters for Jenkins (proposal R5) before pushing |
| `/akili-archive` | **Not ready.** T2 is pending: it needs the deploy, a maintainer-approved qatest run (paid model), and P-12 to be settled. Archive after T2 is recorded in `execution.md` |
