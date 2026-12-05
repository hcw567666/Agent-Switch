import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import clients
import router


class Clients(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.home = Path(tmp.name)
        for ctx in (patch.object(clients, "HOME", self.home),
                    patch.object(router, "HOME", self.home/"data"),
                    patch.dict(os.environ, {k:v for k,v in os.environ.items() if k not in ("DSH_HOME","PI_CODING_AGENT_DIR","CLAUDE_CONFIG_DIR","OPENCODE_CONFIG_DIR","XDG_CONFIG_HOME")}, clear=True)):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_clients_preserve_config_and_repeat(self):
        for key, (_, path, _) in clients.targets().items():
            if key == "codex":
                continue
            with self.subTest(client=key):
                path.parent.mkdir(parents=True, exist_ok=True)
                if key == "opencode":
                    path.write_text('{"nested":{"mcp":{}}, // keep\n"mcp":{"other":{},},}', encoding="utf8")
                clients.install(key)
                data = path.read_text(encoding="utf8")
                clients.install(key)
                self.assertEqual(data, path.read_text(encoding="utf8"))
                if key == "opencode":
                    self.assertIn("// keep", data)
                    cfg = json.loads(clients.plain(data))["mcp"]
                    self.assertIn("other", cfg)
                    self.assertEqual(cfg["agent_switch"]["type"], "local")
                    self.assertEqual(len(list(path.parent.glob("*.bak-*"))), 1)
                elif key.startswith("dsh-"):
                    self.assertIn("dsh-mcp-client", data)
                elif key == "pi-extension":
                    self.assertNotIn("/*COMMAND*/", data)
                    self.assertIn("pi.registerTool", data)
                else:
                    server = json.loads(data)["mcpServers"]["agent_switch"]
                    self.assertEqual(server["type"], "stdio")

    def test_conflict_keeps_original(self):
        with self.assertRaises(ValueError):
            clients.insert('{"mcpServers":{"agent_switch":{}}}', "mcpServers", {"command":"new"})

    def test_global_is_per_provider_and_revocable(self):
        for pid in ("one","two"):
            router.save_provider(dict(id=pid,base_url="https://example.org/v1"))
            router.save_model(dict(id=pid,provider=pid,model_id=pid,input_price=1,output_price=1))
        router.grant("two","",all_projects=True)
        project = self.home/"new-project"
        project.mkdir()
        self.assertEqual(router.route(str(project),1)["model"],"two")
        self.assertEqual(router.route("*",1,preview_all=True)["model"],"two")
        self.assertEqual(router.route("*",1)["action"],"parent")
        self.assertEqual(router.route(str(project),1,sensitive=True)["action"],"parent")
        self.assertEqual(router.route(str(router.HOME),1)["action"],"parent")
        router.grant("two",str(project))
        router.grant("two","*",remove=True)
        self.assertEqual(router.route(str(project),1)["model"],"two")
        other = self.home/"other"
        other.mkdir()
        self.assertEqual(router.route(str(other),1)["action"],"parent")
        router.grant("two","",all_projects=True)
        router.save_provider(dict(id="two",base_url="https://other.example.org/v1"))
        self.assertEqual(router.route(str(project),1)["action"],"parent")
