"""Clientes de LLM sin dependencias externas (urllib).

Proveedores: anthropic (Claude), openai (o compatible), azure_openai y mock (demo sin API).
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, Optional

from .config import settings


class LLMError(RuntimeError):
    pass


def _post(url: str, headers: Dict[str, str], body: Dict, reintentos: int = 3) -> Dict:
    data = json.dumps(body).encode("utf-8")
    for intento in range(reintentos):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method="POST")
            with urllib.request.urlopen(req, timeout=180) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            detalle = e.read().decode("utf-8", "ignore")[:500]
            if e.code in (429, 500, 502, 503, 529) and intento < reintentos - 1:
                time.sleep(2 ** intento * 2)
                continue
            raise LLMError(f"HTTP {e.code}: {detalle}") from e
        except urllib.error.URLError as e:
            if intento < reintentos - 1:
                time.sleep(2)
                continue
            raise LLMError(str(e)) from e
    raise LLMError("sin respuesta")


def extraer_json(texto: str) -> Dict:
    texto = re.sub(r"^```(?:json)?\s*|\s*```$", "", texto.strip(), flags=re.M)
    ini, fin = texto.find("{"), texto.rfind("}")
    if ini < 0 or fin < 0:
        raise LLMError("La respuesta del modelo no contiene JSON")
    return json.loads(texto[ini:fin + 1])


class LLM:
    nombre = "base"

    def generar(self, system: str, prompt: str, hu_id: str = "") -> str:  # pragma: no cover
        raise NotImplementedError


class AnthropicLLM(LLM):
    def __init__(self):
        self.key = os.environ.get("ANTHROPIC_API_KEY") or ""
        if not self.key:
            raise LLMError("Defina ANTHROPIC_API_KEY")
        self.nombre = f"anthropic:{settings.llm_model}"

    def generar(self, system, prompt, hu_id=""):
        # Los modelos Claude actuales rechazan temperature/top_p (HTTP 400): no se envían.
        # fallbacks="default": si el modelo declina por política, la API reintenta con otro modelo.
        r = _post(
            "https://api.anthropic.com/v1/messages",
            {"x-api-key": self.key, "anthropic-version": "2023-06-01",
             "anthropic-beta": "server-side-fallback-2026-07-01",
             "content-type": "application/json"},
            {"model": settings.llm_model, "max_tokens": settings.llm_max_tokens,
             "system": system, "fallbacks": "default",
             "messages": [{"role": "user", "content": prompt}]},
        )
        motivo = r.get("stop_reason")
        if motivo == "refusal":
            raise LLMError(f"El modelo declinó la solicitud: {r.get('stop_details')}")
        if motivo == "max_tokens":
            raise LLMError("Respuesta truncada: aumente LLM_MAX_TOKENS")
        return "".join(b.get("text", "") for b in r.get("content", []) if b.get("type") == "text")


class OpenAILLM(LLM):
    def __init__(self):
        self.key = os.environ.get("OPENAI_API_KEY") or ""
        if not self.key:
            raise LLMError("Defina OPENAI_API_KEY")
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.nombre = f"openai:{settings.llm_model}"

    def generar(self, system, prompt, hu_id=""):
        r = _post(
            f"{self.base}/chat/completions",
            {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            {"model": settings.llm_model, "temperature": settings.llm_temperature,
             "response_format": {"type": "json_object"},
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
        )
        return r["choices"][0]["message"]["content"]


class AzureOpenAILLM(LLM):
    def __init__(self):
        try:
            self.endpoint = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
            self.deployment = os.environ["AZURE_OPENAI_DEPLOYMENT"]
            self.key = os.environ["AZURE_OPENAI_API_KEY"]
        except KeyError as e:
            raise LLMError(f"Falta la variable {e}") from e
        self.version = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
        self.nombre = f"azure_openai:{self.deployment}"

    def generar(self, system, prompt, hu_id=""):
        url = f"{self.endpoint}/openai/deployments/{self.deployment}/chat/completions?api-version={self.version}"
        r = _post(
            url, {"api-key": self.key, "Content-Type": "application/json"},
            {"temperature": settings.llm_temperature, "response_format": {"type": "json_object"},
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
        )
        return r["choices"][0]["message"]["content"]


class MockLLM(LLM):
    """Devuelve una respuesta pregrabada (data/fixtures/mock_<HU>.json) para demostrar el flujo
    completo sin credenciales. NO representa la calidad de un LLM real."""

    nombre = "mock"

    def __init__(self, fixtures: Optional[Path] = None):
        self.fixtures = fixtures or settings.fixtures_dir

    def generar(self, system, prompt, hu_id=""):
        f = self.fixtures / f"mock_{hu_id}.json"
        if f.exists():
            return f.read_text(encoding="utf-8")
        # Sin respuesta grabada: borrador básico con una regla por criterio de aceptación de la HU
        criterios = re.findall(r"^- \[([^\]]+/CA-\d+)\] (.+)$", prompt, re.M)
        reglas = re.findall(r"- \[(RN-[A-Z0-9-]+)\] \(similitud [0-9.]+\) \[[^\]]*\] ([^\n]+)", prompt)
        base = criterios or [(cod, tit) for cod, tit in reglas[:3]]
        return json.dumps({
            "historia": {"id": hu_id, "titulo": hu_id, "narrativa": ""},
            "flujo": [],
            "reglas": [
                {"id": f"R{i}", "descripcion": texto[:160], "fuentes": [cod], "ejemplos": [
                    {"id": f"R{i}-E1", "titulo": f"Cumple {cod.split('/')[-1]}", "tipo": "positivo", "tecnica": "escenario",
                     "gherkin": {"dado": ["<precondición por definir>"], "cuando": ["<acción por definir>"],
                                 "entonces": [texto[:120]]}}]}
                for i, (cod, texto) in enumerate(base, 1)
            ],
            "preguntas": [{"id": "Q1", "pregunta": "Borrador básico del modo demo: conecte un LLM real "
                           "(LLM_PROVIDER=anthropic o azure_openai) para obtener escenarios completos.",
                           "motivo": "LLM_PROVIDER=mock sin respuesta grabada para esta HU"}],
            "supuestos": [],
        }, ensure_ascii=False)


def get_llm() -> LLM:
    p = settings.llm_provider.lower()
    return {"anthropic": AnthropicLLM, "openai": OpenAILLM, "azure_openai": AzureOpenAILLM,
            "mock": MockLLM}[p]()
