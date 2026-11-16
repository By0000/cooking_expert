const i18n = {
  generating: "生成中",
  send: "发送",
  me: "我",
  connecting: "连接中",
  connected: "已连接",
  disconnected: "已断开",
  connectError: "连接异常",
  backendError: "后端处理失败",
  wsOffline: "WebSocket 未连接，请稍后重试。",
  unchecked: "未检查",
  build: "构建",
  noFiles: "workspace/recipes 中暂无文件",
  filesFailed: "无法读取工作区文件",
  loadingDish: "正在读取菜品详情...",
  dishId: "菜品 ID",
  nodes: "节点",
  rels: "关系",
  tags: "标签",
  phase: "阶段",
  chain: "步骤链",
  unnamedStep: "未命名步骤",
  input: "输入",
  output: "输出",
  dishFailed: "读取菜品详情失败",
  uploaded: "已上传",
  queryRunning: "正在执行查询...",
  queryResult: "查询结果",
  queryFailed: "查询失败",
  cleared: "对话已清空。",
  buildPromptPrefix: "读取菜谱 ",
  buildPromptSuffix: " 并构建四层超图"
};

const state = { ws: null, sending: false, activeDish: null, reconnectTimer: null, activeTools: new Map(), knowledgeDishes: [], autoRecipeInitialized: false, autoRecipeBusy: false, autoRecipeOutput: "", autoInputs: [], autoSelectedInput: "", autoReviews: [], autoReviewDetails: {}, autoReviewEditing: "", autoRobotOutput: null, pendingAutoInput: "", uploadBusy: false };
const $ = id => document.getElementById(id);

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function timeNow() {
  return new Date().toLocaleTimeString("zh-CN", { hour12: false });
}

function renderMarkdown(raw) {
  if (!raw) return '<div class="typing"><span></span><span></span><span></span></div>';
  const blocks = [];
  let html = escapeHtml(raw).replace(/```([\s\S]*?)```/g, (_, code) => {
    const key = `@@CODE${blocks.length}@@`;
    blocks.push(`<pre><code>${code.trim()}</code></pre>`);
    return key;
  });
  html = html
    .replace(/^###\s+(.+)$/gm, "<h3>$1</h3>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/`([^`\n]+)`/g, "<code>$1</code>")
    .replace(/^\s*[-*]\s+(.+)$/gm, "<li>$1</li>")
    .replace(/(<li>.*<\/li>(?:\n|$))+/g, match => `<ul>${match}</ul>`)
    .replace(/\n{2,}/g, "</p><p>")
    .replace(/\n/g, "<br>");
  html = `<p>${html}</p>`
    .replace(/<p><\/p>/g, "")
    .replace(/<p>(<h3>)/g, "$1")
    .replace(/(<\/h3>)<\/p>/g, "$1")
    .replace(/<p>(<ul>)/g, "$1")
    .replace(/(<\/ul>)<\/p>/g, "$1");
  blocks.forEach((block, index) => {
    html = html.replace(`@@CODE${index}@@`, block);
  });
  return html;
}

function setConnection(connected, label) {
  $("wsDot").classList.toggle("on", connected);
  $("wsText").textContent = label;
}

function setSending(next) {
  state.sending = next;
  $("btn").disabled = next;
  $("btn").textContent = next ? i18n.generating : i18n.send;
}

function ensureWelcomeHidden() {
  const welcome = $("welcome");
  if (welcome) welcome.remove();
}

function scrollBottom() {
  $("msgs").scrollTop = $("msgs").scrollHeight;
}

function addMessage(role, text, streaming = false) {
  ensureWelcomeHidden();
  const row = document.createElement("div");
  row.className = `msg ${role}${streaming ? " streaming" : ""}`;
  if (role === "system") {
    row.innerHTML = `<div class="bubble">${escapeHtml(text)}</div>`;
  } else {
    const avatar = role === "user" ? i18n.me : "AI";
    const body = role === "user" ? escapeHtml(text).replace(/\n/g, "<br>") : renderMarkdown(text);
    row.innerHTML = `<div class="avatar">${avatar}</div><div class="bubble-wrap"><div class="bubble">${body}</div><div class="meta">${timeNow()}</div></div>`;
    row.querySelector(".bubble")._raw = role === "ai" ? text : "";
  }
  $("msgs").appendChild(row);
  scrollBottom();
  return row;
}

function getStreamingBubble() {
  let row = $("msgs").querySelector(".msg.ai.streaming");
  if (!row) row = addMessage("ai", "", true);
  return row.querySelector(".bubble");
}

function finishStreaming() {
  const row = $("msgs").querySelector(".msg.streaming");
  if (row) row.classList.remove("streaming");
}

function isLegacyToolChunk(text) {
  return /^\s*\[[^\]]+\]/.test(text || "");
}

function toolLabel(name) {
  const labels = {
    request_neo4j_switch_form: "请求数据库切换表单",
    switch_neo4j_database: "切换图数据库",
    check_neo4j_connection: "检查图数据库连接",
    query_neo4j: "执行 Cypher 查询",
    get_graph_stats: "读取图谱统计",
    read_recipe: "读取菜谱文件",
    list_recipes: "列出菜谱文件",
    list_dishes: "列出菜品",
    read_tags: "读取标签",
    read_phases: "读取阶段",
    read_abstracts: "读取抽象步骤",
    read_steps: "读取步骤",
    create_dish: "创建菜品",
    delete_dish: "删除菜谱",
    write_tags: "写入标签",
    write_phases: "写入阶段",
    write_abstracts: "写入抽象步骤",
    write_steps: "写入步骤",
    update_status_panel: "更新状态面板"
  };
  return labels[name] || name;
}

function toolSummary(input = {}) {
  if (!input || typeof input !== "object" || Object.keys(input).length === 0) return "无参数";
  if (input.cypher) return `cypher: ${String(input.cypher).replace(/\s+/g, " ").slice(0, 80)}`;
  const parts = Object.entries(redactSecret(input)).slice(0, 3).map(([key, value]) => {
    const rendered = typeof value === "object" ? JSON.stringify(value) : String(value);
    return `${key}=${rendered.slice(0, 36)}`;
  });
  return parts.join(" · ");
}

function safeJson(value) {
  return escapeHtml(JSON.stringify(value ?? {}, null, 2));
}

function addToolBubble(name, input = {}) {
  ensureWelcomeHidden();
  const id = `${name}:${Date.now()}:${Math.random().toString(16).slice(2)}`;
  const hasInput = input && typeof input === "object" && Object.keys(input).length > 0;
  const row = document.createElement("div");
  row.className = "tool-card";
  row.dataset.toolId = id;
  row.innerHTML = `
    <div class="tool-icon">⌁</div>
    <div class="tool-box">
      <button class="tool-head" type="button">
        <span class="tool-name">${escapeHtml(toolLabel(name))}</span>
        <span class="tool-summary">${escapeHtml(toolSummary(input))}</span>
        <span class="tool-state">执行中</span>
      </button>
      <div class="tool-body">
        <div class="tool-input">${hasInput ? `<strong>输入</strong><pre>${safeJson(input)}</pre>` : `<strong>输入</strong><div class="tool-empty">无参数</div>`}</div>
        <div class="tool-output"></div>
      </div>
    </div>`;
  row.querySelector(".tool-head").addEventListener("click", () => row.querySelector(".tool-box").classList.toggle("open"));
  $("msgs").appendChild(row);
  state.activeTools.set(name, row);
  scrollBottom();
  return row;
}

function updateToolBubble(name, result = {}) {
  const row = state.activeTools.get(name) || addToolBubble(name);
  const stateEl = row.querySelector(".tool-state");
  const outputEl = row.querySelector(".tool-output");
  const ok = isToolSuccess(name, result);
  const largeOutput = JSON.stringify(result ?? {}).length > 900;
  stateEl.textContent = ok ? (largeOutput ? "完成 · 已折叠" : "完成") : "失败";
  stateEl.classList.toggle("ok", ok);
  stateEl.classList.toggle("fail", !ok);

  if (result.form === "neo4j_switch" || result.form === "dynamic") {
    outputEl.innerHTML = renderDynamicForm(result);
    bindDynamicForm(row, result);
  } else {
    syncToolResultToSidebar(name, result);
    outputEl.innerHTML = `<strong>结果</strong><pre>${safeJson(redactSecret(result))}</pre>`;
    if (name === "switch_neo4j_database" && result && result.ok) loadNeo4jStatus();
  }
  row.querySelector(".tool-box").classList.toggle("open", !largeOutput || !ok);
  scrollBottom();
}

function syncToolResultToSidebar(name, result) {
  if (name === "update_status_panel" && result && typeof result === "object" && !Array.isArray(result) && !result.error) {
    renderStatusPanel(result);
  }
}

function isToolSuccess(name, result) {
  if (result && typeof result === "object" && Object.prototype.hasOwnProperty.call(result, "error")) {
    return false;
  }
  if ((name === "switch_neo4j_database" || name === "check_neo4j_connection") && result && typeof result === "object" && Object.prototype.hasOwnProperty.call(result, "ok")) {
    return Boolean(result.ok);
  }
  if (name === "delete_dish" && result && typeof result === "object" && result.status === "not_found") {
    return false;
  }
  return true;
}

function redactSecret(value) {
  if (!value || typeof value !== "object") return value;
  const copy = Array.isArray(value) ? [...value] : { ...value };
  for (const key of Object.keys(copy)) {
    if (/password|api_key|secret/i.test(key)) copy[key] = "******";
    else if (copy[key] && typeof copy[key] === "object") copy[key] = redactSecret(copy[key]);
  }
  return copy;
}

function normalizeFields(result) {
  if (result.form === "neo4j_switch") {
    const defaults = result.defaults || {};
    return [
      { name: "uri", label: "数据库地址", type: "text", placeholder: "bolt://localhost:7687 或 neo4j+s://...", default: defaults.uri || "", required: true },
      { name: "user", label: "用户名", type: "text", default: defaults.user || "neo4j", required: true },
      { name: "database", label: "数据库名", type: "text", default: defaults.database || "", required: false },
      { name: "password", label: "密码", type: "password", placeholder: "仅保存在本机密钥文件", required: true }
    ];
  }
  return Array.isArray(result.fields) ? result.fields : [];
}

function renderField(field) {
  const type = field.type || "text";
  const required = field.required ? "required" : "";
  const value = field.default ?? "";
  const help = field.help ? `<div class="form-note">${escapeHtml(field.help)}</div>` : "";
  const label = `<label class="field-label" for="field-${escapeHtml(field.name)}">${escapeHtml(field.label || field.name)}${field.required ? " *" : ""}</label>`;
  const common = `name="${escapeHtml(field.name)}" id="field-${escapeHtml(field.name)}" ${required}`;

  if (type === "textarea") {
    return `<div class="field">${label}<textarea ${common} placeholder="${escapeHtml(field.placeholder || "")}">${escapeHtml(value)}</textarea>${help}</div>`;
  }
  if (type === "select") {
    const options = (field.options || []).map(opt => {
      const optValue = opt.value ?? opt.label ?? "";
      const selected = String(optValue) === String(value) ? "selected" : "";
      return `<option value="${escapeHtml(optValue)}" ${selected}>${escapeHtml(opt.label ?? optValue)}</option>`;
    }).join("");
    return `<div class="field">${label}<select ${common}>${options}</select>${help}</div>`;
  }
  if (type === "radio") {
    const options = (field.options || []).map(opt => {
      const optValue = opt.value ?? opt.label ?? "";
      const checked = String(optValue) === String(value) ? "checked" : "";
      return `<label class="choice"><input type="radio" name="${escapeHtml(field.name)}" value="${escapeHtml(optValue)}" ${checked} ${required}>${escapeHtml(opt.label ?? optValue)}</label>`;
    }).join("");
    return `<div class="field">${label}<div class="choices">${options}</div>${help}</div>`;
  }
  if (type === "checkbox") {
    const selected = Array.isArray(value) ? value.map(String) : [];
    const options = (field.options || []).map(opt => {
      const optValue = opt.value ?? opt.label ?? "";
      const checked = selected.includes(String(optValue)) ? "checked" : "";
      return `<label class="choice"><input type="checkbox" name="${escapeHtml(field.name)}" value="${escapeHtml(optValue)}" ${checked}>${escapeHtml(opt.label ?? optValue)}</label>`;
    }).join("");
    return `<div class="field">${label}<div class="choices">${options}</div>${help}</div>`;
  }
  if (type === "boolean") {
    return `<div class="field"><label class="choice"><input type="checkbox" name="${escapeHtml(field.name)}" value="true" ${value ? "checked" : ""}>${escapeHtml(field.label || field.name)}</label>${help}</div>`;
  }
  const htmlType = type === "number" || type === "password" ? type : "text";
  const autocomplete = htmlType === "password" ? "new-password" : "off";
  return `<div class="field">${label}<input ${common} type="${htmlType}" placeholder="${escapeHtml(field.placeholder || "")}" value="${escapeHtml(value)}" autocomplete="${autocomplete}">${help}</div>`;
}

function renderDynamicForm(result) {
  const fields = normalizeFields(result);
  const action = result.action || (result.form === "neo4j_switch" ? "switch_neo4j_database" : "collect_user_input");
  return `
    <form class="tool-form dynamic-form" data-action="${escapeHtml(action)}">
      <p>${escapeHtml(result.message || "请补充以下信息。")}</p>
      ${fields.map(renderField).join("")}
      <div class="form-actions"><button class="btn primary" type="submit">${escapeHtml(result.submit_label || "提交")}</button></div>
    </form>`;
}

function bindDynamicForm(row, result) {
  const form = row.querySelector(".dynamic-form");
  if (!form) return;
  form.addEventListener("submit", event => {
    event.preventDefault();
    const formData = new FormData(form);
    const data = {};
    for (const [key, value] of formData.entries()) {
      if (Object.prototype.hasOwnProperty.call(data, key)) {
        data[key] = Array.isArray(data[key]) ? [...data[key], value] : [data[key], value];
      } else {
        data[key] = value;
      }
    }
    for (const field of normalizeFields(result)) {
      if (field.type === "boolean" && !Object.prototype.hasOwnProperty.call(data, field.name)) data[field.name] = false;
    }
    data.timeout = 5;
    const action = form.dataset.action || "collect_user_input";
    addMessage("user", "已提交表单。");
    setSending(true);
    state.ws.send(JSON.stringify({ type: "form_submit", action, data }));
  }, { once: true });
}

function renderStatusPanel(data) {
  if (!data || !data.uri) {
    $("dbStatus").textContent = i18n.unchecked;
    $("statusPanel").innerHTML = `<div class="empty">等待 AI 更新连接信息</div>`;
    return;
  }
  $("dbStatus").textContent = "已连接";
  const linkHtml = data.browser_url
    ? `<a class="neo4j-link" href="${escapeHtml(data.browser_url)}" target="_blank" rel="noopener noreferrer"><svg width="14" height="14" viewBox="0 0 12 12" fill="none"><path d="M9.5 6.5h-7M6.5 3.5l-3 3 3 3" stroke="currentColor" stroke-width="1.2" stroke-linecap="round" stroke-linejoin="round"/><path d="M7 1h3.5v3.5M11.5 1L7 5.5" stroke="currentColor" stroke-width="1" stroke-linecap="round" stroke-linejoin="round"/></svg>打开 Neo4j Browser</a>`
    : "";
  const hostPort = data.uri.replace(/^(?:bolt|neo4j\S*):\/\//, "");
  $("statusPanel").innerHTML = `
    ${linkHtml}
    <div class="conn-info">
      <div class="conn-row"><span class="conn-label">URI</span><span class="conn-val">${escapeHtml(data.uri)}</span></div>
      <div class="conn-row"><span class="conn-label">用户</span><span class="conn-val">${escapeHtml(data.user)}</span></div>
      <div class="conn-row"><span class="conn-label">密码</span><span class="conn-val">${escapeHtml(data.password || "已保存于本机密钥文件")}</span></div>
      <div class="conn-row"><span class="conn-label">数据库</span><span class="conn-val">${escapeHtml(data.database)}</span></div>
    </div>
    <div class="conn-tutorial">
      <div class="conn-tutorial-title">连接教程</div>
      <div class="conn-step"><span class="conn-step-num">1</span><span>点击上方链接打开 Neo4j Browser</span></div>
      <div class="conn-step"><span class="conn-step-num">2</span><span>连接方式选择 <code>bolt://</code></span></div>
      <div class="conn-step"><span class="conn-step-num">3</span><span>URL 填写 <code>${escapeHtml(data.uri)}</code></span></div>
      <div class="conn-step"><span class="conn-step-num">4</span><span>用户名 <code>${escapeHtml(data.user)}</code>，密码使用本机密钥文件中的配置</span></div>
    </div>`;
}

function connect() {
  clearTimeout(state.reconnectTimer);
  setConnection(false, i18n.connecting);
  const protocol = location.protocol === "https:" ? "wss" : "ws";
  state.ws = new WebSocket(`${protocol}://${location.host}/ws`);
  state.ws.onopen = () => setConnection(true, i18n.connected);
  state.ws.onclose = () => {
    setConnection(false, i18n.disconnected);
    state.reconnectTimer = setTimeout(connect, 1800);
  };
  state.ws.onerror = () => setConnection(false, i18n.connectError);
  state.ws.onmessage = event => {
    const msg = JSON.parse(event.data);
    if (msg.type === "start") {
      setSending(true);
      return;
    }
    if (msg.type === "chunk") {
      if (isLegacyToolChunk(msg.content)) return;
      setSending(true);
      const bubble = getStreamingBubble();
      bubble._raw = (bubble._raw || "") + msg.content;
      bubble.innerHTML = renderMarkdown(bubble._raw);
      scrollBottom();
      return;
    }
    if (msg.type === "tool_start") {
      finishStreaming();
      addToolBubble(msg.name, msg.input || {});
      return;
    }
    if (msg.type === "tool") {
      finishStreaming();
      updateToolBubble(msg.name, msg.result || {});
      return;
    }
    if (msg.type === "text") {
      finishStreaming();
      addMessage("ai", msg.content || "");
      return;
    }
    if (msg.type === "done") {
      finishStreaming();
      setSending(false);
      loadRecipes();
      return;
    }
    if (msg.type === "error") {
      finishStreaming();
      setSending(false);
      addMessage("system", msg.content || i18n.backendError);
    }
  };
}

function send(text) {
  const content = text.trim();
  if (!content || state.sending) return;
  addMessage("user", content);
  if (state.ws && state.ws.readyState === WebSocket.OPEN) {
    state.ws.send(JSON.stringify({ content }));
    setSending(true);
  } else {
    addMessage("system", i18n.wsOffline);
  }
  $("inp").value = "";
  autoResize($("inp"));
}

function autoResize(el) {
  el.style.height = "auto";
  el.style.height = Math.min(el.scrollHeight, 150) + "px";
}

async function fetchJson(url, options) {
  const response = await fetch(url, options);
  if (!response.ok) {
    let detail = "";
    try {
      const payload = await response.json();
      detail = payload.detail || payload.message || "";
    } catch {
      detail = await response.text().catch(() => "");
    }
    throw new Error(detail || `${response.status} ${response.statusText}`);
  }
  return response.json();
}

async function refreshData() {
  await Promise.allSettled([loadRecipes(), loadNeo4jStatus(), loadKnowledgeExports()]);
}

async function loadNeo4jStatus() {
  try {
    const data = await fetchJson("/api/neo4j/status");
    if (data.uri) renderStatusPanel(data);
  } catch {
    // ignore — AI tool will update later
  }
}

async function loadRecipes() {
  try {
    const recipes = await fetchJson("/api/recipes");
    $("fileCount").textContent = recipes.length;
    $("recipeList").innerHTML = recipes.length ? recipes.map(file =>
      `<div class="file-item"><div class="file-name" title="${escapeHtml(file.name)}">${escapeHtml(file.name)}</div><button class="mini-btn" type="button" data-build="${escapeHtml(file.name)}">${i18n.build}</button></div>`
    ).join("") : `<div class="empty">${i18n.noFiles}</div>`;
  } catch {
    $("recipeList").innerHTML = `<div class="empty">${i18n.filesFailed}</div>`;
  }
}

async function loadKnowledgeDishes() {
  const button = $("loadKbBtn");
  const oldLabel = button.textContent;
  button.disabled = true;
  button.textContent = "读取中";
  $("knowledgeDishList").innerHTML = `<div class="empty">正在读取 Neo4j 菜品...</div>`;
  try {
    const dishes = await fetchJson("/api/knowledge/dishes");
    state.knowledgeDishes = Array.isArray(dishes) ? dishes : [];
    $("knowledgeDishList").innerHTML = state.knowledgeDishes.length ? state.knowledgeDishes.map(dish => {
      const name = dish.name || dish.id || "未命名菜品";
      return `<div class="file-item"><button class="file-name mini-link" type="button" data-show-dish="${escapeHtml(dish.id)}" data-dish-name="${escapeHtml(name)}" title="${escapeHtml(name)}">${escapeHtml(name)}</button><button class="mini-btn" type="button" data-export-kb="${escapeHtml(dish.id)}">导出HTML</button></div>`;
    }).join("") : `<div class="empty">Neo4j 中暂无菜品</div>`;
  } catch (error) {
    $("knowledgeDishList").innerHTML = `<div class="empty">读取菜品失败：${escapeHtml(error.message)}</div>`;
  } finally {
    button.disabled = false;
    button.textContent = oldLabel;
  }
}

async function loadKnowledgeExports() {
  const list = $("knowledgeExportList");
  if (!list) return;
  try {
    const files = await fetchJson("/api/knowledge/exports");
    list.innerHTML = files.length ? files.slice(0, 8).map(file =>
      `<div class="file-item"><a class="file-name" href="${escapeHtml(file.url)}" target="_blank" rel="noopener noreferrer" title="${escapeHtml(file.name)}">${escapeHtml(file.name)}</a><span class="file-meta">${escapeHtml(file.updated_at || "")}</span></div>`
    ).join("") : `<div class="empty">暂无导出 HTML</div>`;
  } catch {
    list.innerHTML = `<div class="empty">无法读取导出目录</div>`;
  }
}

async function exportKnowledge(dishId = "") {
  const target = dishId ? "当前菜谱" : "全部菜谱";
  const buttons = [...document.querySelectorAll("#exportAllKbBtn,[data-export-kb]")];
  const clicked = dishId
    ? document.querySelector(`[data-export-kb="${CSS.escape(dishId)}"]`)
    : $("exportAllKbBtn");
  const oldLabel = clicked ? clicked.textContent : "";
  buttons.forEach(button => button.disabled = true);
  if (clicked) clicked.textContent = "导出中";
  $("detail").innerHTML = `<div class="empty">正在导出${target} HTML...</div>`;
  try {
    const data = await fetchJson("/api/knowledge/export", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(dishId ? { dish_id: dishId } : {})
    });
    await loadKnowledgeExports();
    const links = (data.files || []).map(file =>
      `<a class="neo4j-link" href="${escapeHtml(file.url)}" target="_blank" rel="noopener noreferrer">打开 ${escapeHtml(file.name)}</a>`
    ).join("");
    $("detail").innerHTML = `<div class="panel-card"><h3>知识库 HTML 导出完成</h3><div class="kv"><span>菜谱数</span><b>${escapeHtml(data.exported)}</b></div>${links || `<div class="empty">没有生成文件</div>`}</div>`;
    toast("知识库 HTML 已导出");
  } catch (error) {
    $("detail").innerHTML = `<div class="empty">导出失败：${escapeHtml(error.message)}</div>`;
  } finally {
    buttons.forEach(button => button.disabled = false);
    if (clicked) clicked.textContent = oldLabel;
  }
}

async function showDish(id, name) {
  state.activeDish = id;
  $("detail").innerHTML = `<div class="empty">${i18n.loadingDish}</div>`;
  try {
    const [graph, chain] = await Promise.all([
      fetchJson(`/api/dishes/${encodeURIComponent(id)}`),
      fetchJson(`/api/dishes/${encodeURIComponent(id)}/chain`)
    ]);
    const nodes = graph.nodes || [];
    const tags = nodes.filter(node => node.group === i18n.tags);
    const phases = nodes.filter(node => node.group === i18n.phase);
    let html = `<div class="panel-card"><h3>${escapeHtml(name || id)}</h3><div class="kv"><span>${i18n.dishId}</span><b>${escapeHtml(id)}</b></div><div class="kv"><span>${i18n.nodes}</span><b>${escapeHtml(nodes.length)}</b></div><div class="kv"><span>${i18n.rels}</span><b>${escapeHtml((graph.edges || graph.links || []).length)}</b></div></div>`;
    if (tags.length) html += `<div class="panel-card"><h3>${i18n.tags}</h3><div class="tags">${tags.map(tag => `<span class="tag">${escapeHtml(tag.label || tag.name || tag.id)}</span>`).join("")}</div></div>`;
    if (phases.length) html += `<div class="panel-card"><h3>${i18n.phase}</h3>${phases.map(phase => `<div class="kv"><span>${i18n.phase}</span><b>${escapeHtml(phase.label || phase.name || phase.id)}</b></div>`).join("")}</div>`;
    if (chain && chain.length) html += `<div class="panel-card"><h3>${i18n.chain}</h3><div class="chain">${chain.map(step => `<div class="chain-step"><strong>${escapeHtml(step.step_name || step.operation || i18n.unnamedStep)}</strong><span>${i18n.phase}: ${escapeHtml(step.phase || "-")}</span><span>${i18n.input}: ${escapeHtml(step.input_state || "-")}</span><span>${i18n.output}: ${escapeHtml(step.output_state || "-")}</span></div>`).join("")}</div></div>`;
    $("detail").innerHTML = html;
    if (window.matchMedia("(max-width: 1180px)").matches) $("panel").classList.add("open");
  } catch {
    $("detail").innerHTML = `<div class="empty">${i18n.dishFailed}</div>`;
  }
}

async function uploadFile(file) {
  const suffix = file.name.toLowerCase().split(".").pop();
  if (!["txt", "md", "json"].includes(suffix)) {
    toast(`不支持的文件类型：${file.name}`);
    return;
  }
  if (state.uploadBusy) return;
  state.uploadBusy = true;
  const upload = $("upload");
  const label = $("uploadLabel");
  const status = $("uploadStatus");
  upload.classList.add("processing");
  label.textContent = `正在上传 ${file.name}…`;
  status.className = "upload-status show";
    status.textContent = "正在调用 LLM 精细化菜谱…";

  const form = new FormData();
  form.append("file", file);
  try {
    const result = await fetchJson("/api/recipes/upload", { method: "POST", body: form });
    status.className = "upload-status show ok";
    const refinedName = result.refined_filename || result.input_filename || file.name;
    status.innerHTML = result.status === "refined"
      ? `已完成精细化：<b>${escapeHtml(refinedName)}</b><br><button class="mini-btn" type="button" data-upload-start="${escapeHtml(refinedName)}">前往流水线生成图谱</button>`
      : `精细化失败：<b>${escapeHtml(result.failure?.error_message || result.stage || "请查看失败队列")}</b>`;
    toast(result.status === "refined" ? `${file.name} 已完成精细化` : `${file.name} 精细化失败`);
    await refreshData();
    if (state.autoRecipeInitialized) await loadAutoOverview(false);
  } catch (error) {
    status.className = "upload-status show fail";
    status.textContent = `处理失败：${error.message}`;
    toast(`${file.name} 处理失败`);
  } finally {
    state.uploadBusy = false;
    upload.classList.remove("processing");
    label.textContent = "点击或拖拽 JSON / MD / TXT 文件";
  }
}

async function runCypher() {
  const cypher = $("cypher").value.trim();
  if (!cypher) return;
  $("detail").innerHTML = `<div class="empty">${i18n.queryRunning}</div>`;
  try {
    const data = await fetchJson("/api/query", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ cypher })
    });
    $("detail").innerHTML = `<div class="panel-card"><h3>${i18n.queryResult}</h3><pre>${escapeHtml(JSON.stringify(data, null, 2))}</pre></div>`;
  } catch (error) {
    $("detail").innerHTML = `<div class="empty">${i18n.queryFailed}: ${escapeHtml(error.message)}</div>`;
  }
}

function toast(message) {
  const node = document.createElement("div");
  node.className = "toast";
  node.textContent = message;
  document.body.appendChild(node);
  setTimeout(() => node.remove(), 2200);
}

$("btn").addEventListener("click", () => send($("inp").value));
$("clearBtn").addEventListener("click", () => {
  $("msgs").innerHTML = "";
  addMessage("system", i18n.cleared);
});
$("panelBtn").addEventListener("click", () => $("panel").classList.toggle("open"));
$("queryBtn").addEventListener("click", runCypher);
$("loadKbBtn").addEventListener("click", loadKnowledgeDishes);
$("exportAllKbBtn").addEventListener("click", () => exportKnowledge(""));
$("inp").addEventListener("input", event => autoResize(event.target));
$("inp").addEventListener("keydown", event => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    send(event.target.value);
  }
});
$("recipeList").addEventListener("click", event => {
  const button = event.target.closest("[data-build]");
  if (button) send(`${i18n.buildPromptPrefix}${button.dataset.build}${i18n.buildPromptSuffix}`);
});
$("knowledgeDishList").addEventListener("click", event => {
  const exportButton = event.target.closest("[data-export-kb]");
  if (exportButton) {
    exportKnowledge(exportButton.dataset.exportKb);
    return;
  }
  const showButton = event.target.closest("[data-show-dish]");
  if (showButton) showDish(showButton.dataset.showDish, showButton.dataset.dishName);
});

const upload = $("upload");
const fileIn = $("fileIn");
upload.addEventListener("click", () => {
  if (!state.uploadBusy) fileIn.click();
});
upload.addEventListener("dragover", event => {
  event.preventDefault();
  upload.classList.add("dragging");
});
upload.addEventListener("dragleave", () => upload.classList.remove("dragging"));
upload.addEventListener("drop", async event => {
  event.preventDefault();
  upload.classList.remove("dragging");
  for (const file of event.dataTransfer.files) await uploadFile(file);
});
fileIn.addEventListener("change", async () => {
  for (const file of fileIn.files) await uploadFile(file);
  fileIn.value = "";
});

async function openGraphForDish(dishId) {
  if (!dishId) return;
  document.querySelector('.tab[data-tab="graph"]')?.click();
  for (let attempt = 0; attempt < 40 && !cy; attempt += 1) {
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  if (!cy) {
    toast("图浏览尚未初始化，请稍后重试");
    return;
  }
  await loadGraphDishOptions();
  $("graphDishSelect").value = dishId;
  await loadGraphOverview(dishId);
}

$("uploadStatus").addEventListener("click", async event => {
  const button = event.target.closest("[data-upload-start]");
  const filename = button?.dataset.uploadStart;
  if (!filename) return;
  state.pendingAutoInput = filename;
  document.querySelector('.tab[data-tab="automation"]')?.click();
  for (let attempt = 0; attempt < 40 && !state.autoInputs.length; attempt += 1) {
    await new Promise(resolve => setTimeout(resolve, 50));
  }
  if (state.autoInputs.some(file => file.filename === filename)) selectAutoInput(filename);
});

// ── Auto_Recipe 自动结构化工作区 ───────────────────────────
function setAutoStatus(message, kind = "") {
  const status = $("autoStatus");
  if (!status) return;
  status.textContent = message;
  status.className = `auto-status ${kind}`.trim();
}

function setAutoBusy(busy, message = "") {
  state.autoRecipeBusy = busy;
  const button = $("autoRunBtn");
  if (button) {
    button.disabled = busy || !state.autoSelectedInput;
    const title = button.querySelector("span");
    const note = button.querySelector("small");
    if (title) title.textContent = busy ? "流水线运行中…" : "启动菜谱流水线";
    if (note) note.textContent = busy ? "请保持页面打开" : "生成 JSON，并自动构建图谱";
  }
  const note = $("autoRunNote");
  if (note && message) note.textContent = message;
  $("autoLaunchCard")?.classList.toggle("running", busy);
}

function autoDate(value) {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString("zh-CN", { hour12: false });
}

function inputTypeForFilename(filename) {
  const lower = String(filename || "").toLowerCase();
  return lower.endsWith(".json") ? "structured_json" : lower.endsWith(".md") ? "markdown" : "text";
}

function renderAutoSelection() {
  const selected = state.autoInputs.find(file => file.filename === state.autoSelectedInput);
  const panel = $("autoSelectedFile");
  const button = $("autoRunBtn");
  if (!selected) {
    panel.innerHTML = "<span>尚未选择任务</span><strong>请先从左侧队列选择菜谱</strong><small>支持 TXT、Markdown 和结构化 JSON</small>";
    button.disabled = true;
    return;
  }
  const suffix = selected.filename.split(".").pop().toUpperCase();
  const sourceLabel = selected.source === "refined" ? "精细化输出" : inputTypeForFilename(selected.filename);
  panel.innerHTML = `<span>已选择 · ${escapeHtml(sourceLabel)}</span><strong>${escapeHtml(selected.filename)}</strong><small>${escapeHtml(suffix)} · ${escapeHtml(String(selected.size || 0))} bytes · 更新于 ${escapeHtml(autoDate(selected.updated_at))}</small>`;
  button.disabled = state.autoRecipeBusy;
}

function renderAutoInputQueue() {
  const queue = $("autoInputQueue");
  const inputs = state.autoInputs;
  if (!inputs.length) {
    queue.innerHTML = '<div class="auto-empty"><strong>队列为空</strong>请先从左侧“上传菜谱”添加一份输入。</div>';
    renderAutoSelection();
    return;
  }
  queue.innerHTML = inputs.map(file => {
    const selected = file.filename === state.autoSelectedInput;
    const suffix = file.filename.split(".").pop().toUpperCase();
    const sourceLabel = file.source === "refined" ? "精细化输出" : inputTypeForFilename(file.filename);
    return `<button class="auto-queue-item${selected ? " selected" : ""}" type="button" data-auto-input="${escapeHtml(file.filename)}"><span class="auto-file-kind">${escapeHtml(suffix)}</span><span class="auto-queue-copy"><b>${escapeHtml(file.filename)}</b><small>${escapeHtml(sourceLabel)} · ${escapeHtml(String(file.size || 0))} bytes · ${escapeHtml(autoDate(file.updated_at))}</small></span><span class="auto-queue-arrow">${selected ? "✓" : "→"}</span></button>`;
  }).join("");
  renderAutoSelection();
}

function selectAutoInput(filename) {
  if (!state.autoInputs.some(file => file.filename === filename)) return;
  state.autoSelectedInput = filename;
  state.pendingAutoInput = "";
  renderAutoInputQueue();
  $("autoRunOutcome").hidden = true;
}

function renderAutoOverview(data) {
  const inputs = Array.isArray(data.inputs) ? data.inputs : [];
  const outputs = Array.isArray(data.outputs) ? data.outputs : [];
  const reviews = Array.isArray(data.reviews) ? data.reviews : [];
  const failures = Array.isArray(data.failures) ? data.failures : [];
  const channels = Array.isArray(data.llm?.channels) ? data.llm.channels : [];
  state.autoInputs = inputs;
  const requested = state.pendingAutoInput || state.autoSelectedInput;
  state.autoSelectedInput = inputs.some(file => file.filename === requested) ? requested : (inputs[0]?.filename || "");
  renderAutoInputQueue();

  const outputHtml = outputs.length ? outputs.map(item => `
    <div class="auto-list-item">
      <div class="auto-list-main"><div class="auto-list-name">${escapeHtml(item.name)}</div><div class="auto-list-meta">${item.phases} 阶段 · ${item.abstracts} 抽象步骤 · ${item.steps} 步骤 · ${escapeHtml(autoDate(item.updated_at))}</div></div>
      <button class="mini-btn" type="button" data-auto-output="${escapeHtml(item.filename)}">查看</button>
    </div>`).join("") : `<div class="auto-alert">尚未生成最终结构化结果。</div>`;

  const reviewHtml = reviews.length ? reviews.map(item => {
    const issue = (item.issues || [])[0];
    return `<div class="auto-alert"><b>${escapeHtml(item.dish_id || item.filename)}</b><br>${escapeHtml(issue?.message || "等待人工审核")}<div class="auto-actions" style="margin-top:8px"><button class="mini-btn" type="button" data-auto-resume="${escapeHtml(item.dish_id)}">检查并续跑</button></div></div>`;
  }).join("") : `<div class="auto-list-meta">当前没有待审核菜谱。</div>`;

  const failureHtml = failures.length ? failures.slice(0, 3).map(item => `
    <div class="auto-alert fail"><b>${escapeHtml(item.stage || "unknown")}</b> · ${escapeHtml(item.error_type || "Error")}<br>${escapeHtml(item.error_message || "流水线执行失败")}</div>`).join("") : `<div class="auto-list-meta">当前没有失败任务。</div>`;

  $("autoOverview").innerHTML = `
    <div class="auto-metrics">
      <div class="auto-metric"><b>${inputs.length}</b><span>可运行菜谱</span></div>
      <div class="auto-metric"><b>${outputs.length}</b><span>成功产物</span></div>
      <div class="auto-metric"><b>${reviews.length}</b><span>待审核</span></div>
      <div class="auto-metric"><b>${failures.length}</b><span>失败任务</span></div>
    </div>
    <div class="auto-monitor-grid">
      <div class="auto-monitor-column outputs"><div class="auto-section-title"><span>结构化产物</span><span>${outputs.length}</span></div><div class="auto-list">${outputHtml}</div></div>
      <div class="auto-monitor-column"><div class="auto-section-title"><span>人工审核</span><span>${reviews.length}</span></div>${reviewHtml}</div>
      <div class="auto-monitor-column"><div class="auto-section-title"><span>失败上下文</span><span>${failures.length}</span></div>${failureHtml}</div>
      <div class="auto-monitor-column"><div class="auto-section-title"><span>LLM 通道</span></div><div class="auto-chip-row">${channels.map(channel => `<span class="auto-chip">${escapeHtml(channel.name)} · ${escapeHtml(channel.model)}${channel.configured ? "" : " · 未配置"}</span>`).join("") || '<span class="auto-chip">未发现配置</span>'}</div></div>
    </div>`;
}

async function loadAutoOverview(loadLatest = false) {
  setAutoStatus("读取工作区");
  try {
    const data = await fetchJson("/api/auto-recipe/overview");
    renderAutoOverview(data);
    setAutoStatus("流水线可用", "ok");
    if (loadLatest && data.outputs?.length) await loadAutoOutput(data.outputs[0].filename);
  } catch (error) {
    setAutoStatus("载入失败", "fail");
    $("autoOverview").innerHTML = `<div class="auto-alert fail">${escapeHtml(error.message)}</div>`;
  }
}

function autoTimes(step) {
  const values = Array.isArray(step.times) ? step.times : [];
  return values.map(value => typeof value === "string" ? value : safeJson(value)).join("、");
}

function renderAutoFinal(finalJson, filename = "") {
  const dish = finalJson.dish || {};
  const ingredients = Array.isArray(finalJson.ingredients) ? finalJson.ingredients : [];
  const tags = Array.isArray(finalJson.tags) ? finalJson.tags : [];
  const phases = [...(finalJson.phases || [])].sort((a, b) => (a.ord || 0) - (b.ord || 0));
  const abstracts = finalJson.abstracts || {};
  const stepsMap = finalJson.steps || {};
  const abstractCount = Object.values(abstracts).reduce((sum, list) => sum + (Array.isArray(list) ? list.length : 0), 0);
  const stepCount = Object.values(stepsMap).reduce((sum, list) => sum + (Array.isArray(list) ? list.length : 0), 0);

  const phaseHtml = phases.map(phase => {
    const ord = phase.ord || 0;
    const groups = abstracts[String(ord)] || [];
    const groupsHtml = groups.map((group, index) => {
      const abstractId = `${dish.dish_id}_ph${ord}_ab${index}`;
      const steps = stepsMap[abstractId] || [];
      const stepsHtml = steps.map(step => {
        const actions = (step.actions || []).join("、");
        const times = autoTimes(step);
        const inputName = step.input_state?.name || "未标注";
        const outputName = step.output_state?.name || "未标注";
        const depends = (step.depends_on || []).join("、");
        return `<div class="auto-step"><div class="auto-step-id">${escapeHtml(step.step_id || "—")}</div><div><div class="auto-step-name">${escapeHtml(step.name || "未命名步骤")}</div><div class="auto-step-meta">${actions ? `动作：${escapeHtml(actions)}` : ""}${times ? ` · 时间：${escapeHtml(times)}` : ""}${depends ? ` · 依赖：${escapeHtml(depends)}` : ""}<br><span class="auto-state-flow">${escapeHtml(inputName)} → ${escapeHtml(outputName)}</span></div></div></div>`;
      }).join("") || `<div class="auto-list-meta">该抽象步骤暂无具体步骤。</div>`;
      return `<div class="auto-abstract"><div class="auto-abstract-title">${escapeHtml(group.name || `抽象步骤 ${index + 1}`)}</div><div class="auto-step-list">${stepsHtml}</div></div>`;
    }).join("") || `<div class="auto-abstract"><div class="auto-list-meta">该阶段没有抽象步骤。</div></div>`;
    return `<div class="auto-phase"><div class="auto-phase-head"><div class="auto-phase-ord">${escapeHtml(ord)}</div><div><b>${escapeHtml(phase.name || `阶段 ${ord}`)}</b><span>${escapeHtml(phase.description || "")}</span></div></div>${groupsHtml}</div>`;
  }).join("");

  state.autoRecipeOutput = filename;
  $("autoResult").innerHTML = `
    <div class="auto-result-head"><div><h3>${escapeHtml(dish.name || "未命名菜谱")}</h3><p>${escapeHtml(dish.dish_id || "")} ${filename ? `· ${escapeHtml(filename)}` : ""}</p></div><div class="auto-result-actions">${filename ? `<button class="btn" type="button" data-auto-action="robot">机械臂候选序列</button><button class="btn primary" type="button" data-auto-action="import">导入 Neo4j</button>` : ""}</div></div>
    <div class="auto-summary-grid"><div class="auto-summary-item"><b>${ingredients.length}</b><span>食材与调料</span></div><div class="auto-summary-item"><b>${tags.length}</b><span>知识标签</span></div><div class="auto-summary-item"><b>${abstractCount}</b><span>抽象步骤</span></div><div class="auto-summary-item"><b>${stepCount}</b><span>原子步骤</span></div></div>
    <div class="auto-block"><h4>标签</h4><div class="auto-chip-row">${tags.map(tag => `<span class="auto-chip">${escapeHtml(tag.dimension)} · ${escapeHtml(tag.value)}</span>`).join("") || '<span class="auto-list-meta">暂无标签</span>'}</div></div>
    <div class="auto-block"><h4>食材</h4><div class="auto-ingredient-grid">${ingredients.map(item => `<span class="auto-ingredient">${escapeHtml(item.name)}${item.amount != null ? ` · ${escapeHtml(item.amount)}${escapeHtml(item.unit || "")}` : ""}</span>`).join("") || '<span class="auto-list-meta">暂无食材数据</span>'}</div></div>
    <div class="auto-block"><h4>四层步骤结构</h4><div class="auto-phases">${phaseHtml}</div></div>
    <div id="autoAuxResult"></div>`;
}

function renderAutoPipelineResult(result) {
  if (result.status === "ok" && result.final_json) {
    renderAutoFinal(result.final_json, result.output_filename || "");
    setAutoStatus("结构化完成", "ok");
    toast(`已生成 ${result.final_json.dish?.name || result.dish_id}`);
    return;
  }
  if (result.status === "pending_review") {
    const issues = result.issues || result.review?.issues || [];
    $("autoResult").innerHTML = `<div class="auto-result-head"><div><h3>需要人工审核</h3><p>${escapeHtml(result.dish_id || "")}</p></div></div><div class="auto-phases">${issues.map(issue => `<div class="auto-alert"><b>${escapeHtml(issue.stage || "validation")}</b> · ${escapeHtml(issue.severity || "error")}<br>${escapeHtml(issue.message || "结构校验未通过")}</div>`).join("")}</div>`;
    setAutoStatus("等待审核");
    return;
  }
  const failure = result.failure || {};
  $("autoResult").innerHTML = `<div class="auto-result-head"><div><h3>流水线未完成</h3><p>失败阶段：${escapeHtml(result.stage || failure.stage || "unknown")}</p></div></div><div class="auto-alert fail"><b>${escapeHtml(failure.error_type || "Error")}</b><br>${escapeHtml(failure.error_message || result.message || "请查看失败队列中的上下文。")}</div>`;
  setAutoStatus("执行失败", "fail");
}

async function loadAutoOutput(filename) {
  setAutoStatus("读取产物");
  try {
    const data = await fetchJson(`/api/auto-recipe/outputs/${encodeURIComponent(filename)}`);
    renderAutoFinal(data, filename);
    setAutoStatus("产物已载入", "ok");
  } catch (error) {
    setAutoStatus("读取失败", "fail");
    toast(error.message);
  }
}

async function importGeneratedGraph(filename) {
  const graph = await fetchJson("/api/auto-recipe/import-graph", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ filename })
  });
  if (state.graphInitialized) await loadGraphDishOptions();
  return graph;
}

async function runAutoRecipe() {
  if (state.autoRecipeBusy) return;
  const filename = state.autoSelectedInput;
  if (!filename) {
    toast("请先从上传队列选择一份菜谱");
    return;
  }
  const payload = { source: "file", filename, input_type: inputTypeForFilename(filename) };
  const outcome = $("autoRunOutcome");

  outcome.hidden = false;
  outcome.className = "auto-run-outcome";
  outcome.textContent = `正在处理 ${filename}，完成前请保持页面打开。`;
  const selected = state.autoInputs.find(item => item.filename === filename);
  const source = selected?.source === "refined" ? "refined" : "file";
  const inputType = selected?.input_type || inputTypeForFilename(filename);
  setAutoBusy(true, source === "refined" ? "正在把精细化菜谱交给结构化流水线，并生成 Neo4j 图谱与 SVG。" : "正在调用 LLM 执行菜谱流水线。");
  setAutoStatus("流水线运行中");
  try {
    const result = await fetchJson("/api/auto-recipe/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source, filename, input_type: inputType })
    });
    renderAutoPipelineResult(result);
    if (result.status === "ok" && result.output_filename) {
      outcome.textContent = `已生成 ${result.output_filename}，正在导入 Neo4j 图谱…`;
      try {
        const graph = await importGeneratedGraph(result.output_filename);
        outcome.className = "auto-run-outcome ok";
        const artifacts = graph.artifacts || {};
        outcome.innerHTML = `精细化菜谱已完成流水线：<b>${escapeHtml(graph.name || graph.dish_id)}</b> · ${escapeHtml(String(graph.steps || 0))} 个步骤<br><a class="mini-btn" href="${escapeHtml(artifacts.urls?.svg || "#")}" target="_blank" rel="noopener">打开 SVG 图</a> <a class="mini-btn" href="${escapeHtml(artifacts.urls?.process || "#")}" target="_blank" rel="noopener">打开完整工艺文件</a> <button class="mini-btn" type="button" data-auto-open-graph="${escapeHtml(graph.dish_id || "")}">查看 Neo4j 图谱</button>`;
        setAutoStatus("图谱生成完成", "ok");
        toast(`${graph.name || graph.dish_id} 已生成图谱`);
      } catch (graphError) {
        outcome.className = "auto-run-outcome fail";
        outcome.textContent = `JSON 已生成，但图谱构建失败：${graphError.message}`;
        setAutoStatus("JSON 已生成，图谱失败", "fail");
      }
    } else if (result.status === "pending_review") {
      outcome.className = "auto-run-outcome";
      outcome.textContent = "结构校验需要人工审核；审核完成并续跑后才会生成 JSON 和图谱。";
    } else {
      const failure = result.failure || {};
      outcome.className = "auto-run-outcome fail";
      outcome.textContent = `流水线在 ${result.stage || failure.stage || "unknown"} 阶段停止：${failure.error_message || "请查看失败上下文"}`;
    }
    await loadAutoOverview(false);
    if (outcome.classList.contains("ok")) setAutoStatus("图谱生成完成", "ok");
    else if (outcome.classList.contains("fail")) setAutoStatus("任务未完全完成", "fail");
  } catch (error) {
    setAutoStatus("执行失败", "fail");
    outcome.className = "auto-run-outcome fail";
    outcome.textContent = `请求失败：${error.message}`;
    $("autoResult").innerHTML = `<div class="auto-alert fail">${escapeHtml(error.message)}</div>`;
  } finally {
    setAutoBusy(false, "选择上传队列中的菜谱后启动。执行时间取决于菜谱步骤数量和 LLM 响应速度。");
  }
}

async function resumeAutoReview(dishId) {
  setAutoStatus("检查审核结果");
  try {
    const result = await fetchJson("/api/auto-recipe/resume-review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dish_id: dishId })
    });
    if (result.status === "pending_review") {
      toast(result.message || "审核文件仍是 pending 状态");
      setAutoStatus("等待审核");
    } else {
      renderAutoPipelineResult(result);
      if (result.status === "ok" && result.output_filename) {
        const outcome = $("autoRunOutcome");
        outcome.hidden = false;
        outcome.textContent = "审核续跑已生成 JSON，正在导入 Neo4j 图谱…";
        try {
          const graph = await importGeneratedGraph(result.output_filename);
          outcome.className = "auto-run-outcome ok";
          outcome.innerHTML = `审核结果已入图：<b>${escapeHtml(graph.name || graph.dish_id)}</b><br><button class="mini-btn" type="button" data-auto-open-graph="${escapeHtml(graph.dish_id || "")}">查看生成的图谱</button>`;
          setAutoStatus("图谱生成完成", "ok");
        } catch (error) {
          outcome.className = "auto-run-outcome fail";
          outcome.textContent = `JSON 已生成，但图谱构建失败：${error.message}`;
          setAutoStatus("JSON 已生成，图谱失败", "fail");
        }
      }
      await loadAutoOverview(false);
      const outcome = $("autoRunOutcome");
      if (outcome.classList.contains("ok")) setAutoStatus("图谱生成完成", "ok");
      else if (outcome.classList.contains("fail")) setAutoStatus("任务未完全完成", "fail");
    }
  } catch (error) {
    setAutoStatus("续跑失败", "fail");
    toast(error.message);
  }
}

async function showRobotPreview() {
  if (!state.autoRecipeOutput) return;
  const aux = $("autoAuxResult");
  aux.innerHTML = `<div class="auto-block"><h4>机械臂候选序列</h4><div class="auto-alert">正在生成候选调用……</div></div>`;
  try {
    const data = await fetchJson("/api/auto-recipe/robot-preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: state.autoRecipeOutput })
    });
    const warnings = Array.isArray(data.warnings) ? data.warnings : [];
    const warningHtml = warnings.length
      ? `<div class="auto-alert fail"><b>需要人工处理 ${warnings.length} 项</b><br>${warnings.map(item => escapeHtml(item)).join("<br>")}</div>`
      : `<div class="auto-alert">未发现映射警告，但执行前仍需人工核对食材名、功率和时间。</div>`;
    aux.innerHTML = `<div class="auto-block"><h4>机械臂候选序列</h4>${warningHtml}<pre class="auto-code">${escapeHtml(data.text)}</pre></div>`;
  } catch (error) {
    aux.innerHTML = `<div class="auto-alert fail">${escapeHtml(error.message)}</div>`;
  }
}

async function importAutoOutput() {
  if (!state.autoRecipeOutput) return;
  setAutoStatus("正在导入 Neo4j");
  try {
    const result = await importGeneratedGraph(state.autoRecipeOutput);
    setAutoStatus("图谱导入完成", "ok");
    toast(`已导入 ${result.name || result.dish_id}：${result.steps || 0} 个步骤`);
  } catch (error) {
    setAutoStatus("图谱导入失败", "fail");
    toast(error.message);
  }
}

// The automation page intentionally exposes only the four user-facing workflow areas.
function setAutoBusy(busy, message = "") {
  state.autoRecipeBusy = busy;
  const runButton = $("autoRunBtn");
  if (runButton) {
    runButton.disabled = busy || !state.autoSelectedInput;
    runButton.textContent = busy ? "正在构建 JSON…" : "开始构建 JSON";
  }
  const robotButton = $("autoRobotBuildBtn");
  if (robotButton) robotButton.disabled = busy || !state.autoRecipeOutput;
  if (message && $("autoSelectedFile")) $("autoSelectedFile").textContent = message;
}

function renderAutoSelection() {
  const select = $("autoInputSelect");
  const selected = state.autoInputs.find(file => file.filename === state.autoSelectedInput);
  if (!select) return;
  select.innerHTML = state.autoInputs.length
    ? state.autoInputs.map(file => `<option value="${escapeHtml(file.filename)}"${file.filename === state.autoSelectedInput ? " selected" : ""}>${escapeHtml(file.filename)}</option>`).join("")
    : '<option value="">请先上传菜谱</option>';
  select.disabled = state.autoRecipeBusy || !state.autoInputs.length;
  $("autoRunBtn").disabled = state.autoRecipeBusy || !selected;
  $("autoSelectedFile").textContent = selected
    ? `${inputTypeForFilename(selected.filename)} · ${selected.size || 0} bytes · 上传于 ${autoDate(selected.updated_at)}`
    : "请先通过左侧“上传菜谱”添加文件。";
}

function renderAutoInputQueue() {
  renderAutoSelection();
}

function selectAutoInput(filename) {
  if (!state.autoInputs.some(file => file.filename === filename)) return;
  state.autoSelectedInput = filename;
  state.pendingAutoInput = "";
  renderAutoSelection();
  $("autoRunOutcome").hidden = true;
}

function renderRobotBuilder(outputs) {
  const select = $("autoOutputSelect");
  const requested = state.autoRecipeOutput;
  state.autoRecipeOutput = outputs.some(item => item.filename === requested) ? requested : (outputs[0]?.filename || "");
  select.innerHTML = outputs.length
    ? outputs.map(item => `<option value="${escapeHtml(item.filename)}"${item.filename === state.autoRecipeOutput ? " selected" : ""}>${escapeHtml(item.name || item.filename)} · ${escapeHtml(item.filename)}</option>`).join("")
    : '<option value="">尚无可用 JSON</option>';
  select.disabled = !outputs.length || state.autoRecipeBusy;
  $("autoRobotBuildBtn").disabled = !state.autoRecipeOutput || state.autoRecipeBusy;
  $("autoRobotBuildNote").textContent = state.autoRecipeOutput
    ? `当前 JSON：${state.autoRecipeOutput}`
    : "完成 JSON 构建后即可生成。";
}

function renderAutoReviews() {
  const list = $("autoReviewList");
  if (!state.autoReviews.length) {
    list.innerHTML = '<div class="auto-empty"><strong>无需人工审核</strong>当前没有需要人工处理的内容。</div>';
    return;
  }
  list.innerHTML = state.autoReviews.map(review => {
    const dishId = review.dish_id || "";
    const issues = Array.isArray(review.issues) ? review.issues : [];
    const detail = state.autoReviewDetails[dishId];
    const editing = state.autoReviewEditing === dishId;
    const issueHtml = issues.map(issue => `<div class="auto-issue"><b>${escapeHtml(issue.stage || "校验")}</b>${escapeHtml(issue.message || "结构化数据需要确认")}</div>`).join("") || '<div class="auto-issue">该任务需要人工确认结构化内容。</div>';
    const editor = editing
      ? `<div class="auto-review-editor"><textarea data-review-structured="${escapeHtml(dishId)}" spellcheck="false">${escapeHtml(JSON.stringify(detail?.structured || {}, null, 2))}</textarea><div class="auto-actions"><button class="mini-btn" type="button" data-review-save="${escapeHtml(dishId)}">保存修改</button><button class="auto-primary-action" type="button" data-review-approve="${escapeHtml(dishId)}">审核通过并继续</button><button class="mini-btn" type="button" data-review-cancel="${escapeHtml(dishId)}">取消</button></div></div>`
      : "";
    return `<article class="auto-review-card"><div class="auto-review-summary"><div><div class="auto-review-name">${escapeHtml(dishId || review.filename)}</div><div class="auto-review-meta">${issues.length} 个待确认问题 · ${escapeHtml(autoDate(review.updated_at))}</div></div><div class="auto-actions"><button class="mini-btn" type="button" data-review-edit="${escapeHtml(dishId)}">修改</button><button class="auto-primary-action" type="button" data-review-approve="${escapeHtml(dishId)}">审核通过</button></div></div><div class="auto-issue-list">${issueHtml}</div>${editor}</article>`;
  }).join("");
}

function renderAutoOverview(data) {
  const inputs = Array.isArray(data.inputs) ? data.inputs : [];
  const outputs = Array.isArray(data.outputs) ? data.outputs : [];
  state.autoInputs = inputs;
  state.autoReviews = Array.isArray(data.reviews) ? data.reviews : [];
  const requested = state.pendingAutoInput || state.autoSelectedInput;
  state.autoSelectedInput = inputs.some(file => file.filename === requested) ? requested : (inputs[0]?.filename || "");
  renderAutoSelection();
  renderAutoReviews();
  renderRobotBuilder(outputs);
}

async function loadAutoOverview() {
  setAutoStatus("读取工作区");
  try {
    renderAutoOverview(await fetchJson("/api/auto-recipe/overview"));
    setAutoStatus("可开始工作", "ok");
  } catch (error) {
    setAutoStatus("载入失败", "fail");
    $("autoReviewList").innerHTML = `<div class="auto-alert fail">${escapeHtml(error.message)}</div>`;
  }
}

async function finishJsonBuild(result, leadText = "JSON 已生成") {
  const outcome = $("autoRunOutcome");
  state.autoRecipeOutput = result.output_filename || "";
  if (!state.autoRecipeOutput) return;
  outcome.hidden = false;
  outcome.className = "auto-run-outcome";
  outcome.textContent = `${leadText}：${state.autoRecipeOutput}，正在生成图谱…`;
  try {
    const graph = await importGeneratedGraph(state.autoRecipeOutput);
    outcome.className = "auto-run-outcome ok";
    const artifacts = graph.artifacts || {};
    outcome.innerHTML = `${escapeHtml(leadText)}：<b>${escapeHtml(state.autoRecipeOutput)}</b>；Neo4j 图谱、SVG 和完整工艺文件已生成。<br><a class="mini-btn" href="${escapeHtml(artifacts.urls?.svg || "#")}" target="_blank" rel="noopener">打开 SVG 图</a> <a class="mini-btn" href="${escapeHtml(artifacts.urls?.process || "#")}" target="_blank" rel="noopener">打开完整工艺文件</a> <button class="mini-btn" type="button" data-auto-open-graph="${escapeHtml(graph.dish_id || "")}">查看 Neo4j 图谱</button>`;
    setAutoStatus("JSON 与图谱已完成", "ok");
  } catch (error) {
    outcome.className = "auto-run-outcome fail";
    outcome.textContent = `${leadText}，但图谱构建失败：${error.message}`;
    setAutoStatus("JSON 已完成，图谱失败", "fail");
  }
}

async function runAutoRecipe() {
  if (state.autoRecipeBusy || !state.autoSelectedInput) return;
  const filename = state.autoSelectedInput;
  const selected = state.autoInputs.find(item => item.filename === filename);
  const source = selected?.source === "refined" ? "refined" : "file";
  const inputType = selected?.input_type || inputTypeForFilename(filename);
  const outcome = $("autoRunOutcome");
  outcome.hidden = false;
  outcome.className = "auto-run-outcome";
  outcome.textContent = `正在读取 ${filename} 并构建 JSON…`;
  setAutoBusy(true, source === "refined" ? "正在把精细化输出交给结构化流水线，并生成 Neo4j 图谱与 SVG。" : `正在处理 ${filename}，请保持页面打开。`);
  setAutoStatus("正在构建 JSON");
  try {
    const result = await fetchJson("/api/auto-recipe/run", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ source, filename, input_type: inputType })
    });
    if (result.status === "ok") {
      await finishJsonBuild(result);
    } else if (result.status === "pending_review") {
      outcome.textContent = "JSON 构建已暂停，请在“人工审核”中修改或审核通过后继续。";
      setAutoStatus("等待人工审核");
    } else {
      const failure = result.failure || {};
      outcome.className = "auto-run-outcome fail";
      outcome.textContent = `构建在 ${result.stage || failure.stage || "unknown"} 阶段停止：${failure.error_message || result.message || "请检查流水线日志"}`;
      setAutoStatus("构建失败", "fail");
    }
  } catch (error) {
    outcome.className = "auto-run-outcome fail";
    outcome.textContent = `构建失败：${error.message}`;
    setAutoStatus("构建失败", "fail");
  } finally {
    setAutoBusy(false);
    await loadAutoOverview();
  }
}

async function editAutoReview(dishId) {
  try {
    state.autoReviewDetails[dishId] = await fetchJson(`/api/auto-recipe/reviews/${encodeURIComponent(dishId)}`);
    state.autoReviewEditing = dishId;
    renderAutoReviews();
  } catch (error) {
    toast(error.message);
  }
}

function reviewStructuredValue(dishId) {
  const editor = document.querySelector(`[data-review-structured="${CSS.escape(dishId)}"]`);
  if (!editor) return state.autoReviewDetails[dishId]?.structured;
  try {
    const structured = JSON.parse(editor.value);
    if (!structured || Array.isArray(structured) || typeof structured !== "object") throw new Error("必须是 JSON 对象");
    return structured;
  } catch (error) {
    throw new Error(`结构化 JSON 格式错误：${error.message}`);
  }
}

async function saveAutoReview(dishId) {
  try {
    const structured = reviewStructuredValue(dishId);
    state.autoReviewDetails[dishId] = await fetchJson(`/api/auto-recipe/reviews/${encodeURIComponent(dishId)}/save`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ structured })
    });
    toast("审核修改已保存");
    renderAutoReviews();
  } catch (error) {
    toast(error.message);
  }
}

async function approveAutoReview(dishId) {
  if (state.autoRecipeBusy) return;
  try {
    if (!state.autoReviewDetails[dishId]) {
      state.autoReviewDetails[dishId] = await fetchJson(`/api/auto-recipe/reviews/${encodeURIComponent(dishId)}`);
    }
    const structured = reviewStructuredValue(dishId);
    setAutoBusy(true);
    setAutoStatus("审核通过，继续构建");
    await fetchJson(`/api/auto-recipe/reviews/${encodeURIComponent(dishId)}/approve`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ structured })
    });
    const result = await fetchJson("/api/auto-recipe/resume-review", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ dish_id: dishId })
    });
    if (result.status === "ok") await finishJsonBuild(result, "审核通过，JSON 已生成");
    else throw new Error(result.message || "审核续跑未生成 JSON");
    state.autoReviewEditing = "";
    delete state.autoReviewDetails[dishId];
  } catch (error) {
    setAutoStatus("审核续跑失败", "fail");
    toast(error.message);
  } finally {
    setAutoBusy(false);
    await loadAutoOverview();
  }
}

async function showRobotPreview() {
  if (!state.autoRecipeOutput || state.autoRecipeBusy) return;
  const result = $("autoRobotResult");
  const button = $("autoRobotBuildBtn");
  button.disabled = true;
  button.textContent = "正在生成…";
  result.innerHTML = '<div class="auto-alert">正在生成机械臂候选函数……</div>';
  try {
    const data = await fetchJson("/api/auto-recipe/robot-preview", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ filename: state.autoRecipeOutput })
    });
    state.autoRobotOutput = data;
    const warnings = Array.isArray(data.warnings) ? data.warnings : [];
    const warningHtml = warnings.length
      ? `<div class="auto-warning-list">${warnings.map(item => `<div class="auto-alert fail">${escapeHtml(item)}</div>`).join("")}</div>`
      : '<div class="auto-warning-list"><div class="auto-alert">未发现函数映射警告，实际执行前仍需核对参数。</div></div>';
    result.innerHTML = `${warningHtml}<div class="auto-copy-row"><button class="mini-btn" type="button" id="autoCopyRobotBtn">复制函数</button></div><pre class="auto-code">${escapeHtml(data.text || "未生成可用函数")}</pre>`;
  } catch (error) {
    result.innerHTML = `<div class="auto-alert fail">${escapeHtml(error.message)}</div>`;
  } finally {
    button.textContent = "开始生成机械臂函数";
    button.disabled = !state.autoRecipeOutput;
  }
}

$("autoRunBtn").addEventListener("click", runAutoRecipe);
$("autoRefreshBtn").addEventListener("click", () => loadAutoOverview(false));
$("autoInputSelect").addEventListener("change", event => selectAutoInput(event.target.value));
$("autoRunOutcome").addEventListener("click", event => {
  const button = event.target.closest("[data-auto-open-graph]");
  if (button) openGraphForDish(button.dataset.autoOpenGraph);
});
$("autoReviewList").addEventListener("click", event => {
  const edit = event.target.closest("[data-review-edit]");
  const save = event.target.closest("[data-review-save]");
  const approve = event.target.closest("[data-review-approve]");
  const cancel = event.target.closest("[data-review-cancel]");
  if (edit) editAutoReview(edit.dataset.reviewEdit);
  if (save) saveAutoReview(save.dataset.reviewSave);
  if (approve) approveAutoReview(approve.dataset.reviewApprove);
  if (cancel) {
    state.autoReviewEditing = "";
    renderAutoReviews();
  }
});
$("autoOutputSelect").addEventListener("change", event => {
  state.autoRecipeOutput = event.target.value;
  state.autoRobotOutput = null;
  $("autoRobotBuildNote").textContent = state.autoRecipeOutput ? `当前 JSON：${state.autoRecipeOutput}` : "完成 JSON 构建后即可生成。";
  $("autoRobotResult").innerHTML = '<div class="auto-empty"><strong>尚未生成</strong>请先点击“开始生成机械臂函数”。</div>';
  $("autoRobotBuildBtn").disabled = !state.autoRecipeOutput;
});
$("autoRobotBuildBtn").addEventListener("click", showRobotPreview);
$("autoRobotResult").addEventListener("click", async event => {
  if (!event.target.closest("#autoCopyRobotBtn") || !state.autoRobotOutput?.text) return;
  try {
    await navigator.clipboard.writeText(state.autoRobotOutput.text);
    toast("机械臂函数已复制");
  } catch (error) {
    toast(`复制失败：${error.message}`);
  }
});

// ── 标签页切换 ──────────────────────────────────────────────
const tabs = Array.from(document.querySelectorAll(".tab"));
const tabContents = Array.from(document.querySelectorAll(".tab-content"));

tabs.forEach(tab => {
  tab.addEventListener("click", () => {
    const targetTab = tab.dataset.tab;
    tabs.forEach(t => t.classList.toggle("active", t.dataset.tab === targetTab));
    tabContents.forEach(tc => tc.classList.toggle("active", tc.id === `${targetTab}Tab`));

    // 切换到图浏览标签时，初始化图（仅首次），否则只调整视图尺寸
    if (targetTab === "graph") {
      if (!state.graphInitialized) {
        console.log("首次切换到图浏览，初始化Cytoscape");
        initGraph();
      } else if (cy) {
        setTimeout(() => {
          cy.resize();
          cy.fit(null, 50);
        }, 100);
      }
    }

    // 切换到分层总览图标签时，初始化菜谱下拉框（仅首次）
    if (targetTab === "layered" && !state.layeredInitialized) {
      state.layeredInitialized = true;
      initLayeredTab();
    }

    if (targetTab === "automation" && !state.autoRecipeInitialized) {
      state.autoRecipeInitialized = true;
      loadAutoOverview(true);
    }
  });
});

// ── 图可视化（同画布逐层展开/收起，并严格保持 L0-L4+状态 的分层布局） ──────────
let cy = null;
const expandableGraphTypes = new Set(["dish", "phase", "abstract", "step"]);
const graphLayerRanks = { L0: 0, L1: 1, L2: 2, L3: 3, L4: 4, "状态": 5 };
const graphState = {
  currentDishId: "",
  baseElements: { nodes: [], edges: [] },
  expansions: new Map(),
  expandedNodeIds: new Set(),
  terminalNodeIds: new Set(),
  loadingNodeIds: new Set(),
  requestVersion: 0,
  defaultInfo: ""
};

function toCytoscapeElements(data) {
  return GraphExpansionModel.normalizeGraph(data);
}

function graphNodeRank(node) {
  const layer = node.data("layer");
  if (graphLayerRanks[layer] != null) return graphLayerRanks[layer];
  return { dish: 0, tag: 1, phase: 2, abstract: 3, step: 4, state: 5 }[node.data("type")] ?? 6;
}

function calculateLayeredPositions() {
  const groups = new Map();
  cy.nodes().forEach(node => {
    const rank = graphNodeRank(node);
    if (!groups.has(rank)) groups.set(rank, []);
    groups.get(rank).push(node);
  });

  const orderById = new Map();
  const positions = {};
  [...groups.keys()].sort((a, b) => a - b).forEach(rank => {
    const nodes = groups.get(rank);
    nodes.sort((left, right) => {
      const parentScore = node => {
        const scores = node.incomers("edge").sources().map(parent => orderById.get(parent.id())).filter(value => value != null);
        return scores.length ? scores.reduce((sum, value) => sum + value, 0) / scores.length : Number.MAX_SAFE_INTEGER;
      };
      const scoreDifference = parentScore(left) - parentScore(right);
      if (scoreDifference) return scoreDifference;
      const leftOrder = Number(left.data("ord"));
      const rightOrder = Number(right.data("ord"));
      if (Number.isFinite(leftOrder) && Number.isFinite(rightOrder) && leftOrder !== rightOrder) return leftOrder - rightOrder;
      return String(left.data("label") || left.id()).localeCompare(String(right.data("label") || right.id()), "zh-CN");
    });

    nodes.forEach((node, index) => {
      orderById.set(node.id(), index);
      positions[node.id()] = {
        x: (index - (nodes.length - 1) / 2) * 280,
        y: 100 + rank * 210
      };
    });
  });
  return positions;
}

function runGraphLayout({ fit = true } = {}) {
  if (!cy || cy.nodes().length === 0) return;
  cy.elements().stop();
  const positions = calculateLayeredPositions();
  const layout = cy.layout({
    name: "preset",
    positions: node => positions[node.id()],
    animate: true,
    animationDuration: 420,
    animationEasing: "ease-out-cubic",
    fit: false
  });
  layout.one("layoutstop", () => {
    if (fit) cy.animate({ fit: { eles: cy.elements(), padding: 70 } }, { duration: 260 });
  });
  layout.run();
}

function applyGraphNodeState() {
  cy.nodes().forEach(node => {
    const nodeId = node.id();
    const canExpand = expandableGraphTypes.has(node.data("type")) && !graphState.terminalNodeIds.has(nodeId);
    const isExpanded = graphState.expandedNodeIds.has(nodeId);
    const isLoading = graphState.loadingNodeIds.has(nodeId);
    node.removeClass("expandable expanded loading terminal");
    if (canExpand) node.addClass("expandable");
    else if (expandableGraphTypes.has(node.data("type"))) node.addClass("terminal");
    if (isExpanded) node.addClass("expanded");
    if (isLoading) node.addClass("loading");
    const prefix = canExpand ? (isLoading ? "… " : isExpanded ? "− " : "＋ ") : "";
    node.data("displayLabel", `${prefix}${node.data("label") || nodeId}`);
  });
}

function visibleGraphElements() {
  return GraphExpansionModel.deriveVisibleGraph(
    graphState.baseElements,
    graphState.expansions,
    graphState.expandedNodeIds
  );
}

function syncGraphElements(infoText, options = {}) {
  const elements = visibleGraphElements();
  const desiredNodeIds = new Set(elements.nodes.map(node => String(node.data.id)));
  const desiredEdgeIds = new Set(elements.edges.map(edge => String(edge.data.id)));

  cy.batch(() => {
    cy.edges().forEach(edge => {
      if (!desiredEdgeIds.has(edge.id())) edge.remove();
    });
    cy.nodes().forEach(node => {
      if (!desiredNodeIds.has(node.id())) node.remove();
    });

    const newNodes = elements.nodes.filter(node => cy.getElementById(String(node.data.id)).empty());
    if (newNodes.length) cy.add(newNodes);
    elements.nodes.forEach(node => {
      const current = cy.getElementById(String(node.data.id));
      Object.entries(node.data).forEach(([key, value]) => {
        if (key !== "id") current.data(key, value);
      });
    });

    const newEdges = elements.edges.filter(edge => cy.getElementById(String(edge.data.id)).empty());
    if (newEdges.length) cy.add(newEdges);
    elements.edges.forEach(edge => {
      const current = cy.getElementById(String(edge.data.id));
      Object.entries(edge.data).forEach(([key, value]) => {
        if (key !== "id" && key !== "source" && key !== "target") current.data(key, value);
      });
    });
  });

  applyGraphNodeState();
  cy.resize();
  runGraphLayout(options);
  $("graphInfo").textContent = infoText;
  $("graphBackBtn").disabled = graphState.expandedNodeIds.size === 0;
}

// 填充菜谱下拉选择器（只在图 Tab 首次初始化时调用一次）
async function loadGraphDishOptions() {
  const select = $("graphDishSelect");
  if (!select) return;
  try {
    const dishes = await fetchJson("/api/dishes");
    const list = Array.isArray(dishes) ? dishes : [];
    const options = list.map(d => `<option value="${escapeHtml(d.id)}">${escapeHtml(d.name || d.id)}</option>`).join("");
    select.innerHTML = `<option value="">全部菜谱（总览）</option>${options}`;
  } catch (error) {
    console.error("加载菜谱下拉列表失败:", error);
  }
}

// 加载图：不传 dishId 时是全部菜品总览（L0+L1），传了则只显示该菜品及标签。
async function loadGraphOverview(dishId = "") {
  graphState.currentDishId = dishId;
  graphState.requestVersion += 1;
  const requestVersion = graphState.requestVersion;
  graphState.expansions.clear();
  graphState.expandedNodeIds.clear();
  graphState.terminalNodeIds.clear();
  graphState.loadingNodeIds.clear();
  try {
    $("graphInfo").textContent = dishId ? "正在加载菜谱..." : "正在加载菜品总览...";
    const url = dishId ? `/api/graph/dishes?dish_id=${encodeURIComponent(dishId)}` : "/api/graph/dishes";
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const data = await response.json();
    if (requestVersion !== graphState.requestVersion) return;
    const elements = toCytoscapeElements(data);
    graphState.baseElements = elements;
    if (elements.nodes.length === 0) {
      syncGraphElements(dishId ? "该菜谱暂无数据" : "数据库中暂无菜品");
      return;
    }
    graphState.defaultInfo = dishId
      ? `「${elements.nodes.find(n => n.data.type === "dish")?.data.label || dishId}」：点击带“＋”的节点逐层展开，再次点击收起`
      : `共有 ${elements.nodes.filter(n => n.data.type === "dish").length} 道菜谱，点击带“＋”的节点逐层展开`;
    syncGraphElements(graphState.defaultInfo);
  } catch (error) {
    if (requestVersion !== graphState.requestVersion) return;
    console.error("加载图失败:", error);
    $("graphInfo").textContent = `加载失败: ${error.message}`;
  }
}

function collapseGraphNode(nodeId, nodeLabel) {
  graphState.requestVersion += 1;
  graphState.loadingNodeIds.clear();
  const branch = GraphExpansionModel.collectExpandedBranch(
    nodeId,
    graphState.expansions,
    graphState.expandedNodeIds
  );
  branch.forEach(id => graphState.expandedNodeIds.delete(id));
  syncGraphElements(`已收起「${nodeLabel}」及其下级节点`);
}

// 点击节点：菜品→阶段→抽象步骤→具体步骤→状态；再次点击收起整个分支。
async function expandNode(node) {
  const nodeType = node.data("type");
  if (!expandableGraphTypes.has(nodeType)) return;

  const nodeId = String(node.data("id"));
  const nodeLabel = node.data("label");
  if (graphState.expandedNodeIds.has(nodeId)) {
    collapseGraphNode(nodeId, nodeLabel);
    return;
  }
  if (graphState.loadingNodeIds.has(nodeId) || graphState.terminalNodeIds.has(nodeId)) return;

  const cached = graphState.expansions.get(nodeId);
  if (cached) {
    graphState.expandedNodeIds.add(nodeId);
    syncGraphElements(`已展开「${nodeLabel}」，再次点击该节点可收起`);
    return;
  }

  const requestVersion = graphState.requestVersion;
  try {
    graphState.loadingNodeIds.add(nodeId);
    applyGraphNodeState();
    $("graphInfo").textContent = `正在展开：${nodeLabel}...`;
    const response = await fetch(`/api/graph/expand/${encodeURIComponent(nodeId)}`);
    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`HTTP ${response.status}: ${errorText}`);
    }
    const data = await response.json();
    if (requestVersion !== graphState.requestVersion || cy.getElementById(nodeId).empty()) return;
    const elements = toCytoscapeElements(data);
    if (elements.nodes.length === 0) {
      graphState.loadingNodeIds.delete(nodeId);
      graphState.terminalNodeIds.add(nodeId);
      applyGraphNodeState();
      $("graphInfo").textContent = `「${nodeLabel}」暂无下一层数据`;
      return;
    }
    graphState.loadingNodeIds.delete(nodeId);
    graphState.expansions.set(nodeId, elements);
    graphState.expandedNodeIds.add(nodeId);
    syncGraphElements(`已展开「${nodeLabel}」的 ${elements.nodes.length} 个下级节点，再次点击可收起`);
  } catch (error) {
    if (requestVersion !== graphState.requestVersion) return;
    graphState.loadingNodeIds.delete(nodeId);
    applyGraphNodeState();
    console.error("展开节点失败:", error);
    $("graphInfo").textContent = `展开失败: ${error.message}`;
    toast(`展开失败: ${error.message}`);
  }
}

function collapseAllGraphNodes() {
  if (graphState.expandedNodeIds.size === 0) return;
  graphState.requestVersion += 1;
  graphState.loadingNodeIds.clear();
  graphState.expandedNodeIds.clear();
  syncGraphElements(graphState.defaultInfo || "已收起全部展开节点");
}

async function initGraph() {
  if (state.graphInitialized) {
    console.log("图已初始化，跳过");
    return;
  }

  console.log("开始初始化图可视化...");
  state.graphInitialized = true;

  const container = $("graphView");
  if (!container) {
    console.error("找不到图容器 #graphView");
    $("graphInfo").textContent = "错误: 找不到图容器";
    return;
  }

  console.log("容器尺寸:", container.offsetWidth, "x", container.offsetHeight);

  try {
    cy = cytoscape({
      container: container,
      style: [
      {
        selector: "node",
        style: {
          "label": "data(displayLabel)",
          "text-valign": "center",
          "text-halign": "center",
          "background-color": "#fff",
          "border-width": 2,
          "border-color": "#1f7a5a",
          "color": "#16202a",
          "font-size": "26px",
          "font-weight": "700",
          "width": "label",
          "height": "label",
          "padding": "14px",
          "text-wrap": "wrap",
          "text-max-width": "200px"
        }
      },
      {
        selector: "node[type='dish']",
        style: {
          "background-color": "#1f7a5a",
          "border-color": "#176448",
          "color": "#fff",
          "font-size": "28px",
          "shape": "roundrectangle",
          "padding": "20px"
        }
      },
      {
        selector: "node[type='tag']",
        style: {
          "background-color": "#e6f4ee",
          "border-color": "#1f7a5a",
          "shape": "ellipse",
          "padding": "10px"
        }
      },
      {
        selector: "node[type='phase']",
        style: {
          "background-color": "#fff8eb",
          "border-color": "#c18b21",
          "shape": "roundrectangle"
        }
      },
      {
        selector: "node[type='abstract']",
        style: {
          "background-color": "#f0f4ff",
          "border-color": "#4778b3"
        }
      },
      {
        selector: "node[type='step']",
        style: {
          "background-color": "#f5f0ff",
          "border-color": "#7661ad"
        }
      },
      {
        selector: "node[type='state']",
        style: {
          "background-color": "#e8f5f0",
          "border-color": "#52906f",
          "shape": "diamond",
          "padding": "8px"
        }
      },
      {
        selector: "node.expandable",
        style: {
          "border-width": 3,
          "border-color": "#d29a2e",
          "underlay-color": "#d8a53d",
          "underlay-opacity": 0.12,
          "underlay-padding": "7px"
        }
      },
      {
        selector: "node.expanded",
        style: {
          "border-color": "#b7790f",
          "underlay-opacity": 0.24,
          "underlay-padding": "10px"
        }
      },
      {
        selector: "node.loading",
        style: {
          "opacity": 0.58
        }
      },
      {
        selector: "edge",
        style: {
          "width": 2,
          "line-color": "#c7d0dc",
          "target-arrow-color": "#c7d0dc",
          "target-arrow-shape": "triangle",
          "curve-style": "bezier",
          "label": "data(relation)",
          "font-size": "18px",
          "color": "#8b97a7",
          "text-rotation": "autorotate",
          "text-margin-y": -8
        }
      },
      {
        selector: 'edge[relation="下一步"]',
        style: {
          "line-color": "#2196F3",
          "line-style": "solid",
          "width": 2,
          "target-arrow-shape": "triangle",
          "target-arrow-color": "#2196F3",
          "curve-style": "bezier",
          "label": "下一步",
          "font-size": "18px",
          "color": "#2196F3",
          "text-rotation": "autorotate",
          "text-margin-y": -10
        }
      }
    ],
    layout: {
      name: "preset"
    },
    wheelSensitivity: 0.2
  });

  console.log("Cytoscape实例创建成功");
  console.log("容器尺寸:", cy.width(), "x", cy.height());

  cy.on("tap", "node", event => expandNode(event.target));
  cy.on("mouseover", "node.expandable", () => { container.style.cursor = "pointer"; });
  cy.on("mouseout", "node", () => { container.style.cursor = "default"; });

  // 填充菜谱下拉框，再加载初始总览（L0菜品 + L1标签）
  await loadGraphDishOptions();
  await loadGraphOverview();

  } catch (error) {
    console.error("初始化失败:", error);
    $("graphInfo").textContent = `初始化失败: ${error.message}`;
  }
}

// 一键恢复到菜品与标签总览
$("graphBackBtn").addEventListener("click", collapseAllGraphNodes);

// 切换菜谱下拉框：选中某道菜谱则只显示该菜谱，选"全部菜谱"回到总览
$("graphDishSelect").addEventListener("change", event => {
  if (cy) loadGraphOverview(event.target.value);
});

// 适应画布
$("fitGraphBtn").addEventListener("click", () => {
  if (cy) {
    cy.fit(null, 50);
    toast("已适应画布");
  }
});

// ── 分层总览图（默认纵向列出全部菜谱各自的 L0-L4 分层图，下拉框用于跳转/筛选到单一菜谱） ──────
async function initLayeredTab() {
  const select = $("layeredDishSelect");
  try {
    const dishes = await fetchJson("/api/dishes");
    const list = Array.isArray(dishes) ? dishes : [];
    const options = list.map(d => `<option value="${escapeHtml(d.id)}">${escapeHtml(d.name || d.id)}</option>`).join("");
    select.innerHTML = `<option value="">全部菜谱</option>${options}`;
  } catch (error) {
    console.error("加载菜谱下拉列表失败:", error);
    $("layeredInfo").textContent = `加载菜谱列表失败: ${error.message}`;
  }
  loadLayeredGraph("");
}

const LAYERED_LEGEND = `
  <div class="layered-legend">
    <span class="lg">同色表示同一分支（标签/阶段/抽象步骤/步骤沿用上级颜色）</span>
  </div>
`;

async function loadLayeredGraph(dishId) {
  const wrap = $("layeredWrap");
  if (!dishId) {
    wrap.innerHTML = `<div class="empty">正在加载全部菜谱的分层知识图谱...</div>`;
    try {
      const data = await fetchJson("/api/graph/layered");
      const dishes = Array.isArray(data.dishes) ? data.dishes : [];
      if (dishes.length === 0) {
        wrap.innerHTML = `<div class="empty">数据库中暂无菜品</div>`;
        return;
      }
      const sections = dishes.map(d => `
        <section class="layered-dish-block" id="layered-${escapeHtml(d.dish_id)}">
          <h3 class="layered-dish-title">${escapeHtml(d.name || d.dish_id)}</h3>
          ${d.svg}
        </section>
      `).join("");
      wrap.innerHTML = `${LAYERED_LEGEND}${sections}`;
    } catch (error) {
      console.error("加载全部分层图失败:", error);
      wrap.innerHTML = `<div class="empty">加载失败: ${escapeHtml(error.message)}</div>`;
    }
    return;
  }
  wrap.innerHTML = `<div class="empty">正在加载「${escapeHtml(dishId)}」的分层图...</div>`;
  try {
    const data = await fetchJson(`/api/graph/layered/${encodeURIComponent(dishId)}`);
    wrap.innerHTML = `${LAYERED_LEGEND}${data.svg}`;
  } catch (error) {
    console.error("加载分层图失败:", error);
    wrap.innerHTML = `<div class="empty">加载失败: ${escapeHtml(error.message)}</div>`;
  }
}

$("layeredDishSelect").addEventListener("change", event => {
  loadLayeredGraph(event.target.value);
});

connect();
refreshData();
