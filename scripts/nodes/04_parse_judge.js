const items = $input.all();
const out = [];

function readPrev(itemJson, idx) {
  if (itemJson && itemJson.deterministic) return itemJson;
  try {
    const all = $("3. Parse Output + Deterministic Checks").all();
    if (all[idx] && all[idx].json && all[idx].json.deterministic) return all[idx].json;
  } catch (e) {}
  try {
    const prev = $("3. Parse Output + Deterministic Checks").item.json;
    if (prev && prev.deterministic) return prev;
  } catch (e2) {}
  return itemJson;
}

function parseJudgeHttp(http) {
  if (!http) return { error: "empty_http_response", value: null, raw: "" };
  if (http.error) return { error: String(http.error), value: null, raw: "" };
  const status = http.statusCode;
  const body = http.body != null ? http.body : http;
  if (status && (status < 200 || status >= 300)) {
    return { error: "http_" + status, value: null, raw: JSON.stringify(body).slice(0, 400) };
  }
  const raw = (body.message && body.message.content) || body.response || (typeof body === "string" ? body : JSON.stringify(body));
  const extracted = extractJson(raw);
  return { error: extracted.ok ? null : (extracted.error || "invalid_judge_json"), value: extracted.value, raw };
}

function clampScore(v) {
  const n = Number(v);
  if (!Number.isFinite(n)) return null;
  return Math.min(5, Math.max(1, Math.round(n)));
}

for (let i = 0; i < items.length; i++) {
  const input = items[i].json || {};
  const prev = readPrev(input, i);
  let judge;
  let judge_error = null;
  let judge_raw = null;
  if (prev.use_live_llm) {
    const parsed = parseJudgeHttp(input);
    judge_raw = parsed.raw;
    judge_error = parsed.error;
    if (parsed.value && typeof parsed.value === "object") {
      judge = {
        accuracy: clampScore(parsed.value.accuracy),
        actionability: clampScore(parsed.value.actionability),
        conciseness: clampScore(parsed.value.conciseness),
        justification: String(parsed.value.justification || "").trim().slice(0, 400),
        source: "ollama",
      };
      if (judge.accuracy == null || judge.actionability == null || judge.conciseness == null) {
        judge_error = judge_error || "judge_scores_missing";
      }
    } else {
      judge = { accuracy: null, actionability: null, conciseness: null, justification: "", source: "ollama" };
    }
  } else {
    judge = mockJudge(prev.case, prev.version, prev.deterministic, prev.config.simulate_regression);
  }
  out.push({
    json: {
      config: prev.config,
      run_meta: prev.run_meta,
      mode: prev.mode,
      mode_reason: prev.mode_reason,
      use_live_llm: prev.use_live_llm,
      version: prev.version,
      case: prev.case,
      raw_output: prev.raw_output,
      http_error: prev.http_error,
      duration_ms: prev.duration_ms,
      duration_source: prev.duration_source,
      total_duration_ms: prev.total_duration_ms,
      eval_duration_ms: prev.eval_duration_ms,
      prompt_eval_duration_ms: prev.prompt_eval_duration_ms,
      token_usage: prev.token_usage,
      extracted: prev.extracted,
      deterministic: prev.deterministic,
      judge,
      judge_error,
      judge_raw,
    },
  });
}
return out;
