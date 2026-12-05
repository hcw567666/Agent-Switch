import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
import clients
import integration
import router


class Profiles(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.project = root / "project"
        self.project.mkdir()
        for ctx in (patch.object(router, "HOME", root / "db"),
                    patch.object(integration, "CODEX", root / "codex")):
            ctx.start()
            self.addCleanup(ctx.stop)
        router.save_provider(dict(id="p", base_url="https://example.org/v1"))
        router.grant("p", str(self.project))
        for name, level, price in [("cheap",3,1),("exact",2,2)]:
            router.save_model(dict(id=name, provider="p", model_id=name,
                                   capability=level, input_price=price, output_price=price))

    def route(self, client, level=2, **kw):
        return router.route(str(self.project), level, client=client, **kw)

    def test_smart_selection_is_per_client(self):
        router.save_profile("claude",strategy="ability")
        self.assertEqual(self.route("claude")["model"],"exact")
        self.assertEqual(self.route("codex")["model"],"cheap")
        router.save_profile("codex",pool=[])
        self.assertEqual(self.route("codex")["action"],"parent")
        self.assertEqual(self.route("claude")["model"],"exact")

    def test_pin_wins_without_bypassing_permissions(self):
        router.save_profile("pi",pool=["exact"],pins={"2":"exact","4":"exact"})
        self.assertTrue(self.route("pi",model="cheap")["pinned"])
        self.assertEqual(self.route("pi",4)["model"],"exact")
        self.assertEqual(self.route("pi",4,sensitive=True)["action"],"parent")
        self.assertEqual(self.route("claude",4)["action"],"native")
        router.grant("p",str(self.project),remove=True)
        self.assertEqual(self.route("pi")["action"],"parent")

    def test_revoke_equivalent_path_preserves_other_grants(self):
        other = self.project.parent / "other"
        other.mkdir()
        router.grant("p", str(other))
        alias = other / ".." / self.project.name
        router.grant("p", str(alias), remove=True)
        self.assertEqual(self.route("pi")["action"], "parent")
        self.assertEqual(router.route(str(other), 2)["action"], "external")

    def test_revoke_deleted_directory(self):
        saved = str(self.project.resolve())
        self.project.rmdir()
        router.grant("p", saved, remove=True)
        self.assertEqual(router.public_state()["grants"], [])

    def test_missing_pin_does_not_switch_models(self):
        router.save_profile("claude",pins={"2":"exact"})
        router.delete("model","exact")
        self.assertEqual(self.route("claude")["action"],"parent")
        self.assertEqual(self.route("claude",1)["model"],"cheap")

    def test_invalid_pool_and_retired_profiles(self):
        with self.assertRaises(ValueError):
            router.save_profile("pi",pool=[],pins={"1":"cheap"})
        self.assertEqual({k for k in clients.targets() if k.startswith("dsh-")},
                         {"dsh-desktop","dsh-web"})

    def test_upgrade_existing_entries(self):
        cmd,args=integration.command()
        old=dict(type="stdio",command=cmd,args=args)
        new=dict(old,args=args+["--client","claude"])
        text=json.dumps({"mcpServers":{"agent_switch":old},"other":42})
        updated=json.loads(clients.insert(text,"mcpServers",new))
        self.assertEqual(updated["mcpServers"]["agent_switch"],new)
        self.assertEqual(updated["other"],42)
        legacy=clients.patch_dsh("",cmd,args)
        self.assertIn("--client",clients.patch_dsh(legacy,cmd,args+["--client","dsh-web"]))
        integration.CODEX.mkdir()
        path=integration.CODEX/"config.toml"
        path.write_text('[mcp_servers.agent_switch]\ncommand = '+json.dumps(cmd)+'\nargs = '+json.dumps(args)+'\n[other]\nargs = []\n',encoding="utf8")
        self.assertTrue(integration.register()["registered"])
        self.assertIn("[other]\nargs = []",path.read_text(encoding="utf8"))

    def test_mcp_process_identity(self):
        router.save_profile("claude",pool=["exact"],pins={"2":"exact"})
        router.save_profile("codex",pool=["cheap"])
        for client,expected in [("claude","exact"),("codex","cheap")]:
            asyncio.run(self.check_client(client,expected))

    async def check_client(self,client,expected):
        cmd,args=integration.command(client)
        if os.getenv("AGENT_SWITCH_TEST_BINARY"):
            cmd,args=os.environ["AGENT_SWITCH_TEST_BINARY"],["--mcp","--client",client]
        params=StdioServerParameters(command=cmd,args=args,env=dict(os.environ,AGENT_SWITCH_HOME=str(router.HOME)))
        async with stdio_client(params) as streams, ClientSession(*streams) as session:
            await session.initialize()
            result=await session.call_tool("model_catalog",{})
            self.assertEqual([m["id"] for m in (result.structuredContent or json.loads(result.content[0].text))["models"]],[expected])
            result=await session.call_tool("preview_route",dict(workspace=str(self.project),difficulty=2))
            self.assertEqual((result.structuredContent or json.loads(result.content[0].text))["model"],expected)
            result=await session.call_tool("parallel_tasks",dict(workspace=str(self.project),tasks=[dict(task="local",difficulty=0)]))
            self.assertFalse(result.isError)
            self.assertEqual(router.public_state()["events"][0]["client"],client)
