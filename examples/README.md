# Example reports

Sanitized copies of real local n8n runs. The tickets are synthetic demo data. Personal paths, webhook IDs and secrets were removed.

- `eval-20261214-105324-ollama-pass.md` / `.json` — **latest full live run** (14 Dec 2026, 8 cases × 2 versions, `qwen2.5:14b`, PASS). Rebuilt workflow with semantic accuracy: composite 72.8 vs 91.3, semantic accuracy 12.5% vs 75%.
- `eval-20261127-213546-ollama-pass.md` / `.json` — earlier full live run (27 Nov 2026, PASS), before semantic accuracy was added
- `eval-20261127-211721-ollama-pass.md` / `.json` — earlier live quick demo (27 Nov 2026, 3 cases, PASS)
- `eval-20261127-205959-mock-pass.md` / `.json` — mock pass
- `eval-20261127-210034-mock-regression.md` / `.json` — mock regression (alert path)

The 14 Dec files are the unedited n8n output; the only change is that the home folder in `config.report_dir` is shown as `~`. That run has no P50 row: P50 was added later and has not been measured on a new live run. The 27 Nov markdown was re-rendered in English from the stored JSON. The 27 Nov live JSON files were not rewritten, and their metric numbers were not changed. The two 27 Nov live JSON files do not include semantic accuracy, so that row is absent there. The mock metric blocks are the CI snapshot. Composites are unchanged. `p50_latency_ms` was added from the same fixture timings (nearest-rank: v1 1200 ms, v2 1000 ms). The mock markdown tables include that row; they are not a new run.
