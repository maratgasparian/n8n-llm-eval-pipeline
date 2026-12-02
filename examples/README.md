# Example reports

Sanitized copies of real local n8n runs. The tickets are synthetic demo data. Personal paths, webhook IDs and secrets were removed.

- `eval-20261127-213546-ollama-pass.md` / `.json` — full live run (8 cases, PASS)
- `eval-20261127-211721-ollama-pass.md` / `.json` — live quick demo (3 cases, PASS)
- `eval-20261127-205959-mock-pass.md` / `.json` — mock pass
- `eval-20261127-210034-mock-regression.md` / `.json` — mock regression (alert path)

The two live files are the original 27 Nov runs and were not re-scored in place. The mock metric blocks are the CI snapshot: they were refreshed when semantic accuracy joined the composite. Case rows in those mock files are still the original fixture text.
