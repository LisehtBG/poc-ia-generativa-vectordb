"""Cliente mínimo del BFF UPI (GraphQL sobre HTTP) para las pruebas de API.

Construye la mutación registerUpiConsent tal como la define el contrato (HU-130 / RN-UPI-001..003):
appId es un String y userIdType, walletId y consentType son enums (sin comillas). Permite cambiar o quitar
campos para los casos negativos sin conocer el nombre del tipo GraphQL del input.

Configuración (variables de entorno o .env):
    BFF_URL            endpoint GraphQL (por defecto staging: https://msupibff.stg.yape.tech/graphql)
    BFF_TIMEOUT_S      timeout de la solicitud en segundos (por defecto 30)
    BFF_HEADERS_EXTRA  headers adicionales en JSON, p. ej. {"x-request-id": "..."} (opcional)
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Dict, Optional

import genia.config  # noqa: F401  (carga el .env de la raíz)

BFF_URL_STG = "https://msupibff.stg.yape.tech/graphql"
ENUMS = ("userIdType", "walletId", "consentType")
INPUT_CONTRATO = {"userIdType": "USER_ID_WALLET", "walletId": "YAPE", "consentType": "TERMS_AND_CONDITIONS"}


def bff_url() -> str:
    return os.environ.get("BFF_URL", "").strip() or BFF_URL_STG


def construir_mutacion(campos: Dict[str, str]) -> str:
    """mutation { registerUpiConsent(upiCreateConsentInput: {...}) { consentId } }"""
    partes = []
    for nombre, valor in campos.items():
        partes.append(f"{nombre}: {valor}" if nombre in ENUMS else f"{nombre}: {json.dumps(valor)}")
    return ("mutation { registerUpiConsent(upiCreateConsentInput: { " + ", ".join(partes) +
            " }) { consentId } }")


@dataclass
class Respuesta:
    status: int
    headers: Dict[str, str]
    texto: str
    ms: float
    cuerpo: Optional[dict] = field(default=None)

    def header(self, nombre: str) -> str:
        return next((v for k, v in self.headers.items() if k.lower() == nombre.lower()), "")

    @property
    def errores(self) -> list:
        return (self.cuerpo or {}).get("errors") or []

    @property
    def data(self) -> dict:
        d = (self.cuerpo or {}).get("data")
        return d if isinstance(d, dict) else {}

    @property
    def consent_id(self) -> Optional[str]:
        r = self.data.get("registerUpiConsent")
        return r.get("consentId") if isinstance(r, dict) else None


def enviar(query: str, token: Optional[str], url: Optional[str] = None) -> Respuesta:
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    extra = os.environ.get("BFF_HEADERS_EXTRA", "").strip()
    if extra:
        headers.update(json.loads(extra))
    req = urllib.request.Request(url or bff_url(), data=json.dumps({"query": query}).encode(),
                                 headers=headers, method="POST")
    t0 = time.perf_counter()
    try:
        with urllib.request.urlopen(req, timeout=float(os.environ.get("BFF_TIMEOUT_S", "30"))) as r:
            status, hdrs, texto = r.status, dict(r.headers), r.read().decode(errors="replace")
    except urllib.error.HTTPError as e:  # 4XX/5XX también son respuestas válidas para las pruebas
        status, hdrs, texto = e.code, dict(e.headers or {}), e.read().decode(errors="replace")
    except (urllib.error.URLError, OSError) as e:
        motivo = getattr(e, "reason", e)
        raise ConnectionError(
            f"No se pudo conectar con el BFF ({url or bff_url()}): {motivo}. "
            "Verifique la VPN / red corporativa o la variable BFF_URL.") from e
    ms = (time.perf_counter() - t0) * 1000
    try:
        cuerpo = json.loads(texto) if texto else None
    except ValueError:
        cuerpo = None
    return Respuesta(status, hdrs, texto, ms, cuerpo)
