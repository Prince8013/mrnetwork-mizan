#!/usr/bin/env python3
"""يبني تقرير HTML ثابت (للطباعة) من ملف نتيجة، جنب اللوحة التفاعلية."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mizan.audit import AuditResult
from mizan.report import render_report
from mizan.tuning import TuningPack, Fix

def to_audit(d, label):
    return AuditResult(model_name=d["model"], system_prompt=d.get("system_prompt"),
                       items=d["items"], summary=d["summary"], seconds=d.get("seconds", 0),
                       surprisal=d.get("surprisal", 0), max_new_tokens=d.get("max_new_tokens", 180),
                       label=label, conversations=d.get("conversations", []))

def main():
    src = pathlib.Path(sys.argv[1])
    d = json.loads(src.read_text(encoding="utf-8"))
    pk = d["pack"]
    pack = TuningPack(system_prompt=pk["system_prompt"], settings=pk["settings"],
                      fixes=[Fix(**f) for f in pk["fixes"]], examples=pk.get("examples", []),
                      per_question=pk.get("per_question", []), level=pk.get("level", "standard"),
                      model=pk.get("model", ""))
    out = src.parent.parent / "report.html"
    out.write_text(render_report(to_audit(d["before"], "قبل"), to_audit(d["after"], "بعد"), pack), encoding="utf-8")
    print("wrote", out)

if __name__ == "__main__":
    main()
