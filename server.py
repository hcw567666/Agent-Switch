"""Agent Switch MCP entrypoint; runs independently of the dashboard."""
import asyncio, sys
from mcp.server.fastmcp import FastMCP
from router import public_state,route,dispatch,POOL,scoped
CLIENT = sys.argv[sys.argv.index("--client")+1] if "--client" in sys.argv else ""
mcp=FastMCP("agent_switch", instructions=(
    "For independent subtasks, use preview_route or delegate_task with the absolute project folder. "
    "Use L1 for lookup, L2 for routine coding, L3 for reasoning. Keep sensitive work in the parent. "
    "Verify worker results. Handle local and parent routes yourself. For native routes use your "
    "client's own subagent if available, otherwise continue in the parent."
))
@mcp.tool()
def model_catalog() -> dict:
    """List external model capabilities, prices, permissions and routing policy. A grant with root * covers all project folders."""
    return scoped(public_state(),CLIENT)
@mcp.tool()
def preview_route(workspace:str,difficulty:int,role:str='worker',input_tokens:int=8000,output_tokens:int=1500,sensitive:bool=False,model:str|None=None)->dict:
    """Preview a route without calling any provider. Difficulty: 0 deterministic, 1 mechanical, 2 routine, 3 reasoning, 4 complex native, 5 core parent. The parent assesses difficulty. Sensitive tasks never go to an external provider."""
    return route(workspace,difficulty,role,input_tokens,output_tokens,sensitive,model,client=CLIENT)
@mcp.tool()
async def delegate_task(workspace:str,task:str,difficulty:int,role:str='worker',input_tokens:int=8000,output_tokens:int=1500,sensitive:bool=False,model:str|None=None)->dict:
    """Use this for independent coding subtasks. Pass the absolute project directory. Prefer L1 for lookup, L2 for routine code, L3 for reasoning. The external worker reads files and suggests changes. Verify its result. For action=native the caller may spawn a native subagent; for local/parent use own tools. No native spawn is performed by MCP. Verify all findings. Roles: explorer, worker, reviewer, tester, docs."""
    from functools import partial
    return await asyncio.get_running_loop().run_in_executor(POOL,partial(dispatch,workspace,task,difficulty,role,input_tokens,output_tokens,sensitive,model,client=CLIENT))
@mcp.tool()
async def parallel_tasks(workspace:str,tasks:list[dict])->list[dict]:
    """Route independent tasks concurrently, each with task, difficulty, optional role, input_tokens, output_tokens, sensitive, model. Native/local/parent decisions return to caller without execution."""
    cap=public_state()['settings']['parallel']
    if not 1<=len(tasks)<=cap: return [{'action':'parent','reason':f'Batch must contain 1–{cap} tasks'}]
    keys={'task','difficulty','role','input_tokens','output_tokens','sensitive','model'}
    if any(not isinstance(t,dict) or not {'task','difficulty'}<=t.keys() or not t.keys()<=keys for t in tasks): return [{'action':'parent','reason':'Invalid task schema'}]
    loop=asyncio.get_running_loop()
    from functools import partial
    return await asyncio.gather(*(loop.run_in_executor(POOL,partial(dispatch,workspace,client=CLIENT,**t)) for t in tasks),return_exceptions=False)
if __name__=='__main__': mcp.run(transport='stdio')
