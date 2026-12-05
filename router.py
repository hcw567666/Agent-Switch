"""Shared local configuration, routing, and external read-only worker execution."""
from __future__ import annotations
import os, sqlite3, json, math, re, time, uuid
from pathlib import Path
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import httpx
from worker import APIError, API, delegate, validate_url, ROLES
HOME=Path(os.environ.get('AGENT_SWITCH_HOME',str(Path.home()/'.agent-switch')))
DEFAULT={'native_at':4,'allow_unknown_price':False,'max_rounds':4,'parallel':3,'prefer_cost':True}
ROLES_LIST=list(ROLES)
ID=re.compile(r'^[a-zA-Z0-9_-]{1,64}$')
POOL=ThreadPoolExecutor(max_workers=3)

def valid_id(s):
    if not isinstance(s,str) or not ID.fullmatch(s): raise ValueError('ID 仅允许 1–64 个英文字母、数字、下划线或短横线')
    return s

def num(v,lo,hi):
    x=float(v)
    if not math.isfinite(x) or not lo<=x<=hi: raise ValueError('数值超出范围')
    return x

def integer(v,lo,hi):
    x=num(v,lo,hi)
    if x!=int(x): raise ValueError('需要整数')
    return int(x)

@contextmanager
def db():
    HOME.mkdir(parents=True,exist_ok=True,mode=0o700)
    p=HOME/'state.sqlite3'
    c=sqlite3.connect(p,timeout=15)
    if os.name!='nt': p.chmod(0o600)
    c.row_factory=sqlite3.Row
    try:
        c.executescript('''CREATE TABLE IF NOT EXISTS profiles(client TEXT PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS providers(id TEXT PRIMARY KEY, data TEXT NOT NULL, secret TEXT NOT NULL); CREATE TABLE IF NOT EXISTS models(id TEXT PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS grants(provider TEXT, root TEXT, PRIMARY KEY(provider,root)); CREATE TABLE IF NOT EXISTS settings(id INTEGER PRIMARY KEY, data TEXT NOT NULL); CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, ts REAL, data TEXT NOT NULL);''')
        with c: yield c
    finally: c.close()

def public_state():
    with db() as c:
        profiles={r['client']:json.loads(r['data']) for r in c.execute('SELECT * FROM profiles')}
        providers=[dict(json.loads(r['data']),has_key=bool(r['secret'])) for r in c.execute('SELECT data,secret FROM providers ORDER BY id')]
        models=[json.loads(r['data']) for r in c.execute('SELECT data FROM models ORDER BY id')]
        grants=[dict(r) for r in c.execute('SELECT provider,root FROM grants ORDER BY provider,root')]
        r=c.execute('SELECT data FROM settings WHERE id=1').fetchone(); settings={**DEFAULT,**(json.loads(r['data']) if r else {})}
        events=[dict(json.loads(r['data']),ts=r['ts']) for r in c.execute('SELECT ts,data FROM events ORDER BY ts DESC LIMIT 100')]
    return dict(profiles=profiles,providers=providers,models=models,grants=grants,settings=settings,events=events)

def save_provider(d):
    i=valid_id(d['id']); url=validate_url(d['base_url']); name=str(d.get('name') or i)[:100]
    with db() as c:
        old=c.execute('SELECT data,secret FROM providers WHERE id=?',(i,)).fetchone()
        raw=d.get("key","")
        if not isinstance(raw,str):
            raise ValueError("API Key 无效")
        k=raw.strip() or (old['secret'] if old and json.loads(old['data'])['base_url']==url else '')
        k=k.strip()
        if not isinstance(k,str) or len(k)>4096: raise ValueError('API Key 无效')
        if old and json.loads(old['data'])['base_url']!=url: c.execute('DELETE FROM grants WHERE provider=?',(i,))
        data=dict(id=i,name=name,base_url=url)
        c.execute('INSERT OR REPLACE INTO providers VALUES(?,?,?)',(i,json.dumps(data),k))

def provider(i):
    with db() as c: r=c.execute('SELECT data,secret FROM providers WHERE id=?',(valid_id(i),)).fetchone()
    if not r: raise ValueError('供应商不存在')
    return json.loads(r['data']),r['secret'].strip()

def discover(pid, import_models=False):
    source, key = provider(pid)
    try:
        with API(source["base_url"], key) as api:
            try:
                ids = api.models()
            except (httpx.TimeoutException,httpx.ConnectError):
                ids = api.models()
    except APIError as exc:
        reason = {
            401:"认证失败，请检查 API Key 和供应商地址是否匹配",
            403:"当前密钥没有读取模型列表的权限，请检查供应商设置",
            404:"找不到 /models，请检查 Base URL 是否需要带 /v1",
            429:"请求太频繁，请稍后再试",
        }.get(exc.status,"供应商未返回模型列表，请检查接口地址")
        raise ValueError(f"HTTP {exc.status} · {reason}") from None
    except httpx.TimeoutException:
        raise ValueError("读取模型列表超时，请稍后重试") from None
    except httpx.HTTPError:
        raise ValueError("连接失败，请检查供应商地址、网络和证书") from None
    except json.JSONDecodeError:
        raise ValueError("接口返回的不是 JSON，请检查 Base URL") from None
    if not import_models:
        return {"models":ids}
    added = 0
    with db() as c:
        c.execute("BEGIN IMMEDIATE")
        current=c.execute("SELECT data,secret FROM providers WHERE id=?",(pid,)).fetchone()
        if not current or json.loads(current["data"])["base_url"] != source["base_url"] or current["secret"].strip()!=key:
            raise ValueError("供应商配置已变化，请重新拉取")
        models=[json.loads(r["data"]) for r in c.execute("SELECT data FROM models")]
        known={m["model_id"] for m in models if m["provider"]==pid}
        used={m["id"] for m in models}
        for mid in ids:
            if mid in known:
                continue
            stem=re.sub(r"[^A-Za-z0-9_-]+","-",mid).strip("-")[:64] or "model"
            alias=stem
            n=1
            while alias in used:
                n+=1
                suffix=f"-{n}"
                alias=stem[:64-len(suffix)]+suffix
            model=dict(id=alias,provider=pid,model_id=mid,name=mid[:100],capability=2,
                       input_price=None,output_price=None,roles=ROLES_LIST,tool_mode="native",enabled=False)
            c.execute("INSERT INTO models VALUES(?,?)",(alias,json.dumps(model)))
            used.add(alias)
            known.add(mid)
            added+=1
    return dict(total=len(ids),added=added,existing=len(ids)-added)


def save_model(d):
    i=valid_id(d['id']); pid=valid_id(d['provider']); provider(pid)
    mid=str(d['model_id']).strip(); name=str(d.get('name') or mid)[:100]
    if not mid or len(mid)>300: raise ValueError('Model ID 无效')
    roles=d.get('roles',ROLES_LIST)
    if not isinstance(roles,list) or not roles or any(r not in ROLES for r in roles): raise ValueError('角色无效')
    mode=d.get('tool_mode','native')
    if mode not in ('native','json'): raise ValueError('工具模式无效')
    def price(k): return None if d.get(k) in ('',None) else num(d[k],0,100000)
    m=dict(id=i,provider=pid,model_id=mid,name=name,capability=integer(d.get('capability',2),1,3),input_price=price('input_price'),output_price=price('output_price'),roles=roles,tool_mode=mode,enabled=bool(d.get('enabled',True)))
    with db() as c: c.execute('INSERT OR REPLACE INTO models VALUES(?,?)',(i,json.dumps(m)))

def save_settings(d):
    s=dict(native_at=integer(d.get('native_at',4),2,4),max_rounds=integer(d.get('max_rounds',4),1,6),parallel=integer(d.get('parallel',3),1,3),allow_unknown_price=bool(d.get('allow_unknown_price',False)),prefer_cost=bool(d.get('prefer_cost',True)))
    with db() as c: c.execute('INSERT OR REPLACE INTO settings VALUES(1,?)',(json.dumps(s),))

ALL = "*"


def project_path(root):
    raw = Path(root).expanduser()
    if not raw.is_absolute() or not raw.is_dir():
        raise ValueError("需要存在的绝对项目路径")
    p = raw.resolve()
    home = Path.home().resolve()
    protected = [HOME.resolve(), Path(os.environ.get("CODEX_HOME", home/".codex")).resolve()]
    protected.extend(home / name for name in (
        ".codex", ".codex-external-workers", ".ssh", ".aws", ".claude", ".pi",
        ".dsh", ".config", ".gnupg", ".agents", ".gemini"))
    if p == Path(p.anchor) or p in (home,home/"AppData") or any(
        p.is_relative_to(d) or d.is_relative_to(p) for d in protected
    ):
        raise ValueError("请选择具体项目目录，系统根目录、用户目录和配置目录除外")
    return str(p)


def grant(pid, root, remove=False, all_projects=False):
    provider(pid)
    if all_projects is True:
        target = ALL
    elif remove:
        target = str(root)
    else:
        target = project_path(root)
    with db() as c:
        if remove:
            # Exact matches also cover deleted folders and the all-projects grant.
            delete_sql = "DELETE FROM grants WHERE provider=? AND root=?"
            removed = c.execute(delete_sql, (pid, target)).rowcount
            if not removed and target != ALL:
                # Match project_path() even when Windows supplied an 8.3 alias.
                path = Path(target).expanduser()
                if path.is_absolute():
                    c.execute(delete_sql, (pid, str(path.resolve())))
        else:
            c.execute('INSERT OR IGNORE INTO grants VALUES(?,?)', (pid,target))


def authorized(grants, root):
    return {g["provider"] for g in grants if g["root"] in (ALL, root)}


def delete(kind,i):
    valid_id(i)
    with db() as c:
        if kind=='model': c.execute('DELETE FROM models WHERE id=?',(i,))
        elif kind=='provider':
            for r in c.execute('SELECT id,data FROM models').fetchall():
                if json.loads(r['data'])['provider']==i: c.execute('DELETE FROM models WHERE id=?',(r['id'],))
            c.execute('DELETE FROM grants WHERE provider=?',(i,)); c.execute('DELETE FROM providers WHERE id=?',(i,))
        else: raise ValueError('未知类型')

def estimate(m,inp,out):
    if m['input_price'] is None or m['output_price'] is None: return None
    return (inp*m['input_price']+out*m['output_price'])/1e6

CLIENTS = ("claude", "codex", "antigravity", "opencode", "pi", "dsh-desktop", "dsh-web")


def save_profile(client, pool=None, pins=None, strategy="inherit"):
    if client not in CLIENTS or strategy not in ("inherit", "cost", "ability"):
        raise ValueError("客户端或调度策略无效")
    if pool is not None and not isinstance(pool, list):
        raise ValueError("请选择模型")
    if pins is None:
        pins = {}
    if not isinstance(pins, dict) or not set(pins) <= set("012345"):
        raise ValueError("任务等级应为 L0 到 L5")
    with db() as c:
        ids = {row["id"] for row in c.execute("SELECT id FROM models")}
        if pool is not None:
            if not all(isinstance(i,str) and i in ids for i in pool):
                raise ValueError("模型列表已变化，请重新选择")
            pool = sorted(set(pool))
        if not all(isinstance(i,str) and i in (ids if pool is None else pool) for i in pins.values()):
            raise ValueError("指定的模型必须在当前应用的模型池里")
        data = dict(pool=pool, pins=pins, strategy=strategy)
        c.execute("INSERT OR REPLACE INTO profiles VALUES(?,?)", (client,json.dumps(data)))
    return data


def scoped(state, client):
    if client and client not in CLIENTS:
        raise ValueError("未知客户端")
    profile = state.get("profiles",{}).get(client, {})
    pool = profile.get("pool")
    models = [m for m in state["models"] if pool is None or m["id"] in pool]
    settings = dict(state["settings"])
    if profile.get("strategy","inherit") != "inherit":
        settings["prefer_cost"] = profile["strategy"] == "cost"
    providers = {m["provider"] for m in models}
    return dict(client=client,models=models,settings=settings,pins=profile.get("pins",{}),
                grants=[g for g in state["grants"] if g["provider"] in providers])


def route(workspace,difficulty,role='worker',input_tokens=8000,output_tokens=1500,sensitive=False,model=None,state=None,*,preview_all=False,client=""):
    s=scoped(state if state is not None else public_state(),client); settings=s['settings']; level=integer(difficulty,0,5)
    if role not in ROLES: raise ValueError('未知任务角色')
    inp=integer(input_tokens,0,1000000); out=integer(output_tokens,0,1000000)
    pin=s["pins"].get(str(level))
    if sensitive: return dict(action="parent",reason="敏感任务由主智能体处理",difficulty=level)
    if not pin and level==0: return {'action':'local','reason':'确定性操作，优先普通工具','difficulty':level}
    if not pin and level==5: return {'action':'parent','reason':'敏感或核心任务由主智能体处理','difficulty':level}
    if not pin and level>=settings['native_at']: return {'action':'native','reason':'达到原生子智能体阈值','difficulty':level}
    try:
        root = ALL if preview_all and workspace == ALL else project_path(workspace)
    except (ValueError, OSError, RuntimeError) as exc:
        return dict(action="parent", reason=str(exc), difficulty=level)
    allowed = authorized(s["grants"], root)
    eligible=[]
    for m in s['models']:
        if not m["enabled"] or m["provider"] not in allowed or role not in m["roles"]:
            continue
        if pin:
            if m["id"] != pin:
                continue
        elif m["capability"] < level or (model and model != m["id"]):
            continue
        cost=estimate(m,inp,out)
        if not pin and cost is None and not settings['allow_unknown_price']: continue
        eligible.append((m,cost))
    if pin and not eligible: return dict(action="parent",reason=f"指定的 {pin} 不可用，请检查模型池、启用状态、角色和项目授权",difficulty=level)
    if not eligible: return {'action':'parent','reason':'没有已授权、启用、能力足够且满足价格规则的外部模型','difficulty':level}
    eligible.sort(key=lambda x: ((x[1] is None, x[1] or 0,x[0]['capability']) if settings['prefer_cost'] else (x[0]['capability'],x[1] is None,x[1] or 0),x[0]['id']))
    m,cost=eligible[0]
    return {'action':'external', "reason":("按当前应用的 L"+str(level)+" 指定模型执行" if pin else ("智能调度 · 费用优先" if settings["prefer_cost"] else "智能调度 · 能力匹配优先")),"pinned":bool(pin),'difficulty':level,'model':m['id'],'model_id':m['model_id'],'provider':m['provider'],'estimated_usd':cost,'candidate_count':len(eligible),'max_rounds':settings['max_rounds']}

def log(data):
    with db() as c:
        c.execute('INSERT INTO events VALUES(?,?,?)',(uuid.uuid4().hex,time.time(),json.dumps(data)))
        c.execute('DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY ts DESC LIMIT 1000)')

def dispatch(workspace,task,difficulty,role='worker',input_tokens=8000,output_tokens=1500,sensitive=False,model=None,*,client=""):
    s=public_state(); r=route(workspace,difficulty,role,input_tokens,output_tokens,sensitive,model,s,client=client)
    event={**r,"client":client,'role':role,'status':'routed'}
    if r['action']!='external': log(event); return r
    workspace=project_path(workspace)
    m=next(m for m in s['models'] if m['id']==r['model']); p,k=provider(m['provider'])
    # Recheck authorization after fetching provider, in case configuration changed.
    latest=public_state()
    check=route(workspace,difficulty,role,input_tokens,output_tokens,sensitive,model,latest,client=client)
    if check.get("model") != m["id"] or m not in latest["models"]:
        return dict(action="parent",reason="模型或调度规则已变化，请重新分配")
    if not any(x['id']==p['id'] and x['base_url']==p['base_url'] for x in latest['providers']) or p['id'] not in authorized(latest['grants'],workspace): return {'action':'parent','reason':'授权已变更，请重新调度'}
    cfg=dict(base_url=p['base_url'],models={m['id']:m['model_id']},allowed_roots=[str(Path(workspace).resolve())],tool_mode=m['tool_mode'])
    result=delegate(workspace,task,role,m['id'],r['max_rounds'],cfg=cfg,api_factory=lambda: API(p['base_url'],k))
    u=result.get('usage_reported',{}); cost=estimate(m,u['prompt_tokens'],u['completion_tokens']) if 'prompt_tokens' in u and 'completion_tokens' in u and not result.get('requests_without_usage') else None
    event.update(status=result['status'],usage=u,actual_estimated_usd=cost,elapsed_seconds=result.get('elapsed_seconds'),requests=result.get('requests'))
    log(event)
    return {**r,'result':result,'actual_estimated_usd':cost,'next_action':'verify_in_parent' if result['status']=='complete' else 'parent_or_native_review'}
