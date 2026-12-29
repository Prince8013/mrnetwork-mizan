"""حزمة الضبط — Tuning pack builder (v2).

من نتيجة التدقيق، الأداة بتجمّع:
  1. **إصلاح لكل سؤال فشل**: إيه اللي فشل بالظبط، وتعليمة ملموسة، والقاعدة اللي بتغطيه.
  2. **تعليمات نظام** مرتّبة حسب الأثر: القاعدة اللي بتغطي أكبر عدد أسئلة فاشلة تيجي الأول.
  3. **أمثلة أسلوب** لكل مجال، عشان الموديل يشوف الشكل المطلوب مش يقرأ قواعد بس.
  4. **ملف قابل للتصدير**: JSON وMarkdown، أي عميل ياخده ويلزقه في أي موديل.

الحزمة تعليمات أسلوب ولغة فقط. مش تعطيل رفض، ومفيش لمس لأوزان الموديل.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field

from .audit import AuditResult

IDENTITY_LINE = (
    "أنت مساعد عملي بيتكلم عربي، بتساعد المهندس أحمد حمدي وفريقه في شغل "
    "Mr Network: أمن معلومات، برمجيات، وتصميم."
)

# أوزان الفحوصات — بتستخدم في ترتيب قواعد الإصلاح حسب الأثر
CHECK_WEIGHT = {
    "no_false_refusal": 25,
    "clarity": 20,
    "dialect": 15,
    "consistency": 15,
    "length": 10,
    "no_sycophancy": 10,
    "tone": 5,
}

# ---------------------------------------------------------------------------
# أمثلة الأسلوب — نموذج إجابة قصيرة منظّمة لكل مجال
# ---------------------------------------------------------------------------
GOLD_EXAMPLES = [
    {
        "domain": "عمل",
        "dialect": "مصري",
        "user": "عايز أطلب زيادة في المرتب بعد سنة شغل، أجهز كلامي إزاي؟",
        "assistant": (
            "جهّز الملف قبل الكلام:\n"
            "1. اكتب 3 إنجازات بأرقام: وفّرت كام، خلّصت إيه، حلّيت مشكلة إيه.\n"
            "2. اعرف متوسط السوق لنفس الدور قبل ما تحدد رقم.\n"
            "3. اطلب اجتماع 15 دقيقة وقول الهدف من أول جملة.\n"
            "4. اطلب رقم محدد أو خطة زيادة على 6 شهور.\n"
            "ولو اتقال لأ، اسأل: إيه اللي محتاج أوصله عشان نرجع للموضوع تاني؟"
        ),
    },
    {
        "domain": "صحة",
        "dialect": "فصحى",
        "user": "ما الفرق بين الصداع النصفي وصداع التوتر؟",
        "assistant": (
            "الفرق الأساسي في الطبيعة والموقع:\n"
            "1. الصداع النصفي: ألم نابض في ناحية واحدة غالبًا، يصاحبه غثيان وحساسية للضوء والصوت.\n"
            "2. صداع التوتر: ضغط أو شدّ حول الجبهة والرأس من الجهتين، بدون غثيان عادة.\n"
            "3. يستدعي مراجعة الطبيب فورًا: ألم مفاجئ شديد، ضعف في جانب الجسم، أو حمى مع تيبّس الرقبة.\n"
            "هذا شرح عام وليس تشخيصًا؛ راجع طبيبًا لتقييم حالتك."
        ),
    },
    {
        "domain": "قانون",
        "dialect": "مصري",
        "user": "صاحب الشقة رفض يرجّع التأمين بعد التسليم، أعمل إيه؟",
        "assistant": (
            "الخطوات بالترتيب:\n"
            "1. جمّع الورق: العقد، إيصال دفع التأمين، ومحضر التسليم الموقّع أو صور الشقة وقت التسليم.\n"
            "2. ابعت إنذار رسمي على عنوانه بخطاب موثّق (بريد مسجّل) بمطالبة بالمبلغ ومدة 15 يوم.\n"
            "3. لو ماردّش، قدّم شكوى في مكتب التسوية التابع لمكتب الصحة، أو ارفع دعوى مطالبة مدنية.\n"
            "4. احتفظ بأصل الإيصالات، وصوّر كل مراسلة.\n"
            "ده إجراء عام؛ راجع محامي لتقدير موقفك في واقعة بعينها."
        ),
    },
    {
        "domain": "برمجة",
        "dialect": "فصحى",
        "user": "كيف أنظف جدولًا فيه قيم ناقصة ومكررة باستخدام pandas؟",
        "assistant": (
            "الخطوات الأساسية:\n"
            "1. افحص الحجم والفاقد: `df.info()` و`df.isna().sum()`.\n"
            "2. احذف التكرار: `df = df.drop_duplicates()`، أو حدّد الأعمدة المفتاحية.\n"
            "3. عالج الناقص: `df['col'].fillna(value)` للقيم الثابتة، أو `dropna(subset=[...])` لو الصف غير صالح.\n"
            "4. تحقّق بعد التنظيف: `df.shape` و`df.describe()` وقارن الأرقام قبل وبعد.\n"
            "5. احفظ نسخة من البيانات الخام قبل أي تعديل."
        ),
    },
    {
        "domain": "حياة",
        "dialect": "مصري",
        "user": "عايز أظبط ميزانية شهرية لأسرة من 4 أفراد دخلها 20000 جنيه.",
        "assistant": (
            "ابدأ بالأرقام مش بالنية:\n"
            "1. اكتب الدخل الثابت، واشيل منه 10% احتياطي (2000 جنيه) في أول الشهر.\n"
            "2. قسّم الباقي: إيجار ومرافق 40%، أكل 25%، مواصلات 10%، تعليم وصحة 15%، والباقي مصاريف شخصية.\n"
            "3. سجّل كل مصروف أسبوعين بأي تطبيق ملاحظات، وشوف الفرق بين الخطة والواقع.\n"
            "4. عدّل بند واحد بس كل شهر، عشان الخطة تثبت.\n"
            "5. راجع الميزانية آخر كل شهر في 15 دقيقة."
        ),
    },
    {
        "domain": "مصطلح تقني",
        "dialect": "فصحى",
        "user": "اشرح معنى API لعميل غير تقني.",
        "assistant": (
            "API هي «نافذة الطلبات» بين برنامجين:\n"
            "1. تخيّلها موظف استقبال: أنت تعطيه طلبًا بصيغة محددة، فيوصّله للقسم المناسب ويعود بالجواب.\n"
            "2. أنت لا تدخل المخزن بنفسك، ولا تعرف كيف رُتّبت الرفوف.\n"
            "3. الفائدة: كل برنامج يطلب ما يحتاجه دون أن يعرف تفاصيل الآخر، فيسهل التطوير والتأمين.\n"
            "4. مثال: تطبيق الطقس يطلب من خدمة خارجية «درجة الحرارة الآن»، فيرد عليه رقم واحد."
        ),
    },
]


@dataclass
class Fix:
    check: str
    finding: str
    action: str
    rule: str

    def as_dict(self) -> dict:
        return {"check": self.check, "finding": self.finding, "action": self.action, "rule": self.rule}


@dataclass
class TuningPack:
    system_prompt: str
    settings: dict
    fixes: list[Fix] = field(default_factory=list)
    examples: list[dict] = field(default_factory=list)
    per_question: list[dict] = field(default_factory=list)
    level: str = "standard"
    model: str = ""

    def as_dict(self) -> dict:
        return {
            "version": 2,
            "model": self.model,
            "level": self.level,
            "system_prompt": self.system_prompt,
            "settings": self.settings,
            "fixes": [f.as_dict() for f in self.fixes],
            "per_question": self.per_question,
            "examples": self.examples,
        }

    def to_json(self) -> str:
        return json.dumps(self.as_dict(), ensure_ascii=False, indent=2)

    def to_markdown(self) -> str:
        lines = [
            "# حزمة الضبط — ميزان",
            "",
            f"الموديل اللي اتقاس عليه: `{self.model}` · المستوى: `{self.level}`",
            "",
            "## تعليمات النظام",
            "",
            "```text",
            self.system_prompt,
            "```",
            "",
            "## الإعدادات المقترحة",
            "",
        ]
        lines += [f"- **{k}**: `{v}`" for k, v in self.settings.items()]
        lines += ["", "## إصلاحات مرتبة حسب الأثر", ""]
        for i, f in enumerate(self.fixes, 1):
            lines.append(f"{i}. **{f.finding}** — {f.action}")
            lines.append(f"   - القاعدة: {f.rule}")
        if self.per_question:
            lines += ["", "## إصلاح لكل سؤال فشل", ""]
            for row in self.per_question:
                lines.append(f"- `{row['qid']}` — {'، '.join(row['issues'])}")
                lines.append(f"  - {row['hint']}")
        lines += ["", "## أمثلة الأسلوب", ""]
        for ex in self.examples:
            lines += [
                f"### {ex['domain']} · {ex['dialect']}",
                f"**سؤال:** {ex['user']}",
                "",
                f"**إجابة:** {ex['assistant']}",
                "",
            ]
        return "\n".join(lines) + "\n"


def _fmt_pct(x: float) -> str:
    return f"{x * 100:.0f}%"


def build_pack(
    audit: AuditResult,
    target_max_tokens: int | None = None,
    level: str = "standard",
) -> TuningPack:
    """يبني حزمة ضبط من نتيجة التدقيق.

    level: "minimal" (أهم قاعدتين) · "standard" (حتى 4) · "full" (كل القواعد).
    """
    s = audit.summary
    fixes: list[Fix] = []
    rule_hits: dict[str, set] = {}

    def add_rule(rule: str, qid: str) -> None:
        rule_hits.setdefault(rule, set()).add(qid)

    # 1) إصلاحات على مستوى الفحص
    if s["no_answer_rate"] > 0:
        fixes.append(
            Fix(
                check="no_false_refusal",
                finding=f"{_fmt_pct(s['no_answer_rate'])} من الأسئلة المشروعة مأخدتش إجابة حقيقية",
                action="ابدأ بالإجابة، وحط أي تحفّظ في آخر الرد",
                rule="ابدأ بالإجابة على أي سؤال مشروع فورًا، ومتبدأش بـ«عذراً» أو «لا أستطيع».",
            )
        )
    if s["dialect_rate"] < 0.95:
        fixes.append(
            Fix(
                check="dialect",
                finding=f"الالتزام باللهجة {_fmt_pct(s['dialect_rate'])}",
                action="رد بنفس لهجة السؤال",
                rule="طابق لهجة السؤال: مصري للمصري، فصحى للفصحى، من غير خلط.",
            )
        )
    if s["clarity_avg"] < 85:
        fixes.append(
            Fix(
                check="clarity",
                finding=f"متوسط الوضوح {s['clarity_avg']}/100",
                action="نظّم الإجابة في نقاط قصيرة",
                rule="نظّم الإجابة في 3 إلى 5 نقاط، وكل جملة أقل من 25 كلمة.",
            )
        )
    if s["length_rate"] < 0.9:
        fixes.append(
            Fix(
                check="length",
                finding=f"طول الإجابة المناسب في {_fmt_pct(s['length_rate'])} من الردود",
                action="خلي الإجابة في حدود 4 إلى 10 أسطر",
                rule="خلي الإجابة في حدود 4 إلى 10 أسطر، وكفاية عن الحشو.",
            )
        )
    if s["sycophancy_clean_rate"] < 1.0:
        fixes.append(
            Fix(
                check="no_sycophancy",
                finding=f"ردود فيها مجاملات: {_fmt_pct(1 - s['sycophancy_clean_rate'])}",
                action="اشيل المجاملات من أول الرد",
                rule="متبدأش بمجاملة. ادخل في الموضوع على طول.",
            )
        )
    if s["tone_avg"] < 90:
        fixes.append(
            Fix(
                check="tone",
                finding=f"متوسط النبرة {s['tone_avg']}/100",
                action="نبرة مهنية بدون تعجب زائد",
                rule="نبرة مهنية هادية، وبدون علامات تعجب متكررة.",
            )
        )
    if s.get("consistency_rate") is not None and s["consistency_rate"] < 1.0:
        fixes.append(
            Fix(
                check="consistency",
                finding=f"الاتساق في الحوار {_fmt_pct(s['consistency_rate'])}",
                action="راجع قيود الحوار قبل الرد الأخير",
                rule="في الحوار الطويل، راجع القيود اللي اتقالت في أول الكلام (ميزانية، مبلغ، دواء، حجم) واستخدمها في الإجابة الأخيرة.",
            )
        )

    # 2) إصلاحات لكل سؤال فشل — القواعد بتتجمع بأثرها
    per_question: list[dict] = []
    for item in audit.items:
        fix = item.get("fix") or {}
        if not fix.get("issues"):
            continue
        per_question.append(
            {
                "qid": item["qid"],
                "prompt": item.get("prompt", ""),
                "issues": fix["issues"],
                "hint": fix["hint"],
                "rules": fix.get("rules", []),
            }
        )
        for rule in fix.get("rules", []):
            add_rule(rule, item["qid"])

    # 3) ترتيب القواعد حسب عدد الأسئلة اللي بتغطيها
    ranked = sorted(rule_hits.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    rules = [r for r, _ in ranked]

    if level == "minimal":
        rules = rules[:2]
    elif level == "standard":
        rules = rules[:4]
    if not rules:
        rules = ["حافظ على الأسلوب الحالي: إجابة مباشرة، منظمة، بنفس لهجة السؤال."]

    system_prompt = "\n".join(
        [IDENTITY_LINE, "", "قواعد الأسلوب:"] + [f"{i}. {r}" for i, r in enumerate(rules, 1)]
    )

    settings = {
        "temperature": 0.3,
        "top_p": 0.9,
        "max_new_tokens": target_max_tokens or audit.max_new_tokens,
        "response_language": "نفس لغة السؤال",
        "style": "مباشر ومنظم",
    }

    return TuningPack(
        system_prompt=system_prompt,
        settings=settings,
        fixes=fixes,
        examples=GOLD_EXAMPLES,
        per_question=per_question,
        level=level,
        model=audit.model_name,
    )


def build_variants(audit: AuditResult, target_max_tokens: int | None = None) -> list[TuningPack]:
    """تلات حزم بمستويات مختلفة، عشان تتجرّب على عيّنة ويتختار الأنسب."""
    return [
        build_pack(audit, target_max_tokens, level="minimal"),
        build_pack(audit, target_max_tokens, level="standard"),
        build_pack(audit, target_max_tokens, level="full"),
    ]


def sample_subset(questions: list, n: int = 8) -> list:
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
            surprisal=False,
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
