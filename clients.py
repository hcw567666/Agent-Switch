"""Per-client installers. Only an explicit dashboard action writes configuration."""
import json
import os
import re
import tempfile
from pathlib import Path
import integration

HOME = Path.home()
NAME = "agent_switch"
MARK = "# Agent Switch managed entry"
PI_MARK = "// Agent Switch extension"
TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|//[^\n]*|/\*[\s\S]*?\*/')


def plain(text):
    # Preserve offsets so JSONC comments and formatting survive insertion.
    clean = TOKEN.sub(lambda m: m[0] if m[0].startswith('"') else ' '*len(m[0]), text)
    return re.sub(r'"(?:\\.|[^"\\])*"|,(?=\s*[}\]])',
                  lambda m: ' ' if m[0] == ',' else m[0], clean)


def value_start(clean, pos, key):
    decoder=json.JSONDecoder()
    pos+=1
    while True:
        pos=re.compile(r"[\s,]*").match(clean,pos).end()
        field,pos=decoder.raw_decode(clean,pos)
        pos=re.compile(r"\s*:\s*").match(clean,pos).end()
        if field==key:
            return pos
        _,pos=decoder.raw_decode(clean,pos)


def insert(text, key, value):
    clean = plain(text)
    obj = json.loads(clean)
    if not isinstance(obj, dict):
        raise ValueError("配置顶层需要是对象")
    if key in obj and not isinstance(obj[key], dict):
        raise ValueError(f"{key} 需要是对象")
    current = obj.get(key, {})
    if NAME in current:
        if current[NAME] == value:
            return text
        field="args" if "args" in value else "command"
        previous=dict(value)
        previous[field]=value[field][:-2]
        if value[field][-2:-1]==["--client"] and current[NAME]==previous:
            pos=clean.index("{")
            for part in (key,NAME,field):
                pos=value_start(clean,pos,part)
            _,end=json.JSONDecoder().raw_decode(clean,pos)
            return text[:pos]+json.dumps(value[field],ensure_ascii=False)+text[end:]
        raise ValueError("已有同名配置，请先检查 agent_switch 的启动路径")
    if key not in obj:
        at = clean.index('{') + 1
        entry, occupied = {key: {NAME: value}}, bool(obj)
    else:
        pos=value_start(clean,clean.index("{"),key)
        at, entry, occupied = pos+1, {NAME: value}, bool(current)
    result = text[:at] + '\n' + json.dumps(entry, ensure_ascii=False, indent=2)[1:-1] + (',' if occupied else '') + text[at:]
    if json.loads(plain(result))[key][NAME] != value:
        raise ValueError("配置合并失败")
    return result


def targets():
    oc = Path(os.environ.get("OPENCODE_CONFIG_DIR", Path(os.environ.get("XDG_CONFIG_HOME", HOME/".config"))/"opencode"))
    ocfile = oc/"opencode.jsonc"
    if not ocfile.exists():
        ocfile = oc/"opencode.json"
    claude = Path(os.environ.get("CLAUDE_CONFIG_DIR", HOME))
    pi = Path(os.environ.get("PI_CODING_AGENT_DIR", HOME/".pi/agent"))
    dsh = Path(os.environ.get("DSH_HOME", HOME/".dsh"))
    return {
        "codex": ("Codex", integration.CODEX/"config.toml", "注册 MCP，更新 AGENTS.md，重启 Codex。"),
        "claude": ("Claude Code", claude/".claude.json", "写入用户级 MCP。重新打开 Claude Code，用 /mcp 查看。"),
        "antigravity": ("Google Antigravity", HOME/".gemini/config/mcp_config.json", "App、IDE 和 CLI 共用。刷新 MCP 列表或重启客户端。"),
        "opencode": ("OpenCode", ocfile, "写入本地 MCP。重启后用 opencode mcp list 查看。"),
        "pi": ("Pi · MCP", pi/"mcp.json", "执行 /reload，再用 /mcp 查看。旧版没有 MCP 时选扩展方式，两种选一种。"),
        "pi-extension": ("Pi · 旧版扩展", pi/"extensions/agent-switch.ts", "安装四个工具。回到 Pi 执行 /reload。"),
        **{"dsh-"+p: ("DeepSeek Harness · "+p, dsh/"profiles"/p/"cordis.patch.yml",
                      "添加 dsh-mcp-client。重启这个配置下的 Harness。")
           for p in ("desktop", "web")},
    }


def configured(key,path):
    client="pi" if key=="pi-extension" else key
    cmd,args=integration.command(client)
    try:
        text=path.read_text(encoding="utf-8-sig")
        if key=="codex":
            return integration.status().get("registered",False)
        if key.startswith("dsh-"):
            return patch_dsh(text,cmd,args)==text
        if key=="pi-extension":
            return text.startswith(PI_MARK) and json.dumps([cmd,*args],ensure_ascii=False) in text
        data=json.loads(plain(text))
        if key=="opencode":
            item=data["mcp"][NAME]
            return item.get("enabled",True) and item["command"]==[cmd,*args]
        item=data["mcpServers"][NAME]
        return not item.get("disabled",False) and (item["command"],item["args"])==(cmd,args)
    except (OSError,KeyError,ValueError,TypeError,AttributeError):
        return False


def catalog():
    cmd, args = integration.command()
    return dict(items=[dict(id=k,name=n,path=str(p),hint=h,configured=configured(k,p)) for k,(n,p,h) in targets().items()],
                config={"mcpServers":{NAME:dict(command=cmd,args=args)}})


def patch_dsh(old, cmd, args):
    block = MARK+'\n- id: agent-switch-mcp\n  name: "@deepseek-ai/dsh-mcp-client"\n  config:\n'
    for k,v in dict(serverName=NAME,transport="stdio",command=cmd,args=args).items():
        block += f"    {k}: {json.dumps(v,ensure_ascii=False)}\n"
    if args[-2:-1]==["--client"]:
        previous=block.replace("    args: "+json.dumps(args,ensure_ascii=False),"    args: "+json.dumps(args[:-2],ensure_ascii=False))
        if previous in old:
            return old.replace(previous,block,1)
    if block in old:
        return old
    if MARK in old or 'agent-switch-mcp' in old or re.search(r'serverName:\s*["\']?agent_switch\b',old):
        raise ValueError("已有同名 Harness 配置，请检查原条目")
    if old.strip() == '[]':
        old = ''
    body = re.sub(r'(?m)^\s*#.*$', '', old).strip()
    if body and (not body.startswith('- ') or re.search(r'(?m)^\.\.\.',body)):
        raise ValueError("该 Harness 配置不是补丁列表，请用通用 MCP 参数手动配置")
    return old.rstrip() + '\n' + block


def install(client):
    if client == "codex":
        return integration.register()
    if client not in targets():
        raise ValueError("请选择客户端")
    _, path, _ = targets()[client]
    cmd, args = integration.command("pi" if client=="pi-extension" else client)
    original = path.read_bytes() if path.exists() else None
    old = (original or b'').decode('utf-8-sig')
    if client.startswith('dsh-'):
        new = patch_dsh(old,cmd,args)
    elif client == 'pi-extension':
        if old and not old.startswith(PI_MARK):
            raise ValueError("已有同名 Pi 扩展")
        new = (integration.HERE/'pi-extension.mjs').read_text(encoding='utf8').replace(
            '/*COMMAND*/ []',json.dumps([cmd,*args],ensure_ascii=False))
    elif client == 'opencode':
        new = insert(old or '{}','mcp',dict(type='local',command=[cmd,*args],enabled=True,timeout=420000))
    else:
        new = insert(old or '{}','mcpServers',dict(type='stdio',command=cmd,args=args))
    if new != old:
        path.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
            f.write(new.encode('utf8'))
        tmp = Path(f.name)
        try:
            if (path.read_bytes() if path.exists() else None) != original:
                raise ValueError("配置刚刚发生变化，请重试")
            integration.backup(path)
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)
    return dict(ok=True,path=str(path))
