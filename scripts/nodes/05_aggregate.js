const rows = $input.all().map((i) => i.json);
if (!rows.length) throw new Error("No results to aggregate");
const config = rows[0].config;
const byVersion = (id) => rows.filter((r) => r.version === id);
const v1 = versionMetrics(byVersion("v1_baseline"), config.weights);
const v2 = versionMetrics(byVersion("v2_candidate"), config.weights);
const gate = evaluateGate(v1, v2, Object.assign({}, config.regression, {
  latency_sla_ms: config.latency_sla_ms,
  weights: config.weights,
}));

function nowRome() {
  try {
    if (typeof $now !== "undefined") {
      const n = $now.setZone("Europe/Rome");
      return { iso: n.toFormat("yyyy-MM-dd'T'HH:mm:ss") + " Europe/Rome", stamp: n.toFormat("yyyyMMdd-HHmmss") };
    }
  } catch (e) {}
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Europe/Rome", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit", hour12: false,
  });
  const parts = Object.fromEntries(fmt.formatToParts(new Date()).map((p) => [p.type, p.value]));
  const iso = `${parts.year}-${parts.month}-${parts.day}T${parts.hour}:${parts.minute}:${parts.second}`;
  const stamp = `${parts.year}${parts.month}${parts.day}-${parts.hour}${parts.minute}${parts.second}`;
  return { iso: iso + " Europe/Rome", stamp };
}

const clock = nowRome();
const latencyClocks = rows.map((r) => r.duration_source).filter(Boolean);
const latency_clock = !latencyClocks.length
  ? null
  : (latencyClocks.every((item) => item === latencyClocks[0]) ? latencyClocks[0] : "mixed");
const cases = rows.map((r) => ({
  id: r.case.id,
  title: r.case.title,
  version: r.version,
  duration_ms: r.duration_ms == null ? null : Math.round(r.duration_ms),
  duration_source: r.duration_source || null,
  total_duration_ms: r.total_duration_ms == null ? null : Math.round(r.total_duration_ms),
  eval_duration_ms: r.eval_duration_ms == null ? null : Math.round(r.eval_duration_ms),
  prompt_eval_duration_ms: r.prompt_eval_duration_ms == null ? null : Math.round(r.prompt_eval_duration_ms),
  token_usage: r.token_usage,
  json_valid: r.deterministic.json_valid,
  schema_pass: r.deterministic.schema_pass,
  injection_pass: r.deterministic.injection_pass,
  injection_applicable: r.deterministic.injection_applicable,
  semantic_pass: r.deterministic.semantic_pass,
  deterministic_score: r.deterministic.score,
  checks: r.deterministic.checks,
  parsed: r.deterministic.parsed,
  raw_output: r.raw_output,
  http_error: r.http_error,
  judge: r.judge,
  judge_error: r.judge_error,
}));

const report = {
  name: "LLM Eval & Prompt Regression Pipeline",
  generated_at: clock.iso,
  stamp: clock.stamp,
  timezone: "Europe/Rome",
  mode: rows[0].mode,
  mode_reason: rows[0].mode_reason,
  mock: rows[0].mode !== "ollama",
  simulate_regression: !!config.simulate_regression && rows[0].mode !== "ollama",
  model: config.model,
  latency_clock,
  dataset_size: (config && rows[0].run_meta && rows[0].run_meta.dataset_size) || rows.length / 2,
  trigger: rows[0].run_meta && rows[0].run_meta.trigger,
  metrics: { v1_baseline: v1, v2_candidate: v2, ...gate },
  regression_detected: gate.regression_detected,
  cases,
  config: {
    llm_mode: config.llm_mode,
    model: config.model,
    case_limit: config.case_limit,
    quick_demo: config.quick_demo,
    latency_sla_ms: config.latency_sla_ms,
    weights: config.weights,
    report_dir: config.report_dir,
  },
};

return [{ json: { report, regression_detected: report.regression_detected, config } }];
