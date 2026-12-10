# Judgment Day: design of innovation package evidence

| Field | Value |
|---|---|
| Target | `proposal.md` + `requirements.md` + `design.md` in this folder, against `dev-ai-qa-helper` @ `787ae1f` |
| Mode | judgment_day; 2 blind read-only judges (Sonnet; the author was Opus) |
| Round | 2 (scoped re-judgment of the round-1 fix delta and T0) |
| Status | approved |

## Frozen ledger (round 1)

| ID | Finding | Judge A | Judge B | Status |
|---|---|---|---|---|
| JD-1 | P-2/P-3 (the ipsr keys and element shape; `general.result_type = 10` in package snapshots) have no source in the repo. The whole fix rests on them, and the only gate is a manual check after deploy. | severe (J-1) | severe (J-1) | **confirmed severe** |
| JD-2 | No row for the ipsr keys being flat dotted keys in `values`, like `evidence.items`, rather than nested | severe (J-2) | warning (J-2) | suspect (severe from one judge only) |
| JD-3 | No row for "package elements carry no `<area>_related` flag". If they carry one, the scope becomes `field` (`snapshot.py:111-114`). | warning (J-3) | warning (J-2) | info |
| JD-4 | The result type parse is not specified. `scalar` does not coerce; the int/bool handling is inline in `reported_value` (`snapshot.py:85-93`). The string "10", `{"value": 10}` and `True` are not covered. | warning (J-4) | warning (J-3) | info |
| JD-5 | Non-list ipsr keys and non-dict elements are not covered by any scenario | warning (J-5) | suggestion (J-6) | info |
| JD-6 | "the other 8 types" ignores ids 3/11/unknown (README:89) | warning (J-6) | warning (J-4) | info |
| JD-7 | Which fields are enqueued for a package is decided in onecgiar_qa; the source of "6 fields" and "8/8" is not cited | suggestion (J-7) | warning (J-2c) | info |
| JD-8 | The `fields.py:16,36` docstrings say `evidence_flag` belongs to `evidence.items` | none | suggestion (J-5) | info |
| JD-9 | A test asserting `evidenceSourceIndex` for a readiness-only link | suggestion (J-8) | none | info |

## Round 1 correction (user-approved, 2026-12-10)

The user approved the recommended plan: correct everything that does not depend on data, and settle JD-1 with the real snapshot.

| ID | Delta |
|---|---|
| JD-1 | `design.md`: new task T0, a hard gate before any code. The 10212 snapshot shape is the test fixture. `requirements.md` labelled the fixtures "assumed shape" until T0. **Settled by T0** (see below). |
| JD-2 | `design.md` P-10 (UNVERIFIED, High; settled by T0) and DD-5 (flat keys) |
| JD-3 | `design.md` P-11 and the Flags row; `requirements.md` FR-1.S7 (a flagged package element gives scope `field`); proposal Blast Radius row annotated |
| JD-4 | `design.md` DD-4 and the result-type parsing row (helper shared with `reported_value`); `requirements.md` FR-1.S6 |
| JD-5 | `design.md` Merge row; `requirements.md` FR-2.S3 |
| JD-6 | "other 8 types" replaced in `requirements.md` FR-3, the defect classes, `proposal.md` (Proposed Outcome, Recommended Approach, Success Criteria) and the `design.md` overview |
| JD-7 | `design.md` P-12; `requirements.md` System Context and the defect class "8/8 user-stated" |
| JD-8 | `design.md` directory table: the `fields.py:16,36` docstrings are in scope |
| JD-9 | `design.md` API row (the index is the `enumerate` position); test to be assigned in `tasks.md` |

### T0: real snapshot (2026-12-10, read-only, caller `cristian.gamboa`, `cgiar-qa-test`, us-east-1)

| Premise | Result |
|---|---|
| P-2, P-3, P-10 | **Confirmed.** Flat lists; `general.result_type = 10`. JD-1 and JD-2 are settled by data. |
| P-11 | **Refuted.** The package elements carry flags (`readiness_evidences` of 10212: nutrition and environmental_biodiversity set to true). Absorbed by FR-1.S7. |
| P-13 (new) | The Environment flag is `environmental_biodiversity_related` in the ipsr lists versus `environment_related` in `evidence.items` (10211). This is a new design decision, DD-6 (alias), with new scenario FR-1.S8. |

The refuted premise was caught before tasks existed, so it changes the design rather than an approved implementation (no Pivot).

Correction sweep: grep `8 types|other 8|8/8|8 result|6 `?general|6 fields|un-?parse|scope `result`` over this folder. Every remaining hit is either updated or a deliberate historical record (this file, the user-stated counts annotated as P-12).

Premise Ledger: both judges confirmed P-1 and P-4 to P-9, re-running both `git log --all` commands. Neither could refute P-2 or P-3: there is no source in the repo. No premise was contradicted.

## Round 2: scoped re-judgment (2026-12-10)

Both judges: **0 severe**; JD-1 to JD-9 **closed**. Code claims re-verified at file:line; the DynamoDB facts (P-2, P-3, P-10, P-11, P-13) are internally consistent but `not re-run` by the judges. Both traced DD-6 through `snapshot.py:101-117` and confirm the expected result for 10212. Both confirm that DD-4 keeps `tests/test_worker.py:487-492` green.

Info rows (warnings/suggestions; under this protocol they are not auto-fixed). Most were fix-caused stale text. They were applied as an editorial cleanup **after** the verdict, **not re-judged**:

| Info | Raised by | Applied |
|---|---|---|
| Blank line splitting the DD table (DD-6 outside it) | A, B | Removed |
| Stale "assumed / once settled / only if refuted" wording after T0 (design Data Model, DD-2, DD-5; requirements defect class; proposal R1) | A, B | Reworded to "confirmed by T0, 2026-12-10" |
| Helper shape: it must return the control id, not the key, to serve `reported_value`'s level branch too | A, B | Backend row: helper returns `int \| None`; the key lookup stays separate |
| No gate row for FR-1.S7/S8 (alias leak) | B | Defect class row added |
| Proposal amendment note / Non-Goal still cite P-11 as open and "no flags" | A, B | Updated to P-11 refuted, P-13, DD-6 |
| Alias mechanism and the absent `innovation_readiness_related` not stated | A, B | Sentence added to the Flags row; FR-1 text says "except the Environment flag name" |
| Ledger count wording and row order | A, B | "13 premises: 11 confirmed, 1 refuted, 1 UNVERIFIED"; P-12 before P-13 |
| 10211 query reused the same sort key | A | P-13 notes that the query returned that sort key |

JUDGMENT: APPROVED ✅ (round 2; the editorial cleanup above was applied after the verdict and was not re-judged)