const items = $input.all();
const out = [];

function readPlan(itemJson, idx) {
  if (itemJson && itemJson.case && itemJson.version) return itemJson;
  try {
    const all = $("2. Build Run Plan").all();
    if (all[idx] && all[idx].json && all[idx].json.case) return all[idx].json;
  } catch (e) {}
  try {
    const planned = $("2. Build Run Plan").item.json;
    if (planned && planned.case && planned.version) return planned;
  } catch (e2) {}
  return itemJson;
}

function parseOllamaHttp(http) {
  if (!http) return { error: "empty_http_response", raw: "", duration_ms: null, usage: {}, status: null };
  if (http.error) return { error: String(http.error), raw: "", duration_ms: null, usage: {}, status: http.statusCode || null };
  const status = http.statusCode;
  const body = http.body != null ? http.body : http;
  if (status && (status < 200 || status >= 300)) {
    return { error: "http_" + status + ": " + JSON.stringify(body).slice(0, 400), raw: "", duration_ms: null, usage: {}, status };
  }
  const message = (body && body.message) || {};
  const raw = message.content || body.response || "";
  const duration_ms = body.total_duration != null ? body.total_duration / 1e6 : null;
  const usage = {
    prompt_tokens: body.prompt_eval_count,
    completion_tokens: body.eval_count,
    prompt_eval_duration_ms: body.prompt_eval_duration != null ? Math.round(body.prompt_eval_duration / 1e6) : null,
    eval_duration_ms: body.eval_duration != null ? Math.round(body.eval_duration / 1e6) : null,
  };
  return { error: raw ? null : (body.error ? String(body.error) : "empty_model_content"), raw, duration_ms, usage, status: status || 200, model: body.model };
}

for (let i = 0; i < items.length; i++) {
  const input = items[i].json || {};
  const planned = readPlan(input, i);
  let raw = planned.llm_raw;
  let duration_ms = planned.latency_ns != null ? planned.latency_ns / 1e6 : null;
  let usage = planned.token_usage || {};
  let http_error = null;
  if (planned.use_live_llm) {
    const parsedHttp = parseOllamaHttp(input);
    raw = parsedHttp.raw;
    duration_ms = parsedHttp.duration_ms;
    usage = parsedHttp.usage || {};
    http_error = parsedHttp.error;
  }
  const extracted = extractJson(raw);
  const det = deterministicScore(planned.case, extracted, duration_ms, planned.config.latency_sla_ms);
  if (http_error) {
    det.checks.push({ id: "llm_http", pass: false, detail: http_error, weight: 0 });
  }
  const judgePrompt = buildJudgePrompt(planned.case, planned.version, raw || "", det);
  const judge_request = {
    model: planned.config.model,
    stream: false,
    format: "json",
    think: false,
    options: { temperature: 0, num_predict: 250, num_ctx: planned.config.num_ctx || 4096 },
    messages: [
      { role: "system", content: judgePrompt.system },
      { role: "user", content: judgePrompt.user },
    ],
  };
  out.push({
    json: {
      config: planned.config,
      run_meta: planned.run_meta,
      mode: planned.mode,
      mode_reason: planned.mode_reason,
      use_live_llm: planned.use_live_llm,
      version: planned.version,
      case: planned.case,
      raw_output: raw,
      http_error,
      duration_ms,
      token_usage: usage,
      extracted,
      deterministic: det,
      judge_request,
    },
  });
}
return out;
