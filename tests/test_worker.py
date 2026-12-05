import json, tempfile, unittest, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from worker import Repo, choose_model, validate_url, delegate, root_for, APIError
class Fake:
    def __init__(self, responses): self.responses=iter(responses); self.messages=[]
    def __enter__(self): return self
    def __exit__(self,*a): pass
    def chat(self,model,msgs,tools): self.messages.append(json.loads(json.dumps(msgs))); return next(self.responses)
def reply(content='',tool_calls=None,reason='stop'):
    return {'choices':[{'message':{'content':content,'tool_calls':tool_calls},'finish_reason':reason}],'usage':{'prompt_tokens':8,'completion_tokens':2,'total_tokens':10}}
class WorkerTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(); self.root=Path(self.tmp.name).resolve(); (self.root/'main.py').write_text('def hello():\n    return 42\n'); (self.root/'.env').write_text('secret'); (self.root/'api_key.txt').write_text('secret'); self.cfg={'base_url':'https://example.com/v1','models':{'qwen':'qwen4-35b-a3b'},'allowed_roots':[str(self.root)]}
    def tearDown(self): self.tmp.cleanup()
    def test_path(self):
        r=Repo(self.root); self.assertEqual(list(r.files()),['main.py']); self.assertIn('return 42',r.run('read_file',{'path':'main.py'})); self.assertIn('rejected',r.run('read_file',{'path':'../main.py'})); self.assertIn('rejected',r.run('read_file',{'path':'.env'})); self.assertIn('rejected',r.run('read_file',{'path':'api_key.txt'}))
    def test_links(self):
        try: (self.root/'link.py').symlink_to(self.root/'main.py')
        except OSError: self.skipTest('Symlinks unavailable')
        self.assertIn('rejected',Repo(self.root).run('read_file',{'path':'link.py'}))
    def test_unapproved(self):
        self.assertEqual(delegate(str(self.root.parent),'test',cfg=self.cfg)['status'],'error')
    def test_detection(self):
        self.assertEqual(choose_model(['other','Qwen/Qwen4-35B-A3B']),'Qwen/Qwen4-35B-A3B'); self.assertIsNone(choose_model(['qwen4-35b-a3b-x','qwen4-35b-a3b-y'])); self.assertEqual(validate_url('https://example.com/v1/chat/completions'),'https://example.com/v1')
        with self.assertRaises(ValueError): validate_url('http://example.com/v1')
    def test_native_loop(self):
        calls=[{'id':'call1','type':'function','function':{'name':'read_file','arguments':'{"path":"main.py"}'}}]
        f=Fake([reply(tool_calls=calls,reason='tool_calls'),reply('main.py:2 returns 42')]); r=delegate(str(self.root),'Find hello',cfg=self.cfg,api_factory=lambda:f)
        self.assertEqual(r['status'],'complete'); self.assertEqual(r['usage_reported']['total_tokens'],20); self.assertIn('return 42',f.messages[1][-1]['content']); self.assertFalse(r['edits_applied'])
    def test_json_loop(self):
        self.cfg['tool_mode']='json'; f=Fake([reply('{"tool":"search_code","arguments":{"query":"hello"}}'),reply('{"final":"found"}')]); r=delegate(str(self.root),'Find hello',cfg=self.cfg,api_factory=lambda:f); self.assertEqual(r['answer'],'found'); self.assertIn('main.py:1',f.messages[1][-1]['content'])
    def test_round_limit(self):
        self.cfg['tool_mode']='json'; f=Fake([reply('{"tool":"list_files","arguments":{}}')]); r=delegate(str(self.root),'Find hello',max_rounds=1,cfg=self.cfg,api_factory=lambda:f); self.assertEqual(r['status'],'incomplete')
    def test_no_automatic_upgrade(self):
        f=Fake([]); f.chat=lambda *args: (_ for _ in ()).throw(APIError(429)); r=delegate(str(self.root),'Test',cfg=self.cfg,api_factory=lambda:f); self.assertEqual(r['requests'],1); self.assertIn('429',r['error'])
if __name__=='__main__': unittest.main()
