# Proposal: innovation package evidence

**In one line:** the worker reads evidence only from `evidence.items`. Innovation packages keep their evidence in `ipsr_step_3.core.use_evidences` and `ipsr_step_3.core.readiness_evidences`, so every package field ends as `no_readable_evidence`. The fix belongs in `app/worker/snapshot.py` and changes no contract.

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` (under `ai-qa-helper/docs/specs/`) |
| Slug | `innovation-package-evidence`, derived from the free-text argument |
| Type | Bug |
| Deliverable | software |
| Stack (detected) | Python (`ai-qa-helper/pyproject.toml`) → no packaged skill (`stack-detection.md` not consulted) |
| Branch | `dev-ai-qa-helper` (service branch of `ai-qa-helper/`) |
| Approval Mode | gated |
| Requirement source | Diagnosis pasted by the user in the session (2026-12-10); no Jira ticket |
| Status | Approved (2026-12-10; see `requirements.md` Source) |

## Intent

Make the worker find the evidence of an `innovation_package` result, so its AI suggestions are produced from that evidence like those of the other result types.

## Problem / Current Behavior

- The worker takes evidence links only from `values["evidence.items"]` (`app/worker/snapshot.py:98`). If that key is not a list, it returns `[]` with scope `none` (`snapshot.py:99-100`).
- With no links, the extractor reports `no_readable_evidence` (`app/evidence/extractor.py:148`, `tests/test_extractor.py:17-19`). The job is then stored as `unavailable` without a model call (`app/worker/process.py:95-101`).
- `innovation_package` is result type id 10 (`snapshot.py:38`). In catalog QA 2026 its evidence lives in `ipsr_step_3.core.use_evidences` and `ipsr_step_3.core.readiness_evidences`, and it has no `evidence.items`. `UNVERIFIED — confirm at source before relying on it` (from the user's diagnosis). Confirmed later in `cgiar-qa-test`, 10212: see `design.md` P-2.
- The QA snapshot of a package already carries both fields. Result 10212 shows `use_evidences = [{"evidence_source": 0, "link": "https://hdl.handle.net/10568/183220", "file_url": …, "is_public_file": null, …}]`. `UNVERIFIED — confirm at source before relying on it` (the user read DynamoDB qatest). Re-read during specify on 2026-12-10: see `design.md` P-2, P-3, P-10, P-13.
- No code in `ai-qa-helper` mentions `ipsr`, `use_evidences` or `readiness_evidences`. A search of the service tree found only `snapshot.py:38`.

## Proposed Outcome

For a package, the worker reads the two `ipsr_step_3.core.*` lists, joins them without duplicate links, and handles each element exactly like an `evidence.items` element. Every other result type (catalogued or not) behaves exactly as today.

> **Amended after judgment round 1** (`judgment.md`): the type is read with a parse shared with the reported category (JD-4). Ids without a catalog key also count as "other types" (JD-6). Package elements carry flags (P-11 refuted), the Environment flag has another name (P-13, DD-6), and the field count is P-12 in `design.md`.

## Scope

- `app/worker/snapshot.py`: choose the evidence source by result type, merge, and remove duplicates.
- `tests/test_worker.py`: regression and boundary tests (see Success Criteria).
- `README.md` §Snapshot (line 123): one sentence on where package evidence comes from.

## Non-Goals

- No change to the job, item, view or event schemas in `contract/`, nor to the onecgiar_qa server.
- No use of `is_public_file`: privacy keeps being detected when the link is fetched (401/403/login, `extractor.py:136`).
- No new flag field in `FieldSpec`: one alias for the Environment flag name only (`design.md` DD-6).
- No change to prompts, criteria, scoring or model IDs.

## Affected Users, Systems, And Specs

| Who / what | Effect |
|---|---|
| QA assessors reviewing packages | See suggestions instead of "not available" |
| `app/worker/snapshot.py` → `process.py` → `extractor.py` | Only `snapshot.py` changes; the other two receive a non-empty link list |
| Other result types | None (verified by test and by run 10211) |
| Related specs | None: this is the first spec under `ai-qa-helper/docs/specs/` |

## Visual Reference

- Source: None
- Notes: backend-only change; the assessor UI is unchanged.

## Bug Diagnosis

### Observed Symptom

Every AI field of an innovation package (6 `general.*` fields: the 5 Impact Area tags and `general.result_type`) is stored `unavailable / no_readable_evidence`, even when the package has a public evidence link (10212 in qatest).

### Reproduction Steps

1. Snapshot `values` = `{"general.result_type": 10, "ipsr_step_3.core.use_evidences": [{"evidence_source": 0, "link": "https://hdl.handle.net/10568/183220"}]}`.
2. `read_field_input(values, "general.gender_tag", AI_FIELDS["general.gender_tag"])`.
3. **Expected:** `links == ["https://hdl.handle.net/10568/183220"]`. **Actual:** `links == []`, `evidence_scope == "none"`, which leads to `no_readable_evidence`.

Not executed in this session: the D: checkout has no Python environment (`uv` and `.venv` missing). The result follows directly from `snapshot.py:98-100`. It becomes the red test in `/akili-specify`.

### Root Cause (confirmed)

`evidence_links` reads a single hardcoded key, `evidence.items` (`snapshot.py:98`), whatever the result type is. For a package that key does not exist, so the function returns no links.

### Blast Radius

| Check | Recorded as | Result |
|---|---|---|
| **Already fixed?** | `git log --all --oneline -i --grep=ipsr --grep=innovation_package --grep=use_evidences` and `git log --all --oneline -S use_evidences -- ai-qa-helper`, both with no output | Not fixed on any branch |
| **Live path?** | SQS handler → `process_job` (`process.py:70`) → `read_field_input` (`process.py:91`) → `evidence_links` (`snapshot.py:121` → `:98`) → `extractor.extract([])` (`process.py:93`) → `no_readable_evidence` (`process.py:98`) | On the live path, with no branch point before it |
| **Siblings on the same state** | `evidence_flag` per field (`fields.py:35-36`, `snapshot.py:111`) is read from the same items. IRL/IUL (`innovation_dev.*`, `innovation_use.*`) and use numbers belong to other result types. | Package items do carry flags (P-11 refuted by the 10212 snapshot), and the same flag rule applies. The Environment flag is named `environmental_biodiversity_related` there (P-13, DD-6). |
| **Downstream consumers** | `process.py` (evidence + `evidenceSourceIndex` = position in the merged list), `tests/test_worker.py`, `scripts/e2e_test.py:35` (fixture with `evidence.items` only), `eval/` (works from a dataset, not from snapshots), README line 123 | Only tests and the README need edits |

### Fix Strategy

Smallest safe correction: in `snapshot.py`, choose the source lists by result type, concatenate them (`use_evidences` first, then `readiness_evidences`), and keep the existing loop (`_url`, dedup, `MAX_LINKS`). Route: `/akili-specify` (Lite) in Bug Mode, with a regression test that fails before the fix and passes after.

## Approach Options

| Option | How | For | Against |
|---|---|---|---|
| **A. By result type** (user's design) | If `scalar(values["general.result_type"]) == 10`, use the two `ipsr_step_3.core.*` lists; otherwise use `evidence.items` | Explicit; matches the catalog; another type can never read package fields | Depends on `general.result_type` being in the snapshot. If it is missing, the package falls back to today's behavior. |
| **B. By presence** | Use `evidence.items` if it is a list; otherwise use the `ipsr` lists | Does not depend on the type field | Implicit; a future catalog change could mix the sources unnoticed |
| C. Union always | Always read all three keys | Simplest code | Hides catalog mistakes; changes the input of the other types if the keys ever appear |

## Recommended Approach

**A, with the type key read through a parse shared with `reported_value` (`scalar` → int → `RESULT_TYPE_KEYS`)**, so that `"innovation_package"` is the only switch. It is the user's design, and the smallest change that keeps every other type byte-identical. A test fixes the fallback when the type is missing (it behaves as today), so it is deliberate.

Correction to the original diagnosis, step 4: `evidenceSource` is filled with the **URL** that was read (`process.py:133`, `out.source_url`), not with a path such as `ipsr_step_3.core.use_evidences`. `evidenceSourceIndex` is the position in the merged link list. Either way no contract change is needed: the conclusion stands, only the example changes.

## Risks, Dependencies, And Open Questions

| # | Item | Proposed handling |
|---|---|---|
| R1 | Is `general.result_type` always present in package snapshots? | **Closed:** confirmed by T0 on 2026-12-10 (`design.md` P-3: `general.result_type = 10`) |
| R2 | ~~Package items carry no per-field flag~~. Superseded: they carry flags, so each tag sees its flagged links, or all links when none is flagged | `design.md` P-11, P-13, DD-6 |
| R3 | `private_link` for packages depends on the fetch returning 401/403/login, not on `is_public_file` | Accepted (Non-Goal); the acceptance check uses a truly private link |
| R4 | Real-run criteria (10212, 10211, `failed = 0`, `complete = true`) need qatest and invoke the paid model | Run only after a deploy to dev/qatest, with the maintainer's OK; local tests are stubbed |
| R5 | Pushing `dev-ai-qa-helper` can trigger Jenkins through `.github/workflows/` | Check the workflow filters before pushing |
| Q1 | Should `readiness_evidences` count for all 6 fields or only for some? | Assumed all 6, as the user proposed |

## Success Criteria

| Case | Expected | Verified by |
|---|---|---|
| Package with a public link in `use_evidences` (10212, qatest) | The 6 `general.*` fields are `available`, or have a legitimate reason (e.g. `no_supporting_quote`); never `no_readable_evidence` | Unit test plus a qatest run |
| Same link in both lists | Read once | Unit test |
| Package with no evidence in either field | `no_readable_evidence` | Unit test |
| Package with a private link | `private_link` | Extractor test with a 401/403 stub, plus qatest if a case exists |
| Every other result type | No change (10211 stays 8/8, a user-stated count) | Existing tests unchanged plus a qatest run |
| Run | `failed = 0`, `complete = true` | Run item in qatest |

## Next Step

```text
/akili-specify bugfix/innovation-package-evidence   (Bug Mode, Lite)
```
