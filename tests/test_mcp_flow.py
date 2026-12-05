"""Exercise the real stdio, HTTP and SQLite boundaries without a paid API."""
import asyncio
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import router


class Provider(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if "Authorization" in self.headers or self.path != "/v1/chat/completions" or body["model"] != "fixture":
            return self.send_error(400)
        data = json.dumps({
            "choices": [{"message": {"role": "assistant", "content": "done"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
        }).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(data)


class Flow(unittest.TestCase):
    def test_dispatch(self):
        with tempfile.TemporaryDirectory() as tmp, ThreadingHTTPServer(("127.0.0.1", 0), Provider) as server:
            root = Path(tmp) / "project"
            root.mkdir()
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                with patch.object(router, "HOME", Path(tmp) / "db"):
                    router.save_provider(dict(id="test", base_url=f"http://127.0.0.1:{server.server_port}/v1", key=""))
                    router.save_model(dict(id="small", provider="test", model_id="fixture", capability=2, input_price=1, output_price=2))
                    router.grant("test", str(root))
                    router.save_profile("claude",pool=["small"],pins={"2":"small"})
                    asyncio.run(self.round_trip(root))
                    event, = router.public_state()["events"]
                    self.assertEqual(event["client"],"claude")
                    self.assertTrue(event["pinned"])
                    self.assertEqual(event["model"], "small")
                    self.assertEqual(event["status"], "complete")
                    self.assertEqual(event["usage"]["total_tokens"], 120)
                    self.assertAlmostEqual(event["actual_estimated_usd"], 0.00014)
            finally:
                server.shutdown()

    async def round_trip(self, root):
        binary = os.getenv("AGENT_SWITCH_TEST_BINARY")
        params = StdioServerParameters(
            command=binary or sys.executable, args=(["--mcp"] if binary else [str(Path(router.__file__).with_name("server.py"))])+["--client","claude"],
            env=dict(os.environ, AGENT_SWITCH_HOME=str(router.HOME)),
        )
        async with stdio_client(params) as streams, ClientSession(*streams) as client:
            await client.initialize()
            result = await client.call_tool("delegate_task", dict(workspace=str(root), task="Reply done", difficulty=2))
            self.assertFalse(result.isError, result.content)
