"""Cliente real de Gemini para el piloto P1 (SEARCH/REPLACE).

No escribe archivos ni realiza llamadas a la API al importarse.
La clave se obtiene del entorno mediante google.genai.Client().
"""
from __future__ import annotations

import json
from typing import Optional

from google import genai
from google.genai import types

from pilot_p1.client import APIError, ClientResponse


def summarize_parts(response) -> Optional[dict]:
    """Resumen serializable de las partes de la respuesta (solo registro; no cambia nada de la peticion).

    ``response.text`` devuelve ``None`` si no hay partes de texto (p. ej. si el modelo devuelve ``function_call``) y descarta esas partes: aqui se conserva
    de cada parte su tipo, el tamano del texto y, para ``function_call``, el nombre y los argumentos (recortados)."""
    try:
        cands = getattr(response, "candidates", None) or []
        content = cands[0].content if cands else None
        parts = (content.parts if content is not None else None) or []
        items = []
        for p in parts[:20]:
            kinds = [k for k, v in p.model_dump(exclude={"text", "thought", "thought_signature"}).items() if v is not None]
            item = {"kinds": kinds or ["text"]}
            if isinstance(getattr(p, "text", None), str):
                item.update(text_chars=len(p.text), thought=bool(getattr(p, "thought", False)))
            fc = getattr(p, "function_call", None)
            if fc is not None:
                args = json.dumps(getattr(fc, "args", None), default=str, ensure_ascii=False)
                item["function_call"] = {"name": getattr(fc, "name", None), "args_chars": len(args), "args_head": args[:300]}
            items.append(item)
        cand = cands[0] if cands else None
        return {"n_candidates": len(cands), "n_parts": len(parts), "parts": items,
                "finish_message": getattr(cand, "finish_message", None) if cand is not None else None}
    except Exception as exc:                          # el resumen nunca debe romper una generacion
        return {"error": f"{type(exc).__name__}: {exc}"[:200]}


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
            parts=summarize_parts(response),
        )
