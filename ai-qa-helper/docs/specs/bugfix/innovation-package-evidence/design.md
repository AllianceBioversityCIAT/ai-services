# Design: innovation package evidence

**In one line:** `evidence_links` in `app/worker/snapshot.py` first chooses the list of evidence elements by result type: the two `ipsr_step_3.core.*` lists for a package, `evidence.items` for everything else. The existing loop (URL reading, deduplication, flags, cap of 5) then runs unchanged on that list. Outside `snapshot.py` and its tests, only the README line and two comments in `fields.py` change.

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/innovation-package-evidence` |
| Type / Depth | Bug (Bug Mode) / Lite |
| Requirements | `requirements.md` (Phase 1 approved by the user, 2026-12-10; amended in judgment round 1) |
| Verified at | `787ae1f` (`dev-ai-qa-helper`) |
| Stack skills | none: Python worker, project conventions (no Skill Map; `stack-detection.md` not consulted) |
| Diagrams | n/a: not architecturally significant |
| Judgment | `judgment.md` round 1: corrections JD-1 to JD-9 applied here; round 2 scoped re-judgment approved (`judgment.md`) |

## Architecture Overview

The flow does not change: SQS handler → `process_job` → `read_field_input` → `evidence_links` → extractor → model.

The only change is inside `evidence_links`, which gets one decision step placed before its current loop:

| Result type in the snapshot | Elements fed to the existing loop |
|---|---|
| `innovation_package` (control id 10, read like the reported value) | `ipsr_step_3.core.use_evidences` elements, then `ipsr_step_3.core.readiness_evidences` elements; a key that is not a list adds nothing |
| Any other id, unknown id (e.g. 3, 11), unparseable or missing type | `evidence.items`, as today |

## Extended Directory Structure

| Path | Change |
|---|---|
| `app/worker/snapshot.py` | A result-type helper shared with `reported_value`, two constants for the ipsr keys, the source choice, and a module docstring line about packages |
| `app/contract/fields.py` (lines 16, 36) | Docstrings: the evidence flag is a subfield of the evidence elements (`evidence.items`, or the ipsr lists for a package) (JD-8) |
| `tests/test_worker.py` | New package tests (snapshot level and job level) |
| `README.md` (line 123) | One sentence on where package evidence comes from |

## Data Model

There is no new data. The package elements are read with the fields `evidence.items` already uses (`link`, `file_url`, and the per-field flag; `snapshot.py:104-111,131-142`). `evidence_source` and `is_public_file` stay unread. The key and element shape is P-2/P-10/P-13, confirmed by T0 on 2026-12-10; the test fixture copies the real 10212 shape.

## API Design / Shared Contracts

None. `evidenceSource` stays the selected URL (`process.py:133`). `evidenceSourceIndex` stays the position in the selected link list (`process.py:134`, the `enumerate` of the extractor's URLs). There are no schema or example changes (NFR-1).

## Backend Module Design

| Element | Decision | Requirement |
|---|---|---|
| Result type parsing | One private helper returns the control id (`int` or `None`) of a field. It applies the parse `reported_value` uses today (`snapshot.py:85-91`): `scalar`, reject `None` and bool, `int()` with TypeError/ValueError meaning `None`. `reported_value` uses it for every kind, levels and result category alike. The source choice uses it on `general.result_type` and maps the id through `RESULT_TYPE_KEYS`, so the two can never disagree (JD-4, R-2/R-5). | FR-1.S6, FR-3.S2 |
| Package test | Only the key `innovation_package` switches the source | FR-1, FR-3 |
| Element sources | Two module constants: `use_evidences` first, `readiness_evidences` second. Their order fixes the order of the links. | FR-1.S3, FR-1.S4 |
| Merge | Concatenate the lists that exist; a key whose value is not a list is skipped. If no list exists at all, the result is `[]` with scope `none`, as the current guard does (`snapshot.py:99-100`). Duplicates are removed by the loop's existing `url not in every` check, which keeps the first occurrence (`snapshot.py:109`). Non-dict elements are skipped by the existing check (`snapshot.py:104-105`). | FR-1.S2, FR-2.S1, FR-2.S3 |
| Mixing | For a package, `evidence.items` is never read | FR-1.S5 |
| Flags | Same rule as `evidence.items`: if an element carries the field's flag set to true, only the flagged links are used (scope `field`); otherwise all links are used (scope `result`), up to 5. Real package elements do carry flags (P-11 refuted). For package elements the flag name goes through a small source alias: `environment_related` → `environmental_biodiversity_related` (P-13, DD-6). Every other flag name is used as is. The flag name is chosen once, in the package branch, before the loop; `spec.evidence_flag` is never mutated, and `evidence.items` keeps the plain name. A flag absent from ipsr elements (`innovation_readiness_related`) means scope `result` for that field. That case is moot if only the 6 `general.*` fields are enqueued (P-12). | FR-1.S1, FR-1.S7, FR-1.S8 |
| Private | The extractor's existing fetch-based detection (`extractor.py:136,148`) | FR-2.S2 |
| Signatures | `evidence_links(values, spec)` and `read_field_input(...)` keep their signatures and return types | NFR-1, NFR-2 |

Backend route: `none — project conventions` (`backend-routing.md` not consulted).

## Frontend / UX Component Architecture

n/a: backend only.

## Design Decisions

| ID | Decision | Alternatives rejected |
|---|---|---|
| DD-1 | Choose the source by result type (proposal option A) | B, by presence: implicit, and a catalog change could mix sources without anyone noticing. C, union: changes the input of the other types if the keys ever appear. |
| DD-2 | A missing or unparseable type falls back to `evidence.items`, which keeps today's behavior | Inferring "package" from the presence of the ipsr keys would bring back option B. P-3 was confirmed by T0 on 2026-12-10. |
| DD-3 | Order: `use_evidences` before `readiness_evidences` | The reverse order. The user's diagnosis names `use_evidences` first, and 10212 has its link there. |
| DD-4 | Share one result-type parse between `reported_value` and the source choice (JD-4) | A second inline parse, which could diverge, for example by accepting `"10"` in one place and not the other |
| DD-5 | Read the ipsr keys as flat dotted keys of `values`, like `evidence.items` and `innovation_use.current_use.*` (`snapshot.py:82,98`) | Nested lookup: P-10 was confirmed by T0 on 2026-12-10. |
| DD-6 | Flag-name alias for package elements, kept next to the ipsr key constants in `snapshot.py`: only `environment_related` → `environmental_biodiversity_related`. `FieldSpec.evidence_flag` keeps the `evidence.items` name. | Adding a second flag field to `FieldSpec`: a contract-wide change for one name. Ignoring the difference: the Environment field of a package would read every link (P-13). |

Expected result for 10212 under this design: gender, climate, poverty and `general.result_type` read both links (no true flag, scope `result`); nutrition and environment read only `https://hdl.handle.net/10568/186778` (scope `field`).

Reversion challenge (Step 2.3): n/a. No DD removes or disables delivered behavior. DD-4 is a refactor that behaves the same for `reported_value`, and the existing tests at `tests/test_worker.py:487-492` pin it.

## Budget (tripwire for `/akili-execute`)

| Measure | Estimate |
|---|---|
| Tasks | 2 (T1 code and tests; T2 manual check on qatest at the HITL pause). T0 (settle P-2/P-3/P-10/P-11) was done during specify on 2026-12-10. |
| LOC | about 30 production lines, about 110 test lines, 1 README line, 2 docstring lines |
| Review rounds | 1 |

## Premise Ledger

13 premises: 12 confirmed (P-12 settled by T2 on 2026-12-10), 1 refuted (P-11).

Blast-radius triggers: `live-path` (a user-visible job outcome), `shared-state` (`evidence_links` and the result-type parse serve every AI field) and `consumer` (the return value of `read_field_input` changes for packages).

| # | Claim | Class | Citation (as run) | Verified at | If false | Settled by |
|---|---|---|---|---|---|---|
| P-1 | Evidence links are read only from `evidence.items` | location | `app/worker/snapshot.py:98`; Grep `ipsr\|innovation_package\|use_evidences\|readiness_evidences` over `D:\ai-services` → 1 file, `snapshot.py` (line 38, the enum only); both judges re-ran it | 787ae1f | High: the root cause is wrong and the spec is void | — |
| P-2 | Package snapshots carry `ipsr_step_3.core.use_evidences` / `readiness_evidences` as lists of elements with `link` / `file_url` | data-env | T0, as run (2026-12-10, caller `cristian.gamboa`): `aws dynamodb query --region us-east-1 --table-name cgiar-qa-test`, `pk = RESULT#10212`, `begins_with(sk, SNAP#)` → 1 item, `SNAP#2026#000034#00000057#0000000048`, attribute `values`. Both keys are `list[1]`. Element fields: `evidence_source, link, is_public_file, file_name, file_url, gender_related, climate_related, nutrition_related, environmental_biodiversity_related, poverty_related, innovation_use_related, description`. `use_evidences` link is `https://hdl.handle.net/10568/183220`; `readiness_evidences` link is `https://hdl.handle.net/10568/186778`. | qatest 2026-12-10 | High: the fix reads keys that do not exist; DD-1 changes | — |
| P-3 | Package snapshots carry `general.result_type` with control id 10, in a form the shared parse accepts | data-env | Same T0 query: `general.result_type = 10` (a bare integer) | qatest 2026-12-10 | High: DD-1 is a no-op for real packages; DD-2 changes to type-or-presence | — |
| P-4 | Control id 10 maps to `innovation_package` | data-env | `app/worker/snapshot.py:38` | 787ae1f | Low: the constant used for the check changes | — |
| P-5 | No prior fix exists on any branch | existence | `git log --all --oneline -i --grep="ipsr" --grep="innovation_package" --grep="use_evidences" --` → no output; `git log --all --oneline -S "use_evidences" -- ai-qa-helper` → no output; both judges re-ran them | 787ae1f | High: no spec needed | — |
| P-6 | Live path: handler → `process_job` (`process.py:70`) → `read_field_input` (`process.py:91`) → `evidence_links` (`snapshot.py:121` → `:98`) → `extractor.extract(fi.links)` (`process.py:93`) → `no_readable_evidence` (`process.py:95-101`); no branch point between them | live-path | file:line chain as listed | 787ae1f | High: the fix site is off the path | — |
| P-7 | Shared state: `evidence_links` is the only link selector for every AI field. Its single production caller is `read_field_input` (`snapshot.py:121`), called only at `process.py:91`. The 9 fields in `AI_FIELDS` (`fields.py:64-83`) all go through it. The result-type parse is used only by `reported_value` (`snapshot.py:92-93`). | shared-state | Grep `evidence_links\|read_field_input\|evidence\.items\|result_type` over `ai-qa-helper`, glob `!**/*.{lock,json}` (run in this session) → `snapshot.py:97,120,121`, `process.py:31,91`, `tests/test_worker.py:18,118,126,133-137,487-492,498` | 787ae1f | Low: another caller would need the same check | — |
| P-8 | Consumers of the selected links: `process.py` (extractor input, `evidenceSource` / `evidenceSourceIndex`), `tests/test_worker.py`, `scripts/e2e_test.py:35` (fixture with `evidence.items` only, not a package), README:123, and the docstrings at `fields.py:16,36`. `eval/` builds its own dataset and does not read snapshots. | consumer | Same Grep as P-7 (its `evidence\.items` hits) → `README.md:123`, `fields.py:16,36`, `snapshot.py:98`, `scripts/e2e_test.py:35`, `tests/test_worker.py:29,498` | 787ae1f | Low: one more file to adjust | — |
| P-9 | Privacy is decided by the fetch (401/403/login), and the job-level fake extractor returns only sources whose URL was requested | other | `app/evidence/extractor.py:136,148`; `tests/test_worker.py:78-80` | 787ae1f | Low: the FR-2.S2 test needs a different stub | — |
| P-10 | The ipsr data sits under flat dotted keys of `values` (`"ipsr_step_3.core.use_evidences"`), not nested objects | data-env | Same T0 query: 67 top-level keys, including the flat `ipsr_step_3.core.use_evidences` and `ipsr_step_3.core.readiness_evidences` | qatest 2026-12-10 | High: DD-5 changes to a nested lookup; flat keys would silently give `[]` | — |
| P-11 | ~~Package elements carry no `<area>_related` flag~~ **Refuted by T0.** They carry flags: in 10212 the `readiness_evidences` element has `nutrition_related` and `environmental_biodiversity_related` set to true; `use_evidences` has none set. | data-env | Same T0 query (flag fields with value `true`) | qatest 2026-12-10 | Was Low. It is absorbed by FR-1.S7 (the same flag rule) and DD-6. | — |
| P-12 | Which AI fields are enqueued for a package (6 `general.*` according to the user) is decided by onecgiar_qa (`is_ai_input`), not by this repo | other | Settled by T2 (2026-12-10): run `load-48` enqueued 6 jobs for 10212 (`general.gender_tag`, `climate_tag`, `nutrition_tag`, `environment_tag`, `poverty_tag`, `result_type`), worker logs `qa-ai-worker-test` | qatest 2026-12-10 | Low: only the expected count in the T2 check changes | user-stated; settled by T2 from the run item's `expected` counter (JD-7) |
| P-13 | Flag names differ by source. The Environment flag is `environment_related` in `evidence.items` but `environmental_biodiversity_related` in the ipsr lists. The other four Impact Area flags have the same name. The ipsr elements have no `innovation_readiness_related` flag. | data-env | T0 query above for 10212; plus the same query with key `evidence.items` on `RESULT#10211` (the query returned the same sort key, `SNAP#2026#000034#00000057#0000000048` as 10212, as returned by the query; `general.result_type = 2`): element fields `source, link, is_public_file, file_name, file_url, gender_related, climate_related, nutrition_related, environment_related, poverty_related, innovation_readiness_related, innovation_use_related, …`; `fields.py:68` uses `environment_related` | qatest 2026-12-10 / 787ae1f | High: without the alias, a package's Environment field ignores its flags and reads all links (scope `result` instead of `field`) | — |
