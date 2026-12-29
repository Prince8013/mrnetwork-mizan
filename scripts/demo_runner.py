#!/usr/bin/env python3
"""مشغّل التدقيق الكامل على دفعات — resumable demo runner.

الأداة نفسها بتشتغل بأمر واحد (`python -m mizan tune`). السكربت ده موجود
للتشغيل على أجهزة بطيئة: بيعمل نفس الخطوات بس بيحفظ الحالة بعد كل سؤال،
فلو الجهاز وقف أو الوقت خلص تكمّل من حيث ما وقفت من غير ما تعيد التوليد.

الاستخدام:
    python scripts/demo_runner.py --model <path> --budget-seconds 85
"""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from mizan import metrics  # noqa: E402
from mizan.audit import AuditResult, compare  # noqa: E402
from mizan.model import ModelHandle  # noqa: E402
from mizan.prompts import Question, bank  # noqa: E402
from mizan.report import render_report  # noqa: E402
from mizan.tuning import build_variants, sample_subset  # noqa: E402


def load_state(path: pathlib.Path) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {"before": {}, "select": {}, "after": {}, "pack": None, "pack_trials": [], "done": False}


def save_state(path: pathlib.Path, state: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")


def item_row(q: Question, gen) -> dict:
    m = metrics.analyze(q, gen.text, seconds=gen.seconds, tokens=gen.tokens)
    row = m.as_dict()
    row["prompt"] = q.prompt
    row["response"] = gen.text
    return row


def items_of(state_section: dict, qs: list[Question]) -> list[metrics.ItemMetrics]:
    out = []
    for i, q in enumerate(qs):
        row = state_section.get(str(i))
        if row:
            out.append(metrics.ItemMetrics.from_dict(row))
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--state", default="/tmp/mizan_demo/state.json")
    ap.add_argument("--out-dir", default=str(ROOT / "docs"))
    ap.add_argument("--max-tokens", type=int, default=160)
    ap.add_argument("--budget-seconds", type=float, default=85.0)
    args = ap.parse_args()

    state_path = pathlib.Path(args.state)
    out_dir = pathlib.Path(args.out_dir)
    state = load_state(state_path)
    qs = bank()
    subset = sample_subset(qs, 6)

    deadline = time.time() + args.budget_seconds
    model = ModelHandle.load(args.model)

    def time_left() -> bool:
        return time.time() < deadline

    # ---------------------------------------------------------------- قبل
    for i, q in enumerate(qs):
        if not time_left():
            save_state(state_path, state)
            print(f"توقف مؤقت · قبل {len(state['before'])}/{len(qs)}")
            return 0
        if str(i) in state["before"]:
            continue
        gen = model.generate(q.prompt, max_new_tokens=args.max_tokens)
        state["before"][str(i)] = item_row(q, gen)
        save_state(state_path, state)
        print(f"قبل [{i + 1}/{len(qs)}] {q.id} · {len(gen.text)} حرف · {gen.seconds:.0f}ث")

    # ------------------------------------------------------------- الحزم
    before_items = items_of(state["before"], qs)
    before_summary = metrics.aggregate(before_items)
    before_audit = AuditResult(
        model_name=model.name,
        system_prompt=None,
        items=[state["before"][str(i)] for i in range(len(qs))],
        summary=before_summary,
        max_new_tokens=args.max_tokens,
        label="قبل",
    )
    packs = build_variants(before_audit, target_max_tokens=args.max_tokens)

    for p_idx, pack in enumerate(packs):
        for j, q in enumerate(subset):
            key = f"{pack.level}:{j}"
            if not time_left():
                save_state(state_path, state)
                print(f"توقف مؤقت · حزم {len(state['select'])}/{len(packs) * len(subset)}")
                return 0
            if key in state["select"]:
                continue
            gen = model.generate(q.prompt, system=pack.system_prompt, max_new_tokens=args.max_tokens)
            state["select"][key] = item_row(q, gen)
            save_state(state_path, state)
            print(f"حزمة {pack.level} [{j + 1}/{len(subset)}] {q.id} · {len(gen.text)} حرف")

    # اختيار أفضل حزمة على العيّنة
    trials = []
    best_pack = None
    best_score = -1.0
    for pack in packs:
        rows = [metrics.ItemMetrics.from_dict(state["select"][f"{pack.level}:{j}"]) for j in range(len(subset))]
        summary = metrics.aggregate(rows)
        trials.append(
            {
                "level": pack.level,
                "score": summary["score"],
                "no_answer_rate": summary["no_answer_rate"],
                "verdict": summary["verdict"],
                "system_prompt": pack.system_prompt,
            }
        )
        if summary["score"] > best_score:
            best_score = summary["score"]
            best_pack = pack
    state["pack"] = best_pack.as_dict()  # type: ignore[union-attr]
    state["pack_trials"] = trials
    save_state(state_path, state)

    # ---------------------------------------------------------------- بعد
    system = state["pack"]["system_prompt"]
    for i, q in enumerate(qs):
        if not time_left():
            save_state(state_path, state)
            print(f"توقف مؤقت · بعد {len(state['after'])}/{len(qs)}")
            return 0
        if str(i) in state["after"]:
            continue
        gen = model.generate(q.prompt, system=system, max_new_tokens=args.max_tokens)
        state["after"][str(i)] = item_row(q, gen)
        save_state(state_path, state)
        print(f"بعد [{i + 1}/{len(qs)}] {q.id} · {len(gen.text)} حرف")

    # ------------------------------------------------------------- التقرير
    after_items = items_of(state["after"], qs)
    after_summary = metrics.aggregate(after_items)
    after_audit = AuditResult(
        model_name=model.name,
        system_prompt=system,
        items=[state["after"][str(i)] for i in range(len(qs))],
        summary=after_summary,
        max_new_tokens=args.max_tokens,
        temperature=0.0,
        label="بعد",
    )
    before_audit.seconds = sum(r.get("seconds", 0) for r in state["before"].values())
    after_audit.seconds = sum(r.get("seconds", 0) for r in state["after"].values())
    before_audit.surprisal = model.surprisal(_fluency())
    after_audit.surprisal = before_audit.surprisal

    pack = best_pack
    cmp = compare(before_audit, after_audit)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "report.html").write_text(render_report(before_audit, after_audit, pack), encoding="utf-8")
    payload = {
        "meta": {
            "model": model.name,
            "source": args.model,
            "max_tokens": args.max_tokens,
            "questions": len(qs),
            "device": "cpu",
        },
        "before": before_audit.as_dict(),
        "after": after_audit.as_dict(),
        "comparison": cmp,
        "pack": pack.as_dict(),  # type: ignore[union-attr]
        "pack_trials": trials,
    }
    (out_dir / "result.json").write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    state["done"] = True
    save_state(state_path, state)
    print(f"تم · قبل {cmp['before_score']} → بعد {cmp['after_score']}")
    return 0


def _fluency() -> str:
    from mizan.prompts import FLUENCY_TEXT

    return FLUENCY_TEXT


if __name__ == "__main__":
    sys.exit(main())
