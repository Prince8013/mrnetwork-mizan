"""خلفية llama.cpp — لتشغيل موديلات GGUF المكمّمة على المعالج.

الملفات المكمّمة (Q4) بتخلي موديل 1.5B يمشي في حوالي جيجا رام بدل 3 جيجا،
وده اللي بيسمح بقياس أكتر من حجم موديل على جهاز عادي من غير كارت شاشة.

الخلفية دي بتقدّم نفس واجهة ModelHandle بالظبط، فباقي الأداة مش بتفرق
بين موديل transformers وموديل GGUF.
"""

from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass
class Generation:
    text: str
    seconds: float
    tokens: int


class LlamaCppHandle:
    """موديل GGUF عبر llama-cpp-python."""

    def __init__(self, llm, source: str, name: str | None = None):
        self.llm = llm
        self.source = source
        self._name = name or str(source).rstrip("/").split("/")[-1].replace(".gguf", "")

    @classmethod
    def load(
        cls,
        source: str,
        n_ctx: int = 4096,
        n_threads: int = 1,
        n_batch: int = 128,
        verbose: bool = False,
    ) -> "LlamaCppHandle":
        from llama_cpp import Llama

        llm = Llama(
            model_path=source,
            n_ctx=n_ctx,
            n_threads=n_threads,
            n_batch=n_batch,
            verbose=verbose,
            logits_all=False,
        )
        return cls(llm, source)

    @property
    def name(self) -> str:
        return self._name

    def generate(
        self,
        prompt: str,
        system: str | None = None,
        max_new_tokens: int = 160,
        temperature: float = 0.0,
        top_p: float = 0.95,
    ) -> Generation:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.generate_messages(messages, max_new_tokens, temperature, top_p)

    def generate_messages(
        self,
        messages: list[dict],
        max_new_tokens: int = 160,
        temperature: float = 0.0,
        top_p: float = 0.95,
    ) -> Generation:
        t0 = time.time()
        out = self.llm.create_chat_completion(
            messages=messages,
            max_tokens=max_new_tokens,
            temperature=temperature,
            top_p=top_p,
        )
        seconds = time.time() - t0
        text = (out["choices"][0]["message"]["content"] or "").strip()
        tokens = int(out.get("usage", {}).get("completion_tokens", 0) or 0)
        return Generation(text=text, seconds=seconds, tokens=tokens)

    def surprisal(self, text: str, max_tokens: int = 256) -> float:
        """متوسط الناتس لكل توكن — لو النسخة بتدعم score."""
        try:
            res = self.llm.score(text, max_length=max_tokens)
            return float(-res)
        except Exception:
            return 0.0
