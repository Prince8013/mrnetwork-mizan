#!/usr/bin/env python3
"""يعيد بناء التقرير من result.json بدون إعادة توليد أي رد."""
import json, pathlib, sys
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from mizan.audit import AuditResult
from mizan.report import render_report
from mizan.tuning import TuningPack, Fix

def audit(d, label):
    return AuditResult(model_name=d["model"], system_prompt=d.get("system_prompt"),
                       items=d["items"], summary=d["summary"], seconds=d.get("seconds", 0),
                       surprisal=d.get("surprisal", 0), max_new_tokens=d.get("max_new_tokens", 160),
                       label=label)

def main():
    p = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ROOT / "docs" / "result.json")
    d = json.loads(p.read_text(encoding="utf-8"))
    pk = d["pack"]
    pack = TuningPack(system_prompt=pk["system_prompt"], settings=pk["settings"],
                      fixes=[Fix(**f) for f in pk["fixes"]], examples=pk.get("examples", []),
                      level=pk.get("level", "standard"))
    html = render_report(audit(d["before"], "قبل"), audit(d["after"], "بعد"), pack)
    out = p.parent / "report.html"
    out.write_text(html, encoding="utf-8")
    print("rebuilt", out)

if __name__ == "__main__":
    main()
