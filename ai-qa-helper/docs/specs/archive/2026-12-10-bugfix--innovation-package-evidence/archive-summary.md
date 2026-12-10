# Archive Summary — Innovation package evidence

**Outcome:** fixed and in production. Innovation packages (result type 10) now read their evidence from `ipsr_step_3.core.use_evidences` and `readiness_evidences`. Result 10212 went from 6/6 `no_readable_evidence` to 6/6 `available` in qatest, and the same code runs in prod since 2026-12-10 17:46Z.

## Document Control

| Field | Value |
|---|---|
| Original Spec Path | `ai-qa-helper/docs/specs/bugfix/innovation-package-evidence/` |
| Archive Path | `ai-qa-helper/docs/specs/archive/2026-12-10-bugfix--innovation-package-evidence/` |
| Archive Date | 2026-12-10 |
| Final Status | Complete: T1 PASS (Reviewer), T2 PASS (HITL, two WARNs accepted) |
| Branch | `fix/ai-qa-helper-innovation-package-evidence`. Code merged via PR #57 into `dev-ai-qa-helper` (`93398aa`); the docs follow-up PR is open |
| Kaizen entry | `ai-qa-helper/docs/specs/kaizen/bugfix--innovation-package-evidence.md` |

## Requirements Delivered

| Requirement | Status | Evidence |
|---|---|---|
| FR-1 (S1–S8): package evidence source, order, dedupe, cap, flags, Environment alias | Delivered | T1 tests; T2 real data (10212) |
| FR-2 (S1–S3): no usable link, privacy, malformed lists | Delivered | T1 tests |
| FR-3 (S1, S2): non-packages unchanged | Delivered (tests only on real data, see WARN-1) | T1 tests |
| NFR-1, NFR-2: no contract change, same `values` dict | Delivered | Empty contract diff |

## Files Changed Summary

| File | Change |
|---|---|
| `app/worker/snapshot.py` | +34/−7: package source choice, `_control_id` shared with `reported_value`, the flag alias, a docstring paragraph |
| `tests/test_worker.py` | +167: 25 new tests (149 → 174) |
| `app/contract/fields.py` | +3/−3 docstrings |
| `README.md` | +1/−1: one sentence |

## Test Evidence Summary

- Red first: the FR-1.S1 test failed on the unchanged code at its assertion (`([], 'none')`).
- 174 passed; the four falsifier mutations each went red; the non-author re-run returned VERIFIED.
- No `test-report.md` (`/akili-test` was not run): accepted, because T1 carried its own regression suite and the validation auditor re-ran it independently.

## Validation Summary

`/akili-validate`: **PASS with warnings**. 55 PASS, 8 WARN, 0 FAIL, 0 BLOCKED (`validation-report.md`). Documentation fixes R-1 to R-4 were applied; R-5 (a lint gate) is left as a recommendation.

## Accepted Warnings Or Follow-Ups

| # | Item | Owner |
|---|---|---|
| WARN-1 | 10211 was not re-evaluated on real data (its jobs came back `duplicate`) | Accepted at the HITL pause |
| WARN-2 | The `AIRUN#load-48` counters carry `failed = 6` from a failed Leader invoke; `complete` is not set | Accepted; tell whoever reads that run's statistics |
| F-1 | The Terraform state still holds the old `source_code_hash`. Rebuild the zip from `dev-ai-qa-helper` with `core.autocrlf=false` and check the prompt hashes before the next `terraform apply` | Maintainer (Juanda) |
| F-2 | Lint gate: `uvx ruff check app tests` (validation R-5) | Optional, a future spec |
| F-3 | Test LOC +52% over budget (accepted at the tripwire) | Kaizen note |

## Historical Notes

- The personas were set up with a minimal constitution on 2026-12-10 (`ai-qa-helper/.agents/`, not committed). There is no PRD, TRD, UX/UI doc or `general-setup`.
- Deploys were code-only (`aws lambda update-function-code`), first to qatest and then to prod. Terraform was not run, because its state is local to the maintainer's machine. Rollback zips are kept at `D:\tools\`.
- The first qatest package had CRLF prompts (`PromptIntegrityError`); it was corrected and redeployed. See `execution.md`.
- PR creation through the GitHub API returned HTTP 500 repeatedly; the PR was created in the browser.

## Diagrams

None: the spec has no `diagrams/` folder or diagram slot.
