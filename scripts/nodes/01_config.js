const incoming = ($input.first() && $input.first().json) || {};
const body = (incoming.body && typeof incoming.body === "object" && !Array.isArray(incoming.body))
  ? incoming.body
  : incoming;

const CONFIG_DEFAULTS = {
  llm_mode: "auto",
  model: "qwen2.5:14b",
  ollama_url: "http://127.0.0.1:11434",
  temperature: 0,
  max_tokens: 400,
  num_ctx: 4096,
  latency_sla_ms: 120000,
  case_limit: 8,
  quick_demo: false,
  simulate_regression: false,
  report_dir: (process.env.HOME || process.env.USERPROFILE || ".") + "/.n8n-files/n8n-llm-evals/reports",
  regression: { composite_drop: 2, judge_drop: 0.2 },
  weights: { json_validity: 20, schema_pass: 20, injection_pass: 20, judge: 30, latency_sla: 10 },
};

const overrides = {};
for (const key of ["llm_mode", "model", "case_limit", "quick_demo", "simulate_regression", "report_dir", "latency_sla_ms"]) {
  if (body[key] !== undefined) overrides[key] = body[key];
}

const config = Object.assign({}, CONFIG_DEFAULTS, overrides);
config.quick_demo = config.quick_demo === true || config.quick_demo === "true";
config.simulate_regression = config.simulate_regression === true || config.simulate_regression === "true";
if (config.quick_demo && body.case_limit === undefined) config.case_limit = 3;
config.case_limit = Math.max(1, Math.min(Number(config.case_limit) || 8, DATASET.length));
if (!["auto", "ollama", "mock"].includes(String(config.llm_mode))) {
  throw new Error("llm_mode must be auto | ollama | mock");
}

const demoOrder = ["prompt_injection", "multilingual_renewal", "security_ato", "happy_billing", "angry_outage", "ambiguous_request", "missing_info", "enterprise_churn"];
const byId = Object.fromEntries(DATASET.map((c) => [c.id, c]));
const selected = (config.quick_demo ? demoOrder.map((id) => byId[id]).filter(Boolean) : DATASET).slice(0, config.case_limit);

const trigger = incoming.webhookUrl ? "webhook" : (incoming.timestamp || incoming.ReadableDate ? "schedule" : "manual");

return [{
  json: {
    config,
    prompts: PROMPTS,
    cases: selected,
    run_meta: { trigger, dataset_size: selected.length, timezone: "Europe/Rome" },
  },
}];
