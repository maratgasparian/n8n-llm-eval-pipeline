function from(name) {
  try { return $(name).first().json; } catch (e) { return null; }
}
const prepared = from("Prepare Report Files") || $input.first().json;
const written = $input.all().map((i) => i.json);
return [{
  json: {
    verdict: prepared.verdict,
    headline: prepared.headline,
    regression_detected: !!(prepared.report && prepared.report.regression_detected),
    mode: prepared.report && prepared.report.mode,
    mode_reason: prepared.report && prepared.report.mode_reason,
    mock: !!(prepared.report && prepared.report.mock),
    model: prepared.report && prepared.report.model,
    generated_at: prepared.report && prepared.report.generated_at,
    metrics: prepared.report && prepared.report.metrics,
    report_paths: prepared.report_paths,
    write_results: written,
  },
}];
