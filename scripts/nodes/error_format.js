function nowRome() {
  try {
    if (typeof $now !== "undefined") {
      const n = $now.setZone("Europe/Rome");
      return { iso: n.toFormat("yyyy-MM-dd'T'HH:mm:ss") + " Europe/Rome", stamp: n.toFormat("yyyyMMdd-HHmmss") };
    }
  } catch (e) {}
  const d = new Date();
  return { iso: d.toISOString(), stamp: d.toISOString().replace(/[-:]/g, "").slice(0, 15) };
}
const input = ($input.first() && $input.first().json) || {};
const execution = input.execution || input;
const workflow = input.workflow || {};
const err = execution.error || input.error || {};
const clock = nowRome();
const headline = `LLM Eval failed: ${(err.message || "unknown error").toString().slice(0, 200)}`;
const markdown = [
  "# LLM Eval — Error",
  "",
  `- Time: ${clock.iso}`,
  `- Workflow: ${workflow.name || "unknown"} (${workflow.id || "n/a"})`,
  `- Execution: ${execution.id || "n/a"}`,
  `- Last node: ${execution.lastNodeExecuted || "n/a"}`,
  `- Message: ${err.message || JSON.stringify(err) || "unknown"}`,
  "",
  "```",
  (err.stack || JSON.stringify(input, null, 2)).toString().slice(0, 4000),
  "```",
  "",
].join("\n");
const report_dir = (process.env.HOME || process.env.USERPROFILE || ".") + "/.n8n-files/n8n-llm-evals/reports";
const path = `${report_dir}/error-${clock.stamp}.md`;
return [{ json: { headline, markdown, report_path: path, workflow, execution_id: execution.id } }];
