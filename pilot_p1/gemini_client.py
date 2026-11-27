"""Cliente real de Gemini para el piloto P1 (SEARCH/REPLACE).

No escribe archivos ni realiza llamadas a la API al importarse.
La clave se obtiene del entorno mediante google.genai.Client().
"""
from __future__ import annotations

from google import genai
from google.genai import types

from pilot_p1.client import APIError, ClientResponse


class GeminiClient:
    """Adaptador de Gemini compatible con GenerationClient."""

    is_synthetic = False

    def __init__(self) -> None:
        self._client = genai.Client()

    def generate(
        self,
        prompt: str,
        *,
        model: str,
        max_output_tokens: int,
        thinking_level: str,
    ) -> ClientResponse:
        try:
            response = self._client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    max_output_tokens=max_output_tokens,
                    thinking_config=types.ThinkingConfig(
                        thinking_level=thinking_level,
                    ),
                ),
            )
        except Exception as exc:
            # La orquestacion reconoce APIError y reintenta los codigos 429 y 503.
            code = getattr(exc, "code", None)
            if isinstance(code, int):
                raise APIError(code, str(exc)) from exc
            raise

        usage = getattr(response, "usage_metadata", None)
        candidates = getattr(response, "candidates", None) or []
        finish_reason = None
        if candidates:
            reason = getattr(candidates[0], "finish_reason", None)
            finish_reason = getattr(reason, "name", None) or (str(reason) if reason is not None else None)

        return ClientResponse(
            text=getattr(response, "text", None),
            input_tokens=getattr(usage, "prompt_token_count", 0) or 0,
            output_tokens=getattr(usage, "candidates_token_count", 0) or 0,
            thinking_tokens=getattr(usage, "thoughts_token_count", 0) or 0,
            total_tokens=getattr(usage, "total_token_count", 0) or 0,
            model_version=getattr(response, "model_version", None),
            finish_reason=finish_reason,
        )
