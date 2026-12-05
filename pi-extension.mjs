// Agent Switch extension
import {spawn} from "node:child_process";
import {createInterface} from "node:readline";
import {Type as T} from "typebox";

const command = /*COMMAND*/ [];

async function call(name, args, signal) {
  const child = spawn(command[0], command.slice(1), {
    windowsHide:true, signal, stdio:["pipe","pipe","ignore"]
  });
  const lines = createInterface({input:child.stdout});
  let failure;
  const fail = e => {failure=e; lines.close()};
  child.once("error",fail);
  child.stdin.on("error",fail);
  const timer = setTimeout(()=>child.kill(),420000);
  const send = message => child.stdin.write(JSON.stringify({jsonrpc:"2.0",...message})+"\n");
  try {
    send({id:1,method:"initialize",params:{protocolVersion:"2025-03-26",capabilities:{},clientInfo:{name:"pi-agent-switch",version:"1"}}});
    for await (const line of lines) {
      const msg=JSON.parse(line);
      if(msg.error) throw Error(msg.error.message);
      if(msg.id===1){
        send({method:"notifications/initialized"});
        send({id:2,method:"tools/call",params:{name,arguments:args}});
      } else if(msg.id===2){
        if(msg.result.isError) throw Error(msg.result.content[0]?.text || "Agent Switch failed");
        return {content:msg.result.content,details:msg.result.structuredContent ?? {}};
      }
    }
    throw failure ?? Error("Agent Switch stopped before returning a result");
  } finally {
    clearTimeout(timer);
    lines.close();
    child.stdin.end();
    child.kill();
  }
}

export default function(pi){
  const fields={
    difficulty:T.Integer({minimum:0,maximum:5}),
    role:T.Optional(T.String({description:"explorer, worker, reviewer, tester or docs"})),
    sensitive:T.Optional(T.Boolean()),model:T.Optional(T.String()),
    input_tokens:T.Optional(T.Integer({minimum:0})),output_tokens:T.Optional(T.Integer({minimum:0}))
  };
  const task={task:T.String(),...fields};
  for(const [name,description,parameters] of [
    ["model_catalog","List available models, project permissions and routing policy.",T.Object({})],
    ["preview_route","Check which worker would handle a task without calling a model.",T.Object(fields)],
    ["delegate_task","Delegate an independent read-only subtask. Use L1 for lookup, L2 for routine code and L3 for reasoning. Verify the result.",T.Object(task)],
    ["parallel_tasks","Delegate independent tasks in the current project.",T.Object({tasks:T.Array(T.Object(task),{minItems:1,maxItems:3})})]
  ]){
    pi.registerTool({
      name:"agent_switch_"+name,label:"Agent Switch / "+name,description,parameters,
      async execute(id,params,signal,update,ctx){
        return call(name,name==="model_catalog"?{}:{...params,workspace:ctx.cwd},signal);
      }
    });
  }
}
