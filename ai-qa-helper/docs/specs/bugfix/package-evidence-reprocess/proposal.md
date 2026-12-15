# Proposal: package evidence reprocess

**In one line:** the 8 production packages still show "Suggestion not available" after the 2026-12-10 fix for two reasons. Their evidence is only in `ipsr_step_3.complementary_components`, which the worker does not read. And a re-enqueue skips their stored `no_readable_evidence` items as duplicates. The fix is two changes in the worker: read the complementary evidence, and let a re-enqueue replace `no_readable_evidence` items with the counts moved on the run that owns each item. Investigation found no counter defect in the worker. The production `expected` mismatch comes from onecgiar_qa.

## Document Control

| Field | Value |
|---|---|
| Spec Path | `bugfix/package-evidence-reprocess` (under `ai-qa-helper/docs/specs/`) |
| Slug | `package-evidence-reprocess`, given in the argument |
| Type | Bug |
| Deliverable | software |
| Stack (detected) | Python (`ai-qa-helper/pyproject.toml`) → no packaged skill (`stack-detection.md` not consulted) |
| Branch | `fix/ai-qa-helper-package-evidence-reprocess`, from `origin/dev-ai-qa-helper` @ `f13157a` |
| Approval Mode | gated |
| Requirement source | Questions from onecgiar_qa (Slack, 2026-12-15), the agreement with Santiago Sánchez (Cris does it, Slack 2026-12-15 14:44), and read-only checks of `cgiar-qa-prod` and `cgiar-qa-test` (2026-12-15). No Jira ticket. |
| Related spec | `archive/2026-12-10-bugfix--innovation-package-evidence` (the prior fix, live in prod since 2026-12-10 17:46Z) |
| Status | Approved (user, 2026-12-15: "dale, hagamos como recomiendas"; option A) |

## Intent

Make an innovation package's AI suggestions use all of its evidence: the core innovation and every complementary innovation. Let a re-enqueue reprocess fields that were stored without readable evidence, so that a worker fix reaches results that were already processed. Keep the run counters exact while doing so.

## Problem / Current Behavior

- For a package, the worker reads links only from `ipsr_step_3.core.use_evidences` and `ipsr_step_3.core.readiness_evidences` (`app/worker/snapshot.py:48`, `:119`). It does not read `ipsr_step_3.complementary_components`.
- A complementary component is a list entry. Each entry has its own `readiness_evidences` and `use_evidences` lists, with the same link shape and the same `*_related` flags as the core lists. Source: prod snapshot of 7949, `SNAP#2026#000001#00000002#0000000001`, read 2026-12-15.
- All 8 packages have **0 core evidence links**. 6 of them have links only in their complementary components (table below), so the 12-10 fix alone cannot produce a suggestion for them.
- The worker's `lookup` returns `done` for any stored item that is not `failed` (`app/worker/store.py:69`). The job is then a `duplicate` and is never processed again (`app/worker/process.py:73-74`). Only `failed` items can be replaced (`store.py:78`, `process.py:75`).
- In `cgiar-qa-prod`, each of the 8 packages has 6 items (5 tags + `general.result_type`), all `unavailable/no_readable_evidence`, `runId load-1`, written on 2026-12-03 between 20:05 and 20:09Z. That is before the 12-10 deploy. Source: query `pk = RESULT#<code>, begins_with(sk, "AI#")`, 2026-12-15.
- When a `failed` item is replaced, the counter move (`failed -1`) goes to the **new** message's run (`item.runId`, `store.py:76`, `:81`, `:93`). It does not go to the run that counted the item. If the two runs differ, one run's `failed` stays high and the other can go negative.

| Package | Core links (readiness / use) | Complementary entries | Complementary links (readiness / use) |
|---|---|---|---|
| 7949 | 0 / 0 | 9 | 6 / 6 |
| 28849 | 0 / 0 | 1 | 1 / 1 |
| 28859 | 0 / 0 | 4 | 4 / 4 |
| 28866 | 0 / 0 | 9 | 9 / 9 |
| 28871 | 0 / 0 | 5 | 0 / 0 |
| 28886 | 0 / 0 | 1 | 1 / 1 |
| 28889 | 0 / 0 | 2 | 0 / 0 |
| 28904 | 0 / 0 | 3 | 3 / 3 |

## Proposed Outcome

- A package's links come from the core lists first, then from each complementary entry's `readiness_evidences` and `use_evidences` in list order. The existing field flags, de-duplication and cap of `MAX_LINKS = 5` (`snapshot.py:54`) still apply.
- A job whose stored item is `unavailable/no_readable_evidence` is processed again. The new outcome replaces the item.
- When an item is replaced, the old outcome's counter goes down and the new one goes up **on the run that owns the item**. The item keeps its `runId`, so the run's total and its `complete` state stay correct. Amended after judgment round 1, J-1.
- After deploy and a re-enqueue (Yeck's OK), 6 of the 8 packages can get suggestions. 28871 and 28889 have no links anywhere and will stay `no_readable_evidence`, which is correct.

## Scope

1. `app/worker/snapshot.py`: read the complementary evidence for `innovation_package`.
2. `app/worker/store.py` and `app/worker/process.py`: let `no_readable_evidence` (and `failed`) be replaced, and move counts to the run that recorded the item.
3. Tests in `tests/test_worker.py`, including regression tests that fail before the fix.
4. README › Worker: document the replace rule.
5. Deploy to qatest, then to prod, each with the user's explicit authorization (KZ-bugfix--innovation-package-evidence-1: build the zip with `core.autocrlf=false` and check the prompt hashes).

## Non-Goals

- The onecgiar_qa side (the `expected` counter, the re-enqueue route). See Risks R-3.
- Re-enqueuing the 8 packages in prod: that needs Yeck's OK and is done from onecgiar_qa.
- Repairing existing counter values in DynamoDB (test `load-48`). That would be a direct write and is not part of this spec.
- Replacing other `unavailable` reasons (`no_supporting_quote`, `invalid_output`, `model_declined`, `private_link`, `out_of_scope_funding`, `no_criteria_for_field`).
- Contract, prompt or schema changes. `UnavailableReason` and the item shape stay as they are.
- Telling the model which complementary innovation a link belongs to.

## Affected Users, Systems, And Specs

| Who / what | Effect |
|---|---|
| Reviewers of innovation packages (QA Review page) | They get suggestions where the evidence is in complementary innovations |
| `qa-ai-worker-test`, `qa-ai-worker-prod` (Lambda) | New code. No configuration, role or queue change |
| `cgiar-qa-test`, `cgiar-qa-prod` (`AIRUN#*`, `RESULT#*` `AI#*` items) | Replaced items, and counters moved within the owning run |
| onecgiar_qa (`POST /timelines/<id>/loads/<loadId>/ai-jobs`) | Unchanged. A re-enqueue now reprocesses `no_readable_evidence` items |
| Bedrock cost | A re-enqueue calls the model again only for fields that now have readable evidence |

## Visual Reference

- Source: None
- Location: n/a
- Notes: backend worker only. The chip in the Review page is unchanged.

## Bug Diagnosis

### Observed Symptom

- The 8 packages show "Suggestion not available" for all 6 fields in prod, five days after the 12-10 fix.
- A re-enqueue would not change that: every job would be a `duplicate`.
- The run counters do not add up to `expected`: test `load-48` has 777 against 765, and prod `load-1` has 145 against 117.

### Reproduction Steps

1. Prod, read-only: query `RESULT#7949` with `begins_with(sk,"AI#")`. Result: 6 items `unavailable/no_readable_evidence` from `load-1` on 12-03.
2. Read `SNAP#2026#000001#00000002#0000000001` of 7949. Result: the core lists are empty, and 9 complementary entries have 6 readiness and 6 use links.
3. Run `evidence_links` on those values with today's code. Expected: complementary links. Actual: `[]`, scope `none`, which means `no_readable_evidence`.
4. Send the same job again (same `snapKey`, field and prompt version). Expected: the job is processed. Actual: `lookup` returns `done`, so the job is a `duplicate`.

Steps 3 and 4 become the regression tests (red before the fix).

### Root Cause (confirmed)

| # | Cause | Where |
|---|---|---|
| RC-1 | The package path reads only the core lists. Complementary components are never read. | `snapshot.py:48`, `:119` |
| RC-2 | The replace rule only accepts `failed`. Every other stored outcome, `no_readable_evidence` included, is final. | `store.py:69`, `:78`; `process.py:73-75` |
| RC-3 | A replace moves the old count on the new message's run, not on the run that counted the item | `store.py:76-93` |

**The counter mismatch is not a worker defect.** Items counted with a read-only scan by `runId`, 2026-12-15:

| Run | Items stored | Worker counters | `expected` |
|---|---|---|---|
| prod `load-1` | 145 (88 available, 55 no_readable_evidence, 2 no_supporting_quote; 22 results) | produced 88, unavailable 57 | 117 |
| test `load-48` | 765 (120 available, 645 unavailable) | produced 120, unavailable 651, failed 6 | 765 |

- **Prod:** produced + unavailable = 145, which equals the stored items. The worker counted exactly. `expected` is written only by onecgiar_qa, which SETs it to the tally of the current lot or re-enqueue (`onecgiar_qa server/src/ai-suggestions/ai-run.store.ts` `setExpected`; `ingestion/ai-enqueue.service.ts` `sendFor`). Why it is 117 and not 145 is `UNVERIFIED — confirm at source before relying on it` (owner: onecgiar_qa back lead). The likely cause is a re-enqueue or a lot that SET it to a smaller count of pending memberships.
- **Test:** the extra 6 `unavailable` and 6 `failed` come from the manual recovery of 12-10: items were deleted, then the worker was invoked directly (archived spec, execution.md T2, and KZ-…-2). Deleting items by hand bypasses the counters. RC-2 is what forced that manual delete.

### Blast Radius

| Check | Recorded as | Result |
|---|---|---|
| **Already fixed?** | `git log --all -S "complementary_components" -- ai-qa-helper`: only `5ac170d`, `e488972` and `2541793`, none of which reads the components. `git log --all -5 -- app/worker/store.py app/worker/snapshot.py`: the last change is `2541793` (the 12-10 fix, core lists only). Remote branches by date: no newer branch than `dev-ai-qa-helper`. Santiago agreed not to start a parallel branch (Slack, 12-15 14:44). | Not fixed. The spec goes ahead. |
| **Live path?** | SQS → `handlers` → `process_job` (`process.py`) → `store.lookup` (`store.py:59`) → `existing == "done"`, so `duplicate` (`process.py:73`, RC-2). Otherwise → `read_field_input` → `evidence_links` → the `innovation_package` branch (`snapshot.py:115-121`, RC-1) → `store.write` (`store.py:71`, RC-3). | On the live path. The 12-03 items confirm the RC-1 outcome in prod. |
| **Siblings on the same state** | `record_failure` (`process.py:108-112`) and `_Job.unavailable` (`process.py:175-185`) both use `replaces_failed`. `_suggest` uses it in `process.py:144`. The `FakeStore` in `tests/test_worker.py:45-71` mirrors the rule. | All four change together with the replace rule |
| **Downstream consumers** | onecgiar_qa reads the items and `AIRUN#` (`ai-suggestion.store.ts`, `ai-run.store.ts`, the status route `complete = produced + unavailable == expected && failed == 0`). The contract schemas `ai-suggestion-item`/`ai-run-item` are unchanged. `eval/` does not use the store. | No contract change. Counters stay consistent per run. |

- No security or privacy impact. Links are fetched by the existing URL guard and extractor.
- Data: replaced items keep their key and `suggestionId` (deterministic, `process.py:168`). The item keeps its `runId`. `createdAt` and the outcome fields take the new values (design DD-4).

### Fix Strategy

`/akili-specify` (Lite) in Bug Mode, with regression tests for RC-1, RC-2 and RC-3. The fix is about 40–80 lines of code plus tests.

## Approach Options

| # | Option | Pros | Cons |
|---|---|---|---|
| A | **Replace `failed` + `no_readable_evidence`.** Read the complementary lists. `lookup` returns the old outcome and its `runId`. Decrement on that run. | Smallest change that unblocks the 8 packages. The model is called again only when there is now readable evidence. No contract change. | A re-enqueue re-reads the links of every `no_readable_evidence` item. That costs HTTP fetches, not model calls. |
| B | Replace every `unavailable` reason | One rule for everything | Re-runs the model for `no_supporting_quote` and `invalid_output` on every re-enqueue: cost and churn with no change in input |
| C | Add a `force` flag to the job message | Explicit control from onecgiar_qa | Contract change (`ai-job-message.schema.json`) and a change in onecgiar_qa. Bigger, and it needs Santiago and Juanda. |

## Recommended Approach

**Option A.** It fixes the two causes that block the 8 packages, keeps counters exact per run, and does not touch the contract. Reprocessing then needs nothing but the existing re-enqueue route.

## Risks, Dependencies, And Open Questions

| # | Item | Mitigation / owner |
|---|---|---|
| R-1 | A DynamoDB transaction cannot touch the same item twice, and one expression cannot name one path twice | A replace has one Update on the owning run, with old and new counters in one expression, or no ADD when they are the same (design DD-6), plus store unit tests |
| R-2 | Concurrent deliveries of the same replace | Put condition: the `unavailableReason` and `runId` that `lookup` read (design DD-5, aligned after judgment round 1). The loser gets `duplicate` and nothing is counted twice. |
| R-3 | Prod `expected` (117) is below the items counted (145). With that, `complete` will never be true for `load-1`. | onecgiar_qa, out of scope. Open question for Santiago and the back lead. |
| R-4 | Deploy path: a Windows-built zip breaks the prompt hashes (KZ-…-1) | Build with `core.autocrlf=false` and check `prompts/manifest.json` before upload. Each deploy is authorized by the user. |
| R-5 | HITL on an unchanged snapshot only returns duplicates (KZ-…-2) | Solved by this fix itself: a re-enqueue of `no_readable_evidence` items is the test. Use a qatest package that has complementary evidence. |
| R-6 | Many complementary links, capped at 5 | Keep the cap. Flagged links still come first. |
| Q-1 | Should `private_link` also be replaceable? | Recommended no: the same snapshot gives the same link. Revisit if requested. |

## Success Criteria

- Unit: a package with empty core lists and complementary links gets those links. The flagged-first order and the 5-link cap hold.
- Unit: a stored `no_readable_evidence` item is processed and replaced. `produced`/`unavailable` move on the correct runs. Same run and different runs are both covered.
- Unit: `available`, `no_supporting_quote` and the other reasons are still `duplicate`.
- qatest: a re-enqueue of a package with complementary evidence replaces its items, and the owning run's total does not change (read-only scan before and after).
- Prod (after deploy and Yeck's OK for the re-enqueue): 6 of the 8 packages have items that are no longer `no_readable_evidence`. 28871 and 28889 stay as they are.

## Next Step

```text
/akili-specify bugfix/package-evidence-reprocess   (Bug Mode)
```
