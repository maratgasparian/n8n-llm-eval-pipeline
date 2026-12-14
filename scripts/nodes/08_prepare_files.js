const input = $input.first().json;
const report = input.report;
const dir = (input.config && input.config.report_dir) || defaultReportDir();
const stamp = report.stamp || "run";
const modeTag = report.mode || "unknown";
const verdict = input.verdict || (report.regression_detected ? "regression" : "pass");
const base = `${dir}/eval-${stamp}-${modeTag}-${verdict}`;
const report_paths = { json: `${base}.json`, markdown: `${base}.md` };
const report_json_text = JSON.stringify({ headline: input.headline, verdict, ...report }, null, 2);
return [{
  json: {
    report,
    config: input.config,
    headline: input.headline,
    markdown: input.markdown,
    verdict,
    report_paths,
    report_json_text,
  },
}];
