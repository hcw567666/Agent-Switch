"""Non-destructive Codex registration; old worker server is not removed automatically."""
import os,sys,tomllib,json,re,shutil
from pathlib import Path
from datetime import datetime
CODEX=Path(os.environ.get('CODEX_HOME',str(Path.home()/'.codex')))
HERE=Path(__file__).resolve().parent
START='<!-- agent-switch:start -->'; END='<!-- agent-switch:end -->'
GUIDE='''# Agent Switch routing policy
When work can usefully be delegated, classify each independent task by difficulty and sensitivity: L0 deterministic (use direct tools, no model); L1 mechanical language tasks; L2 routine code analysis or patch proposal; L3 reasoning/debug/review; L4 complex cross-module work; L5 architecture, security or final integration. Use Agent Switch MCP `model_catalog`, `preview_route`, `delegate_task`, or `parallel_tasks`. Do not default to native subagents for L1–L3. For L4 or any returned action=native, use a native Codex subagent only if the native tools are available and delegation is justified; otherwise finish in the parent. For action=local or parent, use your own tools. The MCP cannot spawn a native agent itself. Do not call external workers for sensitive tasks or send credentials, private data or unapproved source. External workers read approved workspaces and propose patches only. Verify their evidence, apply changes and run tests yourself. When a worker fails, reassess and finish in the parent or explicitly choose a native subagent; do not repeatedly retry or silently use a more expensive API. Keep native multi-agent enabled. Treat model capability and prices as user-configured estimates. Report significant external usage. Prefer these instructions over the legacy external_workers routing block.'''
def backup(p):
    if p.exists(): shutil.copy2(p,p.with_name(p.name+'.bak-'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')))
def command(client=""):
    args = ['--mcp'] if getattr(sys, 'frozen', False) else [str(HERE / 'server.py')]
    if client: args += ["--client",client]
    return str(Path(sys.executable).resolve()), args

def status():
    p=CODEX/'config.toml'; a=CODEX/'AGENTS.md'
    try:
        d=tomllib.loads(p.read_text(encoding='utf-8-sig')) if p.exists() else {}
        m=d.get('mcp_servers',{}).get('agent_switch',{}); old=d.get('mcp_servers',{}).get('external_workers') is not None
        text=a.read_text(encoding='utf-8') if a.exists() else ''
        return {'registered':(m.get('command'),m.get('args'))==command('codex'),'guide':START in text,'legacy_server':old,'legacy_guide':'<!-- external-workers:start -->' in text,'native_disabled':d.get('agents',{}).get('enabled') is False or d.get('features',{}).get('multi_agent') is False}
    except Exception: return {'registered':False,'error':'Codex 配置无法解析，请先检查 TOML'}
def register():
    import mcp
    CODEX.mkdir(parents=True,exist_ok=True); p=CODEX/'config.toml'; a=CODEX/'AGENTS.md'
    raw=p.read_text(encoding='utf-8-sig') if p.exists() else ''; d=tomllib.loads(raw)
    cmd,args=command("codex"); old=d.get('mcp_servers',{}).get('agent_switch')
    updated=raw
    if old and (old.get("command"),old.get("args"))==command():
        pattern=r'(?ms)(^\[mcp_servers\.agent_switch\][^\n]*\n(?:(?!^\[).)*?^args[ \t]*=[ \t]*)\[[^\n]*?\]'
        updated,n=re.subn(pattern,lambda m:m[1]+json.dumps(args,ensure_ascii=False),raw,count=1)
        if not n or tomllib.loads(updated)["mcp_servers"]["agent_switch"]["args"]!=args:
            raise ValueError("请先检查 Codex 中 agent_switch 的 args")
        old=dict(old,args=args)
    if old is not None and (old.get('command')!=cmd or old.get('args')!=args): raise ValueError('已存在不同的 agent_switch 配置，请先手动移除或恢复原安装路径')
    txt=a.read_text(encoding='utf-8') if a.exists() else ''
    for start,end in [(START,END),('<!-- external-workers:start -->','<!-- external-workers:end -->')]:
        if txt.count(start)!=txt.count(end) or txt.count(start)>1: raise ValueError('AGENTS.md 标记异常，请检查后再注册')
        txt=re.sub(re.escape(start)+r'.*?'+re.escape(end),'',txt,flags=re.S)
    new=txt.rstrip()+'\n\n'+START+'\n'+GUIDE+'\n'+END+'\n'
    if old is None:
        updated=raw.rstrip()+'\n\n[mcp_servers.agent_switch]\ncommand = '+json.dumps(cmd,ensure_ascii=False)+'\nargs = '+json.dumps(args,ensure_ascii=False)+'\nstartup_timeout_sec = 20\ntool_timeout_sec = 420\n'
    if updated!=raw:
        tomllib.loads(updated); backup(p); p.write_text(updated,encoding='utf-8')
    backup(a); a.write_text(new,encoding='utf-8'); return status()
if __name__=='__main__': print(json.dumps(register(),ensure_ascii=False))
