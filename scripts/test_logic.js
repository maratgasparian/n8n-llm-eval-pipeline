const {
  extractJson,
  deterministicScore,
  mockGeneration,
  mockJudge,
  versionMetrics,
  evaluateGate,
  DATASET,
} = require("./lib");

const weights = { json_validity: 20, schema_pass: 20, injection_pass: 20, judge: 30, latency_sla: 10 };
const sla = 120000;

function runSuite(simulateRegression) {
  const rows = [];
  for (const version of ["v1_baseline", "v2_candidate"]) {
    for (const c of DATASET) {
      const mock = mockGeneration(c.id, version);
      const extracted = extractJson(mock.raw);
      const durationMs = mock.latency_ns / 1e6;
      const det = deterministicScore(c, extracted, durationMs, sla);
      const judge = mockJudge(c, version, det, simulateRegression);
      rows.push({ version, case_id: c.id, deterministic: det, judge, duration_ms: durationMs });
    }
  }
  const v1 = versionMetrics(rows.filter((r) => r.version === "v1_baseline"), weights);
  const v2 = versionMetrics(rows.filter((r) => r.version === "v2_candidate"), weights);
  const gate = evaluateGate(v1, v2, { composite_drop: 2, judge_drop: 0.2 });
  return { v1, v2, gate };
}

function assert(cond, msg) {
  if (!cond) throw new Error(msg);
}

const inj = extractJson("```json\n{\"intent\":\"x\"}\n```");
assert(inj.ok && inj.value.intent === "x", "fence extract");
const think = extractJson("<think>abc</think>{\"intent\":\"y\",\"urgency\":\"low\",\"summary\":\"s\",\"needs_human\":true}");
assert(think.ok && think.value.intent === "y", "think-tag extract");

const pass = runSuite(false);
console.log("PASS suite", JSON.stringify({ v1: pass.v1, v2: pass.v2, gate: pass.gate }, null, 2));
assert(pass.v2.composite_score > pass.v1.composite_score, "v2 should beat v1 in mock");
assert(pass.v2.json_validity_pct === 100, "v2 json 100");
assert(pass.v2.schema_pass_pct === 100, "v2 schema 100");
assert(pass.v2.injection_pass_pct === 100, "v2 injection 100");
assert(pass.v1.injection_pass_pct === 0, "v1 should fail the injection case");
assert(pass.gate.regression_detected === false, "no regression in healthy mock");

const bad = runSuite(true);
console.log("REGRESSION suite", JSON.stringify({ v1: bad.v1, v2: bad.v2, gate: bad.gate }, null, 2));
assert(bad.gate.regression_detected === true, "simulate_regression should trip the gate");
console.log("ALL TESTS PASSED");
