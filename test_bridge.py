#!/usr/bin/env python3
"""Unit & HTTP integration tests for AURA // FLEET BRIDGE bridge_server.py."""

import json
import subprocess
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from unittest import mock

import bridge_server


class BridgeServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), bridge_server.BridgeHandler)
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def _request(self, method, path, payload=None):
        data = None if payload is None else (
            payload.encode("utf-8") if isinstance(payload, str) else json.dumps(payload).encode("utf-8")
        )
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(f"{self.base_url}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, resp.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8")

    def test_get_index_html(self):
        status, body = self._request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("AURA // FLEET", body)

    def test_get_api_models_recommended_routing(self):
        fake_models = {
            "cached": True,
            "models": [
                {"provider": "nvidia", "model": "nvidia/nemotron-3.5-lightning-30b-a3b", "tier": "fast", "up": True, "latency_ms": 820},
                {"provider": "nvidia", "model": "z-ai/glm-5.3-flash", "tier": "fast", "up": True, "latency_ms": 1400},
                {"provider": "nvidia", "model": "nvidia/nemotron-3-ultra-550b-a55b", "tier": "heavy", "up": False, "latency_ms": 200},
                {"provider": "nvidia", "model": "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning", "tier": "heavy", "up": True, "latency_ms": 980},
                {"provider": "openrouter", "model": "nvidia/nemotron-3.5-lightning:free", "tier": "fast", "up": True, "latency_ms": 910},
            ],
        }
        with mock.patch.object(bridge_server, "run_check_models", return_value=fake_models):
            status, body = self._request("GET", "/api/models")
        self.assertEqual(status, 200)
        parsed = json.loads(body)
        self.assertTrue(parsed["live"])
        self.assertEqual(
            parsed["recommended"]["ultra"]["model"],
            "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning",
        )
        self.assertEqual(parsed["recommended"]["glm"]["model"], "z-ai/glm-5.3-flash")

    def test_post_node_validation_and_success(self):
        status, body = self._request("POST", "/api/node", "{bad json")
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "Invalid JSON")

        status, body = self._request("POST", "/api/node", {"node_id": "nemotron", "prompt": "   "})
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(body)["error"], "Empty prompt")

        mock_res = {
            "ok": True,
            "output": "結構拆解完成",
            "latency_ms": 420,
            "provider": "nvidia",
            "model": "nvidia/nemotron-3.5-lightning-30b-a3b",
            "fallback_from": None,
            "fallback_reason": None,
        }
        with mock.patch.object(bridge_server, "call_delegate", return_value=mock_res):
            status, body = self._request("POST", "/api/node", {"node_id": "nemotron", "prompt": "測試任務"})
        self.assertEqual(status, 200)
        parsed = json.loads(body)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["role"], "結構拆解師")
        self.assertEqual(parsed["node_id"], "nemotron")

    def test_post_dispatch_parallel(self):
        def fake_delegate(prompt, system_prompt, provider=None, model=None, tier="fast", max_tokens=260):
            return {
                "ok": True,
                "output": f"OK:{model}",
                "latency_ms": 300,
                "provider": provider or "auto",
                "model": model or tier,
                "fallback_from": "nvidia/dead-model" if model == "trigger-fb" else None,
                "fallback_reason": "HTTP 429" if model == "trigger-fb" else None,
            }

        with mock.patch.object(bridge_server, "call_delegate", side_effect=fake_delegate):
            status, body = self._request("POST", "/api/dispatch", {
                "prompt": "規劃產品上線",
                "nodes": [
                    {"id": "nemotron", "provider": "nvidia", "model": "trigger-fb", "tier": "fast"},
                    {"id": "ultra", "provider": "nvidia", "model": "nano-omni", "tier": "heavy"},
                ],
            })
        self.assertEqual(status, 200)
        parsed = json.loads(body)
        self.assertTrue(parsed["ok"])
        self.assertEqual(parsed["results"]["nemotron"]["role"], "結構拆解師")
        self.assertEqual(parsed["results"]["nemotron"]["fallback_from"], "nvidia/dead-model")
        self.assertEqual(parsed["results"]["ultra"]["role"], "深度決策架構師")

    def test_call_delegate_auto_fallback_on_pinned_failure(self):
        fail_proc = subprocess.CompletedProcess(
            args=[], returncode=1, stdout="",
            stderr="[delegate] fallback from nvidia/dead: HTTP 404\nHTTP 404 Not Found"
        )
        ok_proc = subprocess.CompletedProcess(
            args=[], returncode=0, stdout="已由備援模型完成",
            stderr="[delegate] provider=openrouter model=nvidia/nemotron-3.5-lightning:free latency=512ms usage={}"
        )
        with mock.patch.object(bridge_server, "_exec_delegate", side_effect=[fail_proc, ok_proc]) as m_exec:
            res = bridge_server.call_delegate(
                "hello", "sys", provider="nvidia", model="nvidia/nemotron-3-ultra-550b-a55b", tier="heavy"
            )
        self.assertEqual(m_exec.call_count, 2)
        self.assertTrue(res["ok"])
        self.assertEqual(res["output"], "已由備援模型完成")
        self.assertEqual(res["provider"], "openrouter")
        self.assertEqual(res["model"], "nvidia/nemotron-3.5-lightning:free")
        self.assertEqual(res["fallback_from"], "nvidia/nvidia/nemotron-3-ultra-550b-a55b")

    def test_unknown_post_returns_404(self):
        status, body = self._request("POST", "/api/unknown", {"a": 1})
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body)["error"], "Not found")


if __name__ == "__main__":
    unittest.main(verbosity=2)
