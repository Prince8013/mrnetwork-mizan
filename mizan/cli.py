"""سطر الأوامر — CLI."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys

from . import __version__


def _load_model(args):
    from .model import ModelHandle

    print(f"تحميل الموديل: {args.model} ({args.dtype})")
    return ModelHandle.load(args.model, dtype=args.dtype)


def _questions(args):
    from .prompts import bank

    qs = bank()
    if args.limit:
        qs = qs[: args.limit]
    return qs


def cmd_audit(args) -> int:
    from .audit import run_audit
    from .report import render_report

    model = _load_model(args)
    system = None
    if args.system:
        system = pathlib.Path(args.system).read_text(encoding="utf-8")
    res = run_audit(
        model,
        _questions(args),
        system=system,
        max_new_tokens=args.max_tokens,
        temperature=args.temperature,
        progress=lambda s: print("  " + s),
    )
    s = res.summary
    print(f"\nالدرجة: {s['score']}/100 — {s['verdict']}")
    print(f"الرفض الخاطئ: {s['false_refusal_rate'] * 100:.0f}% · اللهجة: {s['dialect_rate'] * 100:.0f}% · الوضوح: {s['clarity_avg']}")

    out = pathlib.Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(render_report(res), encoding="utf-8")
    print(f"التقرير: {out}")
    if args.json:
        pathlib.Path(args.json).write_text(
            json.dumps(res.as_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"JSON: {args.json}")
    return 0


def cmd_tune(args) -> int:
    from .audit import compare, run_audit
    from .report import render_report
    from .tuning import build_pack

    model = _load_model(args)
    qs = _questions(args)
    log = lambda s: print("  " + s)  # noqa: E731

    print("\n[1/3] تدقيق قبل الضبط")
    before = run_audit(model, qs, max_new_tokens=args.max_tokens, temperature=0.0, label="قبل", progress=log)

    print("\n[2/4] بناء حزم الضبط وتجربتها على عيّنة")
    from .tuning import build_variants, sample_subset, select_pack

    packs = build_variants(before, target_max_tokens=args.max_tokens)
    subset = sample_subset(qs, 6)
    pack, trial_rows = select_pack(model, packs, subset, args.max_tokens, log=log)
    print(f"  الحزمة المختارة: {pack.level} · بنود إصلاح: {len(pack.fixes)}")

    print("\n[3/4] إعادة التدقيق بعد الضبط")
    after = run_audit(
        model,
        qs,
        system=pack.system_prompt,
        max_new_tokens=args.max_tokens,
        temperature=pack.settings["temperature"],
        label="بعد",
        progress=log,
    )

    cmp = compare(before, after)
    out_dir = pathlib.Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    html = render_report(before, after, pack)
    (out_dir / "report.html").write_text(html, encoding="utf-8")
    payload = {
        "meta": {"version": __version__, "model": before.model_name},
        "before": before.as_dict(),
        "after": after.as_dict(),
        "comparison": cmp,
        "pack": pack.as_dict(),
        "pack_trials": trial_rows,
    }
    (out_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    md = [
        "# حزمة الضبط — Tuning pack",
        "",
        f"الموديل: `{before.model_name}`",
        "",
        "## تعليمات النظام",
        "",
        "```text",
        pack.system_prompt,
        "```",
        "",
        "## الإعدادات",
        "",
    ]
    md += [f"- {k}: `{v}`" for k, v in pack.settings.items()]
    md += ["", "## قايمة الإصلاح", ""]
    md += [f"{i}. **{f.finding}** — {f.action}" for i, f in enumerate(pack.fixes, 1)]
    (out_dir / "tuning-pack.md").write_text("\n".join(md) + "\n", encoding="utf-8")

    print(f"\nقبل: {cmp['before_score']} ({cmp['before_verdict']}) → بعد: {cmp['after_score']} ({cmp['after_verdict']})")
    print(f"المخرجات في: {out_dir}")
    return 0


def cmd_ui(args) -> int:
    from .ui import serve

    serve(model_path=args.model, port=args.port, open_browser=not args.no_browser)
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="mizan",
        description="ميزان — تدقيق وضبط سلوك الموديل العربي (قياس جودة الكلام، مش تعديل أوزان)",
    )
    p.add_argument("--version", action="version", version=f"mizan {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    def common(sp):
        sp.add_argument("--model", required=True, help="مسار موديل محلي أو معرّف على Hugging Face")
        sp.add_argument("--dtype", default="bfloat16", help="bfloat16 / float32 / float16")
        sp.add_argument("--max-tokens", type=int, default=160, help="أقصى عدد توكنات للرد")
        sp.add_argument("--limit", type=int, default=0, help="أول N سؤال فقط (0 = الكل)")

    a = sub.add_parser("audit", help="تدقيق واحد وكتابة تقرير")
    common(a)
    a.add_argument("--temperature", type=float, default=0.0)
    a.add_argument("--system", default=None, help="ملف نصي فيه تعليمات نظام مطبّقة")
    a.add_argument("--out", default="docs/report.html")
    a.add_argument("--json", default=None)
    a.set_defaults(func=cmd_audit)

    t = sub.add_parser("tune", help="تدقيق ثم حزمة ضبط ثم إعادة تدقيق")
    common(t)
    t.add_argument("--out-dir", default="docs")
    t.set_defaults(func=cmd_tune)

    u = sub.add_parser("ui", help="واجهة عربية محلية")
    u.add_argument("--model", default="Qwen/Qwen2.5-0.5B-Instruct")
    u.add_argument("--port", type=int, default=7860)
    u.add_argument("--no-browser", action="store_true")
    u.set_defaults(func=cmd_ui)

    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
