# Requirements: innovation package evidence

**In one line:** for a result of type `innovation_package`, the worker SHALL read its evidence links from `ipsr_step_3.core.use_evidences` and `ipsr_step_3.core.readiness_evidences` instead of `evidence.items`. Every other result type keeps reading `evidence.items` exactly as today.

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` (under `ai-qa-helper/docs/specs/`) |
| Type | Bug (Bug Mode) |
| Depth | Lite |
| Deliverable | software |
| AI Agent | no. The spec changes only which snapshot keys supply evidence links; prompts, model and output are untouched. |
| Approval Mode | gated |
| Source | `proposal.md` (approved by the user, 2026-12-10) |
| Templates | `docs/specs/general-setup/` does not exist in this repository; the format follows `/akili-specify` |

## Glossary

| Term | Meaning |
|---|---|
| Package | A result whose `general.result_type` is control id 10 (`innovation_package`, `app/worker/snapshot.py:38`) |
| Evidence element | An object with `link` / `file_url` (and `evidence_source`, `is_public_file`), the same shape as an `evidence.items` element |
| Package evidence lists | `ipsr_step_3.core.use_evidences`, then `ipsr_step_3.core.readiness_evidences` |

## System Context & Scope

- Today `evidence_links` reads only `evidence.items` (`app/worker/snapshot.py:98`). A package therefore gets no links and ends as `no_readable_evidence` (`app/worker/process.py:95-101`).
- Package snapshots carry the two `ipsr_step_3.core.*` lists as flat dotted keys, and `general.result_type` = 10 as a bare integer. Their elements carry per-field flags; the Environment flag is named `environmental_biodiversity_related` there. Verified in `cgiar-qa-test`, 10212 (`design.md` P-2, P-3, P-10, P-11, P-13). The scenario fixtures use this **real shape**.
- Which AI fields are enqueued for a package is decided by onecgiar_qa (`is_ai_input`), not by this service. `UNVERIFIED — confirm at source before relying on it`
- In scope: link selection in `snapshot.py`, its tests, and README line 123. Out of scope: contract, prompts, the extractor, and `is_public_file`.

## Functional Requirements

### Requirement FR-1: Package evidence comes from the ipsr lists

For a package, the system SHALL take evidence links from `use_evidences` followed by `readiness_evidences`. It reads each element with the same rules as an `evidence.items` element (except the Environment flag name, FR-1.S8) (`link` first, then `file_url`; `http(s)` kept as is; a bare `www.` link gets `https://`), and keeps at most 5 links.

#### Scenario FR-1.S1: Public link in use_evidences (regression)

- GIVEN a snapshot with `general.result_type = 10` and `use_evidences = [{evidence_source: 0, link: "https://hdl.handle.net/10568/183220"}]`
- WHEN the worker reads the input of `general.gender_tag`
- THEN the links are `["https://hdl.handle.net/10568/183220"]` and the evidence scope is `result`
- BUT it must NOT end as `no_readable_evidence` when that link is readable

#### Scenario FR-1.S2: Same link in both lists

- GIVEN a package with the same URL in `use_evidences` and in `readiness_evidences`
- WHEN the links are read
- THEN the URL appears once, at its first position (from `use_evidences`)

#### Scenario FR-1.S3: Order and cap

- GIVEN a package with 4 distinct links in `use_evidences` and 3 in `readiness_evidences`
- THEN the links are the 4 from `use_evidences` followed by the first link from `readiness_evidences` (5 in total)

#### Scenario FR-1.S4: Only readiness_evidences

- GIVEN a package whose `use_evidences` is missing or empty and whose `readiness_evidences` has one link
- THEN that link is used

#### Scenario FR-1.S5: A package ignores evidence.items

- GIVEN a package that also carries an `evidence.items` list with a different link
- THEN only the ipsr links are used
- AND IT MUST NOT mix `evidence.items` into a package's links

#### Scenario FR-1.S6: Forms of the result type

- GIVEN `general.result_type` stored as `10`, `"10"` or `{"value": 10}`
- THEN the result is treated as a package
- BUT it must NOT treat `True`, `null`, `"abc"` or a list as a package; those keep the `evidence.items` path
- AND IT MUST use the same parse as the reported result category, so both always agree

#### Scenario FR-1.S7: Flagged package element

- GIVEN a package whose `use_evidences` holds two links, one with `gender_related: true`
- WHEN the input of `general.gender_tag` is read
- THEN only the flagged link is used, with scope `field` (the same rule as `evidence.items`)

#### Scenario FR-1.S8: Environment flag name in packages

- GIVEN the 10212 shape: `use_evidences` = [183220, no true flag], `readiness_evidences` = [186778, `nutrition_related: true`, `environmental_biodiversity_related: true`]
- WHEN the input of `general.environment_tag` is read
- THEN the links are `["https://hdl.handle.net/10568/186778"]` with scope `field`
- AND `general.gender_tag` reads both links with scope `result`
- BUT it must NOT read `environmental_biodiversity_related` for `evidence.items` elements, which keep `environment_related`

### Requirement FR-2: A package with no evidence keeps the current reasons

When both package lists are missing, empty, or hold no usable URL, the system SHALL return no links. The job then stays `no_readable_evidence`. A private link keeps ending as `private_link`, through the extractor's existing 401/403/login detection.

#### Scenario FR-2.S1: No evidence

- GIVEN a package with neither list, or with both empty, or with elements that have no `link`/`file_url`
- THEN the links are `[]`, the scope is `none`, and the job is stored `unavailable / no_readable_evidence` without a model call

#### Scenario FR-2.S2: Private link

- GIVEN a package whose only link answers 401/403 or a login page
- THEN the job is stored `unavailable / private_link`
- BUT it must NOT decide privacy from `is_public_file`

#### Scenario FR-2.S3: Malformed package lists

- GIVEN a package whose `use_evidences` is a string or an object (not a list), and whose `readiness_evidences` holds `null`, a string and one valid element
- THEN the non-list key adds nothing, the non-dict elements are skipped, and only the valid element's link is used
- AND IT MUST NOT raise

### Requirement FR-3: The other result types do not change

For any result whose type is not `innovation_package` (the other catalogued types, ids without a catalog key such as 3 and 11, unparseable values, or no `general.result_type` at all), the system SHALL select links exactly as before. That means `evidence.items`, per-field flags first, then all links, capped at 5.

#### Scenario FR-3.S1: Non-package with ipsr keys present

- GIVEN `general.result_type = 7` with both `evidence.items` and `ipsr_step_3.core.use_evidences`
- THEN only the `evidence.items` links are used
- AND every existing test in `tests/test_worker.py` passes unchanged

#### Scenario FR-3.S2: Type missing

- GIVEN a snapshot without `general.result_type` that carries only `ipsr_step_3.core.use_evidences`
- THEN the links are `[]`. This is today's behavior, kept on purpose (proposal R1).

## Non-Functional Requirements

| ID | Requirement |
|---|---|
| NFR-1 | No change to `contract/` schemas or examples. `evidenceSource` stays the URL, and `evidenceSourceIndex` stays the position in the selected link list. |
| NFR-2 | No new dependency and no new snapshot read: the same `values` dictionary is used |

## Defect Classes and Gates

| Defect class | Gate |
|---|---|
| A package still reads `evidence.items` (the bug) | Unit test FR-1.S1: red on current code, green after |
| Duplicate links, wrong order, or cap broken | Unit tests FR-1.S2 and FR-1.S3 |
| Regression on the other result types (catalogued or not) | Unit tests FR-3.S1 and FR-3.S2 plus the existing suite `pytest tests` |
| The type parse drifts from the reported category | Unit test FR-1.S6 plus the existing `test_reported_result_type_maps_catalogued_ids_only` |
| Malformed package lists raise or leak | Unit test FR-2.S3 |
| A package flag is ignored, the Environment flag name is read wrongly, or the alias leaks into `evidence.items` | Unit tests FR-1.S7 and FR-1.S8 (including its BUT clause against an `evidence.items` element with `environmental_biodiversity_related`) |
| Empty or private cases misreported | Unit test FR-2.S1, plus a worker test with a `private` stub for FR-2.S2 |
| Snapshot shape drifts after deploy, or the enqueued field set differs from the user-stated one (P-12) | **No local gate.** Manual check on qatest after deploy (10212 available/legitimate, 10211 stays 8/8 as the user states (P-12), run `failed = 0`, `complete = true`), at the HITL pause and with the maintainer's OK, because it calls the paid model |

## Requirement ID Index

| ID | Title | Scenarios |
|---|---|---|
| FR-1 | Package evidence comes from the ipsr lists | S1 (regression), S2, S3, S4, S5, S6, S7, S8 |
| FR-2 | A package with no evidence keeps the current reasons | S1, S2, S3 |
| FR-3 | The other result types do not change | S1, S2 |
| NFR-1 | No contract change | none |
| NFR-2 | No new reads or dependencies | none |
