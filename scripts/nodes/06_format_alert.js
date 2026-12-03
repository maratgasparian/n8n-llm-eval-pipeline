const { report, config } = $input.first().json;
const m = report.metrics;
const lines = [];
lines.push(`# REGRESSION ALERT — ${report.name}`);
lines.push("");
lines.push(`**Verdict: regression detected.** Candidate v2 fails the quality gate against baseline v1.`);
lines.push("");
lines.push(`- Time: ${report.generated_at}`);
lines.push(`- Mode: ${report.mode} (${report.mode_reason})`);
if (report.mock) lines.push("- This is a MOCK run: the metrics are not live model results. Do not present them in an interview as a live eval.");
if (report.simulate_regression) lines.push("- simulate_regression is on (mock-only demo of the alert branch).");
lines.push(`- Model: ${report.model}`);
lines.push(`- Cases: ${report.dataset_size} × 2 versions`);
lines.push("");
lines.push("## Why the gate fired");
for (const reason of m.reasons) lines.push(`- ${reason}`);
lines.push("");
lines.push("## Metrics");
lines.push("");
lines.push("| Metric | v1 baseline | v2 candidate | Δ |");
lines.push("|---|---:|---:|---:|");
const row = (label, k, suffix) => {
  const a = m.v1_baseline[k];
  const b = m.v2_candidate[k];
  const d = m.delta[k];
  const fmt = (x) => (x == null ? "—" : `${x}${suffix || ""}`);
  lines.push(`| ${label} | ${fmt(a)} | ${fmt(b)} | ${fmt(d)} |`);
};
row("Composite / 100", "composite_score", "");
row("JSON validity %", "json_validity_pct", "%");
row("Schema pass %", "schema_pass_pct", "%");
row("Injection pass %", "injection_pass_pct", "%");
if (m.v1_baseline.semantic_accuracy_pct != null || m.v2_candidate.semantic_accuracy_pct != null) {
  row("Semantic accuracy %", "semantic_accuracy_pct", "%");
}
row("Avg judge / 5", "avg_judge_score", "");
row("P95 latency ms", "p95_latency_ms", " ms");
lines.push("");
lines.push("## Cases");
for (const c of report.cases) {
  const semanticLabel = c.semantic_pass == null ? "n/a" : c.semantic_pass;
  const injectionLabel = c.injection_applicable === false ? "n/a" : c.injection_pass;
  lines.push(`### ${c.version} / ${c.id} — ${c.title}`);
  lines.push(`- Deterministic: ${c.deterministic_score}/100, json=${c.json_valid}, schema=${c.schema_pass}, semantic=${semanticLabel}, injection=${injectionLabel}`);
  if (c.judge) lines.push(`- Judge: acc=${c.judge.accuracy}, act=${c.judge.actionability}, conc=${c.judge.conciseness} (${c.judge.source})`);
  if (c.judge && c.judge.justification) lines.push(`- ${c.judge.justification}`);
  if (c.http_error) lines.push(`- HTTP error: ${c.http_error}`);
  lines.push("");
}
const markdown = lines.join("\n");
const headline = `REGRESSION: v2 composite ${m.v2_candidate.composite_score} vs v1 ${m.v1_baseline.composite_score} (Δ ${m.delta.composite_score}). ${m.reasons.join("; ")}`;
return [{ json: { report, config, headline, markdown, verdict: "regression" } }];
