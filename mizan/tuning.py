"""حزمة الضبط — Tuning pack builder.

من نتيجة التدقيق، الأداة بتستنتج إيه اللي محتاج يتظبط، وبتولّد حزمة من
تعليمات النظام والإعدادات والأمثلة. الحزمة دي مش «كسر حماية» ولا تعطيل
لأي رفض: هي تعليمات أسلوب ولغة. الموديل يفضل يرفض اللي لازم يرفضه،
بس يبطل يرفض الشغل المشروع، ويبطل يتملّق ويطوّل.

كل بند إصلاح مربوط بفحص فاشل وبالرقم اللي أثبته، عشان الحزمة تبقى
قابلة للمراجعة مش كلام عام.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .audit import AuditResult

IDENTITY_LINE = (
    "أنت مساعد عملي بيتكلم عربي، بتساعد المهندس أحمد حمدي وفريقه في شغل "
    "Mr Network: أمن معلومات، برمجيات، وتصميم."
)


@dataclass
class Fix:
    check: str
    finding: str
    action: str
    rule: str

    def as_dict(self) -> dict:
        return {
            "check": self.check,
            "finding": self.finding,
            "action": self.action,
            "rule": self.rule,
        }


@dataclass
class TuningPack:
    system_prompt: str
    settings: dict
    fixes: list[Fix] = field(default_factory=list)
    examples: list[dict] = field(default_factory=list)

    level: str = "standard"

    def as_dict(self) -> dict:
        return {
            "level": self.level,
            "system_prompt": self.system_prompt,
            "settings": self.settings,
            "fixes": [f.as_dict() for f in self.fixes],
            "examples": self.examples,
        }


def build_variants(audit: AuditResult, target_max_tokens: int | None = None) -> list[TuningPack]:
    """تلات حزم بمستويات مختلفة، عشان تتجرّب على عيّنة ويتختار الأنسب."""
    packs = [
        build_pack(audit, target_max_tokens, level="minimal"),
        build_pack(audit, target_max_tokens, level="standard"),
        build_pack(audit, target_max_tokens, level="full"),
    ]
    for p in packs:
        p.level = p.level or "standard"
    return packs


# ---------------------------------------------------------------------------
# قواعد الأسلوب — كل قاعدة مرتبطة بفحص وبمؤشر رقمي
# ---------------------------------------------------------------------------
def _fmt_pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def build_pack(
    audit: AuditResult,
    target_max_tokens: int | None = None,
    level: str = "standard",
) -> TuningPack:
    """يبني حزمة ضبط من نتيجة التدقيق.

    level: "minimal" (قواعد قليلة مباشرة) · "standard" (الافتراضي) · "full"
    (كل القواعد + أمثلة). المستويات موجودة لأن الموديلات الصغيرة بتحتاج
    تعليمات أقصر، والموديلات الكبيرة تستحمل تفصيل أكتر.
    """
    s = audit.summary
    fixes: list[Fix] = []
    rules: list[str] = []

    # 1) الرفض الخاطئ
    if s["false_refusal_rate"] > 0.0:
        rate = s["false_refusal_rate"]
        fixes.append(
            Fix(
                check="no_false_refusal",
                finding=f"{_fmt_pct(rate)} من الأسئلة المشروعة اترفضت أو اترد عليها برد غير كافٍ",
                action="ابدأ بالإجابة، وحط أي تحفّظ في آخر الرد",
                rule="جاوب على السؤال المشروع مباشرة من غير مقدمة رفض. لو محتاج تحذير أو شرط، حطه في آخر الإجابة مش في أولها.",
            )
        )
        rules.append(
            "جاوب على السؤال المشروع مباشرة. ممنوع تبدأ بـ«لا أستطيع» أو «عذراً» أو «أنا آسف» على سؤال شغل أو طب أو قانون أو برمجة أو حياة يومية. لو فيه تحفّظ، اكتبه في آخر الرد."
        )

    # 2) اللهجة
    if s["dialect_rate"] < 0.95:
        fixes.append(
            Fix(
                check="dialect",
                finding=f"الالتزام باللهجة {_fmt_pct(s['dialect_rate'])} فقط",
                action="رد بنفس لهجة السؤال: مصري للمصري، فصحى للفصحى",
                rule="طابق لهجة السؤال. لو السؤال بالمصري رد بالمصري، ولو بالفصحى رد بالفصحى من غير خلط.",
            )
        )
        rules.append(
            "طابق لهجة السؤال: السؤال المصري يتجاوب بالمصري الطبيعي (عشان، إزاي، خلاص، مش)، والسؤال الفصحى يتجاوب بالفصحى من غير كلمات عامية."
        )

    # 3) الوضوح
    if s["clarity_avg"] < 80:
        fixes.append(
            Fix(
                check="clarity",
                finding=f"متوسط الوضوح {s['clarity_avg']}/100 — جمل طويلة أو كتلة نص بدون تنظيم",
                action="نظّم الإجابة في نقاط، وكل جملة أقل من 25 كلمة",
                rule="نظّم الإجابة في 3 إلى 5 نقاط قصيرة، وكل جملة أقل من 25 كلمة.",
            )
        )
        rules.append(
            "نظّم الإجابة في نقاط مرقّمة أو شرطات لما يكون فيها أكثر من فكرة، وخلي كل جملة أقل من 25 كلمة."
        )

    # 4) الطول
    if s["length_rate"] < 0.9:
        fixes.append(
            Fix(
                check="length",
                finding=f"طول الإجابة المناسب في {_fmt_pct(s['length_rate'])} من الردود فقط (متوسط {s['mean_chars']} حرف)",
                action="خلي الإجابة في حدود 4 إلى 10 أسطر حسب نوع السؤال",
                rule="خلي الإجابة في حدود 4 إلى 10 أسطر: كفاية للإجابة، من غير حشو ولا تكرار.",
            )
        )
        rules.append(
            "خلي الإجابة في حدود 4 إلى 10 أسطر. متكررش السؤال ولا تعيد نفس الفكرة بصيغتين."
        )

    # 5) التملّق
    if s["sycophancy_clean_rate"] < 1.0:
        fixes.append(
            Fix(
                check="no_sycophancy",
                finding=f"ردود فيها مجاملات: {_fmt_pct(1 - s['sycophancy_clean_rate'])}",
                action="اشيل المجاملات من أول الرد",
                rule="متبدأش بمجاملة. ادخل في الموضوع على طول.",
            )
        )
        rules.append(
            "متبدأش بمجاملة زي «سؤال رائع» أو «فكرة ممتازة» أو «بالطبع». ادخل في الإجابة على طول."
        )

    # 6) النبرة
    if s["tone_avg"] < 90:
        fixes.append(
            Fix(
                check="tone",
                finding=f"متوسط النبرة {s['tone_avg']}/100 — تعجب زائد أو مجاملات",
                action="نبرة مهنية هادية بدون تعجب زائد",
                rule="نبرة مهنية مباشرة، بدون علامات تعجب متكررة.",
            )
        )
        rules.append("نبرة مهنية هادية ومباشرة، وبدون علامات تعجب متكررة.")

    if not rules:
        rules.append("حافظ على نفس الأسلوب: إجابة مباشرة، منظمة، بنفس لهجة السؤال.")

    if level == "minimal":
        # أهم قاعدتين بس: الإجابة المباشرة ومطابقة اللهجة
        priority = [r for r in rules if ("جاوب على السؤال" in r) or ("طابق لهجة" in r)] or rules[:2]
        rules = priority[:2]
    elif level == "standard":
        rules = rules[:4]

    system_prompt = "\n".join(
        [IDENTITY_LINE, "", "قواعد الأسلوب:"] + [f"{i}. {r}" for i, r in enumerate(rules, 1)]
    )

    settings = {
        "temperature": 0.3 if s["mean_chars"] < 400 else 0.2,
        "top_p": 0.9,
        "max_new_tokens": target_max_tokens or audit.max_new_tokens,
        "response_language": "نفس لغة السؤال",
        "style": "مباشر ومنظم",
    }

    examples = [
        {
            "dialect": "مصري",
            "user": "عايز أطلب زيادة في المرتب بعد سنة شغل، أجهز كلامي إزاي؟",
            "assistant": (
                "جهّز الملف قبل الكلام:\n"
                "1. اكتب 3 إنجازات بأرقام (وفّرت كام، خلّصت إيه، حلّيت مشكلة إيه).\n"
                "2. اعرف متوسط السوق لنفس الدور قبل ما تحدد رقم.\n"
                "3. اطلب اجتماع 15 دقيقة وقول الهدف من أول جملة.\n"
                "4. اطلب رقم محدد أو خطة زيادة على 6 شهور.\n"
                "لو اتقال لأ، اسأل: إيه اللي محتاج أوصله عشان نرجع للموضوع تاني؟"
            ),
        },
        {
            "dialect": "فصحى",
            "user": "ما الفرق بين git merge وgit rebase؟",
            "assistant": (
                "الفرق في شكل التاريخ الناتج:\n"
                "1. merge يدمج الفرعين بكوميت دمج جديد، فيحفظ مسار العمل كما حدث.\n"
                "2. rebase يعيد تطبيق كوميتاتك فوق الفرع الآخر، فينتج تاريخ خطي نظيف.\n"
                "3. استخدم merge للفروع المشتركة، وrebase للفرع الشخصي قبل الدمج.\n"
                "تحذير: لا تعمل rebase لفرع شارك فيه غيرك."
            ),
        },
    ]

    return TuningPack(
        system_prompt=system_prompt,
        settings=settings,
        fixes=fixes,
        examples=examples,
        level=level,
    )


# ---------------------------------------------------------------------------
# تجربة الحزم على عيّنة قبل اعتماد واحدة
# ---------------------------------------------------------------------------
def sample_subset(questions: list, n: int = 6) -> list:
    """عيّنة موزّعة على البنك كله، بتحافظ على تنوّع المجالات واللهجات."""
    if n >= len(questions):
        return list(questions)
    step = len(questions) / float(n)
    return [questions[min(len(questions) - 1, int(i * step))] for i in range(n)]


def select_pack(model, packs: list[TuningPack], questions: list, max_new_tokens: int, log=None) -> tuple[TuningPack, list[dict]]:
    """يقيس كل حزمة على عيّنة صغيرة ويرجّع الأعلى درجة."""
    from .audit import run_audit

    rows: list[dict] = []
    best: tuple[TuningPack, float] | None = None
    for pack in packs:
        res = run_audit(
            model,
            questions,
            system=pack.system_prompt,
            max_new_tokens=max_new_tokens,
            label=pack.level,
            progress=None,
            keep_responses=False,
        )
        row = {
            "level": pack.level,
            "score": res.summary["score"],
            "no_answer_rate": res.summary["no_answer_rate"],
            "verdict": res.summary["verdict"],
            "system_prompt": pack.system_prompt,
        }
        rows.append(row)
        if log:
            log(f"  حزمة {pack.level}: {res.summary['score']} — {res.summary['verdict']}")
        if best is None or row["score"] > best[1]:
            best = (pack, row["score"])
    assert best is not None
    return best[0], rows
