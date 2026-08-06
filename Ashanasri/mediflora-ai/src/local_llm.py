import logging
import os
from functools import lru_cache

from dotenv import load_dotenv


os.environ.setdefault("USE_TF", "0")
os.environ.setdefault("TRANSFORMERS_NO_TF", "1")

load_dotenv()

logger = logging.getLogger(__name__)


class LocalLLM:
    def generate(self, prompt: str) -> str:
        raise NotImplementedError

    def chat(self, messages: list[dict], max_tokens: int | None = None, temperature: float | None = None) -> str:
        # default: flatten to a single prompt
        prompt = "\n\n".join(f"[{m['role']}] {m['content']}" for m in messages)
        return self.generate(prompt)


class NoopLLM(LocalLLM):
    def generate(self, prompt: str) -> str:
        return ""

    def chat(self, messages: list[dict], max_tokens: int | None = None, temperature: float | None = None) -> str:
        return ""


class OpenAICompatibleLLM(LocalLLM):
    """OpenAI-compatible chat client (Groq) with an automatic fallback model.

    The primary model may be a Groq *preview* model (e.g. Llama 4 Scout); if it
    is decommissioned, rate-limited, or errors, we retry once on the fallback
    production model so the doctor never goes silent.
    """

    def __init__(
        self,
        base_url: str,
        model_name: str,
        api_key: str = "EMPTY",
        fallback_model: str = "",
    ) -> None:
        import httpx

        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.fallback_model = fallback_model.strip()
        self.api_key = api_key
        self.client = httpx.Client(timeout=float(os.getenv("GREEN_CURE_LLM_TIMEOUT", "60")))

    def _call(self, model: str, messages: list[dict], max_tokens: int, temperature: float) -> str:
        body = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        response = self.client.post(
            f"{self.base_url}/chat/completions",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json=body,
        )
        response.raise_for_status()
        content = (response.json()["choices"][0]["message"].get("content") or "").strip()
        # strip reasoning tags emitted by thinking models
        if "</think>" in content:
            content = content.split("</think>")[-1].strip()
        return content

    def chat(self, messages: list[dict], max_tokens: int | None = None, temperature: float | None = None) -> str:
        max_tokens = max_tokens or int(os.getenv("GREEN_CURE_MAX_NEW_TOKENS", "800"))
        temperature = float(os.getenv("GREEN_CURE_TEMPERATURE", "0.3")) if temperature is None else temperature
        try:
            return self._call(self.model_name, messages, max_tokens, temperature)
        except Exception as exc:
            if not self.fallback_model or self.fallback_model == self.model_name:
                raise
            logger.warning("Primary model %s failed (%s); retrying on fallback %s",
                           self.model_name, exc, self.fallback_model)
            return self._call(self.fallback_model, messages, max_tokens, temperature)

    def generate(self, prompt: str) -> str:
        return self.chat([{"role": "user", "content": prompt}])


class TransformersLLM(LocalLLM):
    def __init__(self, model_name: str, device_map: str = "auto") -> None:
        from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
        import torch

        quantization = None
        if os.getenv("GREEN_CURE_LLM_4BIT", "1") == "1":
            quantization = BitsAndBytesConfig(
                load_in_4bit=True,
                bnb_4bit_compute_dtype=torch.float16,
                bnb_4bit_quant_type="nf4",
                bnb_4bit_use_double_quant=True,
            )

        self.tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
        self.model = AutoModelForCausalLM.from_pretrained(
            model_name,
            device_map=device_map,
            quantization_config=quantization,
            trust_remote_code=True,
        )

    def generate(self, prompt: str) -> str:
        max_new_tokens = int(os.getenv("GREEN_CURE_MAX_NEW_TOKENS", "700"))
        temperature = float(os.getenv("GREEN_CURE_TEMPERATURE", "0.2"))
        messages = [{"role": "user", "content": prompt}]
        text = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True,
        )
        inputs = self.tokenizer([text], return_tensors="pt").to(self.model.device)
        output_ids = self.model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            do_sample=temperature > 0,
            temperature=temperature,
        )
        generated = output_ids[0][inputs.input_ids.shape[-1] :]
        return self.tokenizer.decode(generated, skip_special_tokens=True).strip()


@lru_cache(maxsize=1)
def get_local_llm() -> LocalLLM:
    model_name = os.getenv("GREEN_CURE_LLM_MODEL", "").strip()
    base_url = os.getenv("GREEN_CURE_LLM_BASE_URL", "").strip()
    if not model_name:
        logger.info("GREEN_CURE_LLM_MODEL is not set; using structured fallback responses.")
        return NoopLLM()

    if base_url:
        logger.info("Using OpenAI-compatible LLM endpoint: %s", base_url)
        return OpenAICompatibleLLM(
            base_url=base_url,
            model_name=model_name,
            api_key=os.getenv("GREEN_CURE_LLM_API_KEY", "EMPTY"),
            fallback_model=os.getenv("GREEN_CURE_LLM_FALLBACK_MODEL", ""),
        )

    logger.info("Loading local LLM: %s", model_name)
    return TransformersLLM(model_name=model_name)
