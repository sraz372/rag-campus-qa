"""中文接口文档页（挂在 /docs）。

FastAPI 自带的 Swagger UI 界面文字是英文的，而且官方没有中文包；与其去仓库里
逐条替换 DOM 文案（Swagger 是 React 动态渲染，改起来又脆又丑），不如自己写一个
中文页：静态服务状态 + 两个接口的说明 + 一个能直接调 /ask 的表单。
英文原版还留着，在 /swagger。
"""

DOCS_HTML = """<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>校园知识库问答 · 接口文档</title>
<style>
  :root { --line:#e5e7eb; --ink:#111827; --dim:#6b7280; --brand:#0f766e; --bg:#f8fafc; }
  * { box-sizing:border-box; }
  body { margin:0; padding:32px 20px 64px; font:15px/1.7 -apple-system,"Segoe UI","Microsoft YaHei",sans-serif;
         color:var(--ink); background:var(--bg); }
  .wrap { max-width:860px; margin:0 auto; }
  h1 { font-size:22px; margin:0 0 6px; }
  .sub { color:var(--dim); font-size:14px; margin-bottom:22px; }
  .card { background:#fff; border:1px solid var(--line); border-radius:10px; padding:20px 22px; margin-bottom:18px; }
  .row { display:flex; align-items:center; gap:10px; flex-wrap:wrap; }
  .method { font:600 12px/1 ui-monospace,monospace; padding:5px 9px; border-radius:6px; color:#fff; letter-spacing:.4px; }
  .get { background:#2563eb; } .post { background:#0f766e; }
  code.path { font-family:ui-monospace,Consolas,monospace; font-size:14px; }
  .status { display:inline-flex; align-items:center; gap:6px; font-size:13px; padding:3px 9px; border-radius:999px; background:#f1f5f9; color:var(--dim); }
  .dot { width:8px; height:8px; border-radius:50%; background:#cbd5e1; }
  .ok .dot { background:#16a34a; } .bad .dot { background:#dc2626; }
  table { width:100%; border-collapse:collapse; margin:12px 0; font-size:14px; }
  th, td { border:1px solid var(--line); padding:8px 10px; text-align:left; vertical-align:top; }
  th { background:#f9fafb; font-weight:600; }
  pre { background:#0f172a; color:#e2e8f0; padding:14px 16px; border-radius:8px; overflow:auto; font-size:13px; line-height:1.6; }
  .hint { font-size:13px; color:var(--dim); }
  input, select, button { font:inherit; }
  input[type=text] { flex:1; min-width:240px; padding:9px 11px; border:1px solid var(--line); border-radius:8px; }
  select { padding:9px 8px; border:1px solid var(--line); border-radius:8px; background:#fff; }
  button { padding:9px 18px; border:0; border-radius:8px; background:var(--brand); color:#fff; cursor:pointer; }
  button:disabled { opacity:.6; cursor:default; }
  #out { margin-top:14px; }
  .ans { background:#f0fdfa; border:1px solid #99f6e4; border-radius:8px; padding:12px 14px; white-space:pre-wrap; }
  .src { font-size:13px; color:var(--dim); margin-top:8px; }
  .hit { border-top:1px dashed var(--line); padding:8px 0; font-size:13px; color:#374151; }
  a { color:var(--brand); }
</style>
</head>
<body>
<div class="wrap">
  <h1>校园知识库问答 · 接口文档</h1>
  <div class="sub">本地文档检索增强问答：答案带出处，知识库里没有就拒答。</div>

  <div class="card">
    <div class="row">
      <span class="status" id="health"><span class="dot"></span><span id="health-text">正在检查服务状态…</span></span>
    </div>
    <div class="hint" style="margin-top:10px">
      英文原版 Swagger UI：<a href="/swagger">/swagger</a>　·　ReDoc：<a href="/redoc">/redoc</a>
    </div>
  </div>

  <div class="card">
    <div class="row"><span class="method get">GET</span><code class="path">/health</code></div>
    <p>服务健康检查，顺便返回知识库里现在有多少个文本块。返回 <code>ok=false</code> 说明还没入库。</p>
<pre>{
  "ok": true,
  "chunks": 10
}</pre>
  </div>

  <div class="card">
    <div class="row"><span class="method post">POST</span><code class="path">/ask</code></div>
    <p>提问。服务会先在本地向量库里检索最相关的几段原文，再把这些原文交给大模型作答；
      资料里没有的内容会明确拒答，不会编造。</p>
    <table>
      <tr><th>参数</th><th>类型</th><th>必填</th><th>说明</th></tr>
      <tr><td><code>question</code></td><td>字符串</td><td>是</td><td>要问的问题，不能为空</td></tr>
      <tr><td><code>k</code></td><td>整数</td><td>否</td><td>检索几段原文参与作答，1–10，默认 4</td></tr>
    </table>
    <p class="hint">请求示例</p>
<pre>curl -X POST http://127.0.0.1:8000/ask \\
  -H "Content-Type: application/json" \\
  -d '{"question":"顶岗实习在第几学期？","k":4}'</pre>
    <p class="hint">响应示例</p>
<pre>{
  "answer": "顶岗实习在第 5、6 学期；实习结束提交 3000 字以上实习总结并由企业导师评分。[2]",
  "sources": ["课程大纲-人工智能技术应用.md"],
  "hits": [
    {"src": "课程大纲-人工智能技术应用.md", "score": 0.625, "text": "第 5、6 学期为顶岗实习……"}
  ]
}</pre>
  </div>

  <div class="card">
    <div class="row">
      <input type="text" id="q" placeholder="在这里直接问一句，例如：请假两天需要谁审批？">
      <select id="k">
        <option value="2">检索 2 段</option>
        <option value="4" selected>检索 4 段</option>
        <option value="6">检索 6 段</option>
      </select>
      <button id="btn">提问</button>
    </div>
    <div id="out"></div>
  </div>

  <p class="hint">说明：相似度低于 0.35 会直接判定为「知识库里没有相关内容」；即使过了阈值，模型也只会依据命中的原文作答。</p>
</div>

<script>
async function checkHealth() {
  const box = document.getElementById('health');
  const text = document.getElementById('health-text');
  try {
    const r = await fetch('/health');
    const d = await r.json();
    if (d.ok) {
      box.classList.add('ok');
      text.textContent = '服务正常，知识库 ' + d.chunks + ' 个文本块';
    } else {
      box.classList.add('bad');
      text.textContent = '知识库为空，请先执行 python -m app.ingest';
    }
  } catch (e) {
    box.classList.add('bad');
    text.textContent = '连不上服务';
  }
}

function esc(s) {
  return String(s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
}

async function ask() {
  const q = document.getElementById('q').value.trim();
  const out = document.getElementById('out');
  if (!q) { out.innerHTML = '<div class="hint">先输入一个问题。</div>'; return; }

  const btn = document.getElementById('btn');
  btn.disabled = true; btn.textContent = '检索中…';
  out.innerHTML = '<div class="hint">正在检索并生成答案…（首次调用要加载模型，可能需要几秒）</div>';

  try {
    const r = await fetch('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: q, k: Number(document.getElementById('k').value) })
    });
    const d = await r.json();
    if (!r.ok) {
      out.innerHTML = '<div class="ans">请求失败（' + r.status + '）：' + esc(JSON.stringify(d)) + '</div>';
      return;
    }
    let html = '<div class="ans">' + esc(d.answer) + '</div>';
    if (d.sources && d.sources.length) html += '<div class="src">来源：' + d.sources.map(esc).join('、') + '</div>';
    if (d.hits && d.hits.length) {
      html += '<div style="margin-top:10px">';
      d.hits.forEach((h, i) => {
        html += '<div class="hit"><b>[' + (i + 1) + '] ' + esc(h.src) + '</b>　相似度 ' + h.score +
                '<div>' + esc(h.text) + '…</div></div>';
      });
      html += '</div>';
    }
    out.innerHTML = html;
  } catch (e) {
    out.innerHTML = '<div class="ans">请求出错：' + esc(e.message) + '</div>';
  } finally {
    btn.disabled = false; btn.textContent = '提问';
  }
}

document.getElementById('btn').addEventListener('click', ask);
document.getElementById('q').addEventListener('keydown', e => { if (e.key === 'Enter') ask(); });
checkHealth();
</script>
</body>
</html>
"""
