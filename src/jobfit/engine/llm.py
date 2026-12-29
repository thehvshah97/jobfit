"""Minimal HTTP-based JSON LLM client (Gemini, OpenAI, Anthropic, Ollama)."""

from __future__ import annotations

import json
import re
from typing import Any

import httpx

from jobfit.config import Settings

DEFAULT_MODELS = {
    "gemini": "gemini-2.5-flash",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
    "ollama": "llama3.1",
}


class LLMClient:
    def __init__(self, settings: Settings, provider: str | None = None, model: str | None = None):
        self.settings = settings
        self.provider = (provider or settings.llm_provider or "local").lower()
        self.model = model or settings.llm_model or DEFAULT_MODELS.get(self.provider, "")

    @property
    def is_local(self) -> bool:
        return self.provider == "local"

    def complete_json(self, system_prompt: str, user_prompt: str, timeout: float = 60.0) -> dict[str, Any]:
        if self.provider == "gemini":
            text = self._call_gemini(system_prompt, user_prompt, timeout)
        elif self.provider == "openai":
            text = self._call_openai(system_prompt, user_prompt, timeout)
        elif self.provider == "anthropic":
            text = self._call_anthropic(system_prompt, user_prompt, timeout)
        elif self.provider == "ollama":
            text = self._call_ollama(system_prompt, user_prompt, timeout)
        else:
            raise ValueError(f"Unsupported LLM provider: {self.provider}")
        return _extract_json_object(text)

    def _call_gemini(self, system_prompt: str, user_prompt: str, timeout: float) -> str:
        key = self.settings.gemini_api_key
        if not key:
            raise RuntimeError("GEMINI_API_KEY is not set.")
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{self.model}:generateContent"
        body = {
            "system_instruction": {"parts": [{"text": system_prompt}]},
            "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, params={"key": key}, json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"]

    def _call_openai(self, system_prompt: str, user_prompt: str, timeout: float) -> str:
        key = self.settings.openai_api_key
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set.")
        body = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {key}"},
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["choices"][0]["message"]["content"]

    def _call_anthropic(self, system_prompt: str, user_prompt: str, timeout: float) -> str:
        key = self.settings.anthropic_api_key
        if not key:
            raise RuntimeError("ANTHROPIC_API_KEY is not set.")
        body = {
            "model": self.model,
            "max_tokens": 2048,
            "temperature": 0.1,
            "system": system_prompt,
            "messages": [{"role": "user", "content": user_prompt}],
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(
                "https://api.anthropic.com/v1/messages",
                headers={
                    "x-api-key": key,
                    "anthropic-version": "2023-06-01",
                    "content-type": "application/json",
                },
                json=body,
            )
            resp.raise_for_status()
            data = resp.json()
        return data["content"][0]["text"]

    def _call_ollama(self, system_prompt: str, user_prompt: str, timeout: float) -> str:
        url = f"{self.settings.ollama_base_url}/api/chat"
        body = {
            "model": self.model,
            "stream": False,
            "format": "json",
            "options": {"temperature": 0.1},
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
        }
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, json=body)
            resp.raise_for_status()
            data = resp.json()
        return data["message"]["content"]


def _extract_json_object(text: str) -> dict[str, Any]:
    cleaned = text.strip()
    if cleaned.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
        cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        obj = json.loads(cleaned)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)
    if not match:
        raise ValueError("LLM response did not contain a valid JSON object.")
    obj = json.loads(match.group(0))
    if not isinstance(obj, dict):
        raise ValueError("Expected a JSON object from LLM response.")
    return obj
