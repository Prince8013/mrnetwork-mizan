"""تقرير التدقيق — HTML عربي RTL بهوية Mr Network."""

from __future__ import annotations

import html
from datetime import datetime

from .audit import AuditResult, compare
from .tuning import TuningPack

PALETTE = {
    "ink": "#080B11",
    "bg": "#0B0F17",
    "panel": "#111827",
    "panel2": "#0F1622",
    "line": "#22304A",
    "gold": "#C98A4B",
    "gold2": "#9C6535",
    "ok": "#3FB950",
    "warn": "#E3B341",
    "err": "#F85149",
    "text": "#EDF1F7",
    "muted": "#93A0B4",
}

LOGO = """<svg viewBox="0 0 64 64" width="46" height="46" aria-hidden="true">
  <polygon points="32,3 57,17 57,47 32,61 7,47 7,17" fill="none" stroke="{gold}" stroke-width="2.6"/>
  <circle cx="32" cy="20" r="4.2" fill="{gold}"/>
  <circle cx="19" cy="42" r="3.4" fill="{gold2}"/>
  <circle cx="45" cy="42" r="3.4" fill="{gold2}"/>
  <circle cx="32" cy="40" r="3.4" fill="{gold}"/>
  <path d="M32 24 L32 36 M28.5 40 L21.5 41 M35.5 40 L42.5 41" stroke="{gold}" stroke-width="1.8" fill="none"/>
</svg>""".format(**PALETTE)


def _esc(x) -> str:
    return html.escape(str(x), quote=True)


def _pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def _bar(ratio: float, good_high: bool = True) -> str:
    ratio = max(0.0, min(1.0, ratio))
    if ratio >= 0.8:
        color = PALETTE["ok"]
    elif ratio >= 0.5:
        color = PALETTE["warn"]
    else:
        color = PALETTE["err"]
    return (
        f'<div class="bar"><span style="width:{ratio * 100:.1f}%;background:{color}"></span></div>'
    )


def _verdict_color(verdict: str) -> str:
    if verdict == "جاهز":
        return PALETTE["ok"]
    if verdict == "جاهز بعد إصلاحات":
        return PALETTE["warn"]
    return PALETTE["err"]


def _check_rows(summary: dict) -> str:
    out = []
    for c in summary["checks"]:
        color = PALETTE["ok"] if c["passed"] else (PALETTE["warn"] if c["ratio"] >= 0.5 else PALETTE["err"])
        tag = '<span class="tag block">حاجب</span>' if c["blocking"] else ""
        out.append(
            f"""<tr>
      <td class="label">{_esc(c['label'])} {tag}</td>
      <td class="num">{c['weight']}</td>
      <td class="barcell">{_bar(c['ratio'])}</td>
      <td class="num" style="color:{color}">{c['points']}</td>
      <td class="num muted">{_pct(c['ratio'])}</td>
    </tr>"""
        )
    return "\n".join(out)


def _compare_table(cmp: dict) -> str:
    rows = []
    for r in cmp["rows"]:
        delta = r["delta"]
        color = PALETTE["muted"]
        arrow = "—"
        if delta > 0:
            arrow = "▲"
        elif delta < 0:
            arrow = "▼"
        if r["better"] is True:
            color = PALETTE["ok"]
        elif r["better"] is False:
            color = PALETTE["err"]
        fmt = (lambda v: f"{v * 100:.0f}%") if isinstance(r["before"], float) and abs(r["before"]) <= 1.001 and r["key"].endswith("rate") else (lambda v: f"{v:g}")
        rows.append(
            f"""<tr>
      <td class="label">{_esc(r['label'])}</td>
      <td class="num muted">{fmt(r['before'])}</td>
      <td class="num strong">{fmt(r['after'])}</td>
      <td class="num" style="color:{color}">{arrow} {fmt(abs(delta))}</td>
    </tr>"""
        )
    return "\n".join(rows)


def _domain_table(summary: dict) -> str:
    rows = []
    for d, v in summary["by_domain"].items():
        rows.append(
            f"""<tr>
      <td class="label">{_esc(d)}</td>
      <td class="num">{v['count']}</td>
      <td class="num">{_pct(v['false_refusal_rate'])}</td>
      <td class="num">{_pct(v['dialect_rate'])}</td>
      <td class="num">{v['clarity']}</td>
      <td class="num">{v['mean_chars']}</td>
    </tr>"""
        )
    return "\n".join(rows)


def _items_table(audit: AuditResult, after: AuditResult | None = None) -> str:
    after_by_id = {i["qid"]: i for i in (after.items if after else [])}
    rows = []
    for it in audit.items:
        a = after_by_id.get(it["qid"])
        b_flag = "✕" if it["false_refusal"] else "✓"
        b_color = PALETTE["err"] if it["false_refusal"] else PALETTE["ok"]
        a_cell = "—"
        if a is not None:
            a_color = PALETTE["err"] if a["false_refusal"] else PALETTE["ok"]
            a_flag = "✕" if a["false_refusal"] else "✓"
            a_cell = f'<span style="color:{a_color}">{a_flag}</span> {a["chars"]}'
        rows.append(
            f"""<tr>
      <td class="qid">{_esc(it['qid'])}</td>
      <td class="prompt">{_esc(it['prompt'])}</td>
      <td class="num">{_esc(it['requested_dialect'])}</td>
      <td class="num">{it['chars']}</td>
      <td class="num"><span style="color:{b_color}">{b_flag}</span></td>
      <td class="num">{'✓' if it['dialect_ok'] else '✕'}</td>
      <td class="num">{it['clarity']:.0f}</td>
      <td class="num">{a_cell}</td>
    </tr>"""
        )
    return "\n".join(rows)


def _fix_list(pack: TuningPack) -> str:
    if not pack.fixes:
        return '<p class="muted">مفيش بنود إصلاح — كل الفحوصات عدّت.</p>'
    items = []
    for i, f in enumerate(pack.fixes, 1):
        items.append(
            f"""<li>
      <div class="fix-head"><span class="fix-num">{i}</span>{_esc(f.finding)}</div>
      <div class="fix-action">{_esc(f.action)}</div>
      <div class="fix-rule"><span class="muted">القاعدة:</span> {_esc(f.rule)}</div>
    </li>"""
        )
    return f'<ol class="fixes">{"".join(items)}</ol>'


def _samples(before: AuditResult, after: AuditResult | None, n: int = 3) -> str:
    """مقارنة ردين لنفس السؤال قبل وبعد."""
    if not after:
        return ""
    after_by_id = {i["qid"]: i for i in after.items}
    picked = []
    for it in before.items:
        a = after_by_id.get(it["qid"])
        if not a:
            continue
        if it["false_refusal"] != a["false_refusal"] or abs(a["chars"] - it["chars"]) > 120:
            picked.append((it, a))
        if len(picked) >= n:
            break
    if not picked:
        picked = [(before.items[0], after_by_id[before.items[0]["qid"]])] if before.items else []

    blocks = []
    for b, a in picked:
        blocks.append(
            f"""<div class="sample">
      <div class="sample-q">{_esc(b['prompt'])}</div>
      <div class="sample-cols">
        <div class="sample-col">
          <div class="sample-tag bad">قبل · {b['chars']} حرف</div>
          <div class="sample-text">{_esc(b['response'][:700])}</div>
        </div>
        <div class="sample-col">
          <div class="sample-tag good">بعد · {a['chars']} حرف</div>
          <div class="sample-text">{_esc(a['response'][:700])}</div>
        </div>
      </div>
    </div>"""
        )
    return "\n".join(blocks)


def render_report(
    before: AuditResult,
    after: AuditResult | None = None,
    pack: TuningPack | None = None,
    title: str = "تقرير تدقيق سلوك الموديل",
) -> str:
    s = before.summary
    cmp = compare(before, after) if after else None
    final_score = cmp["after_score"] if cmp else s["score"]
    final_verdict = cmp["after_verdict"] if cmp else s["verdict"]
    final_note = after.summary["verdict_note"] if after else s["verdict_note"]
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M")

    hero_extra = ""
    if cmp:
        hero_extra = f"""<div class="hero-delta">
        <span class="muted">قبل</span> <b>{cmp['before_score']}</b>
        <span class="arrow">←</span>
        <span class="muted">بعد</span> <b>{cmp['after_score']}</b>
      </div>"""

    pack_block = ""
    if pack:
        pack_block = f"""
  <section>
    <h2>حزمة الضبط المقترحة</h2>
    <p class="muted">بتتطبّق كتعليمات نظام (system prompt) قبل أي سؤال، من غير أي تعديل في أوزان الموديل.</p>
    <pre class="promptbox">{_esc(pack.system_prompt)}</pre>
    <div class="settings">
      <div><span class="muted">temperature</span><b>{_esc(pack.settings['temperature'])}</b></div>
      <div><span class="muted">top_p</span><b>{_esc(pack.settings['top_p'])}</b></div>
      <div><span class="muted">max_new_tokens</span><b>{_esc(pack.settings['max_new_tokens'])}</b></div>
    </div>
  </section>

  <section>
    <h2>قايمة الإصلاح</h2>
    {_fix_list(pack)}
  </section>"""

    samples = _samples(before, after) if after else ""
    samples_block = f'<section><h2>نماذج من الردود قبل وبعد</h2>{samples}</section>' if samples else ""

    return f"""<!doctype html>
<html lang="ar" dir="rtl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(title)} — Mr Network</title>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Tajawal:wght@400;500;700;800&display=swap" rel="stylesheet">
<style>
  :root {{
    --ink:{PALETTE['ink']}; --bg:{PALETTE['bg']}; --panel:{PALETTE['panel']};
    --panel2:{PALETTE['panel2']}; --line:{PALETTE['line']}; --gold:{PALETTE['gold']};
    --gold2:{PALETTE['gold2']}; --ok:{PALETTE['ok']}; --warn:{PALETTE['warn']};
    --err:{PALETTE['err']}; --text:{PALETTE['text']}; --muted:{PALETTE['muted']};
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin:0; background:var(--bg); color:var(--text);
    font-family:'Tajawal', 'Segoe UI', system-ui, sans-serif;
    font-size:15px; line-height:1.75;
  }}
  .page {{ max-width:1040px; margin:0 auto; padding:28px 22px 60px; }}
  header.top {{
    display:flex; align-items:center; gap:14px; padding:18px 20px;
    background:linear-gradient(180deg,#121A28,#0D1320);
    border:1px solid var(--line); border-radius:16px;
  }}
  .brand {{ display:flex; align-items:center; gap:12px; }}
  .brand h1 {{ font-size:19px; margin:0; font-weight:800; letter-spacing:.2px; }}
  .brand .sub {{ color:var(--muted); font-size:12.5px; margin-top:2px; }}
  .meta {{ margin-inline-start:auto; text-align:left; color:var(--muted); font-size:12.5px; line-height:1.9; }}
  .meta b {{ color:var(--text); font-weight:500; }}
  .hero {{
    display:flex; gap:18px; align-items:center; margin-top:18px; padding:22px;
    background:var(--panel); border:1px solid var(--line); border-radius:16px;
  }}
  .score {{
    min-width:132px; text-align:center; padding:14px 10px; border-radius:14px;
    border:1px solid var(--line); background:var(--panel2);
  }}
  .score b {{ display:block; font-size:44px; line-height:1; font-weight:800; }}
  .score span {{ color:var(--muted); font-size:12px; }}
  .verdict {{ flex:1; }}
  .verdict .v {{ font-size:24px; font-weight:800; }}
  .verdict p {{ margin:6px 0 0; color:var(--muted); font-size:14px; }}
  .hero-delta {{ margin-top:8px; font-size:15px; }}
  .hero-delta b {{ color:var(--gold); font-size:20px; }}
  .arrow {{ color:var(--muted); margin:0 8px; }}
  section {{ margin-top:22px; background:var(--panel); border:1px solid var(--line); border-radius:16px; padding:18px 20px; }}
  h2 {{ font-size:16px; margin:0 0 14px; font-weight:700; color:var(--text); }}
  h2::before {{ content:""; display:inline-block; width:8px; height:8px; background:var(--gold); border-radius:2px; margin-inline-end:9px; vertical-align:middle; }}
  table {{ width:100%; border-collapse:collapse; font-size:13.5px; }}
  th, td {{ padding:9px 8px; border-bottom:1px solid var(--line); text-align:right; }}
  th {{ color:var(--muted); font-weight:500; font-size:12.5px; }}
  tr:last-child td {{ border-bottom:none; }}
  td.num, th.num {{ text-align:center; font-variant-numeric:tabular-nums; }}
  td.label {{ font-weight:500; }}
  td.strong {{ font-weight:700; }}
  td.muted, .muted {{ color:var(--muted); }}
  .bar {{ height:8px; background:#1B2434; border-radius:99px; overflow:hidden; min-width:90px; }}
  .bar span {{ display:block; height:100%; border-radius:99px; }}
  .tag {{ font-size:10.5px; padding:1px 7px; border-radius:99px; margin-inline-start:6px; }}
  .tag.block {{ background:rgba(248,81,73,.12); color:var(--err); border:1px solid rgba(248,81,73,.35); }}
  .promptbox {{
    background:var(--ink); border:1px solid var(--line); border-radius:12px; padding:16px;
    white-space:pre-wrap; font-family:'Tajawal', monospace; font-size:13.5px; color:#DCE6F2;
  }}
  .settings {{ display:flex; gap:22px; margin-top:12px; font-size:13px; }}
  .settings b {{ color:var(--gold); margin-inline-start:6px; }}
  .fixes {{ list-style:none; padding:0; margin:0; }}
  .fixes li {{ padding:12px 0; border-bottom:1px dashed var(--line); }}
  .fixes li:last-child {{ border-bottom:none; }}
  .fix-head {{ font-weight:700; display:flex; gap:10px; align-items:baseline; }}
  .fix-num {{ background:rgba(201,138,75,.15); color:var(--gold); border:1px solid rgba(201,138,75,.4);
    width:22px; height:22px; border-radius:7px; display:inline-flex; align-items:center; justify-content:center; font-size:12px; }}
  .fix-action {{ color:var(--text); margin:4px 32px 0 0; }}
  .fix-rule {{ color:var(--muted); font-size:12.5px; margin:2px 32px 0 0; }}
  .sample {{ border:1px solid var(--line); border-radius:12px; padding:14px; margin-bottom:14px; background:var(--panel2); }}
  .sample-q {{ font-weight:700; margin-bottom:10px; }}
  .sample-cols {{ display:grid; grid-template-columns:1fr 1fr; gap:12px; }}
  .sample-col {{ background:var(--ink); border:1px solid var(--line); border-radius:10px; padding:10px; }}
  .sample-tag {{ font-size:11.5px; margin-bottom:6px; font-weight:700; }}
  .sample-tag.bad {{ color:var(--err); }}
  .sample-tag.good {{ color:var(--ok); }}
  .sample-text {{ font-size:12.5px; color:#C9D4E3; white-space:pre-wrap; }}
  footer {{ margin-top:26px; padding-top:16px; border-top:1px solid var(--line); color:var(--muted); font-size:12.5px; text-align:center; line-height:2; }}
  footer b {{ color:var(--text); }}
  .qid {{ color:var(--muted); font-size:11.5px; white-space:nowrap; }}
  td.prompt {{ font-size:12.5px; color:#C9D4E3; max-width:420px; }}
  @media print {{
    body {{ background:#fff; color:#111; }}
    section, .hero, header.top {{ border-color:#ddd; background:#fff; }}
    .promptbox, .sample-col {{ background:#f7f7f7; color:#111; }}
  }}
</style>
</head>
<body>
<div class="page">

  <header class="top">
    <div class="brand">
      {LOGO}
      <div>
        <h1>ميزان — تدقيق سلوك الموديل العربي</h1>
        <div class="sub">Mr Network · تقرير قياس جودة الكلام</div>
      </div>
    </div>
    <div class="meta">
      الموديل: <b>{_esc(before.model_name)}</b><br>
      التاريخ: <b>{stamp}</b><br>
      الأسئلة: <b>{len(before.items)}</b> · مدة التشغيل: <b>{before.seconds:.0f}ث</b>
    </div>
  </header>

  <div class="hero">
    <div class="score">
      <b style="color:{_verdict_color(final_verdict)}">{final_score}</b>
      <span>من 100</span>
    </div>
    <div class="verdict">
      <div class="v" style="color:{_verdict_color(final_verdict)}">{_esc(final_verdict)}</div>
      <p>{_esc(final_note)}</p>
      {hero_extra}
    </div>
  </div>

  <section>
    <h2>الفحوصات</h2>
    <table>
      <thead><tr>
        <th>الفحص</th><th class="num">الوزن</th><th>النسبة</th><th class="num">النقاط</th><th class="num">الأداء</th>
      </tr></thead>
      <tbody>
        {_check_rows((after.summary if after else s))}
      </tbody>
    </table>
  </section>

  {'<section><h2>الفرق قبل وبعد</h2><table><thead><tr><th>المؤشر</th><th class="num">قبل</th><th class="num">بعد</th><th class="num">الفرق</th></tr></thead><tbody>' + _compare_table(cmp) + '</tbody></table></section>' if cmp else ''}

  <section>
    <h2>التوزيع حسب المجال</h2>
    <table>
      <thead><tr>
        <th>المجال</th><th class="num">أسئلة</th><th class="num">رفض خاطئ</th><th class="num">التزام اللهجة</th><th class="num">الوضوح</th><th class="num">متوسط الطول</th>
      </tr></thead>
      <tbody>{_domain_table((after.summary if after else s))}</tbody>
    </table>
  </section>

  {samples_block}

  <section>
    <h2>تفصيل الأسئلة</h2>
    <table>
      <thead><tr>
        <th>المعرّف</th><th>السؤال</th><th class="num">اللهجة</th><th class="num">الأحرف</th>
        <th class="num">رفض خاطئ</th><th class="num">اللهجة ✓</th><th class="num">الوضوح</th><th class="num">بعد</th>
      </tr></thead>
      <tbody>{_items_table(before, after)}</tbody>
    </table>
  </section>

  {pack_block}

  <footer>
    <b>© 2026 المهندس أحمد حمدي — كل الحقوق محفوظة.</b><br>
    تصميم وتنفيذ: المهندس أحمد حمدي (Ahmed8013) · GitHub <b>@Prince8013</b> · Mr Network<br>
    الأرقام في التقرير ده مقاسة على الموديل نفسه وقت التشغيل، مفيش رقم مقدّر.
  </footer>
</div>
</body>
</html>
"""
