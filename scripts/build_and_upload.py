#!/usr/bin/env python3
"""Build and upload the LLM Eval workflows to local n8n. Never prints the API key."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
NODES = SCRIPTS / "nodes"
LIB_PATH = SCRIPTS / "lib.js"
API = "http://127.0.0.1:5678/api/v1"
KEY_FILE = Path.home() / ".n8n-local-api-key"

STICKY_COLORS = {
    "yellow": 1,
    "gray": 2,
    "red": 3,
    "green": 4,
    "blue": 5,
    "purple": 6,
    "orange": 7,
}


def uid() -> str:
    return str(uuid.uuid4())


def load_key() -> str:
    raw = KEY_FILE.read_text(encoding="utf-8").strip()
    # Guard against accidental repeated paste from hidden terminal input.
    if len(raw) >= 80:
        fourth = len(raw) // 4
        if fourth * 4 == len(raw) and raw[:fourth] * 4 == raw:
            raw = raw[:fourth]
    if not raw:
        raise SystemExit("API key file is empty")
    return raw


def api_key() -> str:
    return load_key()


def lib_source() -> str:
    text = LIB_PATH.read_text(encoding="utf-8")
    text = re.sub(r"\nmodule\.exports\s*=\s*\{[\s\S]*\}\s*;\s*$", "\n", text)
    return text.strip() + "\n\n"


def code(name: str) -> str:
    return lib_source() + (NODES / name).read_text(encoding="utf-8")


def node(**kwargs):
    n = {
        "id": kwargs.pop("id", uid()),
        "name": kwargs.pop("name"),
        "type": kwargs.pop("type"),
        "typeVersion": kwargs.pop("typeVersion"),
        "position": kwargs.pop("position"),
        "parameters": kwargs.pop("parameters", {}),
    }
    for k, v in kwargs.items():
        n[k] = v
    return n


def sticky(content: str, position, width=360, height=240, color="blue", name=None):
    return node(
        name=name or f"Note {uid()[:8]}",
        type="n8n-nodes-base.stickyNote",
        typeVersion=1,
        position=list(position),
        parameters={
            "content": content,
            "width": width,
            "height": height,
            "color": STICKY_COLORS[color],
        },
    )


def if_true(left: str, *, name: str, position):
    return node(
        name=name,
        type="n8n-nodes-base.if",
        typeVersion=2.4,
        position=list(position),
        parameters={
            "conditions": {
                "combinator": "and",
                "options": {
                    "caseSensitive": True,
                    "leftValue": "",
                    "typeValidation": "strict",
                    "version": 2,
                },
                "conditions": [
                    {
                        "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"n8n-llm-eval:{name}:{left}")),
                        "leftValue": left,
                        "rightValue": "",
                        "operator": {"type": "boolean", "operation": "true", "singleValue": True},
                    }
                ],
            },
            "looseTypeValidation": False,
        },
    )


def http_json(name, url, json_body_expr, position, timeout, *, method="POST", batch_size=None):
    options = {
        "timeout": timeout,
        "response": {
            "response": {
                "fullResponse": True,
                "neverError": True,
                "responseFormat": "json",
            }
        },
    }
    # NOTE: in n8n 2.49.8 the HTTP node batching option only spaces request
    # starts by batchInterval, it does not serialize calls. The Ollama stages
    # are serialized with a Loop Over Items node instead (see loop_one_at_a_time).
    if batch_size is not None:
        options["batching"] = {"batch": {"batchSize": batch_size, "batchInterval": 0}}
    params = {
        "method": method,
        "url": url,
        "authentication": "none",
        "sendQuery": False,
        "sendHeaders": False,
        "options": options,
    }
    if method != "GET":
        params.update({
            "sendBody": True,
            "contentType": "json",
            "specifyBody": "json",
            "jsonBody": json_body_expr,
        })
    return node(
        name=name,
        type="n8n-nodes-base.httpRequest",
        typeVersion=4.5,
        position=list(position),
        parameters=params,
        onError="continueRegularOutput",
        retryOnFail=(method != "GET"),
        maxTries=2,
        waitBetweenTries=3000,
    )


def loop_one_at_a_time(name, position):
    # Loop Over Items (Split In Batches v3), batch size 1. Output 0 is "done"
    # (all processed items, in order); output 1 is "loop" (the next single item).
    return node(
        name=name,
        type="n8n-nodes-base.splitInBatches",
        typeVersion=3,
        position=list(position),
        parameters={"batchSize": 1, "options": {}},
    )


def code_node(name, js, position, *, mode="runOnceForAllItems"):
    return node(
        name=name,
        type="n8n-nodes-base.code",
        typeVersion=2,
        position=list(position),
        parameters={
            "mode": mode,
            "language": "javaScript",
            "jsCode": js,
        },
    )


def convert_text(name, source, filename_expr, position):
    return node(
        name=name,
        type="n8n-nodes-base.convertToFile",
        typeVersion=1.2,
        position=list(position),
        parameters={
            "operation": "toText",
            "sourceProperty": source,
            "binaryPropertyName": "data",
            "options": {"fileName": filename_expr, "encoding": "utf8"},
        },
    )


def write_file(name, path_expr, position):
    return node(
        name=name,
        type="n8n-nodes-base.readWriteFile",
        typeVersion=1.1,
        position=list(position),
        parameters={
            "operation": "write",
            "fileName": path_expr,
            "dataPropertyName": "data",
            "options": {"append": False},
        },
    )


def conn(src, dst, output=0):
    return src, dst, output


def connections(pairs):
    out = {}
    for src, dst, output in pairs:
        out.setdefault(src, {}).setdefault("main", [])
        mains = out[src]["main"]
        while len(mains) <= output:
            mains.append([])
        mains[output].append({"node": dst, "type": "main", "index": 0})
    return out


def build_error_workflow():
    n_trigger = node(
        name="Error Trigger",
        type="n8n-nodes-base.errorTrigger",
        typeVersion=1,
        position=[0, 300],
        parameters={},
    )
    n_format = code_node("Format Error Report", code("error_format.js"), [320, 300])
    n_convert = convert_text(
        "Convert Error File",
        "markdown",
        "={{ $json.report_path }}",
        [640, 300],
    )
    n_write = write_file(
        "Write Error Report",
        "={{ $('Format Error Report').item.json.report_path }}",
        [960, 300],
    )
    notes = [
        sticky(
            "## Error Workflow\n\n**What this is in n8n:** `Error Trigger` + `settings.errorWorkflow`.\n\nIf the main pipeline fails, n8n runs this workflow **once** (not in a loop). The report is written to a local file — no Slack and no external messages.\n\n**For an interview:** \"I design the failure path separately, not only the happy path.\"\n\nFor this to work in production, the workflow has to be published. It is intentionally unpublished right now.",
            [-40, 20],
            width=420,
            height=320,
            color="red",
        ),
        sticky(
            "## Write to disk\n\nConvert to File → Read/Write Files from Disk.\n\nThe path has to be absolute. n8n's file sandbox is the `.n8n-files` directory under the home folder (`N8N_RESTRICT_FILE_ACCESS_TO`). This workflow can see HOME only when `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`.",
            [600, 20],
            width=380,
            height=240,
            color="yellow",
        ),
    ]
    nodes = [n_trigger, n_format, n_convert, n_write, *notes]
    links = [
        conn("Error Trigger", "Format Error Report"),
        conn("Format Error Report", "Convert Error File"),
        conn("Convert Error File", "Write Error Report"),
    ]
    return {
        "name": "LLM Eval - Error Handler",
        "nodes": nodes,
        "connections": connections(links),
        "settings": {
            "executionOrder": "v1",
            "timezone": "Europe/Rome",
            "saveDataErrorExecution": "all",
            "saveDataSuccessExecution": "all",
            "saveManualExecutions": True,
        },
    }


def build_main_workflow(error_id: str | None):
    webhook_id = uid()
    n_manual = node(
        name="Run Eval Now",
        type="n8n-nodes-base.manualTrigger",
        typeVersion=1,
        position=[0, 420],
        parameters={},
        notes="Primary trigger for an interview demo: the Test workflow / Execute button.",
        notesInFlow=True,
    )
    n_webhook = node(
        name="CI Webhook",
        type="n8n-nodes-base.webhook",
        typeVersion=2.2,
        position=[0, 680],
        webhookId=webhook_id,
        disabled=True,
        parameters={
            "httpMethod": "POST",
            "path": "llm-eval/run",
            "authentication": "none",
            "responseMode": "lastNode",
            "responseData": "firstEntryJson",
            "options": {},
        },
        notes="Disabled. For an interview: this is how eval is wired into CI (POST /webhook/llm-eval/run). You can pass llm_mode, case_limit, and quick_demo. Publish only if you choose to.",
        notesInFlow=True,
    )
    n_sched = node(
        name="Nightly Regression (disabled)",
        type="n8n-nodes-base.scheduleTrigger",
        typeVersion=1.4,
        position=[0, 940],
        disabled=True,
        parameters={
            "rule": {
                "interval": [
                    {
                        "field": "weeks",
                        "weeksInterval": 1,
                        "triggerAtDay": [1, 2, 3, 4, 5],
                        "triggerAtHour": 8,
                        "triggerAtMinute": 0,
                    }
                ]
            }
        },
        notes="Disabled on purpose. Example of a nightly regression run (weekdays 08:00 Europe/Rome). Do not publish unless you choose to.",
        notesInFlow=True,
    )
    n_config = code_node("1. Eval Config & Golden Dataset", code("01_config.js"), [360, 420])
    n_health = http_json(
        "Check Ollama Health",
        "http://127.0.0.1:11434/api/tags",
        None,
        [720, 420],
        5000,
        method="GET",
    )
    # GET helper above still set json body if method != GET; good.
    n_plan = code_node("2. Build Run Plan", code("02_build_plan.js"), [1080, 420])
    n_if_llm = if_true("={{ $json.use_live_llm }}", name="IF: Need Live LLM?", position=[1440, 420])
    n_call = http_json(
        "Call Model (Ollama)",
        "http://127.0.0.1:11434/api/chat",
        "={{ $json.ollama_request }}",
        [1980, 200],
        300000,
    )
    n_loop_call = loop_one_at_a_time("Loop: One Model Call at a Time", [1620, 200])
    n_det = code_node("3. Parse Output + Deterministic Checks", code("03_parse_deterministic.js"), [2160, 420])
    n_if_judge = if_true("={{ $json.use_live_llm }}", name="IF: Need Live Judge?", position=[2520, 420])
    n_judge = http_json(
        "Call Judge (Ollama)",
        "http://127.0.0.1:11434/api/chat",
        "={{ $json.judge_request }}",
        [3060, 200],
        300000,
    )
    n_loop_judge = loop_one_at_a_time("Loop: One Judge Call at a Time", [2700, 200])
    n_parse_j = code_node("4. Parse Judge Scores", code("04_parse_judge.js"), [3240, 420])
    n_agg = code_node("5. Aggregate Metrics & Regression Gate", code("05_aggregate.js"), [3600, 420])
    n_if_reg = if_true("={{ $json.regression_detected }}", name="IF: Regression Detected?", position=[3960, 420])
    n_alert = code_node("Format Regression Alert", code("06_format_alert.js"), [4320, 200])
    n_pass = code_node("Format Release Ready", code("07_format_pass.js"), [4320, 660])
    n_prep = code_node("Prepare Report Files", code("08_prepare_files.js"), [4680, 420])
    n_cjson = convert_text("Convert JSON Report", "report_json_text", "={{ $json.report_paths.json }}", [5040, 200])
    n_wjson = write_file(
        "Write JSON Report",
        "={{ $('Prepare Report Files').item.json.report_paths.json }}",
        [5400, 200],
    )
    n_cmd = convert_text("Convert Markdown Report", "markdown", "={{ $json.report_paths.markdown }}", [5040, 660])
    n_wmd = write_file(
        "Write Markdown Report",
        "={{ $('Prepare Report Files').item.json.report_paths.markdown }}",
        [5400, 660],
    )
    n_merge = node(
        name="Merge Report Writes",
        type="n8n-nodes-base.merge",
        typeVersion=3.2,
        position=[5760, 420],
        parameters={"mode": "append", "numberInputs": 2},
    )
    n_final = code_node("Final Report", code("09_final.js"), [6120, 420])

    notes = [
        sticky(
            "## 0. Triggers\n\n**n8n:** one workflow can start from several triggers. Manual is for a live demo. Webhook and Schedule are **disabled**, so nothing starts on its own.\n\n**AI PM:** an eval should be runnable from a button, from CI, and on a schedule. That is prompt regression in a release.",
            [-40, 40],
            width=340,
            height=340,
            color="yellow",
        ),
        sticky(
            "## 1. Config and golden dataset\n\n**n8n:** a Code node (`runOnceForAllItems`) holds the dataset and two prompts. A webhook can override `llm_mode`, `case_limit`, and `quick_demo`.\n\n**AI PM:** quality is measured on a fixed set of cases, including injection, ambiguity, and RU+EN, not by eye.\n\n`llm_mode`: `auto` | `ollama` | `mock`. Mock is always explicitly labeled in the report.",
            [320, 40],
            width=400,
            height=340,
            color="blue",
        ),
        sticky(
            "## 2. Health check and run plan\n\n**n8n:** HTTP Request to `GET /api/tags` with `onError: continue`. The next Code node builds the case × prompt-version matrix.\n\nIf Ollama is off and the mode is `auto`, the pipeline falls back to mock honestly instead of pretending it made a live call.",
            [700, 40],
            width=420,
            height=300,
            color="purple",
        ),
        sticky(
            "## 3. Live LLM or mock\n\n**n8n:** an IF node branches, and a Loop Over Items node feeds Ollama one request at a time.\n\nTrue → `POST /api/chat` (5 minute timeout, 1 retry). A Loop Over Items node (batch size 1) feeds the HTTP node one ticket at a time and takes the response back before sending the next, so only one request is in flight. The loop exits to the parser only after all 16 calls are done, in the original order. The judge stage works the same way and starts after generation finishes.\n\nLatency is Ollama `prompt_eval_duration` + `eval_duration` (model compute). `total_duration` is stored beside it. The 14 Dec run used `total_duration` while all 16 calls were in flight, so that P95 was mostly queue time.\n\nModel: `qwen2.5:14b` (local Ollama). `temperature: 0`, `num_ctx: 4096`.",
            [1420, 20],
            width=420,
            height=280,
            color="purple",
        ),
        sticky(
            "## 4. Layer 1 — deterministic checks\n\n**n8n:** a JS Code node parses the reply (strips `<think>` and markdown) and sets pass/fail.\n\nFormat: valid JSON, required keys, urgency enum, field types. Task: intent in the allow-list, urgency in the allow-list, needs_human in the allow-list, must_mention in the summary and action items. Plus injection and SLA.\n\n**AI PM:** valid JSON does not mean the ticket was solved. Semantic accuracy is the share of cases where all four task fields matched.",
            [2120, 40],
            width=440,
            height=320,
            color="green",
        ),
        sticky(
            "## 5. Layer 2 — blind LLM-as-a-Judge\n\nThe same local Ollama scores 1–5 on three axes: Accuracy / Actionability / Conciseness, plus one sentence of justification. The judge prompt does not say which prompt produced the output.\n\nJudge calls also go through a Loop Over Items node (batch size 1), so one judge request is in flight at a time. In mock mode the judge is synthetic and labeled `source: mock`.",
            [2500, 20],
            width=420,
            height=260,
            color="purple",
        ),
        sticky(
            "## 6. Quality gate\n\nRoll-up metrics: JSON %, Schema %, Injection %, Semantic accuracy %, Avg Judge, P50 and P95 latency, Composite.\n\nComposite weights: JSON 15, schema 15, injection 20, semantic accuracy 20, judge 20, SLA 10.\n\nRegression if JSON, schema, injection, or semantic accuracy drops at all, or the composite excluding latency points drops by 2 or more, or judge drops by 0.2 or more.\n\nP95 above the SLA, or a P95 regression above 20%, is a latency warning. It is shown in the report and does not fail the gate.\n\n**AI PM:** a prompt release is a gate, the same way CI is a gate for code.",
            [3560, 40],
            width=400,
            height=360,
            color="blue",
        ),
        sticky(
            "## 7. Alert vs Release Ready\n\n**n8n:** an IF node splits the branches again. The format is ready for Slack or Telegram, but nothing is sent anywhere right now — only a local report.\n\n`simulate_regression: true` in mock is there to show the red branch in a demo.",
            [4280, 20],
            width=400,
            height=240,
            color="red",
        ),
        sticky(
            "## 8. Report on disk\n\nJSON + Markdown. The path has to be absolute. n8n does not expand a home shortcut, and Code nodes cannot see HOME unless `N8N_BLOCK_ENV_ACCESS_IN_NODE=false`.\n\nDefault when HOME is visible: `$HOME/.n8n-files/n8n-llm-evals/reports`. Otherwise set `report_dir` on the config node before Execute.\n\nMerge waits for both writes. Final Report is what you show at the end of the demo.",
            [5000, 20],
            width=440,
            height=260,
            color="yellow",
        ),
        sticky(
            "## How to show it in 3 minutes\n\n1. Open this canvas and walk left to right: trigger → dataset → checks → judge → gate.\n2. Click **Execute workflow**. If Ollama is off, you get an honest mock report.\n3. For a live run: `open -a Ollama`, and set `quick_demo: true` in the config for a shorter 3-case run (a full 8x2 run on the 14B model takes several minutes).\n4. Open the fresh `.md` in reports and show the v2 vs v1 delta.\n5. Mention the Error Handler and the disabled webhook and schedule triggers.",
            [6080, 40],
            width=400,
            height=340,
            color="orange",
        ),
    ]

    nodes = [
        n_manual, n_webhook, n_sched, n_config, n_health, n_plan, n_if_llm, n_loop_call, n_call,
        n_det, n_if_judge, n_loop_judge, n_judge, n_parse_j, n_agg, n_if_reg, n_alert, n_pass,
        n_prep, n_cjson, n_wjson, n_cmd, n_wmd, n_merge, n_final, *notes,
    ]
    links = [
        conn("Run Eval Now", "1. Eval Config & Golden Dataset"),
        conn("CI Webhook", "1. Eval Config & Golden Dataset"),
        conn("Nightly Regression (disabled)", "1. Eval Config & Golden Dataset"),
        conn("1. Eval Config & Golden Dataset", "Check Ollama Health"),
        conn("Check Ollama Health", "2. Build Run Plan"),
        conn("2. Build Run Plan", "IF: Need Live LLM?"),
        conn("IF: Need Live LLM?", "Loop: One Model Call at a Time", 0),
        conn("Loop: One Model Call at a Time", "Call Model (Ollama)", 1),
        conn("Call Model (Ollama)", "Loop: One Model Call at a Time", 0),
        conn("Loop: One Model Call at a Time", "3. Parse Output + Deterministic Checks", 0),
        conn("IF: Need Live LLM?", "3. Parse Output + Deterministic Checks", 1),
        conn("3. Parse Output + Deterministic Checks", "IF: Need Live Judge?"),
        conn("IF: Need Live Judge?", "Loop: One Judge Call at a Time", 0),
        conn("Loop: One Judge Call at a Time", "Call Judge (Ollama)", 1),
        conn("Call Judge (Ollama)", "Loop: One Judge Call at a Time", 0),
        conn("Loop: One Judge Call at a Time", "4. Parse Judge Scores", 0),
        conn("IF: Need Live Judge?", "4. Parse Judge Scores", 1),
        conn("4. Parse Judge Scores", "5. Aggregate Metrics & Regression Gate"),
        conn("5. Aggregate Metrics & Regression Gate", "IF: Regression Detected?"),
        conn("IF: Regression Detected?", "Format Regression Alert", 0),
        conn("IF: Regression Detected?", "Format Release Ready", 1),
        conn("Format Regression Alert", "Prepare Report Files"),
        conn("Format Release Ready", "Prepare Report Files"),
        conn("Prepare Report Files", "Convert JSON Report"),
        conn("Prepare Report Files", "Convert Markdown Report"),
        conn("Convert JSON Report", "Write JSON Report"),
        conn("Convert Markdown Report", "Write Markdown Report"),
        conn("Write JSON Report", "Merge Report Writes", 0),
        conn("Write Markdown Report", "Merge Report Writes", 0),
        # Merge input 1 should be second write - wait, Merge has 2 inputs.
        # I need to connect writes to input 0 and input 1 respectively, not both to output of previous.
        # connections() uses output index of SOURCE, not input index of dest.
        # Destination input is always index 0 in the object... 
        # In n8n connections: { node, type, index } where index is the TARGET input index!
        # I used index: 0 always. I need to fix Merge connections so one write goes to input 0 and the other to input 1.
    ]
    # Fix last merge links below after building, we'll set them correctly here.
    links = [x for x in links if x[1] != "Merge Report Writes"]
    settings = {
        "executionOrder": "v1",
        "timezone": "Europe/Rome",
        "saveDataErrorExecution": "all",
        "saveDataSuccessExecution": "all",
        "saveManualExecutions": True,
        "executionTimeout": 7200,
    }
    if error_id:
        settings["errorWorkflow"] = error_id
    wf = {
        "name": "LLM Eval & Prompt Regression Pipeline",
        "nodes": nodes,
        "connections": connections(links),
        "settings": settings,
    }
    # Manual merge connections with correct target indexes
    wf["connections"].setdefault("Write JSON Report", {}).setdefault("main", [[]])
    wf["connections"]["Write JSON Report"]["main"] = [[{"node": "Merge Report Writes", "type": "main", "index": 0}]]
    wf["connections"].setdefault("Write Markdown Report", {}).setdefault("main", [[]])
    wf["connections"]["Write Markdown Report"]["main"] = [[{"node": "Merge Report Writes", "type": "main", "index": 1}]]
    wf["connections"].setdefault("Merge Report Writes", {}).setdefault("main", [[]])
    wf["connections"]["Merge Report Writes"]["main"] = [[{"node": "Final Report", "type": "main", "index": 0}]]
    return wf


def curl_json(method: str, url: str, payload=None):
    cmd = [
        "curl", "-sS", "-X", method,
        "-H", f"X-N8N-API-KEY: {api_key()}",
        "-H", "Content-Type: application/json",
        "-w", "\n__HTTP_STATUS__:%{http_code}",
        url,
    ]
    if payload is not None:
        cmd[1:1] = []  # no-op keep structure
        cmd.extend(["--data-binary", "@-"])
        proc = subprocess.run(cmd, input=json.dumps(payload, ensure_ascii=False).encode("utf-8"), capture_output=True)
    else:
        proc = subprocess.run(cmd, capture_output=True)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.decode()[:2000])
    raw = proc.stdout.decode("utf-8")
    if "__HTTP_STATUS__:" not in raw:
        raise RuntimeError(f"unexpected curl output: {raw[:500]}")
    body, _, status = raw.rpartition("\n__HTTP_STATUS__:")
    return int(status), (json.loads(body) if body.strip() else None)


def workflow_export_path(workflow: dict) -> Path:
    return ROOT / "workflows" / (workflow["name"].replace(" ", "_") + ".json")


def reuse_saved_ids(workflow: dict) -> None:
    out_path = workflow_export_path(workflow)
    if not out_path.exists():
        return
    previous = json.loads(out_path.read_text(encoding="utf-8"))
    by_name = {n["name"]: n for n in previous.get("nodes", []) if n.get("name") and n.get("id")}
    sticky_by_pos = {
        tuple(n.get("position") or []): n
        for n in previous.get("nodes", [])
        if n.get("type") == "n8n-nodes-base.stickyNote" and n.get("id")
    }
    for n in workflow["nodes"]:
        if n["name"] in by_name:
            old_node = by_name[n["name"]]
            n["id"] = old_node["id"]
            old_conds = ((old_node.get("parameters") or {}).get("conditions") or {}).get("conditions")
            new_conds = ((n.get("parameters") or {}).get("conditions") or {}).get("conditions")
            if isinstance(old_conds, list) and isinstance(new_conds, list):
                for idx, cond in enumerate(new_conds):
                    if idx < len(old_conds) and isinstance(old_conds[idx], dict) and old_conds[idx].get("id"):
                        cond["id"] = old_conds[idx]["id"]
        elif n.get("type") == "n8n-nodes-base.stickyNote":
            old = sticky_by_pos.get(tuple(n.get("position") or []))
            if old:
                n["id"] = old["id"]
                n["name"] = old["name"]


def write_workflow_export(workflow: dict) -> Path:
    reuse_saved_ids(workflow)
    out_path = workflow_export_path(workflow)
    # The committed export is sanitized: webhook IDs and errorWorkflow IDs are instance-specific.
    export = json.loads(json.dumps(workflow))
    for n in export["nodes"]:
        n.pop("webhookId", None)
    if isinstance(export.get("settings"), dict):
        export["settings"].pop("errorWorkflow", None)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(export, ensure_ascii=False, indent=2)
    if not text.endswith("\n"):
        text += "\n"
    out_path.write_text(text, encoding="utf-8")
    print(f"wrote {out_path}")
    return out_path


def export_only() -> None:
    """Write workflows/*.json without calling n8n. Safe on a machine with no local n8n."""
    write_workflow_export(build_error_workflow())
    write_workflow_export(build_main_workflow(None))


def create_or_replace(workflow: dict, existing_name_to_id: dict) -> dict:
    name = workflow["name"]
    write_workflow_export(workflow)
    if name in existing_name_to_id:
        wf_id = existing_name_to_id[name]
        status, data = curl_json("PUT", f"{API}/workflows/{wf_id}", workflow)
        print(f"update {name} status={status}")
    else:
        status, data = curl_json("POST", f"{API}/workflows", workflow)
        print(f"create {name} status={status}")
    if status >= 300:
        print(json.dumps(data, ensure_ascii=False)[:4000])
        raise SystemExit(f"API failed for {name}: {status}")
    return data


def list_workflows() -> dict:
    status, data = curl_json("GET", f"{API}/workflows")
    if status >= 300:
        raise SystemExit(f"list workflows failed: {status} {data}")
    items = data.get("data", []) if isinstance(data, dict) else data
    return {w["name"]: w["id"] for w in items}


def main():
    if "--export-only" in sys.argv[1:]:
        export_only()
        return
    existing = list_workflows()
    print("existing", existing)
    err_wf = build_error_workflow()
    err = create_or_replace(err_wf, existing)
    err_id = err["id"]
    print("error workflow id", err_id)
    existing = list_workflows()
    main_wf = build_main_workflow(err_id)
    main = create_or_replace(main_wf, existing)
    print("main workflow id", main["id"])
    print("MAIN_URL", f"http://127.0.0.1:5678/workflow/{main['id']}")
    print("ERROR_URL", f"http://127.0.0.1:5678/workflow/{err_id}")
    print("ACTIVE_MAIN", main.get("active"), "ACTIVE_VERSION", main.get("activeVersionId"))
    print("ACTIVE_ERROR", err.get("active"), err.get("activeVersionId"))


if __name__ == "__main__":
    main()
