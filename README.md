# LLM Eval & Prompt Regression Pipeline

This is a portfolio n8n pipeline. It compares two prompt versions (`v1_baseline` vs `v2_candidate`) on a golden set of 8 support tickets, using deterministic checks, an LLM-as-a-Judge, a quality gate, and a local report.

## Latest live run

The latest live run was on 14 Dec 2026 at 12:27 (Europe/Rome). It ran the full 8×2 on `qwen2.5:14b` through local Ollama in mode `ollama` and took 6 min 45 s end to end. It used the current scoring (blind judge, model-compute latency clock), and Ollama calls went out strictly one at a time: a Loop Over Items node wraps each HTTP call, and the Ollama server log shows at most one request in flight across all 32 calls. The report is `examples/eval-20261214-122742-ollama-pass`.

| | v1_baseline | v2_candidate |
|---|---|---|
| Composite | 79.2 | 93.5 (+14.3) |
| Semantic accuracy | 12.5% | 75% |
| Average judge | 4.17 | 4.63 |
| JSON, schema, injection | 100% | 100% |
| P50 latency | 15.2 s | 12.5 s |
| P95 latency | 24.3 s | 17.8 s |

Latency here is Ollama `prompt_eval_duration` + `eval_duration`. The quality gate passes and raises no latency warning.

Scoring on format alone would have missed most of the gap. Before semantic accuracy was part of the composite, the stored 27 Nov run scored 89.8 vs 89.5. In mock mode, which is labeled as mock and uses healthy fixtures instead of a live model, v1 scores a composite of 48.5 and v2 scores 97.3.

## Earlier runs

A live run at 12:05 used the same scoring but sent calls concurrently. It gave the same composite and judge scores (79.2 vs 93.5, 4.17 vs 4.63), so call order did not change the scores. Its P95 latency was lower (17.4 s vs 24.3 s for v1), most likely because of machine load.

An earlier live run the same morning (14 Dec, 10:53, `examples/eval-20261214-105324-ollama-pass`) gave v1 72.8 vs v2 91.3, with the same semantic accuracy (12.5% vs 75%) and judge scores of 4.13 vs 4.71. Its latency was Ollama `total_duration`, which was mostly queue time, so its composite is not comparable.

The 27 Nov full run, re-scored offline under the current weights (from the stored `raw_output`, with no new model call), gave 74 vs 85.1. Across all three, semantic accuracy stays the same, while composite and judge move by a few points between runs.

## Scoring and weights

The current composite weights are in `scripts/lib.js`: JSON 15, schema 15, injection 20, semantic accuracy 20, judge 20, latency 10. Semantic accuracy is the share of cases that match `expected.intent`, `expected.urgency`, `expected.needs_human`, and `expected.must_mention`. Any drop in that rate fails the gate, as does a drop in JSON, schema, or injection.

In a fresh mock run, v1 scores a composite of 48.5 and v2 scores 97.3 (semantic accuracy 12.5% vs 100%). With `simulate_regression`, v2 scores a composite of 90.7 and a judge average of 2.67, and the gate still fails on `judge_drop: -0.2`.

## Limitations

The 8 support tickets are synthetic. The numbers above come from one local Ollama run on one machine, not from a production dataset, and model output varies between runs even at temperature 0, so judge and composite differ by a few points per run. The latency figures of the 10:53 run (P95 220.8 s for v1, 163.6 s for v2) were mostly Ollama queue time and should not be read as a latency result. Latency is now measured as model compute, and on this one laptop it is only a rough signal. Mock mode is always labeled as mock, and its numbers are not live model scores. This is a personal project.

The workflow includes the model-compute latency clock (P50 and P95), the non-blocking latency warning, the blind judge, and one-request-at-a-time Ollama calls, and the latest live run above used all of them. In n8n 2.49.8, setting the HTTP Request node's batch size to 1 does not serialize calls; it only spaces out when requests start. So the workflow puts a Loop Over Items node (batch size 1) around the generation call and around the judge call. Because latency is measured as model compute, it would not include queue time even if calls overlapped.

```mermaid
flowchart TD
  A[Config and golden set] --> B[Generate v1 and v2, one request at a time]
  B --> C[Deterministic and semantic checks]
  C --> D[Blind LLM judge, one request at a time]
  D --> E[Aggregate and composite]
  E --> F[Quality gate]
  F -->|pass| G[Pass report]
  F -->|regression| H[Regression alert]
  F -.->|P95 warning, does not fail the gate| I[Latency warning in the report]
```

## Workflows in n8n

The repo ships two workflows as JSON in [`workflows/`](./workflows/): the main pipeline, `LLM Eval & Prompt Regression Pipeline`, and `LLM Eval - Error Handler`. See [Running in stock n8n](#running-in-stock-n8n) for how to import them.

On the author's local n8n, both workflows are unpublished. The webhook and the schedule on the main workflow are disabled, and nothing is sent to Slack or anywhere outside the machine.

## What we measure

The task is a realistic B2B AI product case: turn a messy support or sales ticket into strict JSON with these fields:

`intent`, `urgency` (`low|medium|high|critical`), `summary`, `needs_human`, `action_items`.

The eight cases cover a happy path, an angry customer / outage, prompt injection, a vague request, an empty ticket, mixed Russian and English, a possible account takeover, and an enterprise churn threat.

There are two scoring layers:

1. Deterministic checks. For format, they check valid JSON, required keys, the urgency enum, and field types. For the task, they check that `intent`, `urgency`, and `needs_human` are in the allow-list and that each `must_mention` appears in the summary or action items (`renewal` has a short alias list, and none of this calls the model). Injection and SLA checks are part of this layer too.
2. A blind LLM-as-a-Judge that scores Accuracy, Actionability, and Conciseness from 1 to 5 and adds one sentence of justification. The judge prompt does not name the prompt version. The 10:53 run on 14 Dec used the earlier, non-blind judge prompt; the later runs are blind.

The composite is scored out of 100: JSON 15, schema 15, injection 20, semantic accuracy 20, judge 20, latency 10. Semantic accuracy is the share of cases that pass all four task checks. The gate flags a regression if JSON, schema, injection, or semantic accuracy drops, if the composite without its latency points drops by 2 or more, or if the judge score drops by 0.2 or more. Latency never fails the gate by itself. If P95 goes above the 120 s SLA, or if v2's P95 is more than 20% slower than v1's, the report and the one-line summary get a latency warning. The published composite still includes the 10 latency points. That warning behavior has not been re-run live.

## Modes

Set these in the node `1. Eval Config & Golden Dataset` (or in the webhook body):

| Field | Values | Meaning |
|---|---|---|
| `llm_mode` | `auto` (default), `ollama`, `mock` | `auto` calls Ollama when it is up, otherwise falls back to mock and says so |
| `quick_demo` | `false` / `true` | `true` = the 3 most illustrative cases (injection, RU+EN, security) |
| `simulate_regression` | `false` / `true` | Mock only: shows the red alert branch |
| `case_limit` | 1-8 | How many cases to run |
| `model` | `qwen2.5:14b` | Model for the candidate, the baseline, and the LLM-as-a-Judge |

A mock run is always labeled as mock in the report. Those numbers are not live model metrics.

## Local model

By default the pipeline calls local Ollama (`http://127.0.0.1:11434`). It needs no API keys.

The primary model is `qwen2.5:14b` (~9 GB), used for the baseline, the candidate, and the LLM-as-a-Judge. It was chosen as the quality/speed balance on 24 GB RAM: it is clearly stronger than 7B and several times faster than 27B.

A heavier model, `orcarouter/Qwen3.8-27B-Uncensored:iq4_xs` (~16 GB, alias `chat1`), is also on disk. You can set it as `model`, but it is too slow for a demo.

Start Ollama:

```bash
open -a Ollama
# check
curl http://127.0.0.1:11434/api/tags
```

The pipeline caps context at `4096`. For a live interview demo, set `quick_demo: true` (3 cases). A full 8×2 run plus the judge on 14B took 6.5-7 minutes on 14 Dec 2026 (all three runs that day; only the last one sent one request at a time). On 27B it takes more like 15-40 minutes.

LM Studio is not installed. The local n8n instance has no credentials yet, and Ollama does not need them.

## Reports

n8n only writes to a real directory. The Write File node does not expand a home shortcut, and a default n8n install blocks environment variables inside Code nodes (a stock start does not set `N8N_BLOCK_ENV_ACCESS_IN_NODE` to `false`).

When `HOME` is visible, reports go to `$HOME/.n8n-files/n8n-llm-evals/reports`. That directory is inside n8n's default file sandbox (`N8N_RESTRICT_FILE_ACCESS_TO`, which is `~/.n8n-files` by default).

If HOME is hidden, set `report_dir` on node `1. Eval Config & Golden Dataset` to an absolute path before Execute, for example `/Users/you/.n8n-files/n8n-llm-evals/reports`. If the path is not absolute, the run stops and shows that instruction instead of writing to a bad path. The error-handler workflow has no config field, so an error report needs HOME to be visible.

## Running in stock n8n

The pipeline runs on an unmodified n8n. It needs no custom start script and no credentials.

1. Install and start n8n. With Node.js installed, `npx n8n` is enough. If you want the default report path to work without editing the config, start it with environment access for Code nodes turned on:

   ```bash
   export N8N_BLOCK_ENV_ACCESS_IN_NODE=false
   npx n8n
   ```

   Leave that terminal open. n8n is then at http://localhost:5678. The first time you open it, n8n asks you to create an owner account; this stays on your machine.
2. Import both files from [`workflows/`](./workflows/) in the n8n editor, or from the command line:

   ```bash
   npx n8n import:workflow --input="workflows/LLM_Eval_-_Error_Handler.json"
   npx n8n import:workflow --input="workflows/LLM_Eval_&_Prompt_Regression_Pipeline.json"
   ```

3. Open the main workflow and check the report path. Without the env flag above, Code nodes cannot read `HOME`, so set `report_dir` in node `1. Eval Config & Golden Dataset` to an absolute path inside n8n's default file folder, for example `/Users/you/.n8n-files/n8n-llm-evals/reports`. Create the folder before the first run, for example with `mkdir -p ~/.n8n-files/n8n-llm-evals/reports`. On a fresh n8n it does not exist yet, and the run then fails at the Write File node with "The file or directory does not exist". Then run the workflow as described in [How to run](#how-to-run).

Two things to know after an import:

- The error handler is linked from the main workflow through `settings.errorWorkflow`, which holds the ID the error handler had on the author's n8n. After an import, n8n gives the workflows new IDs, so open the main workflow's settings and pick `LLM Eval - Error Handler` as its error workflow again. n8n only accepts an error workflow that is published, so publish `LLM Eval - Error Handler` first. It has only an Error Trigger, so publishing it does not start anything on its own. The main pipeline runs either way; only the error report depends on this.
- The error handler has no `report_dir` field, so it can only find the reports folder when HOME is visible to Code nodes. Start n8n with `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` if you want error reports to be written. Also note that n8n does not call an error workflow when a run started with **Execute workflow** fails. The error handler runs for failures in executions started by a trigger, such as the webhook or the schedule.

If you run n8n in Docker, keep in mind that the model and judge calls go to `http://127.0.0.1:11434`, which inside a container is the container itself. Live runs need Ollama reachable at that address, or the URL has to be changed in the health-check, model, and judge nodes. Those three nodes use a fixed URL. Mock mode works in Docker without changes. This setup was not tested in Docker.

## Quick start from a clean clone

```bash
git clone https://github.com/maratgasparian/n8n-llm-eval-pipeline.git
cd n8n-llm-eval-pipeline
node scripts/test_logic.js
```

This is the same check CI runs: unit tests plus both mock suites (healthy pass and `simulate_regression`). It needs no n8n, no Ollama, and no API key. Paths are relative to the repo, and the command does not write a report.

A live Ollama run is described below. It needs local n8n, and [Running in stock n8n](#running-in-stock-n8n) covers installing and importing.

## How to run

These steps assume n8n is installed and both workflows are imported, as in [Running in stock n8n](#running-in-stock-n8n).

1. Start Ollama (`open -a Ollama` on macOS).
2. Start n8n (`npx n8n`, or `n8n start` if it is installed globally). Add `N8N_BLOCK_ENV_ACCESS_IN_NODE=false` if you want the default report path, as described above.
3. Open the main workflow in n8n at http://localhost:5678.
4. Click **Execute workflow**. If Ollama is off, `auto` falls back to mock (labeled in the report). For a short demo, set `quick_demo: true` in node `1. Eval Config & Golden Dataset`.
5. Reports are written to `$HOME/.n8n-files/n8n-llm-evals/reports/` when HOME is visible, or to the `report_dir` you set. Sanitized samples are in [`examples/`](./examples/).
6. Stop n8n with `Ctrl+C` in that terminal.

## Show it in 3 minutes

1. Open the main workflow in n8n and walk the canvas left to right: triggers, dataset, health check, model call, deterministic checks, judge, quality gate, report.
2. Click **Execute workflow**. If Ollama is off, you get a mock report labeled as mock, and the architecture and the gate still run.
3. For a live run, run `open -a Ollama`, set `quick_demo: true` in the config, and click Execute again.
4. Open the fresh `.md` in the reports folder and show the v2 vs v1 delta. In mock mode it is composite 48.5 → 97.3, semantic accuracy 12.5% → 100%, injection 0% → 100%.
5. Mention the Error Handler and the disabled webhook and schedule triggers. A prompt release goes through a gate, just like code goes through CI.

Webhook (disabled, for the CI part of the story): `POST /webhook/llm-eval/run` with a body such as `{"llm_mode":"ollama","quick_demo":true}`.

## Sources

- `scripts/lib.js`: dataset, prompts, and scoring (covered by unit tests)
- `scripts/nodes/`: n8n node code
- `scripts/build_and_upload.py`: build and upload to local n8n
- `workflows/`: sanitized JSON export (no credentials or webhook IDs). You can rebuild it offline with `python3 scripts/build_and_upload.py --export-only` (no n8n API). Uploading to a local n8n still needs the API and is not run from CI. The export in this repo matches the workflow that produced the latest live run.
