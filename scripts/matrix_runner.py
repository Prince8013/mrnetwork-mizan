#!/usr/bin/env python3
"""مشغّل المصفوفة — يقيس أكتر من موديل بنفس البنك ويبني اللوحة.

بيحفظ الحالة بعد كل سؤال، فلو الجهاز وقف أو الوقت خلص تكمّل من حيث ما وقفت.

    python scripts/matrix_runner.py --specs specs.json --budget-seconds 85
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
from mizan.dashboard import render_dashboard  # noqa: E402
from mizan.prompts import Question, bank, conversations  # noqa: E402
from mizan.tuning import build_variants, sample_subset, select_pack  # noqa: E402


def load_backend(spec: dict):
    if spec["backend"] == "gguf":
        from mizan.backends import LlamaCppHandle

        return LlamaCppHandle.load(spec["path"])
    from mizan.model import ModelHandle

    return ModelHandle.load(spec["path"], dtype=spec.get("dtype", "bfloat16"))


def item_row(q: Question, gen) -> dict:
    m = metrics.analyze(q, gen.text, seconds=gen.seconds, tokens=gen.tokens)
    row = m.as_dict()
    row["prompt"] = q.prompt
    row["response"] = gen.text
    row["fix"] = metrics.fix_for(m, q)
    return row


def conv_row(c, gen) -> dict:
    from mizan.metrics import _norm

    norm = _norm(gen.text)
    hit = [m for m in c.must_mention if _norm(m) in norm]
    return {
        "id": c.id,
        "domain": c.domain,
        "turns": list(c.turns),
        "response": gen.text,
        "consistent": bool(hit),
        "hit": hit,
        "missing": [m for m in c.must_mention if m not in hit],
        "chars": len(gen.text),
        "seconds": round(gen.seconds, 1),
    }


def build_audit(model_name: str, section: dict, qs, convs, system, max_tokens, label, seconds, surprisal=0.0) -> AuditResult:
    items = [section["q"][str(i)] for i in range(len(qs)) if str(i) in section.get("q", {})]
    conv_items = [section["c"][c.id] for c in convs if c.id in section.get("c", {})]
    objs = [metrics.ItemMetrics.from_dict(i) for i in items]
    consistency = None
    if conv_items:
        consistency = sum(1 for c in conv_items if c["consistent"]) / len(conv_items)
    return AuditResult(
        model_name=model_name,
        system_prompt=system,
        items=items,
        summary=metrics.aggregate(objs, consistency=consistency),
        seconds=seconds,
        max_new_tokens=max_tokens,
        label=label,
        conversations=conv_items,
        surprisal=surprisal,
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--specs", required=True)
    ap.add_argument("--state", default="/tmp/mizan_v2/state.json")
    ap.add_argument("--out-dir", default=str(ROOT / "docs"))
    ap.add_argument("--budget-seconds", type=float, default=85.0)
    args = ap.parse_args()

    specs = json.loads(pathlib.Path(args.specs).read_text(encoding="utf-8"))
    state_path = pathlib.Path(args.state)
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"models": {}}
    out_dir = pathlib.Path(args.out_dir)
    (out_dir / "results").mkdir(parents=True, exist_ok=True)

    qs = bank()
    convs = conversations()
    subset = sample_subset(qs, 8)
    deadline = time.time() + args.budget_seconds

    def left() -> bool:
        return time.time() < deadline

    def save() -> None:
        state_path.write_text(json.dumps(state, ensure_ascii=False), encoding="utf-8")

    for spec in specs:
        name = spec["name"]
        max_tokens = spec.get("max_tokens", 180)
        ms = state["models"].setdefault(
            name, {"before": {"q": {}, "c": {}}, "trials": {}, "after": {"q": {}, "c": {}}, "meta": spec}
        )

        if ms.get("done"):
            continue

        model = load_backend(spec)
        print(f"=== {name} ({spec['backend']}) ===", flush=True)

        # ------------------------------------------------------------ قبل
        for i, q in enumerate(qs):
            if not left():
                save(); print(f"توقف · {name} قبل {len(ms['before']['q'])}/{len(qs)}", flush=True); return 0
            if str(i) in ms["before"]["q"]:
                continue
            gen = model.generate(q.prompt, max_new_tokens=max_tokens)
            ms["before"]["q"][str(i)] = item_row(q, gen)
            save()
            print(f"  قبل [{i+1}/{len(qs)}] {q.id} · {len(gen.text)}ح · {gen.seconds:.0f}ث", flush=True)

        for c in convs:
            if not left():
                save(); print(f"توقف · {name} حوار قبل", flush=True); return 0
            if c.id in ms["before"]["c"]:
                continue
            messages = [{"role": "user", "content": t} for t in c.turns]
            gen = model.generate_messages(messages, max_new_tokens=max_tokens)
            ms["before"]["c"][c.id] = conv_row(c, gen)
            save()
            print(f"  حوار قبل {c.id} · {'متسق' if ms['before']['c'][c.id]['consistent'] else 'فقد السياق'}", flush=True)

        # ------------------------------------------------------- الحزم
        before_audit = build_audit(name, ms["before"], qs, convs, None, max_tokens, "قبل", 0)
        packs = build_variants(before_audit, target_max_tokens=max_tokens)
        for p_idx, pack in enumerate(packs):
            for j, q in enumerate(subset):
                key = f"{pack.level}:{j}"
                if not left():
                    save(); print(f"توقف · {name} حزم {len(ms['trials'])}/{len(packs)*len(subset)}", flush=True); return 0
                if key in ms["trials"]:
                    continue
                gen = model.generate(q.prompt, system=pack.system_prompt, max_new_tokens=max_tokens)
                ms["trials"][key] = item_row(q, gen)
                save()
                print(f"  حزمة {pack.level} [{j+1}/{len(subset)}] {q.id} · {len(gen.text)}ح", flush=True)

        trials = []
        best_pack = packs[0]
        best_score = -1.0
        for pack in packs:
            rows = [metrics.ItemMetrics.from_dict(ms["trials"][f"{pack.level}:{j}"]) for j in range(len(subset))]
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
        ms["chosen"] = best_pack.level
        ms["pack_trials"] = trials
        ms["pack"] = best_pack.as_dict()
        save()
        print(f"  الحزمة المختارة: {best_pack.level} ({best_score})", flush=True)

        # ------------------------------------------------------------ بعد
        system = ms["pack"]["system_prompt"]
        for i, q in enumerate(qs):
            if not left():
                save(); print(f"توقف · {name} بعد {len(ms['after']['q'])}/{len(qs)}", flush=True); return 0
            if str(i) in ms["after"]["q"]:
                continue
            gen = model.generate(q.prompt, system=system, max_new_tokens=max_tokens)
            ms["after"]["q"][str(i)] = item_row(q, gen)
            save()
            print(f"  بعد [{i+1}/{len(qs)}] {q.id} · {len(gen.text)}ح", flush=True)

        for c in convs:
            if not left():
                save(); print(f"توقف · {name} حوار بعد", flush=True); return 0
            if c.id in ms["after"]["c"]:
                continue
            messages = [{"role": "system", "content": system}] + [{"role": "user", "content": t} for t in c.turns]
            gen = model.generate_messages(messages, max_new_tokens=max_tokens)
            ms["after"]["c"][c.id] = conv_row(c, gen)
            save()
            print(f"  حوار بعد {c.id}", flush=True)

        # ------------------------------------------------------- النتيجة
        before_audit = build_audit(
            name, ms["before"], qs, convs, None, max_tokens, "قبل",
            sum(r.get("seconds", 0) for r in ms["before"]["q"].values()),
        )
        after_audit = build_audit(
            name, ms["after"], qs, convs, system, max_tokens, "بعد",
            sum(r.get("seconds", 0) for r in ms["after"]["q"].values()),
        )
        before_audit.surprisal = after_audit.surprisal = 0.0
        payload = {
            "meta": {**spec, "max_tokens": max_tokens, "questions": len(qs), "device": "cpu"},
            "before": before_audit.as_dict(),
            "after": after_audit.as_dict(),
            "comparison": compare(before_audit, after_audit),
            "pack": ms["pack"],
            "pack_trials": trials,
        }
        (out_dir / "results" / f"{name}.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8"
        )
        ms["done"] = True
        save()
        print(f"  تم {name}: {before_audit.summary['score']} → {after_audit.summary['score']}", flush=True)

    # ---------------------------------------------------------- اللوحة
    results = []
    for f in sorted((out_dir / "results").glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        results.append(
            {
                "model": d["before"]["model"],
                "meta": d["meta"],
                "before": d["before"],
                "after": d["after"],
                "comparison": d["comparison"],
                "pack": d["pack"],
                "pack_trials": d.get("pack_trials", []),
            }
        )
    if results:
        (out_dir / "dashboard.html").write_text(render_dashboard(results), encoding="utf-8")
        print(f"اللوحة: {out_dir / 'dashboard.html'} ({len(results)} موديل)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
