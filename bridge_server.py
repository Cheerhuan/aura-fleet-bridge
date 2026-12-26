#!/usr/bin/env python3
"""
AURA // FLEET BRIDGE — Local Live Bridge Server
Zero external dependencies (Python 3 stdlib only).
Connects the visual Fleet Bridge UI directly to your Mac's real Hermes free-tier models
via check_models.py (5-min TTL cache) and delegate.py.
"""
import concurrent.futures
import json
import os
import re
import subprocess
import sys
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPTS_DIR = os.path.expanduser("~/.gemini/config/skills/ai-fleet-delegation/scripts")
CHECK_SCRIPT = os.path.join(SCRIPTS_DIR, "check_models.py")
DELEGATE_SCRIPT = os.path.join(SCRIPTS_DIR, "delegate.py")

ROLE_PROMPTS = {
    "nemotron": ("結構拆解師", "你是高速結構拆解員。請針對使用者任務，用繁體中文精煉列出 3 個核心切入點與執行架構（限 120 字內）。"),
    "glm":      ("創意與挑刺員", "你是毒舌但精準的創意總監。請針對使用者任務，給出 1 個最有記憶點的切角與 1 個最容易踩的雷（限 120 字內）。"),
    "ultra":    ("深度決策架構師", "你是資深系統架構師。請針對使用者任務，提出最具前瞻性且零浪費資源的實作建議（限 120 字內）。"),
    "openclaw": ("落地執行助理", "你是落地執行助理。請針對使用者任務，列出今晚 15 分鐘內可完成的 3 個具體行動（限 120 字內）。"),
}

_DELEGATE_META_RE = re.compile(r"\[delegate\]\s+provider=(\S+)\s+model=(\S+)\s+latency=(\d+)ms")
_FALLBACK_RE = re.compile(r"\[delegate\]\s+fallback from\s+([^:]+):\s*(.+)")


def parse_delegate_stderr(stderr_text):
    """Extract actual provider/model and any fallback trace from delegate.py stderr."""
    actual_provider = None
    actual_model = None
    fallbacks = []
    for line in (stderr_text or "").splitlines():
        m = _DELEGATE_META_RE.search(line)
        if m:
            actual_provider = m.group(1)
            actual_model = m.group(2)
        fb = _FALLBACK_RE.search(line)
        if fb:
            fallbacks.append({"from": fb.group(1).strip(), "reason": fb.group(2).strip()})
    return actual_provider, actual_model, fallbacks


def build_recommended_nodes(models_payload):
    """Map the 4 fleet node roles to currently UP free models from check_models output."""
    models = (models_payload or {}).get("models") or []
    up_fast = [m for m in models if m.get("up") and m.get("tier") == "fast"]
    up_heavy = [m for m in models if m.get("up") and m.get("tier") == "heavy"]

    def pick(candidates, preferred_substrings, fallback_pool):
        for sub in preferred_substrings:
            for m in candidates:
                if sub in (m.get("model") or ""):
                    return m
        if candidates:
            return candidates[0]
        return fallback_pool[0] if fallback_pool else None

    picks = {
        "nemotron": pick(up_fast, ["nemotron-3.5-lightning-30b", "nemotron-3.5-lightning"], up_heavy),
        "glm": pick(up_fast, ["glm-5.3-flash", "lfm-3"], up_heavy),
        "ultra": pick(up_heavy, ["nemotron-3-nano-omni", "nemotron-3-ultra"], up_fast),
        "openclaw": pick(up_fast, ["nemotron-3.5-lightning:free", "lfm-3"], up_heavy),
    }
    out = {}
    for nid, item in picks.items():
        if item:
            out[nid] = {
                "provider": item.get("provider"),
                "model": item.get("model"),
                "tier": item.get("tier"),
                "latency_ms": item.get("latency_ms"),
            }
    return out


def run_check_models(refresh=False):
    cmd = [sys.executable, CHECK_SCRIPT, "--json"]
    if refresh:
        cmd.append("--refresh")
    try:
        out = subprocess.check_output(cmd, stderr=subprocess.STDOUT, timeout=30).decode("utf-8", errors="ignore")
        start = out.find("{")
        if start == -1:
            start = out.find("[")
        return json.loads(out[start:]) if start != -1 else {"raw": out, "models": []}
    except Exception as e:
        return {"error": str(e), "models": []}


def _exec_delegate(prompt, system_prompt, tier="fast", provider=None, model=None, max_tokens=260):
    cmd = [
        sys.executable, DELEGATE_SCRIPT,
        "--tier", tier,
        "--system", system_prompt,
        "--prompt", prompt,
        "--max-tokens", str(max_tokens),
        "--timeout", "35",
    ]
    if provider and model:
        cmd += ["--provider", provider, "--model", model]
    return subprocess.run(cmd, capture_output=True, text=True, timeout=42)


def call_delegate(prompt, system_prompt, provider=None, model=None, tier="fast", max_tokens=260):
    t0 = time.time()
    fallback_from = None
    fallback_reason = None
    try:
        proc = _exec_delegate(prompt, system_prompt, tier=tier, provider=provider, model=model, max_tokens=max_tokens)
        text = (proc.stdout or "").strip()
        err = (proc.stderr or "").strip()
        actual_provider, actual_model, fallbacks = parse_delegate_stderr(err)

        # If pinned provider/model failed (e.g. 429/404), auto-fallback to live tier pool
        if (proc.returncode != 0 or not text) and provider and model:
            fallback_from = f"{provider}/{model}"
            fallback_reason = err.splitlines()[-1] if err else "Primary model failed"
            proc = _exec_delegate(prompt, system_prompt, tier=tier, provider=None, model=None, max_tokens=max_tokens)
            text = (proc.stdout or "").strip()
            err = (proc.stderr or "").strip()
            actual_provider, actual_model, tier_fallbacks = parse_delegate_stderr(err)
            fallbacks.extend(tier_fallbacks)

        if not fallback_from and fallbacks:
            fallback_from = fallbacks[0]["from"]
            fallback_reason = fallbacks[0]["reason"]

        elapsed_ms = int((time.time() - t0) * 1000)
        ok = proc.returncode == 0 and bool(text)
        return {
            "ok": ok,
            "output": text if ok else (err or text or "Model unavailable / rate-limited"),
            "latency_ms": elapsed_ms,
            "provider": actual_provider or provider or "auto",
            "model": actual_model or model or tier,
            "fallback_from": fallback_from,
            "fallback_reason": fallback_reason,
        }
    except Exception as e:
        return {
            "ok": False,
            "output": f"Timeout or error: {e}",
            "latency_ms": int((time.time() - t0) * 1000),
            "provider": provider or "auto",
            "model": model or tier,
            "fallback_from": fallback_from,
            "fallback_reason": fallback_reason,
        }


MAX_PROMPT_CHARS = 1200
MAX_BODY_BYTES = 16384
ALLOWED_STATIC = {"/", "/index.html"}

class BridgeHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT_DIR, **kwargs)

    def _allowed_origin(self):
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return None
        if re.match(r"^http://(127\.0\.0\.1|localhost)(:\d+)?$", origin):
            return origin
        return None

    def _send_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        origin = self._allowed_origin()
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        origin = self._allowed_origin()
        self.send_response(204 if origin else 403)
        if origin:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type, X-Bridge-Token")
        self.end_headers()

    def _authorized(self):
        token = os.environ.get("BRIDGE_TOKEN", "")
        if not token:
            return True
        return self.headers.get("X-Bridge-Token", "") == token

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/models":
            if not self._authorized():
                self._send_json({"error": "Unauthorized"}, 401)
                return
            refresh = "refresh=1" in self.path
            data = run_check_models(refresh=refresh)
            self._send_json({
                "live": True,
                "data": data,
                "recommended": build_recommended_nodes(data),
            })
            return
        if path not in ALLOWED_STATIC:
            self._send_json({"error": "Forbidden"}, 403)
            return
        super().do_GET()

    def do_POST(self):
        if not self._authorized():
            self._send_json({"error": "Unauthorized"}, 401)
            return
        length = int(self.headers.get("Content-Length", "0"))
        if length > MAX_BODY_BYTES:
            self._send_json({"error": "Payload too large"}, 413)
            return
        raw = self.rfile.read(length).decode("utf-8", errors="ignore") if length else "{}"
        try:
            body = json.loads(raw)
        except Exception:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        if self.path == "/api/node":
            prompt = (body.get("prompt") or "").strip()
            if not prompt:
                self._send_json({"error": "Empty prompt"}, 400)
                return
            if len(prompt) > MAX_PROMPT_CHARS:
                self._send_json({"error": f"Prompt too long (max {MAX_PROMPT_CHARS} chars)"}, 400)
                return
            node_id = body.get("node_id") or "nemotron"
            role_title, sys_p = ROLE_PROMPTS.get(node_id, ("AI 助理", "請用繁體中文簡潔回答（限 150 字內）。"))
            res = call_delegate(
                prompt=prompt,
                system_prompt=sys_p,
                provider=body.get("provider"),
                model=body.get("model"),
                tier=body.get("tier") or "fast",
            )
            res["node_id"] = node_id
            res["role"] = role_title
            self._send_json(res)
            return

        if self.path == "/api/dispatch":
            prompt = (body.get("prompt") or "").strip()
            nodes = body.get("nodes") or []
            if not prompt or not nodes:
                self._send_json({"error": "Missing prompt or active nodes"}, 400)
                return
            if len(prompt) > MAX_PROMPT_CHARS:
                self._send_json({"error": f"Prompt too long (max {MAX_PROMPT_CHARS} chars)"}, 400)
                return

            results = {}
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(nodes))) as ex:
                fut_map = {}
                for n in nodes[:4]:
                    nid = n.get("id")
                    role_title, sys_p = ROLE_PROMPTS.get(nid, ("協作節點", "請用繁體中文精煉回答（限 120 字內）。"))
                    fut = ex.submit(
                        call_delegate,
                        prompt,
                        sys_p,
                        n.get("provider"),
                        n.get("model"),
                        n.get("tier") or "fast",
                    )
                    fut_map[fut] = (nid, role_title)
                for fut in concurrent.futures.as_completed(fut_map):
                    nid, role_title = fut_map[fut]
                    r = fut.result()
                    r["role"] = role_title
                    results[nid] = r

            self._send_json({"ok": True, "prompt": prompt, "results": results})
            return

        self._send_json({"error": "Not found"}, 404)


if __name__ == "__main__":
    host = os.environ.get("BIND_HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "8765"))
    if host != "127.0.0.1" and not os.environ.get("BRIDGE_TOKEN"):
        import secrets
        os.environ["BRIDGE_TOKEN"] = secrets.token_urlsafe(16)
        print(f"[SECURITY] LAN bind enabled. Required X-Bridge-Token: {os.environ['BRIDGE_TOKEN']}")
    server = ThreadingHTTPServer((host, port), BridgeHandler)
    print(f"AURA // FLEET BRIDGE live at http://{host}:{port} (loopback-safe)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBridge stopped.")
