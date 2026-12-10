# Tasks: innovation package evidence

**In one line:** T1 writes the package tests first (red), then the change in `snapshot.py` (green). T2 checks the real run in qatest at the HITL pause. Estimated about 30 production lines, about 110 test lines and 3 lines of docs: one PR.

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` |
| Type / Depth | Bug (Bug Mode) / Lite |
| Inputs | `requirements.md`, `design.md` (judgment-day approved in round 2, `judgment.md`) |
| Branch | Task branch from `dev-ai-qa-helper`, suggested `fix/ai-qa-helper-innovation-package-evidence` |
| Environment | On D: `uv` and `python` are missing; only `py.exe` exists. T1 step 1 sets up the environment. |

## Graph

```text
T1 (code + tests, local) → T2 (qatest run, HITL, after deploy)
```

---

## T1: Package evidence source, with regression tests

| Field | Value |
|---|---|
| Status | done (2026-12-10, Reviewer PASS, see `execution.md`) |
| Size | S (about 30 production lines and 110 test lines) |
| Depends on | none |
| Requirements | FR-1 (S1 to S8), FR-2 (S1 to S3), FR-3 (S1, S2), NFR-1, NFR-2 |
| Design | Backend Module Design (all rows), DD-1 to DD-6, Premise Ledger P-2, P-3, P-10, P-13 |
| Review | `full`: a behavior change on the live path of every AI field, with a shared parse refactor (DD-4) |
| Skills | `tdd`, `systematic-debugging` |

**Scope**

1. **Environment.** In `ai-qa-helper/`, run `uv sync` (install `uv` if it is missing, via `py -m pip install uv` or the official installer). Then run `uv run pytest -q` on the untouched tree and record the baseline: pass count and failures.
2. **Tests first**, in `tests/test_worker.py`. Use the 10212 fixture shape from P-2/P-13: flat keys, `general.result_type: 10`, and elements with `evidence_source, link, is_public_file, file_name, file_url, *_related, description`.

   | Test | Covers |
   |---|---|
   | Package `use_evidences` link → links `[183220]`, scope `result` | FR-1.S1 (regression) |
   | Job level: package snapshot + `text_source` for that URL → `available`, with `evidenceSource` = that URL | FR-1.S1 BUT clause; JD-9 index (`evidenceSourceIndex` of a link that comes only from `readiness_evidences` = its position in the merged list) |
   | Same URL in both lists → read once | FR-1.S2 |
   | 4 + 3 distinct links → 4 from use, then the first from readiness | FR-1.S3 |
   | Only `readiness_evidences` | FR-1.S4 |
   | Package with an `evidence.items` list too → never read | FR-1.S5 |
   | Type as `10`, `"10"`, `{"value": 10}` → package; `True`, `None`, `"abc"`, `[10]` → `evidence.items` | FR-1.S6 |
   | Flagged package element → only that link, scope `field` | FR-1.S7 |
   | 10212 shape: environment and nutrition → `[186778]`, scope `field`; gender → both, scope `result`; an `evidence.items` element with only `environmental_biodiversity_related: true` does not flag `general.environment_tag` | FR-1.S8 (including its BUT clause) |
   | Neither list / empty lists / no usable URL → `[]`, scope `none`; job → `no_readable_evidence` with no model call | FR-2.S1 |
   | Package whose only source is `private` → `private_link`; and a package element with `is_public_file: false` whose source is readable text → `available` (privacy is never taken from `is_public_file`) | FR-2.S2 (including its BUT clause) |
   | Non-list key, `null` and string elements → skipped, no exception | FR-2.S3 |
   | Type 7 with both `evidence.items` and ipsr keys → only `evidence.items` | FR-3.S1 |
   | No `general.result_type` with only ipsr keys → `[]` | FR-3.S2 |

3. **Fix** in `app/worker/snapshot.py`:
   - control-id helper shared with `reported_value` (DD-4);
   - constants for the two ipsr keys and the flag alias (DD-6);
   - source choice before the existing loop (DD-1, DD-2, DD-3, DD-5).
   - The module docstring gets one sentence about packages (shipped as 2 lines, `snapshot.py:12-13`; see `execution.md`).
4. **Docs.** `app/contract/fields.py:16,36` docstrings (JD-8) and `README.md:123` (one sentence).

Backend route: `none — project conventions` (`backend-routing.md` not consulted).

**Verification**

| Check | Command |
|---|---|
| New and existing tests | `uv run pytest -q` (from `ai-qa-helper/`) |
| Targeted | `uv run pytest -q tests/test_worker.py -k "package or result_type"` |
| No contract drift | `git diff --stat -- ai-qa-helper/contract ai-qa-helper/app/contract/items.py ai-qa-helper/app/worker/process.py` → empty |

| Field | Value |
|---|---|
| Falsifier | (a) Revert only the `snapshot.py` source choice → FR-1.S1/S4/S7/S8 go red; the regression test fails on `links == []`. (b) Apply the alias to every source → the FR-1.S8 BUT test goes red. (c) Parse the type without the shared helper (`scalar(...) == 10`) → the FR-1.S6 `"10"` case goes red. (d) Drop the non-list guard → FR-2.S3 raises. Each mutation must be run against the post-change code and seen red. |
| Red run | `predicted — greenfield artifact (observed in T1)`. The package tests do not exist yet, and there is no Python environment on D: to run them at specify time. T1 must quote in `execution.md` the observed red of the FR-1.S1 test on the unchanged `snapshot.py`: the assertion on `links`, not an import or setup error. |
| Disqualifier | Not evidence: a red from collection, import or fixture errors; a baseline that was already red before step 2 (report it, do not attribute it); a pass that needs any edit to an existing test other than adding new ones. |
| Consumers | `tests/test_worker.py` (`:18,118,126,133-137,487-492,498`, and the `FakeExtractor` at `:72-80`); `app/worker/process.py:91,93,133-134` (unchanged); `scripts/e2e_test.py:35` (fixture with `evidence.items` only, unaffected); `README.md:123`; `app/contract/fields.py:16,36`. Sweep: grep `evidence_links\|read_field_input\|reported_value\|evidence_flag` over `ai-qa-helper/` during T1 and list any new hit. |

**Done criteria**

- [x] The baseline is recorded, and the FR-1.S1 red is quoted in `execution.md` (assertion-level).
- [x] Every test in the table passes; the full suite passes with the baseline count plus the new tests.
- [x] Each of the four falsifier mutations was run against the post-change code and seen red, then reverted.
- [x] `contract/`, `items.py` and `process.py` are unchanged.
- [x] README and docstrings are updated.

---

## T2: Real run in qatest (HITL)

| Field | Value |
|---|---|
| Status | pending (blocked until T1 is merged into `dev-ai-qa-helper` and deployed to the environment that reads `cgiar-qa-test`) |
| Size | XS (manual) |
| Depends on | T1, deploy |
| Requirements | FR-1.S1, FR-2 (on real data), FR-3 (10211), the defect class "shape drift / enqueued fields" |
| Design | Expected result for 10212 (`design.md` DD-6), P-12 |
| Review | `checklist`: a read-only check of stored items, no code |
| Skills | none |

**Scope.** The maintainer launches a QA run that includes 10212 and 10211, which calls the paid model. Then read only, in `cgiar-qa-test` (us-east-1):
- the run item: `expected`, `failed`, `complete`;
- the suggestions of 10212 and 10211 for the new `snapSort`.

**Verification**

| Check | Expected |
|---|---|
| Run item | `failed = 0`, `complete = true` |
| 10212, every enqueued field | `available`, or a legitimate reason such as `no_supporting_quote`; never `no_readable_evidence` |
| 10212 `evidenceSource` | nutrition/environment = `…/186778`; others = `…/183220` or `…/186778` |
| 10211 | Same outcome as before the change (8/8 as the user states) |
| P-12 | The number of jobs enqueued for 10212 is recorded; the ledger row is updated |

| Field | Value |
|---|---|
| Falsifier | Running the same check on a build without T1 shows 10212 as `no_readable_evidence`; this is the user's original observation, so the check can fail |
| Red run | The user's original observation (10212 → `no_readable_evidence` on all fields) before T1; quoted from the proposal, not re-run |
| Disqualifier | A run whose snapshot predates the deploy, or a run that reused cached `done` items (`duplicate`), is not evidence: check that `createdAt` is after the deploy |
| Consumers | n/a (read-only) |

**Done criteria**

- [ ] All checks above are recorded in `execution.md` with the run id.
- [ ] P-12 is settled in `design.md`.
- [ ] The user approves at the HITL pause.

---

## Coverage

| Clause | Owner |
|---|---|
| FR-1.S1 to S8, including the S1 BUT, S5 AND IT MUST NOT, S6 BUT/AND IT MUST, and S8 BUT clauses | T1 (test table rows) |
| FR-2.S1, S2 (including its BUT clause on `is_public_file`), S3 (including AND IT MUST NOT raise) | T1 |
| FR-3.S1 (including "every existing test passes unchanged"), S2 | T1 |
| NFR-1, NFR-2 | T1 (verification: contract diff empty, same `values` dict) |
| Real-data behavior, P-12 | T2 |
