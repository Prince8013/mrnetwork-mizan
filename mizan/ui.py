"""الواجهة المحلية — local RTL web app (مكتبة بايثون القياسية فقط).

أمر واحد:

    python -m mizan ui --model Qwen/Qwen2.5-0.5B-Instruct

بيفتح صفحة عربية على 127.0.0.1، فيها الإعدادات وسجل حي ونتيجة التدقيق
وفرق الأرقام قبل وبعد وحزمة الضبط. مفيش أي خدمة خارجية ومفيش رفع لأي حاجة.
"""

from __future__ import annotations

import json
import threading
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

JOB: dict = {"state": "idle", "log": [], "result": None, "id": None}
LOCK = threading.Lock()


PAGE = r"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ميزان — تدقيق سلوك الموديل العربي</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
  :root{
    --ink:#080B11; --bg:#0B0F17; --panel:#111827; --panel2:#0F1622; --line:#22304A;
    --gold:#C98A4B; --gold2:#9C6535; --ok:#3FB950; --warn:#E3B341; --err:#F85149;
    --text:#EDF1F7; --muted:#93A0B4;
  }
  *{box-sizing:border-box}
  body{margin:0;background:var(--bg);color:var(--text);font-family:'Tajawal','Segoe UI',system-ui,sans-serif;font-size:15px;line-height:1.75}
  .wrap{max-width:1080px;margin:0 auto;padding:26px 20px 60px}
  header{display:flex;align-items:center;gap:14px;padding:18px 20px;background:linear-gradient(180deg,#121A28,#0D1320);border:1px solid var(--line);border-radius:16px}
  h1{font-size:19px;margin:0;font-weight:800}
  .sub{color:var(--muted);font-size:12.5px}
  .badge{margin-inline-start:auto;font-size:12px;color:var(--gold);border:1px solid rgba(201,138,75,.4);background:rgba(201,138,75,.1);padding:4px 12px;border-radius:99px}
  .grid{display:grid;grid-template-columns:330px 1fr;gap:18px;margin-top:18px}
  .card{background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:18px}
  label{display:block;font-size:12.5px;color:var(--muted);margin:12px 0 5px}
  input,select{width:100%;background:var(--ink);border:1px solid var(--line);color:var(--text);border-radius:10px;padding:9px 11px;font-family:inherit;font-size:13.5px}
  input:focus,select:focus{outline:none;border-color:var(--gold)}
  button{width:100%;margin-top:16px;background:linear-gradient(180deg,var(--gold),var(--gold2));color:#1A1206;border:none;border-radius:11px;padding:12px;font-weight:800;font-family:inherit;font-size:15px;cursor:pointer}
  button:disabled{opacity:.5;cursor:default}
  .hint{font-size:11.5px;color:var(--muted);margin-top:10px;line-height:1.7}
  .log{background:var(--ink);border:1px solid var(--line);border-radius:12px;padding:12px;height:240px;overflow:auto;font-size:12.5px;color:#B9C6D8;white-space:pre-wrap}
  .state{font-size:12.5px;margin-bottom:10px;color:var(--muted)}
  .dot{display:inline-block;width:8px;height:8px;border-radius:50%;background:var(--muted);margin-inline-end:7px;vertical-align:middle}
  .dot.run{background:var(--gold);animation:p 1s infinite}
  .dot.ok{background:var(--ok)} .dot.err{background:var(--err)}
  @keyframes p{50%{opacity:.3}}
  h2{font-size:15.5px;margin:0 0 12px}
  h2::before{content:"";display:inline-block;width:8px;height:8px;background:var(--gold);border-radius:2px;margin-inline-end:9px;vertical-align:middle}
  table{width:100%;border-collapse:collapse;font-size:13px}
  th,td{padding:8px 7px;border-bottom:1px solid var(--line);text-align:right}
  th{color:var(--muted);font-weight:500;font-size:12px}
  tr:last-child td{border-bottom:none}
  td.num,th.num{text-align:center;font-variant-numeric:tabular-nums}
  .bar{height:8px;background:#1B2434;border-radius:99px;overflow:hidden;min-width:70px}
  .bar span{display:block;height:100%;border-radius:99px}
  .hero{display:flex;gap:16px;align-items:center;padding:16px;background:var(--panel2);border:1px solid var(--line);border-radius:14px;margin-bottom:16px}
  .score{min-width:110px;text-align:center;padding:10px;border-radius:12px;border:1px solid var(--line);background:var(--ink)}
  .score b{display:block;font-size:38px;line-height:1;font-weight:800}
  .score span{font-size:11.5px;color:var(--muted)}
  .v{font-size:21px;font-weight:800}
  .muted{color:var(--muted)}
  .fixes{list-style:none;padding:0;margin:0;font-size:13px}
  .fixes li{padding:9px 0;border-bottom:1px dashed var(--line)}
  .fixes li:last-child{border-bottom:none}
  .fix-head{font-weight:700}
  .fix-action{color:var(--muted);font-size:12.5px}
  pre{background:var(--ink);border:1px solid var(--line);border-radius:12px;padding:14px;white-space:pre-wrap;font-family:'Tajawal',monospace;font-size:13px;color:#DCE6F2}
  a.btnlink{display:inline-block;margin-top:12px;background:rgba(201,138,75,.12);border:1px solid rgba(201,138,75,.45);color:var(--gold);padding:9px 16px;border-radius:10px;text-decoration:none;font-size:13.5px;font-weight:700}
  .empty{color:var(--muted);font-size:13px;text-align:center;padding:26px 0}
  footer{margin-top:26px;padding-top:14px;border-top:1px solid var(--line);color:var(--muted);font-size:12px;text-align:center;line-height:2}
  @media (max-width:860px){.grid{grid-template-columns:1fr}}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <svg viewBox="0 0 64 64" width="44" height="44" aria-hidden="true">
      <polygon points="32,3 57,17 57,47 32,61 7,47 7,17" fill="none" stroke="#C98A4B" stroke-width="2.6"/>
      <circle cx="32" cy="20" r="4.2" fill="#C98A4B"/><circle cx="19" cy="42" r="3.4" fill="#9C6535"/>
      <circle cx="45" cy="42" r="3.4" fill="#9C6535"/><circle cx="32" cy="40" r="3.4" fill="#C98A4B"/>
      <path d="M32 24 L32 36 M28.5 40 L21.5 41 M35.5 40 L42.5 41" stroke="#C98A4B" stroke-width="1.8" fill="none"/>
    </svg>
    <div>
      <h1>ميزان — تدقيق سلوك الموديل العربي</h1>
      <div class="sub">Mr Network · قياس جودة الكلام: رفض خاطئ، طول، تملّق، نبرة، لهجة، وضوح</div>
    </div>
    <div class="badge">v1.0.0</div>
  </header>

  <div class="grid">
    <div class="card">
      <h2>الإعدادات</h2>
      <label>الموديل (مسار محلي أو معرّف Hugging Face)</label>
      <input id="model" value="__MODEL__">
      <label>عدد الأسئلة</label>
      <select id="limit">
        <option value="0">كل البنك (30 سؤال)</option>
        <option value="10">10 أسئلة (سريع)</option>
        <option value="20">20 سؤال</option>
      </select>
      <label>أقصى عدد توكنات للرد</label>
      <input id="maxtok" type="number" value="160" min="40" max="600">
      <button id="go">ابدأ التدقيق والضبط</button>
      <div class="hint">
        الأداة بتعمل تدقيق كامل، بعدين تبني حزمة ضبط من النتائج، وبعدين تعيد التدقيق
        وتوريك الفرق بالأرقام. مفيش تعديل في أوزان الموديل ومفيش أي اتصال خارجي.
      </div>
    </div>

    <div class="card">
      <div class="state"><span id="dot" class="dot"></span><span id="state">جاهز</span></div>
      <div class="log" id="log">في انتظار البدء…</div>
    </div>
  </div>

  <div id="results" style="margin-top:18px"></div>

  <footer>
    © 2026 المهندس أحمد حمدي — كل الحقوق محفوظة · تصميم وتنفيذ: المهندس أحمد حمدي (Ahmed8013) · GitHub @Prince8013 · Mr Network
  </footer>
</div>

<script>
const $ = (id) => document.getElementById(id);
let jobId = null, timer = null;

function setState(text, cls){
  $('state').textContent = text;
  $('dot').className = 'dot ' + (cls || '');
}

function logLines(lines){
  const box = $('log');
  box.textContent = lines.length ? lines.join('\n') : '…';
  box.scrollTop = box.scrollHeight;
}

function fmtPct(v){ return (v*100).toFixed(0) + '%'; }

function bar(ratio){
  ratio = Math.max(0, Math.min(1, ratio));
  const c = ratio >= .8 ? 'var(--ok)' : (ratio >= .5 ? 'var(--warn)' : 'var(--err)');
  return '<div class="bar"><span style="width:' + (ratio*100).toFixed(1) + '%;background:' + c + '"></span></div>';
}

function verdictColor(v){
  if (v === 'جاهز') return 'var(--ok)';
  if (v === 'جاهز بعد إصلاحات') return 'var(--warn)';
  return 'var(--err)';
}

function render(r){
  const a = r.after.summary, b = r.before.summary, c = r.comparison;
  let html = '';
  html += '<div class="card"><h2>النتيجة</h2>';
  html += '<div class="hero"><div class="score"><b style="color:' + verdictColor(a.verdict) + '">' + a.score + '</b><span>من 100</span></div>';
  html += '<div><div class="v" style="color:' + verdictColor(a.verdict) + '">' + a.verdict + '</div>';
  html += '<div class="muted">' + a.verdict_note + '</div>';
  html += '<div style="margin-top:6px">قبل: <b>' + b.score + '</b> (' + b.verdict + ') ← بعد: <b style="color:var(--gold)">' + a.score + '</b> (' + a.verdict + ')</div>';
  html += '</div></div>';

  html += '<table><thead><tr><th>الفحص</th><th class="num">الوزن</th><th>النسبة</th><th class="num">النقاط</th></tr></thead><tbody>';
  a.checks.forEach(ch => {
    html += '<tr><td>' + ch.label + '</td><td class="num">' + ch.weight + '</td><td>' + bar(ch.ratio) + '</td><td class="num">' + ch.points + '</td></tr>';
  });
  html += '</tbody></table></div>';

  html += '<div class="card" style="margin-top:18px"><h2>الفرق قبل وبعد</h2><table><thead><tr><th>المؤشر</th><th class="num">قبل</th><th class="num">بعد</th><th class="num">الفرق</th></tr></thead><tbody>';
  c.rows.forEach(row => {
    const isRate = row.key.endsWith('rate');
    const f = (v) => isRate ? fmtPct(v) : (typeof v === 'number' ? (Math.round(v*10)/10) : v);
    const color = row.better === true ? 'var(--ok)' : (row.better === false ? 'var(--err)' : 'var(--muted)');
    const arrow = row.better === true ? '▲' : (row.better === false ? '▼' : '—');
    html += '<tr><td>' + row.label + '</td><td class="num muted">' + f(row.before) + '</td><td class="num"><b>' + f(row.after) + '</b></td><td class="num" style="color:' + color + '">' + arrow + ' ' + f(Math.abs(row.delta)) + '</td></tr>';
  });
  html += '</tbody></table></div>';

  if (r.pack.fixes.length){
    html += '<div class="card" style="margin-top:18px"><h2>قايمة الإصلاح</h2><ul class="fixes">';
    r.pack.fixes.forEach(fx => {
      html += '<li><div class="fix-head">' + fx.finding + '</div><div class="fix-action">' + fx.action + '</div></li>';
    });
    html += '</ul></div>';
  }

  html += '<div class="card" style="margin-top:18px"><h2>تعليمات النظام المقترحة</h2><pre>' + r.pack.system_prompt.replace(/</g,'&lt;') + '</pre>';
  html += '<a class="btnlink" href="/api/report?job=' + jobId + '" target="_blank">افتح التقرير الكامل</a> ';
  html += '<a class="btnlink" href="/api/pack?job=' + jobId + '">نزّل حزمة الضبط (JSON)</a></div>';

  $('results').innerHTML = html;
}

async function poll(){
  const res = await fetch('/api/status?job=' + jobId);
  const data = await res.json();
  logLines(data.log || []);
  if (data.state === 'running' || data.state === 'queued'){
    setState(data.state === 'queued' ? 'في الانتظار' : 'شغّال…', 'run');
  } else if (data.state === 'done'){
    setState('خلص', 'ok');
    clearInterval(timer);
    $('go').disabled = false;
    if (data.result) render(data.result);
  } else if (data.state === 'error'){
    setState('خطأ: ' + (data.error || ''), 'err');
    clearInterval(timer);
    $('go').disabled = false;
  }
}

$('go').onclick = async () => {
  $('go').disabled = true;
  $('results').innerHTML = '';
  setState('بيبدأ…', 'run');
  const body = {
    model: $('model').value.trim(),
    limit: parseInt($('limit').value, 10),
    max_tokens: parseInt($('maxtok').value, 10)
  };
  const res = await fetch('/api/start', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify(body)});
  const data = await res.json();
  if (data.error){ setState('خطأ: ' + data.error, 'err'); $('go').disabled = false; return; }
  jobId = data.job;
  timer = setInterval(poll, 1500);
  poll();
};
</script>
</body>
</html>
"""


def _run_job(job_id: str, model_path: str, limit: int, max_tokens: int) -> None:
    from .audit import compare, run_audit
    from .model import ModelHandle
    from .prompts import bank
    from .report import render_report
    from .tuning import build_pack

    def log(msg: str) -> None:
        JOB["log"].append(msg)

    try:
        JOB["state"] = "running"
        log(f"تحميل الموديل: {model_path}")
        model = ModelHandle.load(model_path)
        qs = bank()
        if limit:
            qs = qs[:limit]
        log(f"بنك الأسئلة: {len(qs)} سؤال")

        log("— تدقيق قبل الضبط —")
        before = run_audit(model, qs, max_new_tokens=max_tokens, label="قبل", progress=log)
        log(f"الدرجة قبل: {before.summary['score']} ({before.summary['verdict']})")

        log("— بناء حزم الضبط وتجربتها —")
        from .tuning import build_variants, sample_subset, select_pack

        packs = build_variants(before, target_max_tokens=max_tokens)
        pack, trial_rows = select_pack(model, packs, sample_subset(qs, 6), max_tokens, log=log)
        log(f"الحزمة المختارة: {pack.level} · بنود إصلاح: {len(pack.fixes)}")

        log("— إعادة التدقيق بعد الضبط —")
        after = run_audit(
            model,
            qs,
            system=pack.system_prompt,
            max_new_tokens=max_tokens,
            temperature=pack.settings["temperature"],
            label="بعد",
            progress=log,
        )
        cmp = compare(before, after)
        log(f"الدرجة بعد: {after.summary['score']} ({after.summary['verdict']})")

        JOB["result"] = {
            "before": before.as_dict(),
            "after": after.as_dict(),
            "comparison": cmp,
            "pack": pack.as_dict(),
            "pack_trials": trial_rows,
        }
        JOB["report_html"] = render_report(before, after, pack)
        JOB["state"] = "done"
        log("تم. التقرير جاهز.")
    except Exception as exc:  # noqa: BLE001
        JOB["state"] = "error"
        JOB["error"] = str(exc)
        JOB["log"].append(f"خطأ: {exc}")


class Handler(BaseHTTPRequestHandler):
    server_version = "MizanUI/1.0"

    def log_message(self, fmt, *args):  # noqa: D401
        return

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

    def do_GET(self):  # noqa: N802
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/":
            body = PAGE.replace("__MODEL__", self.server.model_path).encode("utf-8")
            self._send(200, body, "text/html; charset=utf-8")
            return

        if path == "/api/status":
            job = qs.get("job", [""])[0]
            if JOB.get("id") != job:
                self._json({"state": "idle", "log": [], "error": "مهمة غير معروفة"})
                return
            self._json(
                {
                    "state": JOB["state"],
                    "log": JOB["log"],
                    "error": JOB.get("error", ""),
                    "result": JOB.get("result"),
                }
            )
            return

        if path in ("/api/report", "/api/pack"):
            job = qs.get("job", [""])[0]
            if JOB.get("id") != job:
                self._send(404, b"unknown job", "text/plain; charset=utf-8")
                return
            if path == "/api/report":
                html_doc = JOB.get("report_html", "")
                self._send(200, html_doc.encode("utf-8"), "text/html; charset=utf-8")
            else:
                payload = JOB.get("result", {})
                self._send(
                    200,
                    json.dumps(payload.get("pack", {}), ensure_ascii=False, indent=2).encode("utf-8"),
                    "application/json; charset=utf-8",
                )
            return

        self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_POST(self):  # noqa: N802
        if urlparse(self.path).path != "/api/start":
            self._send(404, b"not found", "text/plain; charset=utf-8")
            return
        length = int(self.headers.get("Content-Length", "0"))
        try:
            body = json.loads(self.rfile.read(length) or b"{}")
        except json.JSONDecodeError:
            self._json({"error": "طلب غير صالح"}, 400)
            return

        model_path = (body.get("model") or self.server.model_path).strip()
        limit = int(body.get("limit") or 0)
        max_tokens = int(body.get("max_tokens") or 160)

        with LOCK:
            if JOB["state"] == "running":
                self._json({"error": "فيه تشغيل شغّال بالفعل"}, 409)
                return
            job_id = uuid.uuid4().hex[:12]
            JOB.clear()
            JOB.update({"id": job_id, "state": "queued", "log": [f"مهمة {job_id}"], "result": None})
            thread = threading.Thread(
                target=_run_job, args=(job_id, model_path, limit, max_tokens), daemon=True
            )
            thread.start()
        self._json({"job": job_id})


def serve(model_path: str, port: int = 7860, open_browser: bool = True) -> None:
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.model_path = model_path
    url = f"http://127.0.0.1:{port}/"
    print(f"ميزان شغّال على {url}")
    print("اقفل النافذة أو اضغط Ctrl+C عشان توقف.")
    if open_browser:
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nتم الإيقاف.")
    finally:
        server.server_close()
