# Example reports

Sanitized copies of real local n8n runs. The tickets are synthetic demo data. Personal paths, webhook IDs and secrets were removed.

- `eval-20261214-120508-ollama-pass.md` / `.json` — **latest full live run** (14 Dec 2026, 12:05, 8 cases × 2 versions, `qwen2.5:14b`, PASS). Current scoring: semantic accuracy, honest latency clock (P50/P95), blind judge. Composite 79.2 vs 93.5, semantic accuracy 12.5% vs 75%, judge 4.17 vs 4.63.
- `eval-20261214-105324-ollama-pass.md` / `.json` — earlier full live run the same morning (10:53). Composite 72.8 vs 91.3. Its latency is Ollama `total_duration` (mostly queue time), and it has no P50 row.
- `eval-20261127-213546-ollama-pass.md` / `.json` — earlier full live run (27 Nov 2026, PASS), before semantic accuracy was added
- `eval-20261127-211721-ollama-pass.md` / `.json` — earlier live quick demo (27 Nov 2026, 3 cases, PASS)
- `eval-20261127-205959-mock-pass.md` / `.json` — mock pass
- `eval-20261127-210034-mock-regression.md` / `.json` — mock regression (alert path)

The 14 Dec files are n8n output with two edits: the home folder in `config.report_dir` is shown as `~`, and in the 12:05 markdown one header sentence was corrected. The workflow generated it as "Calls run one at a time, so this is not queue time", but n8n 2.49.8 sends the requests together and Ollama queues them (see the README). The latency numbers are unaffected because the clock excludes queue time. The corrected wording is now in `scripts/lib.js`. The 10:53 run has no P50 row. The 27 Nov markdown was re-rendered in English from the stored JSON. The 27 Nov live JSON files were not rewritten, and their metric numbers were not changed. The two 27 Nov live JSON files do not include semantic accuracy, so that row is absent there. The mock metric blocks are the CI snapshot. Composites are unchanged. `p50_latency_ms` was added from the same fixture timings (nearest-rank: v1 1200 ms, v2 1000 ms). The mock markdown tables include that row; they are not a new run.
