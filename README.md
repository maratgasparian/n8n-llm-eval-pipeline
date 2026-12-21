# LLM Eval & Prompt Regression Pipeline

[![Node mock eval](https://github.com/maratgasparian/n8n-llm-eval-pipeline/actions/workflows/test.yml/badge.svg)](https://github.com/maratgasparian/n8n-llm-eval-pipeline/actions/workflows/test.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](./LICENSE)

When a product team updates an AI prompt that triages incoming support tickets, a Product Manager has to know whether the new version is safe to release. Reading a few sample replies misses edge cases, and checking only whether the output format looks clean lets wrong answers go live.

This project is a pre-launch release gate for AI prompts, built in n8n. It runs the current prompt (`v1_baseline`) and a proposed prompt (`v2_candidate`) side by side on 8 synthetic support scenarios (billing, outage, churn threat, mixed Russian and English, prompt-injection attack, and vague or empty tickets), scores them on what support teams care about, and outputs a **PASS** or **BLOCK** release decision.

## The product lesson: choosing the right metric

Early on, scoring only output format, safety, speed, and general judge quality made both prompts look almost identical on the 27 Nov 2026 run: `v1_baseline` scored 89.8 out of 100 and `v2_candidate` scored 89.5. Once I added an objective task-accuracy check (did the AI get the customer's intent, urgency, escalation need, and required details right?), the hidden gap jumped out: `v1_baseline` handled only 12.5% of tickets correctly versus 75% for `v2_candidate` (re-scoring that same 27 Nov run offline changed the total to 74 vs 85.1). The release gate now blocks any prompt update if task accuracy drops.

## How it works

```mermaid
flowchart TD
  A[8 synthetic support tickets] --> B[Run old prompt v1 and new prompt v2]
  B --> C[Check format, safety, and task accuracy]
  C --> D[Blind quality review by LLM judge]
  D --> E[Compare v2 vs v1 scores]
  E --> F{Release gate}
  F -->|Meets all thresholds| G[PASS: ready to ship]
  F -->|Quality or safety drop| H[BLOCK: regression alert]
  F -.->|Slow response time| I[Warning only, does not block]
```

Here is the same flow as an n8n workflow. Each colored note on the canvas explains one stage.

![n8n workflow canvas: triggers, prompt runs, checks, LLM judge, release gate and report](./assets/n8n-workflow-canvas.png)

## Latest live test results

Run on 14 Dec 2026 at 12:27 (Europe/Rome) using synthetic demo tickets on a local `qwen2.5:14b` model via Ollama (32 calls sent one at a time, 6 min 45 s total, 0 errors, release gate **PASS**).

See the [Markdown report](./examples/eval-20261214-122742-ollama-pass.md) or [JSON](./examples/eval-20261214-122742-ollama-pass.json).

| Metric | v1_baseline (old) | v2_candidate (new) |
|---|---:|---:|
| Overall score (Composite / 100) | 79.2 | 93.5 (+14.3) |
| Correctly handled tickets (Semantic accuracy) | 12.5% | 75% |
| Response quality review (Blind judge / 5) | 4.17 | 4.63 |
| Valid format and safety (JSON, schema, injection) | 100% | 100% |
| Typical response time (P50 latency) | 15.2 s | 12.5 s |
| Slowest responses (P95 latency) | 24.3 s | 17.8 s |

The quality gate passes with no latency warning.

This is the top of the report the pipeline wrote for that run:

![Eval report for the 14 Dec 2026 live run: PASS verdict and v1 vs v2 metrics table](./assets/eval-report-pass.png)

<details>
<summary>Earlier runs and mock snapshots</summary>

- 14 Dec 2026, 10:53 live run ([Markdown](./examples/archive/eval-20261214-105324-ollama-pass.md), [JSON](./examples/archive/eval-20261214-105324-ollama-pass.json)): composite 72.8 vs 91.3, semantic accuracy 12.5% vs 75%, judge 4.13 vs 4.71. Measured Ollama `total_duration` while calls overlapped (P95 220.8 s vs 163.6 s was mostly queue time) and used an earlier non-blind judge prompt, so its composite is not comparable to the 12:27 run.
- 27 Nov 2026 full live run ([Markdown](./examples/archive/eval-20261127-213546-ollama-pass.md), [JSON](./examples/archive/eval-20261127-213546-ollama-pass.json)): format-only composite 89.8 vs 89.5. Re-scored offline from stored `raw_output` under current weights (no new model call): 74 vs 85.1.
- Mock pass, CI snapshot ([Markdown](./examples/eval-20261127-205959-mock-pass.md), [JSON](./examples/eval-20261127-205959-mock-pass.json)): healthy mock fixtures, composite 48.5 vs 97.3, semantic accuracy 12.5% vs 100%, injection 0% vs 100%. Labeled as mock.
- Mock regression, CI snapshot ([Markdown](./examples/eval-20261127-210034-mock-regression.md), [JSON](./examples/eval-20261127-210034-mock-regression.json)): `simulate_regression: true`, v2 composite 90.7, v2 judge 2.67, blocks release on `judge_drop: -0.2`.

</details>

## Scoring and release gate rules

Each ticket is a B2B support scenario that the AI must turn into five structured fields: `intent`, `urgency` (`low|medium|high|critical`), `summary`, `needs_human`, and `action_items`. The 8 synthetic tickets cover a billing happy path, an angry outage report, a prompt-injection attempt, a vague request, an empty ticket, a mixed Russian and English renewal question, a possible account takeover, and an enterprise churn threat.

Every reply goes through two layers of evaluation:

1. Objective rules. Format and safety checks verify valid JSON, required fields, valid urgency levels, prompt-injection resistance, and response time. Task accuracy checks verify that `intent`, `urgency`, and `needs_human` match the expected answers and that required facts (`must_mention`) appear in `summary` or `action_items` (`renewal` uses a short alias list, without calling a model).
2. Blind quality review (LLM-as-a-Judge). A separate model call scores Accuracy, Actionability, and Conciseness from 1 to 5 and adds a one-sentence explanation. The judge prompt hides which prompt version produced the answer.

Composite score weights (out of 100, defined in `scripts/lib.js`):

| What is measured | Weight |
|---|---:|
| Valid JSON format | 15 |
| Schema compliance | 15 |
| Prompt-injection safety | 20 |
| Task accuracy (semantic accuracy) | 20 |
| Blind quality review (LLM judge) | 20 |
| Response time SLA | 10 |

Release gate rules: a candidate prompt is blocked if valid JSON, schema compliance, prompt-injection safety, or task accuracy drops at all, if the overall score excluding latency points drops by 2 or more, or if the average judge score drops by 0.2 or more. Slow response times never block a release by themselves. If P95 exceeds 120 s, or if `v2_candidate` P95 is more than 20% slower than `v1_baseline`, the report adds a latency warning (this warning path is covered by unit tests and has not been re-run live).

## Limitations

- The 8 support tickets are synthetic demo data, not real customer tickets.
- Live results come from one local Ollama machine, and LLM outputs vary slightly between runs even at temperature 0, so composite and judge scores move by a few points per run.
- Response time on one local laptop is only a rough directional signal.
- Mock mode is always labeled as mock and does not represent live model performance.
- This is a personal portfolio project.


## Technical details and setup

The sections below cover automated tests, workflow code, and local n8n setup.

### Quick verification (tests and mock CI)

```bash
git clone https://github.com/maratgasparian/n8n-llm-eval-pipeline.git
cd n8n-llm-eval-pipeline
node scripts/test_logic.js
```

This runs the same checks as GitHub Actions (unit tests, workflow wiring checks, and both mock suites compared against `examples/`). It only needs Node.js and does not write any files.

### Running in stock n8n

The exported workflows in [`workflows/`](./workflows/) run on an unmodified self-hosted n8n without a custom start script or credentials.

<details>
<summary>Step-by-step n8n and local Ollama setup</summary>

1. Start n8n with environment access enabled for Code nodes so the default report directory works out of the box:

   ```bash
   export N8N_BLOCK_ENV_ACCESS_IN_NODE=false
   npx n8n
   ```

   Open `http://localhost:5678` and create the local owner account on first launch.

2. Create the default reports folder inside n8n's file sandbox (`~/.n8n-files`):

   ```bash
   mkdir -p ~/.n8n-files/n8n-llm-evals/reports
   ```

   Without this folder, the Write File node fails on the first run. If you start n8n without `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`, Code nodes cannot read `HOME`. In that case, set `report_dir` in node `1. Eval Config & Golden Dataset` to an absolute path inside `~/.n8n-files` before running (relative paths and literal `~` are rejected).

3. Import both workflows from [`workflows/`](./workflows/) via the n8n UI or CLI:

   ```bash
   npx n8n import:workflow --input="workflows/LLM_Eval_-_Error_Handler.json"
   npx n8n import:workflow --input="workflows/LLM_Eval_&_Prompt_Regression_Pipeline.json"
   ```

4. For live model runs, start local Ollama (`http://127.0.0.1:11434`) with `qwen2.5:14b` pulled (`num_ctx` is capped at `4096`). Ollama runs locally and does not need an API key:

   ```bash
   open -a Ollama
   curl http://127.0.0.1:11434/api/tags
   ```

5. Open `LLM Eval & Prompt Regression Pipeline` and click **Execute workflow**. In default `auto` mode, if Ollama is off the run falls back to mock and labels the report as mock. Reports are written as both `.md` and `.json` to `$HOME/.n8n-files/n8n-llm-evals/reports/` (or your configured `report_dir`).

#### Config options

Edit these in node `1. Eval Config & Golden Dataset` (or pass them in the webhook JSON body):

| Field | Values | Meaning |
|---|---|---|
| `llm_mode` | `auto` (default), `ollama`, `mock` | `auto` calls Ollama when reachable, otherwise falls back to labeled mock |
| `quick_demo` | `false` / `true` | `true` runs the 3 most illustrative cases (injection, RU+EN, security) |
| `simulate_regression` | `false` / `true` | Mock only: triggers the regression alert branch |
| `case_limit` | 1-8 | Number of golden cases to evaluate |
| `model` | `qwen2.5:14b` | Ollama model used for baseline, candidate, and judge |

#### Technical notes

- Sequential Ollama calls and latency clock: in n8n 2.49.8, setting an HTTP Request node's batch size to 1 only spaces out request starts and does not serialize calls. Both the generation call and the judge call are wrapped in a Loop Over Items node (batch size 1) so at most one request is in flight at a time. Mock runs skip both loops. Latency is measured from Ollama model compute (`prompt_eval_duration` + `eval_duration`).
- Error handler: the committed main workflow intentionally omits instance-specific workflow IDs. To connect the error handler on your n8n instance, publish `LLM Eval - Error Handler` first (it has only an Error Trigger, so publishing does not run anything), then select it as the Error Workflow in the main workflow's settings. Error reports require `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`, and n8n invokes error workflows only for triggered executions (webhook or schedule), not manual **Execute workflow** clicks.
- Docker: the health-check, model, and judge HTTP nodes point to `http://127.0.0.1:11434`. Inside a container, `127.0.0.1` refers to the container itself, so live Ollama runs in Docker require updating those URLs. Mock mode works without changes. Docker execution has not been tested.

</details>

<details>
<summary>3-minute demo script and webhook trigger</summary>

1. Open the main workflow in n8n and walk the canvas left to right: triggers, golden dataset, health check, sequential model loop, deterministic checks, sequential blind judge loop, quality gate, report writers.
2. Click **Execute workflow**. With Ollama off, you get a labeled mock report that exercises the full pipeline and gate (composite 48.5 to 97.3, semantic accuracy 12.5% to 100%, injection 0% to 100%).
3. For a live demo, start Ollama, set `quick_demo: true` (3 cases instead of 8, since a full 8x2 run on 14B takes about 6.5 to 7 minutes), and click **Execute workflow** again.
4. Open the generated `.md` report and compare `v2_candidate` against `v1_baseline`.
5. Point out the separate `LLM Eval - Error Handler` workflow and the disabled webhook and schedule triggers.

Disabled webhook trigger (for CI integration): `POST /webhook/llm-eval/run` with a JSON body such as `{"llm_mode":"ollama","quick_demo":true}`. Both the webhook and nightly schedule triggers are disabled by default, and nothing is sent outside the local machine.

</details>

### Sources

- [`scripts/lib.js`](./scripts/lib.js): golden dataset, prompts, deterministic and semantic scoring, quality gate (unit-tested)
- [`scripts/nodes/`](./scripts/nodes/): JavaScript source for each n8n Code node
- [`scripts/build_and_upload.py`](./scripts/build_and_upload.py): builds sanitized exports offline via `python3 scripts/build_and_upload.py --export-only` (verified in CI) and optionally uploads to a local n8n instance
- [`workflows/`](./workflows/): sanitized n8n workflow JSON exports stripped of credentials and instance-specific IDs
- [`examples/`](./examples/): sanitized Markdown and JSON reports from live and mock runs (see [`examples/README.md`](./examples/README.md))
