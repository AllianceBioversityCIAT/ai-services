# AI QA Helper

AI suggestion worker for the OneCGIAR QA platform (Jira P2-3918, epic P2-3902).

For each AI-input field of a result snapshot, this service proposes a value with a supporting quote from the evidence. The QA platform shows the assessor a green, amber or red signal and a short explanation. The AI never validates a field or writes a comment.

| Item | Value |
| --- | --- |
| Development branch | `dev-ai-qa-helper` |
| Runtime | AWS Lambda, Python 3.13 (arm64), triggered by SQS |
| Model | Claude Haiku 5.5 through Bedrock Runtime InvokeModel, inference profile `us.anthropic.claude-haiku-5-5` (`BEDROCK_API=runtime`). Claude in Amazon Bedrock (Mantle, `anthropic.claude-haiku-5-5`) stays selectable with `BEDROCK_API=mantle`; in the TEST account it answered 404 for Haiku 5.5 on 2026-11-11 |
| Infrastructure | Terraform in [`infra/`](infra/) (prefix `qa-ai-`, region us-east-1) |
| Package manager | uv (`pyproject.toml`, `uv.lock`); `requirements.txt` is exported from the lock for the Lambda build |
| Claude client | `anthropic.lib.bedrock.AnthropicBedrock` (runtime) or `AnthropicBedrockMantle` (mantle) from `anthropic[bedrock]` (pinned) |

## Where the code lives

| Repository | Contents |
| --- | --- |
| This folder | Worker, prompts, eval, Terraform, smoke test and the **canonical contract**: Pydantic models in [`app/contract/`](app/contract/), published as JSON Schema in [`contract/schema/`](contract/schema/) with example items in [`contract/examples/`](contract/examples/) |
| `onecgiar_qa` | API endpoints, role filtering, usage table, sync hook and the review chip. It keeps a copy of the contract that is checked by a contract test. |

## Flow

1. **Enqueue.** The QA API sync enqueues one SQS message per (snapshot, AI-input field) after it stores the snapshots.
2. **Extract evidence.** The worker extracts the evidence. If no evidence is readable, it does not call the model and stores `unavailable` with the reason.
3. **Call the model.** The worker calls Claude with structured output: value, quote and explanation.
4. **Compute the signal in code.** The signal is computed deterministically ([`app/signal/`](app/signal/)):

   | Signal | When |
   | --- | --- |
   | Green | Same value as reported, with a verified quote and complete evidence |
   | Amber | Off by one, unverified quote, partial evidence, or no reported value |
   | Red | Off by two or more, with a verified quote |

5. **Store and track.** The worker stores the suggestion in the `cgiar-qa-{env}` DynamoDB table and updates the run counters. A run is complete only when every expected job is produced or marked unavailable, with none failed.

## Development

Run from `ai-qa-helper/` with Python 3.13 and [uv](https://docs.astral.sh/uv/):

```bash
uv sync                                   # creates .venv from uv.lock
uv run pytest                             # unit tests; no AWS or model calls
uv run python -m scripts.export_schemas   # regenerate contract/ after changing app/contract/
scripts/build.sh                          # dist/ai-qa-helper-lambda.zip (Linux arm64 wheels)
```

The tests use `FakeLlmProvider` and a fake Anthropic client ([`tests/fakes.py`](tests/fakes.py)). The [`BedrockProvider`](app/llm/bedrock.py) calls a paid model and is exercised only through the smoke test and the eval, each run with prior approval.

`pyproject.toml` sets `[tool.uv] exclude-newer` so the lock only resolves releases at least a week old. Move the date forward deliberately when upgrading.

| Path | Contents |
| --- | --- |
| `app/contract/` | Job message, API view and event models; DynamoDB items and key builders |
| `app/signal/` | Deterministic signal and quote verification |
| `app/llm/` | `LlmProvider` port, Bedrock adapter (runtime or Mantle), v1/v2 output schemas |
| `app/evidence/` | Evidence extraction copied from `qa-service` without the browser paths, plus the SSRF guard and the OCR fallback |
| `app/handlers/` | Lambda handlers: `smoke.handler`, `worker.handler` |
| `app/worker/` | One job (`process.py`), snapshot reader, DynamoDB store |
| `app/prompts/`, `prompts/` | Prompt loader and request builder; prompt texts and manifest |
| `app/utils/` | Logger and configuration, same interface as `qa-service` |
| `eval/` | v1 vs v2 comparison on the 2025 sample; data in `eval/.data/` (gitignored) |
| `contract/` | Generated JSON Schema and example items for the `onecgiar_qa` contract test |

## Contract with onecgiar_qa

The QA API reads the suggestions with ElectroDB, and this worker writes them with boto3, so both sides must produce the same items. This was checked against ElectroDB 3.9.3, the version in `onecgiar_qa/server`:

- With `template` and `casing: 'none'`, keys are written exactly as the template. The default casing lowercases them.
- ElectroDB adds `__edb_e__` (entity) and `__edb_v__` (version) to each item, and its queries silently drop items without them. The worker writes both as constants.
- The example items in `contract/examples/` are returned by an ElectroDB 3.9.3 query that uses the definitions below.

Proposed entity definitions for `onecgiar_qa` (same pattern as its `resultSnapshot` entity):

| Entity | Model | pk | sk |
| --- | --- | --- | --- |
| `aiSuggestion` | `{entity: 'aiSuggestion', version: '1', service: 'qa'}` | `RESULT#${resultCode}` | `AI#${snapKey}#${fieldKey}#${promptVersion}` |
| `aiRun` | `{entity: 'aiRun', version: '1', service: 'qa'}` | `AIRUN#${runId}` | `RUN` |

**Contract version** `2.0.1` (`CONTRACT_VERSION` in `app/contract/messages.py`; `x-contractVersion` in every schema). 2.0.0 adds the indicative fields, `valueKind`, a typed `suggestedValue`, `coversFieldKeys` and the signal `indicative`; 2.0.1 fixes `suggestionId` to 32 lowercase hex characters (`^[0-9a-f]{32}$`, no hyphens).

**Production versions** are per field: `prompts/manifest.json` `production`, published with each field's value kind, signal type and scale in `contract/production.json`, so the API does not hard-code them. December 2026: `v2-1.0.0` for the 5 Impact Areas, IRL and IUL; `v1-1.0.0` for the two indicative fields.

**Indicative fields** (signal `indicative`: no colour, no quote, value always present):

| Field (catalog 2026.30) | Prompt | `suggestedValue` | `reportedValue` |
| --- | --- | --- | --- |
| `general.result_type` (all result types) | 06, verbatim | `"Innovation"` or the alternative category of prompt 06 (`Knowledge Product`, `Capacity Sharing for Development`, `Routine Activity`, `Other`) | catalog result-type key, e.g. `innovation_development` (from `ResultTypeEnum` id; ids 3 and 11 have no key) |
| `innovation_use.current_use.actors` | 09, verbatim | list of prompt 09 user groups (`user`, `user_type`, `user_subtype`, `quantity`, sex/age disaggregation, `geolocation`, `other_quantitative_measures`); may be empty | `{actors, organizations, measures}`: the three `innovation_use.current_use.*` lists of the snapshot (not `projection_2030`) |

The use-numbers suggestion covers actors, organizations and measures: `coversFieldKeys` lists the other two, and the chip must say so. For it to be enqueued, `innovation_use.current_use.actors` must be marked as AI input in the QA field config.

**Events** (`contract/schema/ai-suggestion-event.schema.json`, discriminated by `action`):

- `shown`, `copied`, `comment_saved` (with `commentId`): usage. The API computes whether the comment was edited.
- `validated_above_ai`: the assessor validated a level 2 or more above the AI's. Body `{aiLevel, validatedLevel, reason}`, levels 0–9, `reason` one line of at most 200 characters. The API checks the difference and that `aiLevel` equals the stored `suggestedValue`.

Events measure the AI only (AC9) and are never aggregated per reviewer.

Every key uses `field: 'pk'` / `'sk'` and `casing: 'none'`. `fieldKey` and `promptVersion` never contain `#`, so a `begins_with` query on `AI#${snapKey}#` returns exactly one snapshot's suggestions. The `onecgiar_qa` contract test should load `contract/examples/*.json` through its entities and validate its API responses against `contract/schema/ai-suggestion-view.schema.json`.

## Evidence extraction

`app/evidence/scraper.py` is a copy of `qa-service/app/web_scraping/` (branch `dev-qa`, commit `4959345`), not a shared package: each service is promoted through its own branches, and this copy has to differ anyway. The module docstring lists what was kept and what changed. The main differences:

- **No Playwright.** The worker is a zip Lambda and Chromium does not fit. Web and DOI landing pages are fetched over plain HTTP, so pages that need JavaScript end up `unreadable`. The v1 vs v2 comparison measures how often this happens.
- **Guarded HTTP.** Each redirect hop passes an SSRF check (public addresses, default ports, http/https only). Downloads are capped at 25 MB and 45 s, and nothing is written to disk.
- **OCR fallback.** A PDF without a text layer is sent to the model as a `document` block when it is 10 MB or smaller.
- **Private links.** 401/403 responses and Microsoft or Google login pages count as private.
- **DOIs that land on CGSpace.** The DOI is resolved first; if it ends on a CGSpace item, the CGSpace API is used (metadata and public PDF), as for `hdl.handle.net` links. Other DOIs keep Crossref, then the landing page.
- **Login heuristics.** The "login/error words in the content" check applies only to HTML pages shorter than 5,000 characters. PDFs, office files, API records and long pages are never rejected as `likely_auth_page`; the title checks still apply.

The extractor gives each link one of five statuses: `text`, `pdf_ocr`, `private`, `unreadable` or `error`. Transient errors are not cached, so a retry fetches them again. When no link is readable, the job stores `unavailable` without calling the model: the reason is `private_link` if any link was private, otherwise `no_readable_evidence`.

## Worker

Handler: `app.handlers.worker.handler` (SQS, batch size 1, partial batch failures). Each job is
one (snapshot, field, promptVersion):

1. **Already stored?** A final outcome (`available`, or any `unavailable` reason except `failed` and `no_readable_evidence`) skips the job, with no extractor or model call. A duplicate SQS delivery never counts twice. A stored `failed` or `no_readable_evidence` item is replaceable: the job is processed again.
2. **Criteria.** A field without a prompt in that version is stored as `no_criteria_for_field`.
3. **Snapshot.** `RESULT#<code>` / `SNAP#<snapKey>`, written by `onecgiar_qa`. The worker reads the title, the description, the reported value and the evidence links ([`app/worker/snapshot.py`](app/worker/snapshot.py)). It uses the links flagged for the field (`evidence.items[].<area>_related`); if none are flagged, it uses all of the result's links, up to 5. For an innovation package (result type id 10) the evidence comes from `ipsr_step_3.core.use_evidences` and then `readiness_evidences`, followed by each `ipsr_step_3.complementary_components` entry's `use_evidences` and then `readiness_evidences`, instead, with the Environment flag named `environmental_biodiversity_related`; `evidence.items` is not read.
4. **Evidence.** Nothing readable means `unavailable` with its reason, and no model call.
5. **Model.** A truncated answer is retried once with a higher cap. A refusal is stored as `model_declined`; invalid JSON or an out-of-range value as `invalid_output`. Indicative fields skip the signal and the quote. IRL and IUL also need a quote found verbatim in the evidence, because the assessor UI shows them as "Evidence explicitly supports level X" with the quote; without one the field is stored as `no_supporting_quote`. In the 2025 sample this applied to 16 of 65 v2 IRL/IUL answers.
6. **Signal and write.** One DynamoDB transaction puts the suggestion, conditional on the key, and adds 1 to the `AiRun` counter. A replace is conditional on the stored reason and `runId`, keeps the item's `runId`, and moves the count on that run (old outcome −1, new outcome +1, nothing when both share a counter). Over a replaceable item, a new `failed` or an `unavailable` with the same reason writes nothing.

Transient errors (throttling, 5xx, timeouts, a snapshot not found yet) are retried by SQS. On the
last delivery (`MAX_RECEIVE_COUNT`, the same value as the queue's redrive) the job is stored as
`unavailable/failed`, so every expected job is accounted for. A `failed` or `no_readable_evidence`
item can be replaced: re-enqueuing the job overwrites it and moves its count on the run that owns
the item. Every other stored outcome is final. Only messages that cannot be parsed or recorded reach
the DLQ.

**Control-list ids → levels** (`LEVEL_MAPS`, confirmed by Reporting on 2026-11-12):
`tag_levels` 1/2/3 → 0/1/2; `readiness_levels` 11–20 → 0–9; `innovation_use_levels` 1–10 → 0–9.
An id outside these maps counts as "not reported" (amber), never guessed. A `single_select` may
come as a bare id or as `{"value": id}`; both are accepted.

## Infrastructure

See [`infra/`](infra/):

- `infra/envs/test` and `infra/envs/prod` hold the environment roots.
- `infra/modules/ai-worker` holds the shared module.
- State is local and gitignored; the S3 backend is prepared but commented out.
- The Lambda execution role is created by the infrastructure team and passed in as `execution_role_arn` in `terraform.tfvars`, which is gitignored.

The maintainer runs `terraform apply`.

Both Lambda functions (`qa-ai-smoke-{env}` with handler `app.handlers.smoke.handler`, and `qa-ai-worker-{env}` with `app.handlers.worker.handler`) use the zip from `scripts/build.sh`, runtime `python3.13`, architecture `arm64`.

```bash
scripts/build.sh                               # from ai-qa-helper/
cd infra/envs/test
cp terraform.tfvars.example terraform.tfvars   # fill in the role ARN
terraform init && terraform plan
```

## December 2026 batch

| Item | Value |
| --- | --- |
| Size | About 100 results from 2026, 3 assessors |
| Dates | TEST ready by 20 Nov; operational testing with the QA coordinator from 23 Nov; PROD on 1 Dec; assessment 1–5 Dec |
| Fields | The five Impact Areas, Innovation Readiness Level and Innovation Use Level (to be confirmed by the PO) |
| Out of scope until after the batch | Incremental re-runs, quota tuning and the metrics job |

## Prompts

The scoring criteria in the previous AI QA Helper's prompts (scales, definitions and per-field rules) were validated with the QA coordinator. They do not change for the December batch.

| Version | What it is |
| --- | --- |
| `v1-1.0.0` | The previous helper's seven AI-input prompts (01–05, 07, 08), byte for byte, sent the way its code sent them (`Context: <JSON>\n\n<prompt>`, empty placeholders included). Only the mechanics differ: no temperature, structured output with its own keys plus `Evidence Quote`. This is the baseline. |
| `v2-1.0.0` | The same criteria in a common frame: the rubric is a cached system prompt, the evidence is tagged by source, the quote must be verbatim, and the explanation has at most 50 words. The input and output instructions and the contradictions of the old prompts are removed. |

Neither version sends the reported value to the model. Every prompt file is pinned by sha256 in [`prompts/manifest.json`](prompts/manifest.json), so a released version cannot change. Details of the differences: [`prompts/README.md`](prompts/README.md).

Both versions run on the same 2025 sample. The December batch uses whichever version scores better against the final QA values. Changes to the criteria themselves are proposed after the batch, based on its data, and validated with the QA coordinator before use (February 2027 cycle).

## Status

| Done | Pending |
| --- | --- |
| Python port: contract (Pydantic + JSON Schema), evidence extraction (from `qa-service`, no browser), signal mapping, quote verification, LLM provider port and Bedrock adapter, prompts v1 and v2 loaded by version, worker handler (idempotent writes, partial batch failures, run counters), v1 vs v2 comparison tooling ([`eval/`](eval/README.md): sample, estimate, budget-capped run, report), smoke handler, Lambda build (unit-tested, no live call yet) | End-to-end test in TEST (waiting for table write access), running the v1 vs v2 comparison (waiting for the 2025 export and Bedrock access for the deployer) |
