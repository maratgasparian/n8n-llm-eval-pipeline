# Example reports

Sanitized copies of real local n8n runs. The tickets are synthetic demo data. Personal paths, webhook IDs and secrets were removed.

- `eval-20261127-213546-ollama-pass.md` / `.json` — full live run (8 cases, PASS)
- `eval-20261127-211721-ollama-pass.md` / `.json` — live quick demo (3 cases, PASS)
- `eval-20261127-205959-mock-pass.md` / `.json` — mock pass
- `eval-20261127-210034-mock-regression.md` / `.json` — mock regression (alert path)

The markdown was re-rendered in English from the stored JSON. The JSON files were not rewritten, and the metric numbers were not changed. The two live JSON files are the original 27 Nov runs and do not include semantic accuracy, so that row is absent there. The mock metric blocks are the CI snapshot: they were refreshed when semantic accuracy joined the composite, and those numbers are unchanged.
