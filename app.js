"use strict";
const $ = (id) => document.getElementById(id);
let token = location.hash.slice(1);
if (token) {
  sessionStorage.setItem("agentSwitchToken", token);
  history.replaceState(null, "", "/");
} else token = sessionStorage.getItem("agentSwitchToken") || "";
let state = null,
  found = [],
  foundProvider = "",
  first = true;
const roles = {
  explorer: "探索",
  worker: "编码",
  reviewer: "审查",
  tester: "测试",
  docs: "文档",
};
const titles = {
  apps: ["应用", ""],
  overview: ["调度总览", ""],
  providers: ["API 供应商", ""],
  models: ["全部模型", ""],
  routing: ["调度策略", ""],
  access: ["项目授权", ""],
  logs: ["调用记录", ""],
  integration: ["客户端接入", ""],
};
function el(tag, text, cls) {
  const x = document.createElement(tag);
  if (text !== undefined) x.textContent = String(text);
  if (cls) x.className = cls;
  return x;
}
function button(text, fn, cls = "secondary") {
  const b = el("button", text, cls);
  b.type = "button";
  b.addEventListener("click", () => run(b, fn));
  return b;
}
function notice(text) {
  $("notice").hidden = false;
  $("notice").textContent = text;
}
async function api(path, data) {
  const opts = { headers: { "X-Agent-Switch-Token": token } };
  if (data !== undefined) {
    opts.method = "POST";
    opts.headers["Content-Type"] = "application/json";
    opts.body = JSON.stringify(data);
  }
  const r = await fetch("/api/" + path, opts);
  const x = await r.json();
  if (!r.ok) throw new Error(x.error || "操作失败");
  return x;
}
async function run(b, fn) {
  if (b) b.disabled = true;
  try {
    await fn();
  } catch (e) {
    notice("操作未完成：" + e.message);
  } finally {
    if (b) b.disabled = false;
  }
}
function page(p) {
  window.scrollTo(0, 0);
  document.querySelectorAll(".page").forEach((s) => (s.hidden = s.id !== p));
  document
    .querySelectorAll("nav button")
    .forEach((b) =>
      b.classList.toggle(
        "active",
        b.dataset.page === p &&
          (p !== "integration" || b.dataset.agent === activeAgent),
      ),
    );
  $("title").textContent = titles[p][0];
  $("subtitle").textContent = titles[p][1];
  if (p === "integration")
    $("title").replaceChildren(
      badge(activeAgent),
      document.createTextNode(agents[activeAgent]),
    );
}
document
  .querySelectorAll("[data-page]")
  .forEach((b) => b.addEventListener("click", () => page(b.dataset.page)));
$("refresh").onclick = () => run($("refresh"), refresh);
function formData(f) {
  const d = Object.fromEntries(new FormData(f));
  for (const x of f.querySelectorAll("input[type=checkbox][name]"))
    if (x.name !== "roles") d[x.name] = x.checked;
  return d;
}
function fill(f, d) {
  for (const [k, v] of Object.entries(d)) {
    const x = f.elements.namedItem(k);
    if (!x || k === "roles") continue;
    if (x.type === "checkbox") x.checked = !!v;
    else if (x instanceof HTMLElement) x.value = v ?? "";
  }
  if (d.roles)
    for (const x of f.querySelectorAll("[name=roles]"))
      x.checked = d.roles.includes(x.value);
}
function submit(id, fn) {
  const f = $(id);
  f.addEventListener("submit", (e) => {
    e.preventDefault();
    run(
      f.querySelector("button[type=submit]") || f.querySelector("button"),
      () => fn(formData(f), f),
    );
  });
}
function options(select, items) {
  const old = select.value;
  select.replaceChildren(
    ...items.map(([v, l]) => {
      const o = el("option", l);
      o.value = v;
      return o;
    }),
  );
  if (items.some((x) => x[0] === old)) select.value = old;
}
for (const [v, l] of Object.entries(roles)) {
  const label = el("label", undefined, "check"),
    x = el("input");
  x.type = "checkbox";
  x.name = "roles";
  x.value = v;
  x.defaultChecked = true;
  label.append(x, document.createTextNode(l));
  $("roleChecks").append(label);
}
options($("previewRole"), Object.entries(roles));
$("previewRole").value = "worker";
function entry(container, title, lines, buttons) {
  const a = el("div", undefined, "entry"),
    b = el("div"),
    c = el("div", undefined, "actions");
  b.append(el("h3", title), ...lines.map((x) => el("p", x)));
  c.append(...buttons);
  a.append(b, c);
  container.append(a);
}
function empty(container, text) {
  container.replaceChildren(el("div", text, "empty"));
}
function price(n) {
  return n == null ? "未知" : "$" + Number(n).toFixed(4);
}
function events(container, rows) {
  if (!rows.length)
    return empty(container, "还没有调用记录。接好客户端，派个任务试试。");
  const w = el("div", undefined, "tablewrap"),
    t = el("table"),
    h = el("tr");
  for (const v of [
    "时间",
    "应用",
    "难度",
    "执行者",
    "角色",
    "状态",
    "Tokens",
    "估算 USD",
  ])
    h.append(el("th", v));
  const head = el("thead");
  head.append(h);
  t.append(head);
  const body = el("tbody");
  for (const r of rows) {
    const tr = el("tr");
    for (const v of [
      new Date(r.ts * 1000).toLocaleString("zh-CN", { hour12: false }),
      agents[r.client] || "通用",
      "L" + r.difficulty,
      r.model ||
        { native: "原生子 Agent", parent: "主 Agent", local: "直接工具" }[
          r.action
        ] ||
        r.action,
      roles[r.role] || r.role,
      { complete: "已完成", routed: "已分流" }[r.status] || r.status,
      r.usage?.total_tokens?.toLocaleString() ?? "—",
      r.action === "external" ? price(r.actual_estimated_usd) : "—",
    ])
      tr.append(el("td", v));
    if (r.status === "complete")
      tr.cells[5].replaceChildren(el("span", "已完成", "success"));
    body.append(tr);
  }
  t.append(body);
  w.append(t);
  container.replaceChildren(w);
}
function render() {
  const s = state;
  let total = s.events.reduce((a, e) => a + (e.usage?.total_tokens || 0), 0),
    cost = s.events
      .filter((e) => e.actual_estimated_usd != null)
      .reduce((a, e) => a + e.actual_estimated_usd, 0);
  $("stats").replaceChildren(
    ...[
      ["供应商", s.providers.length, "本地配置"],
      ["启用模型", s.models.filter((m) => m.enabled).length, "外部模型池"],
      [
        "已报告 Tokens",
        s.events.some((e) => e.usage?.total_tokens != null)
          ? total.toLocaleString()
          : "—",
        "最近 100 条事件",
      ],
      [
        "估算费用 · USD",
        s.events.some((e) => e.actual_estimated_usd != null)
          ? price(cost)
          : "—",
        "最近 100 条 · 按模型单价计算",
      ],
    ].map(([a, b, c]) => {
      const x = el("div", undefined, "stat");
      const glyph = document.querySelector("nav .icon").cloneNode(true);
      glyph.firstElementChild.setAttribute(
        "d",
        {
          供应商: "M9 3v5m6-5v5M6 8h12v4a6 6 0 0 1-12 0zM12 18v4",
          启用模型: "M12 2l10 6-10 6L2 8zM2 12l10 6 10-6M2 16l10 6 10-6",
          "已报告 Tokens": "M3 19V9m6 10V4m6 15v-7m6 7V7",
          "估算费用 · USD":
            "M12 2v20m5-15c-2-4-10-3-10 1 0 5 10 3 10 8 0 4-8 5-10 1",
        }[a],
      );
      x.append(glyph);
      x.append(el("small", a), el("strong", b), el("span", c));
      return x;
    }),
  );
  initAgentMenus();
  syncPreview();
  events($("recent"), s.events.slice(0, 5));
  events($("eventList"), s.events);
  for (const f of [$("modelForm"), $("grantForm")])
    options(
      f.elements.provider,
      s.providers.map((p) => [p.id, p.name]),
    );
  options($("pullSource"), [
    ["", "全部供应商"],
    ...s.providers.map((v) => [v.id, v.name + " · " + v.id]),
  ]);
  const p = $("providerList");
  p.replaceChildren();
  if (!s.providers.length) empty(p, "暂无供应商。先添加 API 地址及密钥。");
  for (const v of s.providers)
    entry(
      p,
      v.name,
      [v.id + " · " + v.base_url, v.has_key ? "已配置密钥" : "无密钥"],
      [
        button(
          s.grants.some((g) => g.provider === v.id && g.root === "*")
            ? "撤销全部项目授权"
            : "授权全部项目",
          () => toggleAll(v.id),
        ),
        button("编辑", () => {
          fill($("providerForm"), { ...v, key: "" });
          $("providerForm").scrollIntoView();
        }),
        button("获取模型", async () => {
          $("discoverBox").hidden = true;
          const x = await api("discover", { id: v.id });
          found = x.models;
          foundProvider = v.id;
          $("discoverBox").hidden = false;
          $("modelFilter").value = "";
          renderFound();
          $("discoverBox").scrollIntoView();
          notice("获取到 " + found.length + " 个模型");
        }),
        button(
          "删除",
          async () => {
            if (confirm("删除供应商及关联模型、授权？")) {
              await api("delete", { kind: "provider", id: v.id });
              await refresh();
            }
          },
          "danger",
        ),
      ],
    );
  renderPool();
  const g = $("grantList");
  g.replaceChildren();
  if (!s.grants.length) empty(g, "还没授权项目。");
  for (const v of s.grants)
    entry(
      g,
      v.provider,
      [v.root === "*" ? "全部项目 · 包含以后新建的项目" : v.root],
      [
        button(
          "撤销",
          async () => {
            if (confirm("从下一次调用开始撤销授权？")) {
              await api("grant", { ...v, remove: true });
              await refresh();
            }
          },
          "danger",
        ),
      ],
    );
  if (first) {
    fill($("settingsForm"), {
      ...s.settings,
      prefer_cost: String(s.settings.prefer_cost),
    });
    first = false;
  }
  renderAgents();
  $("generic").textContent = JSON.stringify(s.clients.config, null, 2);
  const c = s.codex;
  $("codexStatus").replaceChildren(
    el("p", c.registered ? "MCP 已注册到当前安装路径" : "尚未注册当前安装路径"),
    el("p", c.guide ? "全局路由规则已写入" : "全局路由规则未写入"),
    ...(c.native_disabled
      ? [el("p", "原生子智能体已关闭，可在 Codex 设置里开启。")]
      : []),
    ...(c.legacy_server
      ? [el("p", "还在使用旧版 external_workers，可在 Codex 里停用。")]
      : []),
    ...(c.error ? [el("p", c.error)] : []),
  );
}
async function refresh() {
  state = await api("state");
  render();
}
function renderFound() {
  const q = $("modelFilter").value.toLowerCase(),
    x = $("discovered");
  x.replaceChildren();
  for (const id of found.filter((v) => v.toLowerCase().includes(q))) {
    entry(
      x,
      id,
      [],
      [
        button(
          state.models.some(
            (m) => m.provider === foundProvider && m.model_id === id,
          )
            ? "编辑已有模型"
            : "添加",
          () => {
            $("modelForm").reset();
            const existing = state.models.find(
              (m) => m.provider === foundProvider && m.model_id === id,
            );
            const stem = ("m_" + id.replace(/[^a-z0-9_-]/gi, "_")).slice(0, 54);
            let alias = stem,
              n = 1;
            while (state.models.some((m) => m.id === alias))
              alias = stem + "_" + ++n;
            fill(
              $("modelForm"),
              existing || {
                id: alias,
                provider: foundProvider,
                model_id: id,
                name: id,
              },
            );
            page("models");
            $("modelForm").scrollIntoView();
          },
        ),
      ],
    );
  }
  if (!x.children.length) empty(x, "没有匹配模型");
}
$("modelFilter").oninput = renderFound;
submit("providerForm", async (d, f) => {
  await api("provider", d);
  f.reset();
  await refresh();
  notice("供应商已保存");
});
submit("modelForm", async (d, f) => {
  d.roles = [...f.querySelectorAll("[name=roles]:checked")].map((x) => x.value);
  await api("model", d);
  f.reset();
  await refresh();
  notice("模型已保存");
});
submit("settingsForm", async (d) => {
  d.prefer_cost = d.prefer_cost === "true";
  await api("settings", d);
  await refresh();
  notice("策略已保存");
});
submit("grantForm", async (d, f) => {
  if (!d.consent) return;
  await api("grant", d);
  f.reset();
  await refresh();
  notice("项目授权已保存");
});
submit("previewForm", async (d) => {
  $("previewResult").textContent = JSON.stringify(
    await api("preview", d),
    null,
    2,
  );
});
async function toggleAll(provider, onlyAdd = false) {
  if (!provider) throw Error("先选一个供应商");
  const remove =
    !onlyAdd &&
    state.grants.some((g) => g.provider === provider && g.root === "*");
  if (
    !confirm(
      remove
        ? "撤销 " + provider + " 的全部项目授权？单独授权的目录会保留。"
        : "允许 " +
            provider +
            " 处理当前及以后所有项目的代码？每次任务可读取本次指定的项目目录。",
    )
  )
    return;
  await api("grant", { provider, all_projects: true, remove });
  await refresh();
  notice(remove ? "已撤销全部项目授权" : "已授权全部项目");
}
$("allowAll").onclick = () =>
  run($("allowAll"), () =>
    toggleAll($("grantForm").elements.provider.value, true),
  );
function showClient() {
  const item = state.clients.items.find((v) => v.id === target());
  $("connection").textContent = item.configured
    ? "已写入接入配置"
    : "接入 " + agents[activeAgent];
  $("clientHint").textContent = item.hint;
  $("clientPath").textContent = item.path;
  $("codexStatus").hidden = item.id !== "codex";
  $("register").textContent = item.configured ? "更新接入配置" : "接入";
}
$("client").onchange = showClient;
$("register").onclick = () =>
  run($("register"), async () => {
    const client = target();
    if (
      !confirm(
        "写入 " +
          $("clientPath").textContent +
          (client === "codex" ? " 和 AGENTS.md" : "") +
          "？",
      )
    )
      return;
    await api("register", { client });
    await refresh();
    notice("配置已写入。" + $("clientHint").textContent);
  });
page("apps");
run(null, refresh);
setInterval(() => {
  if (document.visibilityState === "visible")
    api("state")
      .then((s) => {
        state = s;
        render();
      })
      .catch(() => notice("连接中断，请检查本地服务并刷新。"));
}, 10000);
let level = 2,
  revision = 0;
const names = [
  "确定性操作",
  "简单提取",
  "常规编码",
  "逻辑推理",
  "复杂重构",
  "核心决策",
];
names.forEach((name, i) => {
  const b = button("L" + i, () => {
    level = i;
    return preview();
  });
  b.title = name;
  b.setAttribute("aria-label", "L" + i + " " + name);
  $("levels").append(b);
});
function syncPreview() {
  const roots = [...new Set(state.grants.map((g) => g.root))];
  const entries = roots.length
    ? roots.map((r) =>
        r === "*"
          ? [r, "全部项目 · 仅按通用授权试算"]
          : [r, r.split(/[\\/]/).pop() + " · " + r],
      )
    : [["", "尚未授权项目"]];
  if (JSON.stringify(entries) !== $("project").dataset.entries) {
    options($("project"), entries);
    $("project").dataset.entries = JSON.stringify(entries);
  }
  run(null, preview);
}
async function preview() {
  const id = ++revision,
    workspace = $("project").value;
  [...$("levels").children].forEach((b, i) =>
    b.setAttribute("aria-pressed", i === level),
  );
  let r;
  try {
    r = await api("preview", {
      workspace,
      difficulty: level,
      role: "worker",
      client: $("previewAgent").value,
    });
  } catch (e) {
    if (id !== revision) return;
    $("decision").textContent = "试算失败";
    $("why").textContent = e.message;
    document
      .querySelectorAll("[data-out]")
      .forEach((g) => g.classList.remove("on"));
    return;
  }
  if (id !== revision) return;
  document
    .querySelectorAll("[data-out]")
    .forEach((g) => g.classList.toggle("on", g.dataset.out === r.action));
  $("decision").textContent =
    names[level] +
    " → " +
    (r.model ||
      { local: "本地工具", native: "原生子智能体", parent: "主智能体" }[
        r.action
      ]);
  $("why").textContent =
    r.action === "external"
      ? (r.pinned ? "指定模型 · " : "智能调度 · ") +
        r.candidate_count +
        " 个候选 · 编码角色 · 单轮估算 " +
        price(r.estimated_usd)
      : !workspace && r.reason.includes("路径")
        ? "先添加供应商和模型，再授权项目，即可试算外部分流。"
        : r.reason;
}
$("project").onchange = preview;
$("detail").onclick = () => {
  page("routing");
  const f = $("previewForm");
  fill(f, {
    client: $("previewAgent").value,
    workspace: $("project").value,
    difficulty: level,
    role: "worker",
    input_tokens: 8000,
    output_tokens: 1500,
    sensitive: false,
  });
  f.scrollIntoView();
  f.requestSubmit();
};
$("notice").onclick = () => ($("notice").hidden = true);
$("notice").title = "点击关闭";
if (window.chrome?.webview) {
  const bridge = window.chrome.webview;
  const root = $("grantForm").elements.root;
  const pick = button("选择文件夹", () => bridge.postMessage("pick"));
  root.parentElement.after(pick);
  bridge.addEventListener("message", (e) => {
    if (typeof e.data === "string") root.value = e.data;
  });
}
const agents = {
  claude: "Claude Code",
  codex: "Codex",
  antigravity: "Antigravity",
  opencode: "OpenCode",
  pi: "Pi",
  "dsh-desktop": "Harness 桌面版",
  "dsh-web": "Harness 网页版",
};
let activeAgent = "codex",
  editorKey = "",
  drafts = new Map();
function badge(id) {
  const box = el("span", undefined, "agentBadge"),
    img = el("img");
  img.src = "/icons/" + (id.startsWith("dsh-") ? "deepseek" : id) + ".svg";
  img.alt = "";
  box.append(img);
  if (id.startsWith("dsh-")) {
    const symbol = el("small", id === "dsh-web" ? "◎" : "▣");
    box.append(symbol);
  }
  return box;
}
function target() {
  return activeAgent === "pi" ? $("client").value : activeAgent;
}
function openAgent(id) {
  activeAgent = id;
  editorKey = "";
  renderAgents();
  page("integration");
}
function initAgentMenus() {
  if ($("agentNav").children.length) return;
  for (const [id, name] of Object.entries(agents)) {
    const b = button(name, () => openAgent(id), "agentLink");
    b.prepend(badge(id));
    b.dataset.agent = id;
    b.dataset.page = "integration";
    $("agentNav").append(b);
  }
  const items = [["", "通用策略"], ...Object.entries(agents)];
  for (const id of ["previewAgent", "advancedAgent"]) options($(id), items);
  options($("client"), [
    ["pi", "MCP"],
    ["pi-extension", "旧版扩展"],
  ]);
  if (
    state.clients.items.find((x) => x.id === "pi-extension").configured &&
    !state.clients.items.find((x) => x.id === "pi").configured
  )
    $("client").value = "pi-extension";
}
function renderAgents() {
  $("profileForm").querySelector("[type=submit]").textContent = drafts.has(
    activeAgent,
  )
    ? "保存分配规则 · 未保存"
    : "保存分配规则";
  const rows = $("appRows");
  rows.replaceChildren();
  for (const [id, name] of Object.entries(agents)) {
    const profile = state.profiles[id] || {},
      count = Object.keys(profile.pins || {}).length;
    const ready = state.clients.items.some(
      (x) =>
        x.configured &&
        (x.id === id || (id === "pi" && x.id === "pi-extension")),
    );
    const row = button("", () => openAgent(id), "appRow"),
      title = el("span", undefined, "appName");
    title.append(
      badge(id),
      document.createTextNode(
        id.startsWith("dsh-") ? "DeepSeek " + name : name,
      ),
    );
    row.append(
      title,
      el(
        "span",
        profile.pool == null
          ? "全部模型"
          : "自选 " + profile.pool.length + " 个",
      ),
      el(
        "span",
        count ? count + " 级指定 · " + (6 - count) + " 级自动" : "智能调度",
      ),
      el("span", ready ? "已配置" : "待接入", ready ? "linked" : "unlinked"),
      el("span", "›", "chevron"),
    );
    rows.append(row);
  }
  $("piMode").hidden = activeAgent !== "pi";
  showClient();
  const saved = state.profiles[activeAgent] || {},
    key = JSON.stringify([
      activeAgent,
      saved,
      state.models,
      state.settings.native_at,
    ]);
  if (editorKey === key) return;
  editorKey = key;
  const d = drafts.get(activeAgent) || saved;
  $("strategy").value = d.strategy || "inherit";
  $("customPool").checked = d.pool != null;
  const choices = $("poolChoices");
  choices.replaceChildren();
  for (const m of state.models) {
    const l = el("label", undefined, "check modelChoice"),
      x = el("input");
    x.type = "checkbox";
    x.value = m.id;
    x.checked = d.pool == null || d.pool.includes(m.id);
    l.append(
      x,
      el("span", m.name),
      el(
        "small",
        m.provider +
          " / " +
          m.id +
          " · L" +
          m.capability +
          (m.enabled ? "" : " · 停用"),
      ),
    );
    choices.append(l);
  }
  if (!state.models.length)
    choices.append(el("p", "先在「全部模型」里添加模型。"));
  updateRules(d.pins || {});
}
function profileData() {
  const pool = $("customPool").checked
    ? [...$("poolChoices").querySelectorAll("input:checked")].map(
        (x) => x.value,
      )
    : null;
  const pins = {};
  for (const s of $("tierRules").querySelectorAll("select"))
    if (s.value) pins[s.dataset.level] = s.value;
  return { client: activeAgent, pool, pins, strategy: $("strategy").value };
}
function updateRules(pins) {
  const { pool } = profileData();
  $("poolChoices").hidden = pool === null && state.models.length > 0;
  const available = state.models.filter(
    (m) => pool === null || pool.includes(m.id),
  );
  const box = $("tierRules");
  box.replaceChildren();
  names.forEach((name, i) => {
    const row = el("label", undefined, "tierRule"),
      s = el("select");
    s.dataset.level = i;
    const fallback =
      i === 0
        ? "本地工具"
        : i === 5
          ? "主智能体"
          : i >= state.settings.native_at
            ? "原生子智能体"
            : "从模型池选择";
    const items = [
      ["", "智能调度 · " + fallback],
      ...available.map((m) => [
        m.id,
        m.name +
          (m.name === m.id ? "" : " · " + m.id) +
          (m.enabled ? "" : "（停用）"),
      ]),
    ];
    if (pins[i] && !items.some(([id]) => id === pins[i]))
      items.push([pins[i], "请重新选择 · " + pins[i] + " 已移出模型池"]);
    options(s, items);
    s.value = pins[i] || "";
    row.append(el("b", "L" + i), el("span", name), s);
    box.append(row);
  });
}
$("profileForm").onchange = (e) => {
  if (e.target.id === "customPool" || $("poolChoices").contains(e.target))
    updateRules(profileData().pins);
  drafts.set(activeAgent, profileData());
  $("profileForm").querySelector("[type=submit]").textContent =
    "保存分配规则 · 未保存";
};
$("resetPins").onclick = () => {
  updateRules({});
  $("profileForm").dispatchEvent(new Event("change"));
};
submit("profileForm", async () => {
  const data = profileData();
  await api("profile", data);
  if (JSON.stringify(drafts.get(data.client)) === JSON.stringify(data))
    drafts.delete(data.client);
  await refresh();
  notice(agents[data.client] + " 的规则已保存。");
});
$("previewAgent").onchange = preview;
$("tryProfile").onclick = () => {
  $("previewAgent").value = activeAgent;
  page("overview");
  preview();
};

function renderPool() {
  const s = state;
  const m = $("modelList");
  m.replaceChildren();
  const q = $("poolSearch").value.trim().toLowerCase();
  const matches = s.models.filter((v) =>
    [v.name, v.id, v.provider, v.model_id].some((x) =>
      x.toLowerCase().includes(q),
    ),
  );
  if (!matches.length)
    empty(
      m,
      q ? "没有匹配的模型" : "点上面的「一键拉取模型」，也可以手动添加。",
    );
  for (const v of matches)
    entry(
      m,
      v.name,
      [
        v.provider + " / " + v.model_id,
        "L" +
          v.capability +
          " · " +
          (v.enabled ? "启用" : "停用") +
          " · " +
          v.roles.map((r) => roles[r]).join("、"),
        "输入 " +
          price(v.input_price) +
          " / 输出 " +
          price(v.output_price) +
          " 每百万 tokens",
      ],
      [
        button("编辑", () => {
          fill($("modelForm"), v);
          $("modelForm").scrollIntoView();
        }),
        button(v.enabled ? "停用" : "启用", async () => {
          await api("model", { ...v, enabled: !v.enabled });
          await refresh();
        }),
        button("连通测试", async () => {
          if (confirm("发送一次真实 API 请求，可能收费。继续？")) {
            const x = await api("test", { id: v.id });
            notice(
              "测试 " +
                (x.ok ? "有返回" : "无文本返回") +
                " · usage: " +
                JSON.stringify(x.usage),
            );
          }
        }),
        button(
          "删除",
          async () => {
            if (confirm("删除模型？")) {
              await api("delete", { kind: "model", id: v.id });
              await refresh();
            }
          },
          "danger",
        ),
      ],
    );
}

$("poolSearch").oninput = renderPool;
$("manualModel").onclick = () => {
  $("modelForm").reset();
  $("modelForm").elements.id.focus();
};
$("pullModels").onclick = () =>
  run($("pullModels"), async () => {
    const id = $("pullSource").value;
    const queue = state.providers.filter((v) => !id || v.id === id);
    const report = $("pullReport"),
      btn = $("pullModels");
    report.replaceChildren();
    if (!queue.length) {
      report.textContent = "先在 API 供应商里添加地址和密钥。";
      return;
    }
    $("notice").hidden = true;
    $("pullSource").disabled = true;
    btn.textContent = "正在拉取…";
    const tasks = queue.map((v) => {
      const line = el("p", v.name + " · 等待拉取");
      report.append(line);
      return async () => {
        line.textContent = v.name + " · 正在拉取…";
        try {
          const r = await api("import-models", { id: v.id });
          line.textContent =
            v.name +
            " · 共 " +
            r.total +
            " 个，新增 " +
            r.added +
            " 个，已有 " +
            r.existing +
            " 个";
        } catch (e) {
          line.textContent = v.name + " · " + e.message;
          line.className = "pullError";
        }
      };
    });
    async function next() {
      while (tasks.length) await tasks.shift()();
    }
    try {
      await Promise.all(
        Array.from({ length: Math.min(3, tasks.length) }, next),
      );
      $("poolSearch").value = "";
      await refresh();
    } finally {
      $("pullSource").disabled = false;
      btn.textContent = "一键拉取模型";
    }
  });
