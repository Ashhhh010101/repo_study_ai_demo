from __future__ import annotations

import json
import time
from typing import Callable

import httpx
from pydantic import SecretStr

from app.core.security import redact_sensitive_text


class ProviderError(Exception):
    """A provider failure whose message is safe to expose or persist."""


class HTTPProvider:
    name = "provider"

    def __init__(self, timeout: float, max_tokens: int, temperature: float, max_retries: int, client_factory: Callable[..., httpx.Client] = httpx.Client) -> None:
        self.timeout = timeout
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.max_retries = max_retries
        self.client_factory = client_factory

    def request(self, url: str, headers: dict, payload: dict) -> dict:
        for attempt in range(self.max_retries + 1):
            try:
                with self.client_factory(timeout=self.timeout, follow_redirects=False) as client:
                    response = client.post(url, headers=headers, json=payload)
                    response.raise_for_status()
                    return response.json()
            except httpx.HTTPStatusError as exc:
                status = exc.response.status_code
                if status in {401, 403}:
                    raise ProviderError(f"{self.name.title()} rejected the API key or the key lacks API access.") from None
                if status not in {408, 425, 429, 500, 502, 503, 504} or attempt == self.max_retries:
                    message = f"{self.name.title()} rate-limited the request. Try again after the quota resets." if status == 429 else f"{self.name.title()} returned an upstream error (HTTP {status})."
                    raise ProviderError(message) from None
            except httpx.RequestError:
                if attempt == self.max_retries:
                    raise ProviderError(f"{self.name.title()} could not be reached from the backend.") from None
            except ValueError:
                raise ProviderError(f"{self.name.title()} returned an unreadable response.") from None
            time.sleep(min(0.25 * (2**attempt), 2.0))
        raise ProviderError(f"{self.name.title()} request failed.")

    @staticmethod
    def safe_prompt(prompt: str, key: str) -> str:
        return redact_sensitive_text(prompt, extra_values=(key,))


class GeminiProvider(HTTPProvider):
    name = "gemini"

    def generate(self, prompt: str, api_key: SecretStr, model: str, response_mime_type: str) -> str:
        key = api_key.get_secret_value().strip()
        data = self.request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            {"Content-Type": "application/json", "x-goog-api-key": key},
            {"contents": [{"parts": [{"text": self.safe_prompt(prompt, key)}]}], "generationConfig": {"responseMimeType": response_mime_type, "maxOutputTokens": self.max_tokens, "temperature": self.temperature, "topP": 0.8}},
        )
        try:
            return data["candidates"][0]["content"]["parts"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            shape = list(data) if isinstance(data, dict) else type(data).__name__
            raise ProviderError(f"Gemini returned an unexpected response shape: {json.dumps(shape)}") from exc


class OpenAIProvider(HTTPProvider):
    name = "openai"

    def generate(self, prompt: str, api_key: SecretStr, model: str, response_mime_type: str) -> str:
        key = api_key.get_secret_value().strip()
        data = self.request("https://api.openai.com/v1/chat/completions", {"Content-Type": "application/json", "Authorization": f"Bearer {key}"}, {"model": model, "messages": [{"role": "user", "content": self.safe_prompt(prompt, key)}], "max_tokens": self.max_tokens})
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("OpenAI returned an unexpected response shape.") from exc


class AnthropicProvider(HTTPProvider):
    name = "anthropic"

    def generate(self, prompt: str, api_key: SecretStr, model: str, response_mime_type: str) -> str:
        key = api_key.get_secret_value().strip()
        data = self.request("https://api.anthropic.com/v1/messages", {"Content-Type": "application/json", "x-api-key": key, "anthropic-version": "2023-06-01"}, {"model": model, "max_tokens": self.max_tokens, "messages": [{"role": "user", "content": self.safe_prompt(prompt, key)}]})
        try:
            return data["content"][0]["text"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError("Anthropic returned an unexpected response shape.") from exc
