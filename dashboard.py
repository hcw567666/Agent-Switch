"""Loopback-only dashboard. Random session token, strict host/origin, no remote assets."""
import json,secrets,webbrowser,argparse
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit
import router,integration,clients
TOKEN=secrets.token_urlsafe(32); HERE=Path(__file__).resolve().parent
class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args): pass
    def send(self,status,data,content='application/json; charset=utf-8'):
        raw=data.encode('utf-8') if isinstance(data,str) else json.dumps(data,ensure_ascii=False).encode('utf-8')
        self.send_response(status); self.send_header('Content-Type',content); self.send_header('Content-Length',str(len(raw))); self.send_header('Cache-Control','no-store'); self.send_header('X-Content-Type-Options','nosniff'); self.send_header('Referrer-Policy','no-referrer'); self.send_header('X-Frame-Options','DENY'); self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"); self.end_headers(); self.wfile.write(raw)
    def host_ok(self): return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'
    def allowed(self):
        origin=self.headers.get('Origin'); return self.host_ok() and (not origin or origin==f'http://127.0.0.1:{self.server.server_port}') and secrets.compare_digest(self.headers.get('X-Agent-Switch-Token',''),TOKEN)
    def do_GET(self):
        if not self.host_ok(): return self.send(403,{'error':'Invalid host'})
        p=urlsplit(self.path).path
        if p in {"/icons/"+name+".svg" for name in ("claude","codex","antigravity","opencode","pi","deepseek")}:
            return self.send(200,(HERE/"desktop"/p[1:]).read_text(encoding="utf8"),"image/svg+xml")
        if p in ('/','/app.js','/style.css','/mark.svg'):
            names={'/mark.svg':('desktop/mark.svg','image/svg+xml'),'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css')}; f,ct=names[p]; return self.send(200,(HERE/f).read_text(encoding='utf-8'),ct+'; charset=utf-8')
        if not self.allowed(): return self.send(403,{'error':'Invalid session'})
        if p=='/api/state':
            try: return self.send(200,{**router.public_state(),'codex':integration.status(),'clients':clients.catalog()})
            except Exception: return self.send(500,{'error':'本地状态读取失败'})
        return self.send(404,{'error':'Not found'})
    def do_POST(self):
        if not self.allowed(): return self.send(403,{'error':'Invalid session'})
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=100000 or self.headers.get('Content-Type','').split(';')[0]!='application/json': raise ValueError('请求格式不正确')
            d=json.loads(self.rfile.read(n)); p=urlsplit(self.path).path; result={'ok':True}
            if p=='/api/provider': router.save_provider(d)
            elif p=='/api/model': router.save_model(d)
            elif p=='/api/settings': router.save_settings(d)
            elif p=='/api/grant': router.grant(d['provider'],d.get('root',''),d.get('remove',False),d.get('all_projects',False))
            elif p=='/api/delete': router.delete(d['kind'],d['id'])
            elif p=='/api/profile': result=router.save_profile(**d)
            elif p=='/api/preview': result=router.route(**d,preview_all=True)
            elif p=='/api/register': result=clients.install(d.get('client','codex'))
            elif p=='/api/discover': result=router.discover(d['id'])
            elif p=='/api/import-models': result=router.discover(d['id'],True)
            elif p=='/api/test':
                s=router.public_state(); m=next((m for m in s['models'] if m['id']==d['id']),None)
                if not m: raise ValueError('模型不存在')
                provider,key=router.provider(m['provider'])
                with router.API(provider['base_url'],key) as api: res=api.chat(m['model_id'],[{'role':'user','content':'Reply OK only.'}]); result={'ok':bool(res['choices'][0]['message'].get('content')),'usage':res.get('usage',{})}
            else: return self.send(404,{'error':'Not found'})
            return self.send(200,result)
        except (ValueError,KeyError,TypeError) as e: return self.send(400,{'error':str(e) if isinstance(e,ValueError) and not isinstance(e,json.JSONDecodeError) else '检查字段或请求格式'})
        except Exception as e:
            return self.send(502,{'error':str(e) if type(e).__name__=='APIError' else '操作失败：'+type(e).__name__})
def main():
    p=argparse.ArgumentParser(); p.add_argument('--port',type=int,default=0); p.add_argument('--no-browser',action='store_true'); a=p.parse_args(); server=ThreadingHTTPServer(('127.0.0.1',a.port),Handler); url=f'http://127.0.0.1:{server.server_port}/#{TOKEN}'; print('Agent Switch:',url,flush=True)
    if not a.no_browser: webbrowser.open(url)
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally: server.server_close()
if __name__=='__main__': main()
