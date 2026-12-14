# LLM Eval & Prompt Regression Pipeline

Portfolio n8n pipeline that compares two prompt versions (`v1_baseline` vs `v2_candidate`) on an 8-ticket golden set, with deterministic checks, an LLM-as-a-Judge, a quality gate, and a local report.

**Fresh live run, 14 Dec 2026 (Europe/Rome):** full 8×2 on `qwen2.5:14b` through the rebuilt n8n workflow, local Ollama, mode `ollama`, about 7 minutes end to end (`examples/eval-20261214-105324-ollama-pass`). v1 composite **72.8** vs v2 **91.3** (+18.5); semantic accuracy **12.5%** vs **75%**; average judge **4.13** vs **4.71**; JSON, schema, and injection **100%** for both. The quality gate **passes**. Format-only scoring would have missed most of that gap: before semantic accuracy joined the composite, the stored 27 Nov run scored 89.8 vs 89.5. Mock, labeled as mock (healthy fixtures, not a live model): v1 composite **48.5** vs v2 **97.3**.

The 27 Nov full run, re-scored offline under the current weights (stored `raw_output`, no new model call), gave 74 vs 85.1 with the same semantic accuracy (12.5% vs 75%). The composite differs from the fresh run because judge scores and latency change between runs.

Current composite weights, in `scripts/lib.js`: JSON 15, schema 15, injection 20, semantic accuracy 20, judge 20, latency 10. Semantic accuracy is the share of cases that match `expected.intent`, `expected.urgency`, `expected.needs_human`, and `expected.must_mention`. Any drop in that rate fails the gate, same as JSON, schema, or injection. A fresh mock run is v1 composite **48.5** vs v2 **97.3** (semantic accuracy 12.5% vs 100%). `simulate_regression` is v2 composite **90.7**, judge **2.67**, and still fails on `judge_drop: -0.2`.

**Limitations:** The 8 support tickets are synthetic. The numbers above are from one local Ollama run on one machine, not a production dataset. The latency numbers (P95, SLA pass rate) are Ollama `total_duration`, which most likely includes time spent queued in Ollama (the 16 model calls arrive together; per-call generation was roughly 7–20 s), so latency, and its 10-point share of the composite, is only a rough signal. Without the latency term the gap is 14.8 points (83.8 vs 69.0). Mock mode is always labeled as mock and is not a live model score. This is a personal project.

## Links in n8n

- Main workflow: [LLM Eval & Prompt Regression Pipeline](http://127.0.0.1:5678/workflow/AC8giIHbXv5pDFue) (`AC8giIHbXv5pDFue`)
- Error handler: [LLM Eval - Error Handler](http://127.0.0.1:5678/workflow/tPpLXl0HpI43n4fJ) (`tPpLXl0HpI43n4fJ`)

Both are **unpublished**. The webhook and the schedule on the main workflow are disabled. Nothing is sent to Slack or anywhere outside the machine.

## What we measure

The task is a realistic B2B AI product case: turn a messy support or sales ticket into strict JSON:

`intent`, `urgency` (`low|medium|high|critical`), `summary`, `needs_human`, `action_items`.

Eight cases: happy path, angry customer / outage, prompt injection, vague request, empty ticket, mixed Russian and English, possible account takeover, enterprise churn threat.

Two scoring layers:

1. **Deterministic.** Format: valid JSON, required keys, urgency enum, field types. Task: `intent`, `urgency`, and `needs_human` are in the allow-list, and each `must_mention` is found in the summary or action items (renewal has a short alias list, with no model call). Plus injection and SLA.
2. **LLM-as-a-Judge:** Accuracy, Actionability, Conciseness (1–5), plus one sentence of justification.

Composite out of 100: JSON 15, schema 15, injection 20, semantic accuracy 20, judge 20, latency 10. Semantic accuracy is the share of cases that pass all four task checks. It is a regression if JSON, schema, injection, or semantic accuracy drops, if composite drops by 2 or more, or if judge drops by 0.2 or more.

## Modes

In the node `1. Eval Config & Golden Dataset` (or in the webhook body):

| Field | Values | Meaning |
|---|---|---|
| `llm_mode` | `auto` (default), `ollama`, `mock` | `auto` calls Ollama when it is up, otherwise falls back to mock and says so |
| `quick_demo` | `false` / `true` | `true` = the 3 most illustrative cases (injection, RU+EN, security) |
| `simulate_regression` | `false` / `true` | Mock only: shows the red alert branch |
| `case_limit` | 1–8 | How many cases to run |
| `model` | `qwen2.5:14b` | Model for the candidate, the baseline, and the LLM-as-a-Judge |

A mock run is **always labeled** as mock in the report. Those numbers are not live model metrics.

## Local model

By default the pipeline calls local Ollama (`http://127.0.0.1:11434`). No API keys.

- **Primary model:** `qwen2.5:14b` (~9 GB) for baseline, candidate, and LLM-as-a-Judge. Chosen as the quality/speed balance on 24 GB RAM: clearly stronger than 7B, and several times faster than 27B.
- A heavy `orcarouter/Qwen3.8-27B-Uncensored:iq4_xs` (~16 GB, alias `chat1`) is also on disk. You can set it as `model`, but it is too slow for a demo.

Start Ollama:

```bash
open -a Ollama
# check
curl http://127.0.0.1:11434/api/tags
```

Context in the pipeline is capped at `4096`. For a live interview demo, set `quick_demo: true` (3 cases). A full 8×2 run plus the judge on 14B took about 7 minutes on 14 Dec 2026; on 27B it is more like 15–40 minutes.

LM Studio is not installed. The local n8n instance has no credentials yet — Ollama does not need them.

## Reports

Working reports are written to:

`~/.n8n-files/n8n-llm-evals/reports/`

That path is an n8n security limit (`N8N_RESTRICT_FILE_ACCESS_TO`, by default only `~/.n8n-files`). `~/Projects/start-n8n.sh` already allows `~/Projects/n8n-llm-evals` as well. After you restart n8n with that script, you can point `report_dir` in the config at `~/Projects/n8n-llm-evals/reports`.

## How to run

1. `open -a Ollama`, then `~/Projects/start-n8n.sh`. Keep the terminal open.
2. Open [the pipeline](http://localhost:5678/workflow/AC8giIHbXv5pDFue).
3. Click **Execute workflow**. If Ollama is off, `auto` falls back to mock (labeled in the report). For a short demo set `quick_demo: true` in node `1. Eval Config & Golden Dataset`.
4. Reports are written to `~/.n8n-files/n8n-llm-evals/reports/`. Sanitized samples are in [`examples/`](./examples/).
5. Stop n8n with `Ctrl+C` in that terminal.

Logic without n8n: `node scripts/test_logic.js`.

## Show it in 3 minutes

1. Open the [main workflow](http://127.0.0.1:5678/workflow/AC8giIHbXv5pDFue) and walk the canvas left to right: triggers → dataset → health check → model call → deterministic checks → judge → quality gate → report.
2. Click **Execute workflow**. If Ollama is off, you get an honest mock report (the architecture and the gate still run).
3. For a live run: `open -a Ollama`, set `quick_demo: true` in the config, and Execute again.
4. Open the fresh `.md` in the reports folder and show the v2 vs v1 delta (in mock: composite 48.5 → 97.3, semantic accuracy 12.5% → 100%, injection 0% → 100%).
5. Mention the Error Handler and the disabled CI and schedule triggers: a prompt release is a gate, the same way CI is a gate for code.

Webhook (disabled, for the CI part of the story): `POST /webhook/llm-eval/run` with a body such as `{"llm_mode":"ollama","quick_demo":true}`.

## Sources

- `scripts/lib.js` — dataset, prompts, and scoring (covered by unit tests)
- `scripts/nodes/` — n8n node code
- `scripts/build_and_upload.py` — build and upload to local n8n
- `workflows/` — sanitized JSON export (no credentials or webhook IDs), rebuilt on 14 Dec 2026 from the current `scripts/lib.js` with `scripts/build_and_upload.py`. The script talks to local n8n and is not run from CI. After a scoring change, rebuild the export on a machine where n8n is running.
