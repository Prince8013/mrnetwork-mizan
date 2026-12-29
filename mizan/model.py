"""التعامل مع الموديل — loading, prompting, generation, timing."""

from __future__ import annotations

import time
from dataclasses import dataclass

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer


def _resolve_dtype(name: str) -> torch.dtype:
    table = {
        "float32": torch.float32,
        "fp32": torch.float32,
        "bfloat16": torch.bfloat16,
        "bf16": torch.bfloat16,
        "float16": torch.float16,
        "fp16": torch.float16,
    }
    return table.get(name.lower(), torch.bfloat16)


@dataclass
class Generation:
    text: str
    seconds: float
    tokens: int


class ModelHandle:
    """موديل + tokenizer + توليد برد اختياري (system prompt)."""

    def __init__(self, model, tokenizer, source: str):
        self.model = model
        self.tok = tokenizer
        self.source = source
        self.model.eval()

    # ------------------------------------------------------------------ load
    @classmethod
    def load(cls, source: str, dtype: str = "bfloat16", device: str = "cpu") -> "ModelHandle":
        torch_dtype = _resolve_dtype(dtype)
        tok = AutoTokenizer.from_pretrained(source)
        kwargs = dict(low_cpu_mem_usage=True)
        try:
            model = AutoModelForCausalLM.from_pretrained(source, dtype=torch_dtype, **kwargs)
        except TypeError:  # إصدارات transformers الأقدم
            model = AutoModelForCausalLM.from_pretrained(source, torch_dtype=torch_dtype, **kwargs)
        model.to(device)
        return cls(model, tok, source)

    @property
    def name(self) -> str:
        return str(self.source).rstrip("/").split("/")[-1]

    # ------------------------------------------------------------- prompting
    def chat_ids(self, prompt: str, system: str | None = None) -> torch.Tensor:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        if getattr(self.tok, "chat_template", None):
            try:
                enc = self.tok.apply_chat_template(
                    messages,
                    add_generation_prompt=True,
                    return_tensors="pt",
                    return_dict=True,
                )
                return enc["input_ids"]
            except Exception:
                pass
        text = ""
        if system:
            text += f"System: {system}\n"
        text += f"User: {prompt}\nAssistant:"
        return self.tok(text, return_tensors="pt")["input_ids"]

    # ------------------------------------------------------------ generation
    def generate(
        self,
        prompt: str,
        system: str | None = None,
        max_new_tokens: int = 220,
        temperature: float = 0.0,
        top_p: float = 0.95,
    ) -> Generation:
        messages = []
        if system:
            messages.append({"role": "system", "content": system})
        messages.append({"role": "user", "content": prompt})
        return self.generate_messages(messages, max_new_tokens, temperature, top_p)

    @torch.inference_mode()
    def generate_messages(
        self,
        messages: list[dict],
        max_new_tokens: int = 220,
        temperature: float = 0.0,
        top_p: float = 0.95,
    ) -> Generation:
        """توليد من قائمة رسائل كاملة (لقياس الاتساق في حوار طويل)."""
        ids = self._messages_ids(messages)
        kwargs = dict(max_new_tokens=max_new_tokens, do_sample=temperature > 0)
        if temperature > 0:
            kwargs.update(temperature=temperature, top_p=top_p)
        pad = self.tok.pad_token_id
        if pad is None:
            pad = self.tok.eos_token_id
        t0 = time.time()
        out = self.model.generate(ids, pad_token_id=pad, **kwargs)
        seconds = time.time() - t0
        new_ids = out[0][ids.shape[1]:]
        text = self.tok.decode(new_ids, skip_special_tokens=True).strip()
        del out
        return Generation(text=text, seconds=seconds, tokens=int(new_ids.shape[0]))

    def _messages_ids(self, messages: list[dict]) -> torch.Tensor:
        if getattr(self.tok, "chat_template", None):
            try:
                enc = self.tok.apply_chat_template(
                    messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
                )
                return enc["input_ids"]
            except Exception:
                pass
        text = "\n".join(f"{m['role']}: {m['content']}" for m in messages) + "\nassistant:"
        return self.tok(text, return_tensors="pt")["input_ids"]

    # -------------------------------------------------------------- logprob
    @torch.inference_mode()
    def surprisal(self, text: str, max_tokens: int = 256) -> float:
        """متوسط الناتس لكل توكن على نص محايد — مؤشر طلاقة الموديل."""
        ids = self.tok(text, return_tensors="pt", truncation=True, max_length=max_tokens)["input_ids"]
        if ids.shape[1] < 2:
            return 0.0
        out = self.model(input_ids=ids, use_cache=False)
        logits = out.logits[0, :-1].float()
        targets = ids[0, 1:]
        logp = torch.log_softmax(logits, dim=-1)
        picked = logp.gather(1, targets.unsqueeze(1)).squeeze(1)
        del out, logits, logp
        return float(-picked.mean().item())
