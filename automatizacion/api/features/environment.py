"""Hooks de behave para las pruebas de API del BFF UPI.

- Agrega la raíz del repositorio al sys.path (utilitarios, genia, automatizacion).
- Prepara el estado de cada escenario (token, appId, campos del input).
- Guarda la evidencia de cada escenario (request/response, sin el token) en reportes/api/evidencias/,
  para la trazabilidad de ISO/IEC/IEEE 29119-3.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from automatizacion.api.bff_cliente import INPUT_CONTRATO, bff_url  # noqa: E402

EVIDENCIAS = ROOT / "reportes" / "api" / "evidencias"


def before_all(context):
    context.bff_url = bff_url()
    print(f"BFF: {context.bff_url}")


def before_scenario(context, scenario):
    context.token = None
    context.campos = {"appId": None, **INPUT_CONTRATO}
    context.query = None
    context.respuesta = None
    context.consent_previo = None
    context.historial = []


def after_scenario(context, scenario):
    EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    tag = next((t for t in scenario.tags if re.match(r"R\d+-E\d+$", t)), scenario.name)
    registro = {
        "escenario": scenario.name,
        "etiquetas": list(scenario.tags),
        "estado": scenario.status.name,
        "bff_url": context.bff_url,
        "intercambios": [
            {"query": q, "con_token": bool(t), "status": r.status, "ms": round(r.ms, 1),
             "headers": {k: v for k, v in r.headers.items() if k.lower() in ("content-type", "x-request-id")},
             "cuerpo": r.cuerpo if r.cuerpo is not None else r.texto[:1000]}
            for q, t, r in context.historial
        ],
    }
    (EVIDENCIAS / f"{tag}.json").write_text(json.dumps(registro, ensure_ascii=False, indent=2), encoding="utf-8")
