import logging
import re

import httpx
from pydantic import SecretStr

from app.adapters.llm import AnthropicProvider, GeminiProvider, OpenAIProvider, ProviderError
from app.core.config import get_settings


class LLMService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.logger = logging.getLogger(__name__)

    def generate_text(
        self,
        prompt: str,
        gemini_api_key: SecretStr,
        response_mime_type: str = "text/plain",
        model: str | None = None,
        provider: str = "gemini",
    ) -> str:
        defaults = {
            "gemini": self.settings.gemini_model,
            "openai": "gpt-5.2",
            "anthropic": "claude-sonnet-4-20250514",
        }
        if provider not in defaults:
            raise ProviderError("The selected AI provider is not supported.")
        selected_model = model or defaults[provider]
        if not selected_model or len(selected_model) > 150 or not re.fullmatch(
            r"[A-Za-z0-9._:/-]+", selected_model
        ):
            raise ProviderError("The selected AI model ID is invalid.")
        self.logger.info("LLM request provider=%s model=%s prompt_chars=%s", provider, selected_model, len(prompt))
        adapter_type = {
            "gemini": GeminiProvider,
            "openai": OpenAIProvider,
            "anthropic": AnthropicProvider,
        }[provider]
        adapter = adapter_type(
            timeout=self.settings.request_timeout_seconds,
            max_tokens=self.settings.gemini_max_output_tokens,
            temperature=self.settings.llm_temperature,
            max_retries=self.settings.provider_max_retries,
            client_factory=httpx.Client,
        )
        return adapter.generate(prompt, gemini_api_key, selected_model, response_mime_type)
