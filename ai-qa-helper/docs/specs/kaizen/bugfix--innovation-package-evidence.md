# Kaizen Entry — bugfix/innovation-package-evidence

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` (`ai-qa-helper/docs/specs/`) |
| Date | 2026-12-10 |
| Branch | fix/ai-qa-helper-innovation-package-evidence (Branch Context: spec; default `main` resolved from `origin/HEAD`, no `Default Branch:` pin) |
| Archive Run | 1 |
| Approval Mode | gated |

## Metrics

| Signal | Value | Source |
|---|---|---|
| Tasks executed | 2 (T1 code, T2 HITL) | tasks.md |
| Reviewer FAIL rework attempts | 0 | execution.md — T1 |
| HALTs / FATAL_FAILs | 0 | execution.md |
| Pivots | 0 | execution.md |
| PRODUCT_BUGs | n/a (no `test-report.md`) | — |
| Judgment-day severe findings | 1 confirmed (JD-1: package shape unsourced), closed in round 2 | judgment.md |
| Validation FAIL / WARN | 0 / 8 | validation-report.md |
| Budget tripwire | 1 (test LOC 167 vs about 110) | execution.md — T1 Budget |
| Tasks closed under `REVIEW_WAIVED` (by flag) | 0 | execution.md |
| Tasks closed under `REVIEW_SKIPPED` (by task) | 0 | execution.md |
| Escaped defects (§3) | 0 in code. 1 deploy defect after T1 closed: CRLF prompts in the Leader-built zip (not a skipped-review task) | execution.md — T2 attempt and deploy defect |
| T2 attempts | 3 (reused run → duplicates; Leader invoke → `failed`; Santiago's re-enqueue → PASS) | execution.md — T2 |

## Lessons

- **KZ-bugfix--innovation-package-evidence-1 — A Windows-built Lambda zip broke the pinned prompt hashes, and the zip check hid it.** (Product, Medium)
  - Root cause: the package was built from `git archive` with `core.autocrlf=true`, so the prompt files became CRLF and `prompts/manifest.json`'s sha256 pins failed (`PromptIntegrityError`) for every non-duplicate job. The pre-deploy comparison used `diff --strip-trailing-cr`, which ignores exactly that difference. `scripts/build.sh` needs `zip` and assumes a POSIX checkout; README › Infrastructure has no Windows or hash-check step.
  - Evidence: execution.md — "T2 attempt and deploy defect" (17:33Z invoke: 6 × `error_PromptIntegrityError`, `calls=0`), and "Deploy to qatest before merge" (Zip check row).
  - Standardization: → P1

- **KZ-bugfix--innovation-package-evidence-2 — A HITL re-run on an unchanged snapshot only returns duplicates.** (Product, Medium)
  - Root cause: suggestions are keyed by (snapKey, fieldKey, promptVersion), so a run over the same snapshot skips every stored field as `duplicate`. T2's scope said "launch a QA run" without saying how to get non-duplicate jobs; the Disqualifier caught it only after the run. The recovery (deleting items, a direct invoke, a re-enqueue) skewed the `load-48` counters and cost two extra attempts.
  - Evidence: execution.md — T2 attempt (765/770 jobs `duplicate`); tasks.md — T2 Scope and Disqualifier; README.md › Worker step 1.
  - Standardization: → P2

- **KZ-bugfix--innovation-package-evidence-3 — A task gated on "deploy" had no premise for how the deploy happens.** (Methodology, Medium)
  - Root cause: T2 was "blocked until T1 is merged and deployed", but the spec never verified the deploy path. In this service, deploy is a manual `terraform apply` with state local to one maintainer, and no CI targets `dev-ai-qa-helper`. The gap surfaced only at execution time and led to an improvised code-only deploy built on a Windows machine (KZ-…-1).
  - Evidence: tasks.md — T2 Status field; execution.md — "Deploy to qatest before merge"; README.md › Infrastructure ("State is local and gitignored"; "The maintainer runs `terraform apply`").
  - Standardization: → P3 (upstream)

## Noted, not a lesson

- Test LOC came in +52% over budget, because the test table was implemented with parametrized cases. This is an estimation miss on table-driven tests; with one occurrence it stays below the lesson bar.
- The validation WARNs on stale spec statuses (proposal "Proposed", design "re-judgment pending") show that approval statuses are not flipped at approval time. Fixed as R-1 to R-4.
- A user stop instruction ("stop at cleaning Dynamo") arrived while a combined delete-and-invoke turn was running. Separating the destructive step from the costly step into separate tool calls would have let the instruction land in between.
- The minimal constitution (no `Default Branch:` pin, no Model Routing or Skill Map, root `AGENTS.md` without an ai-qa-helper row) is a known gap, not a lesson.
- GitHub returned HTTP 500 on PR creation (GraphQL and REST); this is environmental.
- The first `uv` install landed on C: before the "D: only" constraint was relayed; that was a session constraint, now recorded in memory.

## Pending Items

### P1

| Field | Value |
|---|---|
| Kind | standardization |
| Target | `ai-qa-helper/README.md` › Infrastructure |
| Edit | On Windows, build from a `core.autocrlf=false` checkout or `git -c core.autocrlf=false archive`, then check every prompt against `prompts/manifest.json` (`sha256sum -c`) before deploying. A diff that ignores line endings is not a valid package check. |
| Severity | Medium |
| Status | pending |

### P2

| Field | Value |
|---|---|
| Kind | standardization |
| Target | `ai-qa-helper/README.md` › Worker, step 1 |
| Edit | To re-evaluate a result after a code fix, enqueue jobs for a new snapshot (new `snapKey`); a run over the same snapshot returns `duplicate` for every stored field. |
| Severity | Medium |
| Status | pending |

### P3

| Field | Value |
|---|---|
| Kind | upstream |
| Target | methodology |
| Edit | `/akili-specify` Premise Ledger: a task gated on a deploy ("after deploy", HITL real-data checks) must carry a premise for the deploy mechanism (who deploys, with what tool, from which state, on which trigger), verified at specify time; when the path is manual or single-owner, the task names the owner and the build-verification step. |
| Severity | Medium |
| Status | pending |

### P4

| Field | Value |
|---|---|
| Kind | factual-sweep |
| Target | root `AGENTS.md` › Branch and integration workflow (service table) |
| Edit | Add the row `` | `ai-qa-helper/` | `dev-ai-qa-helper` | not established (prod deployed from `dev-ai-qa-helper` via Terraform or code-only) | ``. The table claims to list the known service pairs and omits this service. |
| Severity | Low |
| Status | pending |
