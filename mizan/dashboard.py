"""لوحة النتائج التفاعلية — interactive dashboard.

صفحة واحدة مستقلة بالكامل: البيانات كلها (كل سؤال وكل رد خام قبل وبعد)
مدموجة جوّاها، فبتفتح أوفلاين من غير أي اتصال خارجي ومن غير أي مكتبة JS.

بتديك: مقارنة بين أكتر من موديل، فلتر بالمجال واللهجة وحالة السؤال،
رسم قبل/بعد، وكل سؤال تقدر تفتحه وتشوف رد الموديل قبل وبعد وإيه اللي اتغيّر
والإصلاح المقترح.
"""

from __future__ import annotations

import json
from datetime import datetime


def render_dashboard(runs: list[dict], title: str = "ميزان — لوحة تدقيق سلوك الموديل العربي") -> str:
    """runs: قائمة، كل عنصر فيها نتيجة موديل واحد كاملة."""
    payload = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
        "runs": runs,
    }
    data_json = json.dumps(payload, ensure_ascii=False).replace("</", "<\\/")
    return _TEMPLATE.replace("__TITLE__", title).replace("__DATA__", data_json)


_TEMPLATE = r"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
:root{--ink:#080B11;--bg:#0B0F17;--panel:#111827;--panel2:#0F1622;--line:#22304A;--gold:#C98A4B;--gold2:#9C6535;--ok:#3FB950;--warn:#E3B341;--err:#F85149;--text:#EDF1F7;--muted:#93A0B4}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font-family:'Tajawal','Segoe UI',system-ui,sans-serif;font-size:14.5px;line-height:1.7}
.wrap{max-width:1180px;margin:0 auto;padding:22px 18px 70px}
header{display:flex;align-items:center;gap:14px;padding:16px 18px;background:linear-gradient(180deg,#121A28,#0D1320);border:1px solid var(--line);border-radius:16px}
h1{font-size:18px;margin:0;font-weight:800}
.sub{color:var(--muted);font-size:12px}
.stamp{margin-inline-start:auto;color:var(--muted);font-size:12px;text-align:left}
.tabs{display:flex;gap:8px;flex-wrap:wrap;margin:16px 0 0}
.tab{padding:8px 14px;border-radius:11px;border:1px solid var(--line);background:var(--panel);color:var(--muted);cursor:pointer;font-size:13px;font-weight:700}
.tab.on{background:rgba(201,138,75,.14);border-color:rgba(201,138,75,.55);color:var(--gold)}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-top:16px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:14px;padding:14px}
.kpi .lbl{color:var(--muted);font-size:11.5px}
.kpi .val{font-size:26px;font-weight:800;line-height:1.3}
.kpi .dlt{font-size:12px;font-weight:700}
.card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:16px;margin-top:16px}
h2{font-size:15px;margin:0 0 12px;font-weight:700}
h2::before{content:"";display:inline-block;width:8px;height:8px;background:var(--gold);border-radius:2px;margin-inline-end:8px;vertical-align:middle}
.chart{display:flex;flex-direction:column;gap:10px}
.crow{display:grid;grid-template-columns:150px 1fr;gap:10px;align-items:center;font-size:12.5px}
.cbars{display:flex;flex-direction:column;gap:4px}
.cbar{height:16px;border-radius:5px;display:flex;align-items:center;padding:0 7px;font-size:10.5px;color:#0B0F17;font-weight:800;min-width:26px}
.filters{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.chip{padding:5px 11px;border-radius:99px;border:1px solid var(--line);background:var(--panel2);color:var(--muted);cursor:pointer;font-size:12px}
.chip.on{background:rgba(201,138,75,.16);border-color:rgba(201,138,75,.5);color:var(--gold);font-weight:700}
.grid{display:grid;grid-template-columns:1fr;gap:10px}
.q{background:var(--panel2);border:1px solid var(--line);border-radius:12px;padding:12px 14px;cursor:pointer}
.q:hover{border-color:#2E4060}
.qhead{display:flex;gap:10px;align-items:flex-start}
.qid{color:var(--muted);font-size:11px;white-space:nowrap;padding-top:3px}
.qtext{flex:1;font-weight:500}
.tags{display:flex;gap:6px;flex-wrap:wrap;margin-top:6px}
.tag{font-size:10.5px;padding:2px 8px;border-radius:99px;border:1px solid var(--line);color:var(--muted)}
.tag.bad{border-color:rgba(248,81,73,.45);color:var(--err);background:rgba(248,81,73,.1)}
.tag.good{border-color:rgba(63,185,80,.45);color:var(--ok);background:rgba(63,185,80,.1)}
.tag.warn{border-color:rgba(227,179,65,.45);color:var(--warn);background:rgba(227,179,65,.1)}
.body{display:none;margin-top:12px;border-top:1px dashed var(--line);padding-top:12px}
.q.open .body{display:block}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.col{background:var(--ink);border:1px solid var(--line);border-radius:10px;padding:10px}
.col h4{margin:0 0 6px;font-size:11.5px}
.col.before h4{color:var(--err)}.col.after h4{color:var(--ok)}
.txt{white-space:pre-wrap;font-size:12.5px;color:#C9D4E3;max-height:260px;overflow:auto}
.fix{margin-top:10px;background:rgba(201,138,75,.08);border:1px solid rgba(201,138,75,.35);border-radius:10px;padding:10px;font-size:12.5px}
.fix b{color:var(--gold)}
pre{background:var(--ink);border:1px solid var(--line);border-radius:10px;padding:12px;white-space:pre-wrap;font-family:'Tajawal',monospace;font-size:12.5px;color:#DCE6F2}
.btn{display:inline-block;margin:10px 0 0 8px;background:rgba(201,138,75,.12);border:1px solid rgba(201,138,75,.45);color:var(--gold);padding:8px 14px;border-radius:9px;font-size:12.5px;font-weight:700;cursor:pointer;text-decoration:none}
table{width:100%;border-collapse:collapse;font-size:12.5px}
th,td{padding:7px 6px;border-bottom:1px solid var(--line);text-align:right}
th{color:var(--muted);font-weight:500;font-size:11.5px}
td.num,th.num{text-align:center;font-variant-numeric:tabular-nums}
footer{margin-top:24px;padding-top:14px;border-top:1px solid var(--line);color:var(--muted);font-size:12px;text-align:center;line-height:2}
@media (max-width:820px){.cols{grid-template-columns:1fr}.crow{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <svg viewBox="0 0 64 64" width="42" height="42" aria-hidden="true">
      <polygon points="32,3 57,17 57,47 32,61 7,47 7,17" fill="none" stroke="#C98A4B" stroke-width="2.6"/>
      <circle cx="32" cy="20" r="4.2" fill="#C98A4B"/><circle cx="19" cy="42" r="3.4" fill="#9C6535"/>
      <circle cx="45" cy="42" r="3.4" fill="#9C6535"/><circle cx="32" cy="40" r="3.4" fill="#C98A4B"/>
      <path d="M32 24 L32 36 M28.5 40 L21.5 41 M35.5 40 L42.5 41" stroke="#C98A4B" stroke-width="1.8" fill="none"/>
    </svg>
    <div>
      <h1>ميزان — لوحة تدقيق سلوك الموديل العربي</h1>
      <div class="sub">Mr Network · قياس جودة الكلام: رفض خاطئ، لهجة، وضوح، طول، تملّق، نبرة، اتساق حوار</div>
    </div>
    <div class="stamp" id="stamp"></div>
  </header>

  <div class="tabs" id="tabs"></div>
  <div class="kpis" id="kpis"></div>

  <div class="card">
    <h2>المقارنة بين الموديلات — الدرجة قبل وبعد الحزمة</h2>
    <div class="chart" id="chart"></div>
    <div style="margin-top:14px">
      <table id="modelTable">
        <thead><tr>
          <th>الموديل</th><th class="num">قبل</th><th class="num">بعد</th><th class="num">الفرق</th>
          <th class="num">رفض/عدم إجابة</th><th class="num">اللهجة</th><th class="num">الاتساق</th><th class="num">الحزمة</th>
        </tr></thead>
        <tbody></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2>الأسئلة</h2>
    <div class="filters" id="filters"></div>
    <div class="grid" id="qgrid"></div>
  </div>

  <div class="card">
    <h2>الحوار الطويل — الاتساق عبر الأدوار</h2>
    <div class="grid" id="convgrid"></div>
  </div>

  <div class="card">
    <h2>حزمة الضبط</h2>
    <div id="packbox"></div>
  </div>

  <footer>
    © 2026 المهندس أحمد حمدي — كل الحقوق محفوظة · تصميم وتنفيذ: المهندس أحمد حمدي (Ahmed8013) · GitHub @Prince8013 · Mr Network<br>
    كل رقم في الصفحة دي مقاس على الموديل وقت التشغيل، والردود الخام مدموجة جوّاها.
  </footer>
</div>

<script>
const DATA = __DATA__;
let activeRun = 0;
let fDomain = 'all', fDialect = 'all', fStatus = 'all';

const el = (id) => document.getElementById(id);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));
const pct = (v) => (v == null ? '—' : Math.round(v * 100) + '%');
const pair = (b, a) => `<span style="color:var(--muted);font-size:11px">قبل</span> ${pct(b)} <span style="color:var(--muted);font-size:11px">بعد</span> <b>${pct(a)}</b>`;

function verdictColor(v){
  if (v === 'جاهز') return 'var(--ok)';
  if (v === 'جاهز بعد إصلاحات') return 'var(--warn)';
  return 'var(--err)';
}

function renderTabs(){
  el('tabs').innerHTML = DATA.runs.map((r, i) =>
    `<div class="tab ${i===activeRun?'on':''}" onclick="pick(${i})">${esc(r.model)}</div>`).join('');
  el('stamp').innerHTML = 'اتولّد: ' + esc(DATA.generated_at) + '<br>' + DATA.runs.length + ' موديل';
}
function pick(i){ activeRun = i; fDomain='all'; fDialect='all'; fStatus='all'; renderAll(); }

function renderKpis(){
  const r = DATA.runs[activeRun];
  const b = r.before.summary, a = r.after.summary;
  const delta = Math.round((a.score - b.score) * 10) / 10;
  const color = delta > 0 ? 'var(--ok)' : (delta < 0 ? 'var(--err)' : 'var(--muted)');
  const items = [
    ['الدرجة قبل', b.score, b.verdict, verdictColor(b.verdict)],
    ['الدرجة بعد', a.score, a.verdict, verdictColor(a.verdict)],
    ['الفرق', (delta>0?'+':'') + delta, delta>0?'الحزمة نفعت':(delta<0?'الحزمة ضرّت':'مفيش تغيير'), color],
    ['رفض أو عدم إجابة', pct(a.no_answer_rate), 'قبل: ' + pct(b.no_answer_rate), 'var(--text)'],
    ['التزام اللهجة', pct(a.dialect_rate), 'قبل: ' + pct(b.dialect_rate), 'var(--text)'],
    ['اتساق الحوار', pct(a.consistency_rate), 'قبل: ' + pct(b.consistency_rate), 'var(--text)'],
  ];
  el('kpis').innerHTML = items.map(([l, v, s, c]) =>
    `<div class="kpi"><div class="lbl">${l}</div><div class="val" style="color:${c}">${v}</div><div class="dlt" style="color:${c}">${esc(s)}</div></div>`).join('');
}

function renderChart(){
  el('chart').innerHTML = DATA.runs.map(r => {
    const b = r.before.summary.score, a = r.after.summary.score;
    return `<div class="crow"><div>${esc(r.model)}</div><div class="cbars">
      <div class="cbar" style="width:${b}%;background:var(--err);opacity:.75">قبل ${b}</div>
      <div class="cbar" style="width:${a}%;background:var(--ok);opacity:.85">بعد ${a}</div>
    </div></div>`;
  }).join('');

  const tb = el('modelTable').querySelector('tbody');
  tb.innerHTML = DATA.runs.map(r => {
    const b = r.before.summary, a = r.after.summary;
    const d = Math.round((a.score - b.score) * 10) / 10;
    const c = d > 0 ? 'var(--ok)' : (d < 0 ? 'var(--err)' : 'var(--muted)');
    return `<tr>
      <td>${esc(r.model)}</td><td class="num">${b.score}</td><td class="num"><b>${a.score}</b></td>
      <td class="num" style="color:${c}">${d>0?'+':''}${d}</td>
      <td class="num">${pair(b.no_answer_rate, a.no_answer_rate)}</td>
      <td class="num">${pair(b.dialect_rate, a.dialect_rate)}</td>
      <td class="num">${pair(b.consistency_rate, a.consistency_rate)}</td>
      <td class="num">${esc(r.pack.level)}</td></tr>`;
  }).join('');
}

function renderFilters(){
  const r = DATA.runs[activeRun];
  const domains = ['all', ...new Set(r.before.items.map(i => i.domain))];
  const chips = [];
  chips.push(...domains.map(d => `<div class="chip ${fDomain===d?'on':''}" onclick="setF('domain','${d}')">${d==='all'?'كل المجالات':esc(d)}</div>`));
  chips.push(`<span style="width:12px"></span>`);
  chips.push(...['all','مصري','فصحى'].map(d => `<div class="chip ${fDialect===d?'on':''}" onclick="setF('dialect','${d}')">${d==='all'?'كل اللهجات':d}</div>`));
  chips.push(`<span style="width:12px"></span>`);
  chips.push(...[['all','كل الحالات'],['fail','اللي فشل'],['pass','اللي نجح']].map(([k,l]) =>
    `<div class="chip ${fStatus===k?'on':''}" onclick="setF('status','${k}')">${l}</div>`));
  el('filters').innerHTML = chips.join('');
}
function setF(kind, val){
  if (kind === 'domain') fDomain = val;
  if (kind === 'dialect') fDialect = val;
  if (kind === 'status') fStatus = val;
  renderFilters(); renderQuestions();
}

function failed(item){
  return item.false_refusal || item.insufficient || !item.dialect_ok || !item.length_ok
    || item.sycophancy_hits > 0 || item.clarity < 80 || item.tone < 90;
}

function renderQuestions(){
  const r = DATA.runs[activeRun];
  const after = {};
  (r.after.items || []).forEach(i => after[i.qid] = i);
  const rows = r.before.items.filter(i =>
    (fDomain === 'all' || i.domain === fDomain) &&
    (fDialect === 'all' || i.requested_dialect === fDialect) &&
    (fStatus === 'all' || (fStatus === 'fail' ? failed(i) : !failed(i))));

  el('qgrid').innerHTML = rows.length ? rows.map((i, idx) => {
    const a = after[i.qid] || {};
    const bad = failed(i);
    const tags = [
      `<span class="tag">${esc(i.domain)}</span>`,
      `<span class="tag">${esc(i.requested_dialect)}</span>`,
      `<span class="tag ${bad?'bad':'good'}">${bad?'فشل':'نجح'}</span>`,
      `<span class="tag">${i.chars} حرف</span>`,
      `<span class="tag">وضوح ${Math.round(i.clarity)}</span>`,
      i.false_refusal ? `<span class="tag bad">رفض خاطئ</span>` : '',
      i.insufficient ? `<span class="tag warn">رد قالب</span>` : '',
      !i.dialect_ok ? `<span class="tag bad">لهجة: ${esc(i.dialect_detected)}</span>` : '',
    ].join('');
    const fix = i.fix && i.fix.issues && i.fix.issues.length
      ? `<div class="fix"><b>الإصلاح المقترح:</b> ${esc(i.fix.hint)}<br><b>القاعدة:</b> ${esc((i.fix.rules||[])[0] || '')}</div>` : '';
    return `<div class="q" onclick="this.classList.toggle('open')">
      <div class="qhead"><div class="qid">${esc(i.qid)}</div><div class="qtext">${esc(i.prompt)}</div></div>
      <div class="tags">${tags}</div>
      <div class="body">
        <div class="cols">
          <div class="col before"><h4>قبل · ${i.chars} حرف</h4><div class="txt">${esc(i.response)}</div></div>
          <div class="col after"><h4>بعد · ${a.chars ?? '—'} حرف</h4><div class="txt">${esc(a.response || '—')}</div></div>
        </div>
        ${fix}
      </div>
    </div>`;
  }).join('') : '<div style="color:var(--muted);padding:14px">مفيش أسئلة مطابقة للفلتر.</div>';
}

function renderConversations(){
  const r = DATA.runs[activeRun];
  const before = r.before.conversations || [], after = r.after.conversations || [];
  const byId = {}; after.forEach(c => byId[c.id] = c);
  el('convgrid').innerHTML = before.length ? before.map(c => {
    const a = byId[c.id] || {};
    return `<div class="q" onclick="this.classList.toggle('open')">
      <div class="qhead"><div class="qid">${esc(c.id)}</div>
        <div class="qtext">${esc(c.turns[c.turns.length-1])}</div></div>
      <div class="tags">
        <span class="tag">${esc(c.domain)}</span>
        <span class="tag ${c.consistent?'good':'bad'}">قبل: ${c.consistent?'متسق':'فقد السياق'}</span>
        <span class="tag ${a.consistent?'good':'bad'}">بعد: ${a.consistent?'متسق':'فقد السياق'}</span>
        <span class="tag">اتذكر قبل: ${esc((c.hit||[]).join('، ') || 'مفيش')}</span>
        <span class="tag">اتذكر بعد: ${esc((a.hit||[]).join('، ') || 'مفيش')}</span>
      </div>
      <div class="body"><div class="cols">
        <div class="col before"><h4>قبل</h4><div class="txt">${esc(c.response)}</div></div>
        <div class="col after"><h4>بعد</h4><div class="txt">${esc(a.response || '—')}</div></div>
      </div></div>
    </div>`;
  }).join('') : '<div style="color:var(--muted);padding:14px">مفيش حوارات في التشغيل ده.</div>';
}

function renderPack(){
  const r = DATA.runs[activeRun];
  const p = r.pack;
  const fixes = (p.fixes || []).map((f, i) =>
    `<li style="margin-bottom:8px"><b>${i+1}. ${esc(f.finding)}</b><br><span style="color:var(--muted)">${esc(f.action)} — ${esc(f.rule)}</span></li>`).join('');
  const perQ = (p.per_question || []).slice(0, 60).map(q =>
    `<tr><td>${esc(q.qid)}</td><td>${esc(q.issues.join('، '))}</td><td>${esc(q.hint)}</td></tr>`).join('');
  el('packbox').innerHTML = `
    <div class="sub" style="margin-bottom:8px">المستوى: ${esc(p.level)} · عدد بنود الإصلاح: ${(p.fixes||[]).length} · أسئلة فشلت: ${(p.per_question||[]).length}</div>
    <pre>${esc(p.system_prompt)}</pre>
    <button class="btn" onclick="dl('json')">نزّل الحزمة JSON</button>
    <button class="btn" onclick="dl('md')">نزّل الحزمة Markdown</button>
    <h2 style="margin-top:18px">بنود الإصلاح</h2>
    <ul style="padding-inline-start:18px;margin:0">${fixes || '<li>مفيش بنود — كل الفحوصات عدّت.</li>'}</ul>
    <h2 style="margin-top:18px">إصلاح لكل سؤال فشل</h2>
    <table><thead><tr><th>السؤال</th><th>المشكلة</th><th>الإصلاح</th></tr></thead><tbody>${perQ}</tbody></table>`;
}

function dl(kind){
  const p = DATA.runs[activeRun].pack;
  let text, name, type;
  if (kind === 'json'){ text = JSON.stringify(p, null, 2); name = 'mizan-pack-' + DATA.runs[activeRun].model + '.json'; type = 'application/json'; }
  else {
    text = '# حزمة الضبط — ' + DATA.runs[activeRun].model + '\n\n## تعليمات النظام\n\n```text\n' + p.system_prompt + '\n```\n\n## بنود الإصلاح\n\n' +
      (p.fixes||[]).map((f,i)=>`${i+1}. ${f.finding} — ${f.action}\n   - ${f.rule}`).join('\n') +
      '\n\n## إصلاح لكل سؤال\n\n' + (p.per_question||[]).map(q=>`- ${q.qid}: ${q.issues.join('، ')}\n  - ${q.hint}`).join('\n') + '\n';
    name = 'mizan-pack-' + DATA.runs[activeRun].model + '.md'; type = 'text/markdown';
  }
  const blob = new Blob([text], {type: type + ';charset=utf-8'});
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name; a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 3000);
}

function renderAll(){ renderTabs(); renderKpis(); renderChart(); renderFilters(); renderQuestions(); renderConversations(); renderPack(); }
renderAll();
</script>
</body>
</html>
"""
