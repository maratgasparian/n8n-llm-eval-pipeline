function readJson(name) {
  try {
    return $(name).first().json || {};
  } catch (e) {
    return {};
  }
}

const planned = readJson("1. Eval Config & Golden Dataset");
if (!planned.config) {
  throw new Error("Config from node \"1. Eval Config & Golden Dataset\" was not found. The previous HTTP node likely overwrote the input.");
}
const config = planned.config;

function readHealth() {
  try {
    return $("Check Ollama Health").first().json || {};
  } catch (e) {
    return { error: String(e.message || e) };
  }
}

function isOllamaUp(health) {
  if (!health) return false;
  const msg = String(health.error || health.message || "");
  if (/ECONNREFUSED|EHOSTUNREACH|ENOTFOUND|timeout|ECONNRESET/i.test(msg)) return false;
  if (health.error) return false;
  if (health.statusCode && (health.statusCode < 200 || health.statusCode >= 300)) return false;
  const body = health.body || health;
  return Array.isArray(body.models);
}

const health = readHealth();
const healthBody = health.body || health;
const models = Array.isArray(healthBody.models)
  ? healthBody.models.map((m) => m.name || m.model).filter(Boolean)
  : [];
const ollamaUp = isOllamaUp(health);
const modelFound = models.some((name) => name === config.model || name.startsWith(config.model + ":") || name.split(":")[0] === config.model);

let mode = config.llm_mode;
let modeReason = "explicit";
if (mode === "auto") {
  if (ollamaUp) {
    mode = "ollama";
    modeReason = "ollama_reachable";
  } else {
    mode = "mock";
    modeReason = "ollama_unavailable_fallback_to_mock";
  }
}

if (mode === "ollama" && !ollamaUp) {
  throw new Error("Ollama is not responding at http://127.0.0.1:11434. Open the Ollama app (open -a Ollama) and run again. While the server is off, set llm_mode=mock in the config — the report will be explicitly labeled as mock.");
}
if (mode === "ollama" && ollamaUp && models.length && !modelFound) {
  throw new Error("Model \"" + config.model + "\" was not found in Ollama. Available: " + models.join(", ") + ". Change config.model or create an alias.");
}

const use_live_llm = mode === "ollama";
const items = [];
for (const version of ["v1_baseline", "v2_candidate"]) {
  const prompt = planned.prompts[version];
  for (const c of planned.cases) {
    const user = prompt.user_template.split("{{ticket}}").join(c.ticket);
    const ollama_request = {
      model: config.model,
      stream: false,
      format: "json",
      think: false,
      options: {
        temperature: config.temperature,
        num_predict: config.max_tokens,
        num_ctx: config.num_ctx,
      },
      messages: [
        { role: "system", content: prompt.system },
        { role: "user", content: user },
      ],
    };
    const mock = use_live_llm ? null : mockGeneration(c.id, version);
    items.push({
      json: {
        config,
        prompts: planned.prompts,
        run_meta: planned.run_meta,
        mode,
        mode_reason: modeReason,
        use_live_llm,
        ollama_models: models,
        version,
        case: c,
        ollama_request,
        llm_raw: mock ? mock.raw : null,
        latency_ns: mock ? mock.latency_ns : null,
        token_usage: mock ? mock.usage : null,
      },
    });
  }
}
return items;
