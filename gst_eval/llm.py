"""Model adapters. Standard library only.

An episode gives the adapter: system, prompt, tools (name, description, schema),
call(name, args), over, and reminder (text to send once if the model stops
without finishing, or None).
"""
import json
import os
import time
import urllib.error
import urllib.request

MAX_TURNS = 25


def _post(url, headers, body, attempts=5):
    data = json.dumps(body).encode()
    for attempt in range(attempts):
        req = urllib.request.Request(url, data, {"content-type": "application/json", **headers})
        try:
            with urllib.request.urlopen(req, timeout=300) as resp:
                return json.load(resp)
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")[:500]
            if not (exc.code == 429 or exc.code >= 500) or attempt == attempts - 1:
                raise RuntimeError(f"HTTP {exc.code}: {detail}") from None
        except urllib.error.URLError:
            if attempt == attempts - 1:
                raise
        time.sleep(2 ** attempt)


def _key(name):
    if not os.environ.get(name):
        raise SystemExit(f"Set {name} first.")
    return os.environ[name]


def anthropic_agent(model, base_url=None, max_tokens=4096):
    url = (base_url or "https://api.anthropic.com").rstrip("/") + "/v1/messages"
    headers = {"x-api-key": _key("ANTHROPIC_API_KEY"), "anthropic-version": "2023-06-01"}

    def agent(ep):
        tools = [{"name": t["name"], "description": t["description"], "input_schema": t["schema"]}
                 for t in ep.tools]
        messages = [{"role": "user", "content": ep.prompt}]
        reminded = False
        for _ in range(MAX_TURNS):
            reply = _post(url, headers, {"model": model, "max_tokens": max_tokens, "system": ep.system,
                                         "tools": tools, "messages": messages})
            messages.append({"role": "assistant", "content": reply["content"]})
            uses = [b for b in reply["content"] if b["type"] == "tool_use"]
            if uses:
                content = [{"type": "tool_result", "tool_use_id": u["id"],
                            "content": json.dumps(ep.call(u["name"], u["input"]))} for u in uses]
                if ep.over:
                    return
            elif ep.reminder and not reminded and reply["content"]:
                content, reminded = ep.reminder, True
            else:
                return
            messages.append({"role": "user", "content": content})

    return agent


def openai_agent(model, base_url=None):
    """Any server with an OpenAI-style /chat/completions endpoint."""
    url = (base_url or "https://api.openai.com/v1").rstrip("/") + "/chat/completions"
    headers = {"authorization": "Bearer " + _key("OPENAI_API_KEY")}

    def agent(ep):
        tools = [{"type": "function", "function": {"name": t["name"], "description": t["description"],
                                                   "parameters": t["schema"]}} for t in ep.tools]
        messages = [{"role": "system", "content": ep.system}, {"role": "user", "content": ep.prompt}]
        reminded = False
        for _ in range(MAX_TURNS):
            reply = _post(url, headers, {"model": model, "tools": tools, "messages": messages})
            message = reply["choices"][0]["message"]
            messages.append(message)
            uses = message.get("tool_calls") or []
            for u in uses:
                try:
                    args = json.loads(u["function"]["arguments"] or "{}")
                except json.JSONDecodeError:
                    args = None
                messages.append({"role": "tool", "tool_call_id": u["id"],
                                 "content": json.dumps(ep.call(u["function"]["name"], args))})
            if ep.over:
                return
            if not uses:
                if not ep.reminder or reminded:
                    return
                messages.append({"role": "user", "content": ep.reminder})
                reminded = True

    return agent
