# Relay

[![Relay CI](https://github.com/vaadewoyin/relay/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/vaadewoyin/relay/actions/workflows/ci.yml)

**An evidence-backed shift handover for Even G2 smart glasses.**

One operator reports that pump P-17 tripped twice under load. The control panel shows it as available. The next shift needs to see both reports, decide what to investigate and know who owns the work.

I built Relay to separate two decisions. Acknowledging a discrepancy records a review. Taking responsibility for the work requires a second, explicit confirmation.

| Incoming shift brief | Prioritized finding queue | Transfer confirmation |
| --- | --- | --- |
| ![Official simulator shift brief](docs/submission/screenshots/01-shift-brief.png) | ![Official simulator prioritized queue](docs/submission/screenshots/02-finding-queue.png) | ![Official simulator confirm transfer with Cancel selected](docs/submission/screenshots/08-confirm-cancel-default.png) |

*Actual Even Hub simulator captures using synthetic data.*

## Try a handover

From the repository root with Python 3.12 and [uv](https://docs.astral.sh/uv/), run

```bash
uv run --project backend --locked python -m relay.smoke
```

The first run installs locked dependencies. The demo starts a temporary loopback API, submits three synthetic reports, checks the citations and reads back the saved receipt. It closes the server and removes its temporary database on exit. No hardware, API keys or external inference required.

| What to look for in the JSON | Why it matters |
| --- | --- |
| `transferred: 1` and `outstanding: 1` | Tunde takes over the pump inspection. The bypass inspection still needs an owner. |
| `stale_update: "stale_version"` | An older edit cannot overwrite newer work. |
| `duplicate_acceptance: "handover_already_accepted"` | Retrying the same command returns its receipt. A second acceptance with a new ID fails. |

For the wearable, run `bash scripts/demo.sh offline` and follow the printed commands. The [simulator setup](frontend/README.md) uses Node.js 22.12+ in the 22.x line and npm. The [live walkthrough](docs/DEMO.md) requires a [dedicated Notion workspace and Gemini credentials](backend/README.md#notion-demo).

## How it works

| Stage | Design decision |
| --- | --- |
| [Intake and rules](backend/src/relay/rules.py) | FastAPI stores the original reports in SQLite. Rules flag missing owners, overdue actions and contradictory status records even when the model is unavailable. |
| [Model review](backend/src/relay/intelligence/workflow.py) | Gemini extracts observations and proposes findings. Local code [checks each citation](backend/src/relay/intelligence/validation.py) against the report, asset and linked actions. If inputs change during inference, Relay records the failed attempt and discards the proposals. |
| [Wearable](frontend/src/wearable.ts) | The TypeScript client requests findings tied to the outgoing shift. The operator can compare the cited text with the source and accept or dismiss the finding. Transfer confirmation starts on Cancel. |
| [Acceptance](backend/src/relay/service.py) | A single transaction checks the incoming operator and preview, transfers eligible actions and stores a receipt. The [local journal](frontend/src/transfer-journal.ts) keeps the operation ID for recovery after a lost response. |
| [Publication](backend/src/relay/notion/sync.py) | Notion publication is separate from the local transfer. A pending or uncertain write stays visible for reconciliation. |

## What the model got right and wrong

The original Gemini Flash-Lite run completed **30 of 40 synthetic cases** across development, challenge and holdout sets. Only ten cases were new holdouts, of which seven completed.

| Measure | Recorded result |
| --- | ---: |
| Completion | 30/40 (75.0%) |
| Finding precision on completed cases | 16/17 (94.1%) |
| Recall across all attempted positive labels | 16/19 (84.2%) |
| Completed negative cases with a false positive | 1/14 |
| Candidates with valid citations | 17/17 |

Every emitted candidate passed citation checks, yet one finding was wrong because the report was ambiguous about which equipment it described. A matching quote establishes where the text came from. The operator still has to judge the conclusion.

Six timeouts, three availability failures and one rejected request prevented completion. A separate retry completed 9 of those 10 cases. The table keeps the original results. [Benchmark and scoring](backend/evals/results-phase5.md) · [Recovery analysis](docs/AI-RECOVERY.md) · [Run the evaluation](backend/README.md#evaluate)

## Verification and limits

[CI](.github/workflows/ci.yml) runs the backend tests, HTTP handover, benchmark fixture and citation checks, frontend tests, TypeScript build and Even Hub packaging. Live model scoring is opt-in. [Backend commands](backend/README.md#checks) · [Frontend commands](frontend/README.md#checks-and-packaging)

The live workflow was demonstrated in the official simulator. Physical G2 installation and [voice input](docs/VOICE.md) remain unverified. Keep the demo on trusted loopback with synthetic data. It trusts supplied operator IDs. A [shared deployment](backend/README.md#shared-deployment-boundary) needs authenticated identities, record-level permissions, HTTPS and [phone networking](frontend/README.md#simulator-and-physical-networking).

## Build-week disclosure and license

Built for the Heads Up Even Realities Hackathon, Track 04 (AI Assistants & Work).

Pre-existing components used include the official Even Hub starter, SDK, CLI, and simulator, along with TypeScript, Vite, Python, FastAPI, Pydantic, SQLite, and the Notion and Gemini APIs and their client tooling. The Even Realities starter supplied the initial WebView and build scaffold. Relay’s workflow, backend, screens, fixtures, and documentation are original project work. This repository’s first recorded Relay commit is November 26, 2026. The disclosure describes the recorded project and upstream inputs.

Relay’s original code is [MIT licensed](LICENSE). The [starter notice](frontend/LICENSE) and [SDK notice](frontend/public/EVEN-HUB-SDK-LICENSE.txt) retain their upstream attribution. [Third-party inventory](docs/submission/LICENSES.md) · [Submission checklist](SUBMISSION.md)
