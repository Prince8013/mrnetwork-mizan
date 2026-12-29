"""ميزان — أداة تدقيق وضبط سلوك الموديل العربي.

قياس جودة الكلام (رفض خاطئ، طول، تملّق، نبرة، لهجة، وضوح) ثم توليد حزمة
ضبط وتعليمات نظام، وإعادة القياس بالأرقام.
"""

__version__ = "1.0.0"
__author__ = "المهندس أحمد حمدي"

from .model import ModelHandle  # noqa: F401
from .audit import run_audit, compare  # noqa: F401
from .tuning import build_pack  # noqa: F401
