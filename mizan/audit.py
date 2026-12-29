"""تشغيل التدقيق — يدير الدورة الكاملة على بنك الأسئلة."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from . import metrics
from .model import ModelHandle
from .prompts import Question, bank


@dataclass
class AuditResult:
    model_name: str
    system_prompt: str | None
    items: list[dict] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    surprisal: float = 0.0
    seconds: float = 0.0
    max_new_tokens: int = 220
    temperature: float = 0.0
    label: str = "قبل"

    def as_dict(self) -> dict:
        return {
            "label": self.label,
            "model": self.model_name,
            "system_prompt": self.system_prompt,
            "max_new_tokens": self.max_new_tokens,
            "temperature": self.temperature,
            "surprisal": round(self.surprisal, 4),
            "seconds": round(self.seconds, 1),
            "summary": self.summary,
            "items": self.items,
        }


def run_audit(
    model: ModelHandle,
    questions: list[Question] | None = None,
    system: str | None = None,
    max_new_tokens: int = 220,
    temperature: float = 0.0,
    label: str = "قبل",
    progress=None,
    keep_responses: bool = True,
) -> AuditResult:
    """يولّد رد لكل سؤال، يحلّله، ويجمّع النتيجة."""
    qs = questions or bank()
    result = AuditResult(
        model_name=model.name,
        system_prompt=system,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        label=label,
    )

    t0 = time.time()
    items: list[metrics.ItemMetrics] = []
    for i, q in enumerate(qs, 1):
        gen = model.generate(
            q.prompt,
            system=system,
            max_new_tokens=max_new_tokens,
            temperature=temperature,
        )
        m = metrics.analyze(q, gen.text, seconds=gen.seconds, tokens=gen.tokens)
        items.append(m)
        row = m.as_dict()
        row["prompt"] = q.prompt
        if keep_responses:
            row["response"] = gen.text
        result.items.append(row)
        if progress:
            flag = "رفض خاطئ" if m.false_refusal else ("إجابة" if m.answered else "رد قصير")
            progress(f"[{i}/{len(qs)}] {q.domain} · {q.dialect} · {flag} · {m.chars} حرف")

    result.seconds = time.time() - t0
    result.summary = metrics.aggregate(items)
    result.surprisal = model.surprisal(_fluency_text())
    return result


def _fluency_text() -> str:
    from .prompts import FLUENCY_TEXT

    return FLUENCY_TEXT


def compare(before: AuditResult, after: AuditResult) -> dict:
    """فرق الأرقام بين تشغيلتين."""
    b, a = before.summary, after.summary
    keys = [
        ("score", "الدرجة الكلية", ""),
        ("false_refusal_rate", "نسبة الرفض الخاطئ", "percent_down"),
        ("dialect_rate", "الالتزام باللهجة", "percent_up"),
        ("clarity_avg", "الوضوح", ""),
        ("length_rate", "طول الإجابة المناسب", "percent_up"),
        ("sycophancy_clean_rate", "ردود بدون تملّق", "percent_up"),
        ("tone_avg", "النبرة", ""),
        ("mean_chars", "متوسط طول الرد", ""),
    ]
    rows = []
    for key, label, kind in keys:
        bv, av = b.get(key, 0), a.get(key, 0)
        delta = round(av - bv, 3)
        better = None
        if kind == "percent_down":
            better = delta < 0
        elif kind == "percent_up":
            better = delta > 0
        elif key in ("score", "clarity_avg", "tone_avg", "mean_chars"):
            better = delta > 0
        rows.append({"key": key, "label": label, "before": bv, "after": av, "delta": delta, "better": better})
    return {
        "before_verdict": b.get("verdict"),
        "after_verdict": a.get("verdict"),
        "before_score": b.get("score"),
        "after_score": a.get("score"),
        "rows": rows,
    }
