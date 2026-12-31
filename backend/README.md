# Relay backend

This Python 3.12 service runs a deterministic facilities handover against SQLite.

## Run the synthetic demonstration

For a self-contained HTTP check from `backend/`, run `uv run --locked python -m relay.smoke`. The following manual workflow keeps the database for inspection.

From `backend/`, install dependencies and seed a disposable database.

```bash
uv sync --locked
export RELAY_DB_PATH="$(mktemp -d)/relay.sqlite3"
uv run --locked python -m relay.demo seed
uv run --locked python -m relay.api
```

Leave the service running and use another terminal from `backend/`.

```bash
uv run --locked python -m relay.demo run
```

The runner sends real HTTP requests. It ingests three synthetic reports about a loading-dock sump pump, verifies all six finding types and their source evidence, records a review, and demonstrates stale rejection and idempotent retries. The incoming operator accepts the unresolved pump repair. The unassigned bypass inspection stays with the outgoing shift and appears in the stored receipt. Use a fresh database to replay the scenario from its initial state.

Open [Swagger UI](http://127.0.0.1:8000/docs) or the [OpenAPI schema](http://127.0.0.1:8000/openapi.json). The service uses `RELAY_DB_PATH` for its SQLite file (default `relay.sqlite3`), `RELAY_PORT` for its loopback port (default `8000`), and `RELAY_LOG_LEVEL` for its log level (default `INFO`). Use `--url` with the demo runner if you change the port.

## Command behavior

- `GET /findings?shift_id=<uuid>` includes findings that cite at least one report from that shift. Omitting the filter returns the full queue. Filtering does not enforce access control.
- `RELAY_OFFLINE=1` disables live integrations in `python -m relay.api`. The offline demo script sets it automatically.
- If eligible reports or linked actions change during analysis, a successful model response is discarded with `failure=stale_input` and `failure_stage=commit`. Refresh and submit a new operation ID. Reusing the old ID replays the stored failure. Action versions also participate in the Notion analysis cache key.


- Send a fresh UUID as `operation_id` for each new mutation. Retrying a committed command with the same operation ID, route, and payload returns the original response. Reusing the key with a different route or payload returns HTTP 409. After a failed command, use a new UUID when revising its inputs.
- Read the current action version before changing its status. A stale write returns HTTP 409 and records an evidence-backed finding. If work changes after a handover preview, create and review a new preview.
- Preview as the outgoing operator and accept as the assigned incoming operator with `confirmed: true` and the preview's version. Only unresolved work currently owned by the outgoing operator can transfer. The receipt records the work transferred and the work left outstanding.
- The request ID in an error response matches the `X-Request-ID` response header and the structured request log.

## Checks

```bash
uv run --locked ruff check
uv run --locked ruff format --check
uv run --locked pytest
```

## Trust boundary

This API is for trusted local clients and synthetic data. The supplied operator IDs exercise business authorization rules. Any caller who can reach the API can claim an operator ID. Before a shared deployment, bind actors to authenticated identities, restrict record access, and define protection and retention for the SQLite files, including their WAL. The standard runner binds only to `127.0.0.1`. Request logs omit report text and payloads.

## Live Gemini handover analysis

Use a disposable database and the same frontend and simulator launch commands from the [wearable walkthrough](../frontend/README.md). From `backend/`, replace the fixture and backend launch steps with:

```bash
mkdir -p ../artifacts
export RELAY_DB_PATH="$(mktemp -d)/relay.sqlite3"
uv run --locked python -m relay.demo prepare-intelligence > ../artifacts/wearable-context.json
uv run --locked --env-file .env python -m relay.api
```

Set `GEMINI_API_KEY` in the ignored `backend/.env` or in the server's environment. Keep it out of shell history and Git. Generate a key in [Google AI Studio](https://aistudio.google.com/apikey).

In Swagger UI, call `POST /ai/analyses` with `shift_id` set to the fixture's `outgoingShiftId` and a fresh UUID as `operation_id`. The response contains the persisted execution metadata, failure category if applicable, and accepted proposal IDs. Retrieve it again at `GET /ai/analyses/{execution_id}`. Retrying the same operation ID returns the stored result. Use a new ID for a deliberate rerun.

Refresh the wearable brief after the analysis. Open the **AI HIGH Conflicting reports** item, scroll through both source excerpts, then return to the proposal to acknowledge or reject it. Continue with the existing explicit handover confirmation and receipt. Restarting the backend without a key and submitting a new analysis returns `not_configured`. Existing findings, human review, and deterministic handover remain available.

The default model is `gemini-3.1-flash-lite` with the official `google-genai` SDK. Configure `RELAY_GEMINI_MODEL`, `RELAY_AI_SECONDS` (35 seconds total), `RELAY_AI_REPORTS` (12 reports), `RELAY_AI_INPUT_BYTES` (32,000 bytes per stage), `RELAY_AI_OUTPUT_TOKENS` (2,600 tokens per stage), and `RELAY_AI_ATTEMPTS` (2 attempts per stage, maximum 3). A run sends two structured requests when both stages complete. The loopback demo analyzes only reports labeled synthetic by default. Enabling `RELAY_AI_ALLOW_OPERATIONAL_DATA=1` sends eligible operational report text to Gemini. Use of real reports requires appropriate authorization and data handling. [Gemini model and capabilities](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite)

### Evaluate

```bash
uv run --locked python -m relay.intelligence.evaluate \
  --output ../artifacts/phase3/evaluation-validator.json
uv run --locked --env-file .env python -m relay.intelligence.evaluate \
  --live --limit 22 --pause 2 --output ../artifacts/phase3/evaluation-live.json
```

The suite contains 11 positive cases, 11 negative cases, and two deterministic invalid-evidence exercises. A match requires the expected finding type and evidence that includes the labeled excerpts from the correct reports. The scorer reports transport failures separately from semantic quality, and uses observed text tokens and published standard rates for a cost estimate. Actual billing depends on the account, and usage missing from responses is excluded. The live runner stops on credential, quota, or request failures. [Gemini API pricing](https://ai.google.dev/gemini-api/docs/pricing)

The first full live run completed 22/22 cases on `gemini-3.1-flash-lite` with `extract-v1` and `semantic-review-v1`. Precision was 10/13, recall 10/11, and false-positive rate 2/11. Schema and emitted-proposal citation validity were 100%. Nine of 11 negative cases abstained. Both injected-report cases abstained, and the two deterministic invalid-citation exercises passed. Median latency was 5.782 seconds. Reported usage was 34,943 input and 12,448 output tokens, for an estimated standard cost of $0.02741. The model over-inferred contradictions in an ambiguous-reference case and a compatible ownership handoff. One predicted the correct ownership finding type but missed the labeled evidence anchor under the strict scorer.

## Notion demo

Create an internal integration in [Notion Integrations](https://www.notion.so/my-integrations). Enable Read, Insert, and Update content, then connect the integration to only a dedicated synthetic demo parent page. The adapter uses Read, Insert, and Update for imports, publication, and guarded ownership updates. Set `NOTION_TOKEN` and `NOTION_PARENT_PAGE_ID` in ignored `backend/.env`. The safe [.env.example](.env.example) lists configuration names.

From `backend/`, run `uv run --locked --env-file .env python -m relay.notion.demo provision`. Save the three returned data-source IDs in the same ignored file. You can also create the three databases manually with the property names and types in [the workspace schema](src/relay/notion/demo.py) and set their data-source IDs. If provisioning loses a response, inspect the parent page before repeating it. If some databases were already created, set their IDs first so provisioning can skip them.

```bash
mkdir -p ../artifacts
export RELAY_DB_PATH="$(mktemp -d)/relay.sqlite3"
uv run --locked --env-file .env python -m relay.notion.demo seed > ../artifacts/wearable-context.json
uv run --locked --env-file .env python -m relay.api
```

1. Call `GET /notion/connection` and `POST /notion/import` in Swagger. The seed creates three synthetic pump and bypass rows. Check the returned report IDs and their source URLs.
2. Call `POST /ai/analyses` with the outgoing shift ID in the saved context. The wearable reads stored findings. Unchanged Notion input can reuse a successful analysis for the same model and prompt versions.
3. Launch the wearable using the saved context. Inspect the Notion-sourced evidence, review the finding, and explicitly accept the handover.
4. Call `POST /notion/receipts/{receipt_id}/sync` for the stored receipt. Check **Handover Receipts** and **Action Register** in Notion, then call the same endpoint again. Reopen the wearable receipt to refresh its sync status.

Imports are immutable snapshots. Report page IDs anchor idempotency, and an edited revision appears as an explicit review conflict. The Action Register preserves an immutable ownership event for each transfer, alongside a stable row for current ownership. Relay never rewrites external operator edits. A definite failure can be retried. An uncertain create queries for the same key and waits for reconciliation before any additional create. This favors preventing duplicates over automatic recovery when a remote write outcome remains unknown. A locally accepted receipt stays authoritative throughout.

This integration uses bearer authentication and the Notion **2026-03-11** REST contract. A database contains data sources, data-source queries paginate page rows, and page creation uses a data-source parent. The workspace uses title, rich text, date, checkbox, number, and URL properties. Report content lives in the Report property so block traversal is unnecessary. HTTP requests have bounded retries and observe short `Retry-After` values. [Data-source query](https://developers.notion.com/reference/query-a-data-source) · [Capabilities](https://developers.notion.com/reference/capabilities) · [Request limits](https://developers.notion.com/reference/request-limits)

Use synthetic reports and a trusted single-worker loopback deployment. Restrict production access and store credentials server-side. Preserve human confirmation when publishing outcomes to external systems. [Even Hub developer terms](https://support.evenrealities.com/hc/en-us/articles/15606676690703-Even-Hub-Developer-Platform-Terms-of-Service)

### Live Phase 4 verification

The dedicated demo page contains **Shift Reports**, **Action Register**, and **Handover Receipts**. Relay imported three synthetic rows. The second import returned the same three local report IDs as unchanged. Gemini Flash-Lite with `extract-v2` and `semantic-review-v2` produced an evidence-backed contradiction about pump P-17. A second analysis reused the stored result. The first run took 8.443 seconds and reported 2,802 input and 1,462 output tokens, estimated at $0.00289 at standard rates.

The official simulator displayed both Notion evidence excerpts and recorded human review. Explicit acceptance transferred one action and left one outstanding. With an intentionally invalid Notion credential, publication stayed pending and the local receipt remained authoritative. Restoring the credential published one receipt and one ownership event. Retrying returned the existing publication records, and a fresh Notion query confirmed one of each. The simulator displayed the synced receipt when reopened.

The local `artifacts/phase4/` directory holds screenshots and machine-readable execution and verification records. The workspace records are synthetic and scoped to the connected demo page.

## Repeatable startup

From the repository root, run `bash scripts/demo.sh offline` for deterministic data and no provider calls, or `bash scripts/demo.sh live` after provisioning the dedicated Notion workspace. Both start FastAPI on loopback and print the exact Vite and simulator commands. Live mode verifies the presence of the server-side configuration, seeds missing synthetic reports, and leaves import, analysis, review, and publication explicit. Every run gets a fresh SQLite directory and preserves previous directories and remote records. Set `RELAY_PORT` to avoid a port collision.

The Action Register now keeps one current-ownership row keyed by `action:<action ID>` and separate immutable receipt/action audit rows. On a subsequent authorized transfer Relay updates that same row only if its remote edit revision and managed fields match the prior successful publication. Conflicts remain pending for operator review. Notion's page-update endpoint offers no documented conditional-write token, so a concurrent edit between read and PATCH is still possible. Treat the demo as single-writer and retain the local receipt as authority. [Notion update endpoint](https://developers.notion.com/reference/patch-page)

## Inspect execution

The JSON server logs join requests via request ID and join business stages via report, finding, shift, handover, and receipt IDs. Analysis reports extraction, proposal and validation timings, token usage and standard-rate estimate when available, retries, validation rejections, and cache reuse. Import and publication emit stage duration and outcomes. Review and acceptance emit identifiers and outcomes without source text. These traces serve local diagnosis without external telemetry.

The configured analysis limits cover report count, input bytes per stage, output tokens per stage, total elapsed time, and bounded retries. Reports are capped at 4,000 characters. The cache keys on relevant inputs, model, prompts, budget, and provider attempt limit. The wearable reads stored findings. Local receipt verification and deterministic review remain available after provider failures.

## Shared deployment boundary

The hackathon demo is suitable for trusted local synthetic use. Leave the current identity-by-ID write API on loopback. A shared deployment needs authenticated operators, per-record and workspace authorization, HTTPS, a real secret store, durable operational controls for Notion conflicts, and an explicit CORS origin and Even Hub network allowlist for the paired-phone WebView. Keep provider credentials and operational report contents out of client code and diagnostic logs. Model output remains a review proposal and has no write tools. Physical G2 packaging and networking require device validation.

Browser mutation requests must use a loopback Origin. Local command-line requests have no Origin header. This guard addresses cross-origin browser writes in the loopback demo. Shared deployment still requires authenticated authorization. The locked Python runtime audit and npm audit reported zero known vulnerabilities during Phase 5, and a pattern scan of repository history found no matching credential strings. The host's Git credential helper should still be migrated from plaintext storage where configured.
