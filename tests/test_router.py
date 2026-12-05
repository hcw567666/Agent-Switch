import json, tempfile, unittest, threading, urllib.request, urllib.error
from pathlib import Path
from unittest.mock import patch
import router, dashboard, integration
from http.server import ThreadingHTTPServer
class Tests(unittest.TestCase):
    def setUp(self):
        self.t=tempfile.TemporaryDirectory(); self.addCleanup(self.t.cleanup); p=Path(self.t.name); self.root=p/'repo'; self.root.mkdir(); (self.root/'main.py').write_text('print(42)'); self.p=patch.object(router,'HOME',p/'db'); self.p.start(); self.addCleanup(self.p.stop)
        router.save_provider({'id':'p','base_url':'https://example.org/v1','key':'private-key'}); router.grant('p',str(self.root));
        for name,level,price in [('tiny',1,.1),('qwen',2,.5),('deepseek',3,2)]: router.save_model({'id':name,'provider':'p','model_id':name,'capability':level,'input_price':price,'output_price':price*2})
    def r(self,l,**kw): return router.route(str(self.root),l,**kw)
    def test_tiers(self): self.assertEqual([self.r(i).get('model',self.r(i)['action']) for i in range(6)],['local','tiny','qwen','deepseek','native','parent'])
    def test_sensitive(self): self.assertEqual(self.r(2,sensitive=True)['action'],'parent')
    def test_no_auth(self): self.assertEqual(router.route(str(self.root.parent),1)['action'],'parent')
    def test_provider_change_revokes(self):
        router.save_provider({'id':'p','base_url':'https://new.example.org/v1'}); self.assertEqual(self.r(1)['action'],'parent'); self.assertEqual(router.provider('p')[1],'')
    def test_disabled_model(self):
        m=router.public_state()['models']; q=next(x for x in m if x['id']=='qwen'); router.save_model(dict(q,enabled=False)); self.assertEqual(self.r(2)['model'],'deepseek')
    def test_unknown_price(self):
        router.save_model({'id':'unknown','provider':'p','model_id':'x','capability':3}); self.assertEqual(self.r(3,model='unknown')['action'],'parent'); router.save_settings({'allow_unknown_price':True}); self.assertEqual(self.r(3,model='unknown')['model'],'unknown')
    def test_cost_not_capability(self):
        router.save_model({'id':'cheap3','provider':'p','model_id':'x','capability':3,'input_price':0,'output_price':0}); self.assertEqual(self.r(1)['model'],'cheap3'); router.save_settings({'prefer_cost':False}); self.assertEqual(self.r(1)['model'],'tiny')
    def test_native_no_api(self):
        with patch.object(router,'delegate') as d:
            self.assertEqual(router.dispatch(str(self.root),'task',4)['action'],'native'); d.assert_not_called()
    def test_mock_dispatch(self):
        reply={'status':'complete','usage_reported':{'prompt_tokens':1000,'completion_tokens':500,'total_tokens':1500},'requests_without_usage':0,'requests':1,'elapsed_seconds':1}
        with patch.object(router,'delegate',return_value=reply) as d:
            x=router.dispatch(str(self.root),'analyze code',2); self.assertEqual(x['model'],'qwen'); self.assertAlmostEqual(x['actual_estimated_usd'],.001); self.assertEqual(d.call_args.kwargs['cfg']['models'],{'qwen':'qwen'})
        self.assertNotIn('analyze code',json.dumps(router.public_state()))
    def test_real_worker_mock_api(self):
        class Mock:
            def __init__(self,*a): self.n=0
            def __enter__(self): return self
            def __exit__(self,*a): pass
            def chat(self,model,messages,tools):
                self.n+=1
                if self.n==1: return {'choices':[{'message':{'tool_calls':[{'id':'1','type':'function','function':{'name':'read_file','arguments':'{"path":"main.py"}'}}]}}],'usage':{'prompt_tokens':10,'completion_tokens':5,'total_tokens':15}}
                assert 'print(42)' in messages[-1]['content']; return {'choices':[{'message':{'content':'main.py:1'}}],'usage':{'prompt_tokens':20,'completion_tokens':5,'total_tokens':25}}
        with patch.object(router,'API',Mock): x=router.dispatch(str(self.root),'inspect',1,'explorer')
        self.assertEqual(x['result']['status'],'complete'); self.assertEqual(x['result']['tool_calls'],1); self.assertEqual(x['result']['usage_reported']['total_tokens'],40)
    def test_public_no_key(self): self.assertNotIn('private-key',json.dumps(router.public_state()))
    def test_http_session(self):
        server=ThreadingHTTPServer(('127.0.0.1',0),dashboard.Handler); t=threading.Thread(target=server.serve_forever,daemon=True); t.start()
        try:
            base=f'http://127.0.0.1:{server.server_port}'
            with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(base+'/api/state');
            self.assertEqual(e.exception.code,403)
            req=urllib.request.Request(base+'/api/state',headers={'X-Agent-Switch-Token':dashboard.TOKEN}); self.assertNotIn(b'private-key',urllib.request.urlopen(req).read())
            req=urllib.request.Request(base+'/api/state',headers={'X-Agent-Switch-Token':dashboard.TOKEN,'Origin':'https://evil.example'});
            with self.assertRaises(urllib.error.HTTPError): urllib.request.urlopen(req)
        finally: server.shutdown(); server.server_close(); t.join()
if __name__=='__main__': unittest.main()
