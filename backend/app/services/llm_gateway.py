from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from app.core.config import settings


DEFAULT_BASE_URLS = {
    "deepseek": "https://api.deepseek.com",
    "qwen": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "openai": "https://api.openai.com/v1",
    "gpt": "https://api.openai.com/v1",
}

DEFAULT_MODELS = {
    "deepseek": "deepseek-chat",
    "qwen": "qwen-plus",
    "openai": "gpt-4o-mini",
    "gpt": "gpt-4o-mini",
}

MODEL_COST_CNY_PER_1K = {
    "deepseek": 0.002,
    "qwen": 0.006,
    "openai": 0.018,
    "gpt": 0.018,
    "custom": 0.01,
}


@dataclass
class LLMCallConfig:
    provider: str
    model_name: str
    api_key: str
    base_url: str | None = None


@dataclass
class LLMCallResult:
    text: str
    prompt_tokens: int
    completion_tokens: int
    estimated_cost_cny: float
    raw: dict[str, Any]


class LLMGateway:
    def classify_intent(self, message: str) -> str:
        normalized = message.lower()
        if "训练" in message or "training" in normalized or "方案" in message:
            return "recommend_training"
        if "报告" in message or "report" in normalized:
            return "create_report"
        if "专家" in message or "复审" in message or "评审" in message:
            return "vision_expert_review"
        if "相似" in message or "记忆" in message or "memory" in normalized:
            return "search_memory"
        if "为什么" in message or "解释" in message:
            return "explain_result"
        if "推理" in message or "检测" in message or "inference" in normalized:
            return "run_inference"
        return "unknown"

    def summarize(self, text: str) -> str:
        return f"mock 总结：{text}"

    def default_model(self, provider: str) -> str:
        return DEFAULT_MODELS.get(provider, DEFAULT_MODELS["deepseek"])

    def default_base_url(self, provider: str) -> str:
        return DEFAULT_BASE_URLS.get(provider, "")

    def estimate_cost(self, provider: str, prompt_tokens: int, completion_tokens: int) -> float:
        rate = MODEL_COST_CNY_PER_1K.get(provider, MODEL_COST_CNY_PER_1K["custom"])
        return round(((prompt_tokens + completion_tokens) / 1000) * rate, 6)

    def estimate_tokens(self, text: str) -> int:
        return max(1, len(text) // 2)

    def chat(
        self,
        *,
        config: LLMCallConfig | None,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        require_real: bool = False,
    ) -> LLMCallResult:
        if require_real and not settings.enable_real_llm:
            raise RuntimeError("真实模型 API 调用未启用：请在后端环境变量中设置 ENABLE_REAL_LLM=true 后重启服务。")
        if require_real and (not config or not config.api_key.strip()):
            raise RuntimeError("模型 API Key 未配置，请先在 API 池中保存密钥。")
        if not settings.enable_real_llm or not config or not config.api_key.strip():
            return self._mock_chat(config, system_prompt, user_prompt)

        provider = config.provider.lower()
        base_url = (config.base_url or self.default_base_url(provider)).rstrip("/")
        endpoint = f"{base_url}/chat/completions"
        payload = {
            "model": config.model_name,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
        }
        request = urllib.request.Request(
            endpoint,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {config.api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                body = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="ignore")
            raise RuntimeError(f"模型 API 调用失败 HTTP {exc.code}: {detail}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"模型 API 网络连接失败: {exc.reason}") from exc

        text = str(body.get("choices", [{}])[0].get("message", {}).get("content", "")).strip()
        usage = body.get("usage") or {}
        prompt_tokens = int(usage.get("prompt_tokens") or self.estimate_tokens(system_prompt + user_prompt))
        completion_tokens = int(usage.get("completion_tokens") or self.estimate_tokens(text))
        return LLMCallResult(
            text=text,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_cny=self.estimate_cost(provider, prompt_tokens, completion_tokens),
            raw=body,
        )

    def _mock_chat(self, config: LLMCallConfig | None, system_prompt: str, user_prompt: str) -> LLMCallResult:
        provider = config.provider if config else "mock"
        model = config.model_name if config else "mock-local"
        text = (
            f"当前未启用真实大模型调用，已使用本地规则生成建议。\n\n"
            f"模型配置：{provider}/{model}\n"
            f"任务摘要：{user_prompt[:500]}"
        )
        prompt_tokens = self.estimate_tokens(system_prompt + user_prompt)
        completion_tokens = self.estimate_tokens(text)
        return LLMCallResult(
            text=text,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            estimated_cost_cny=0.0,
            raw={"mock": True},
        )


llm_gateway = LLMGateway()
