# Example reports

Sanitized outputs from local n8n runs. All tickets are synthetic demo data, and personal paths, webhook IDs, and secrets have been removed.

## Canonical runs

- Latest live run (14 Dec 2026, 12:27 Europe/Rome, PASS) ([Markdown](./eval-20261214-122742-ollama-pass.md), [JSON](./eval-20261214-122742-ollama-pass.json)).
  8 cases x 2 versions on `qwen2.5:14b` through local Ollama, sent one request at a time. Uses current scoring (semantic accuracy, model-compute P50/P95 latency, blind judge). Composite 79.2 vs 93.5, semantic accuracy 12.5% vs 75%, judge 4.17 vs 4.63.
- Mock pass, CI snapshot ([Markdown](./eval-20261127-205959-mock-pass.md), [JSON](./eval-20261127-205959-mock-pass.json)).
  Healthy mock fixtures, PASS. Composite 48.5 vs 97.3, semantic accuracy 12.5% vs 100%.
- Mock regression, CI snapshot, alert branch ([Markdown](./eval-20261127-210034-mock-regression.md), [JSON](./eval-20261127-210034-mock-regression.json)).
  `simulate_regression: true`, FAIL on `judge_drop: -0.2`. Composite 48.5 vs 90.7, v2 judge 2.67.

## Archive

Earlier runs live in [`archive/`](./archive/) for traceability:

- 14 Dec 2026, 10:53 live run, PASS ([Markdown](./archive/eval-20261214-105324-ollama-pass.md), [JSON](./archive/eval-20261214-105324-ollama-pass.json)). Composite 72.8 vs 91.3, semantic accuracy 12.5% vs 75%, judge 4.13 vs 4.71. Measured Ollama `total_duration` (mostly queue time) and has no P50 row.
- 27 Nov 2026 full live run, PASS ([Markdown](./archive/eval-20261127-213546-ollama-pass.md), [JSON](./archive/eval-20261127-213546-ollama-pass.json)). Pre-semantic-accuracy run (format-only composite 89.8 vs 89.5, offline re-scored with semantic accuracy 74 vs 85.1).
- 27 Nov 2026 quick demo, 3 cases, PASS ([Markdown](./archive/eval-20261127-211721-ollama-pass.md), [JSON](./archive/eval-20261127-211721-ollama-pass.json)).

## Notes on stored files

The 14 Dec files are direct n8n outputs with only the home directory in `config.report_dir` shortened to `~`. The 27 Nov Markdown files were re-rendered in English from their stored JSON without changing any metric numbers, and their JSON files do not contain a semantic accuracy field. The mock JSON files match the CI fixture snapshot in `scripts/test_logic.js`, with `p50_latency_ms` derived from the same fixture timings (nearest-rank: v1 1200 ms, v2 1000 ms).
