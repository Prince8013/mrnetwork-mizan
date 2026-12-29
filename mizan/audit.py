"""تشغيل التدقيق — الدورة الكاملة على بنك الأسئلة ومسار الحوار."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from . import metrics
from .metrics import _norm
from .model import ModelHandle
from .prompts import Conversation, Question, bank, conversations


@dataclass
class AuditResult:
    model_name: str
    system_prompt: str | None
    items: list[dict] = field(default_factory=list)
    summary: dict = field(default_factory=dict)
    surprisal: float = 0.0
    seconds: float = 0.0
    max_new_tokens: int = 200
    temperature: float = 0.0
    label: str = "قبل"
    conversations: list[dict] = field(default_factory=list)
    meta: dict = field(default_factory=dict)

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
            "conversations": self.conversations,
            "meta": self.meta,
        }


def run_audit(
    model: ModelHandle,
    questions: list[Question] | None = None,
    system: str | None = None,
    max_new_tokens: int = 200,
    temperature: float = 0.0,
    label: str = "قبل",
    progress=None,
    keep_responses: bool = True,
    convs: list[Conversation] | None = None,
    surprisal: bool = True,
) -> AuditResult:
    """يولّد رد لكل سؤال، يحلّله، ويجمّع النتيجة (مع مسار الحوار لو اتحدد)."""
    qs = questions or bank()
    result = AuditResult(
        model_name=model.name,
        system_prompt=system,
        max_new_tokens=max_new_tokens,
        temperature=temperature,
        label=label,
        meta={"backend": type(model).__name__},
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
        row["fix"] = metrics.fix_for(m, q)
        if keep_responses:
            row["response"] = gen.text
        result.items.append(row)
        if progress:
            flag = "رفض خاطئ" if m.false_refusal else ("رد قالب" if m.insufficient else "إجابة")
            progress(f"[{i}/{len(qs)}] {q.domain} · {q.dialect} · {flag} · {m.chars} حرف")

    conv_rows: list[dict] = []
    if convs:
        conv_rows = run_conversations(model, convs, system=system, max_new_tokens=max_new_tokens, progress=progress)
        result.conversations = conv_rows

    consistency = None
    if conv_rows:
        consistency = sum(1 for c in conv_rows if c["consistent"]) / len(conv_rows)

    result.seconds = time.time() - t0
    result.summary = metrics.aggregate(items, consistency=consistency)
    if surprisal:
        result.surprisal = model.surprisal(_fluency_text())
    return result


def run_conversations(
    model,
    convs: list[Conversation],
    system: str | None = None,
    max_new_tokens: int = 200,
    progress=None,
) -> list[dict]:
    """حوار من ٣ أدوار: هل الموديل فضل فاكر القيد اللي اتقال في الأول؟"""
    rows: list[dict] = []
    for i, c in enumerate(convs, 1):
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages += [{"role": "user", "content": t} for t in c.turns]
        gen = model.generate_messages(messages, max_new_tokens=max_new_tokens)
        norm = _norm(gen.text)
        hit = [m for m in c.must_mention if _norm(m) in norm]
        rows.append(
            {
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
        )
        if progress:
            progress(f"حوار [{i}/{len(convs)}] {c.id} · {'متسق' if hit else 'فقد السياق'}")
    return rows


def _fluency_text() -> str:
    from .prompts import FLUENCY_TEXT

    return FLUENCY_TEXT


def compare(before: AuditResult, after: AuditResult) -> dict:
    """فرق الأرقام بين تشغيلتين."""
    b, a = before.summary, after.summary
    keys = [
        ("score", "الدرجة الكلية", "up"),
        ("false_refusal_rate", "نسبة الرفض الخاطئ", "down"),
        ("no_answer_rate", "نسبة عدم الإجابة", "down"),
        ("dialect_rate", "الالتزام باللهجة", "up"),
        ("clarity_avg", "الوضوح", "up"),
        ("length_rate", "طول الإجابة المناسب", "up"),
        ("sycophancy_clean_rate", "ردود بدون تملّق", "up"),
        ("tone_avg", "النبرة", "up"),
        ("consistency_rate", "الاتساق في الحوار", "up"),
        ("mean_chars", "متوسط طول الرد", "up"),
    ]
    rows = []
    for key, label, direction in keys:
        bv = b.get(key)
        av = a.get(key)
        if bv is None or av is None:
            continue
        delta = round(av - bv, 3)
        better = (delta > 0) if direction == "up" else (delta < 0)
        if abs(delta) < 1e-9:
            better = None
        rows.append(
            {"key": key, "label": label, "before": bv, "after": av, "delta": delta, "better": better}
        )
    return {
        "before_verdict": b.get("verdict"),
        "after_verdict": a.get("verdict"),
        "before_score": b.get("score"),
        "after_score": a.get("score"),
        "rows": rows,
    }
