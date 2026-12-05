import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

import router


class Catalog(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != "/v1/models":
            return self.send_error(404)
        if self.headers.get("Authorization") != "Bearer test-key":
            return self.send_error(401)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"data":[{"id":i} for i in ["vendor/a","vendor-a","vendor/a"]]}).encode())


class Discovery(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        ctx = patch.object(router,"HOME",Path(tmp.name))
        ctx.start()
        self.addCleanup(ctx.stop)
        server = ThreadingHTTPServer(("127.0.0.1",0),Catalog)
        threading.Thread(target=server.serve_forever,daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f"http://127.0.0.1:{server.server_port}/v1"
        router.save_provider(dict(id="p",base_url=self.url,key="  test-key \n"))

    def test_saved_and_legacy_whitespace(self):
        self.assertEqual(router.provider("p")[1],"test-key")
        with router.db() as c:
            c.execute("UPDATE providers SET secret='  test-key  '")
        self.assertEqual(router.discover("p")["models"],["vendor/a","vendor-a"])

    def test_import_preserves_edits_and_separates_providers(self):
        router.save_model(dict(id="custom",provider="p",model_id="vendor/a",
                               capability=3,input_price=5,output_price=8,roles=["docs"]))
        original=router.public_state()["models"][0]
        self.assertEqual(router.discover("p",True)["added"],1)
        self.assertEqual(router.discover("p",True)["added"],0)
        router.save_provider(dict(id="q",base_url=self.url,key="test-key"))
        self.assertEqual(router.discover("q",True)["added"],2)
        models=router.public_state()["models"]
        self.assertIn(original,models)
        self.assertEqual(len(models),4)
        self.assertTrue(all(not m["enabled"] and m["input_price"] is None for m in models if m!=original))

    def test_auth_error(self):
        router.save_provider(dict(id="p",base_url=self.url,key="wrong"))
        with self.assertRaisesRegex(ValueError,"401"):
            router.discover("p",True)
        self.assertEqual(router.public_state()["models"],[])
