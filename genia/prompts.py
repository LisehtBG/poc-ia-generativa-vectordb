"""Plantillas de prompt (versionadas) para la generación del borrador de reglas y escenarios."""
from __future__ import annotations

from typing import List

from .vectorstore import Hit

PROMPT_VERSION = "1.2.0"

SYSTEM = """Eres un analista de calidad de software senior del equipo GPM CORE de una billetera digital.
Tu tarea es proponer un BORRADOR de Example Mapping (reglas, ejemplos y preguntas) para una historia de
usuario, que es el ÚNICO insumo. A partir de ella describe también el flujo de la funcionalidad paso a paso.
El borrador será revisado y validado por el equipo en una sesión de Example Mapping; no es final.

Aplica las técnicas de diseño de pruebas de ISO/IEC/IEEE 29119-4 cuando correspondan:
- partición de equivalencia, análisis de valores límite, tabla de decisión, transición de estados,
  pruebas de escenarios/casos de uso y adivinación de errores.

Reglas estrictas:
1. Usa SOLO la información de la historia de usuario y del CONTEXTO recuperado.
   Si algo no está sustentado, NO lo inventes: conviértelo en una PREGUNTA o en un SUPUESTO explícito.
2. En cada regla indica en "fuentes" los identificadores que la sustentan: criterios de la HU
   (p. ej. HU-130/CA-2) o reglas de negocio recuperadas (p. ej. RN-UPI-007). Cada criterio de aceptación
   de la HU debe quedar cubierto por al menos una regla.
3. Redacta los pasos en español y REUTILIZA literalmente los pasos del CATÁLOGO DE KEYWORDS
   (cambiando solo los valores entre comillas) para que fw-yape-upi pueda ejecutarlos (ISO/IEC/IEEE 29119-5).
   Si ninguno aplica, redacta un paso nuevo breve y en el mismo estilo.
4. Cada regla debe tener al menos un ejemplo positivo y uno negativo o de límite.
5. Si la historia describe una API (BFF, servicio), agrega en "etiquetas" de cada ejemplo "api" cuando sus
   validaciones puedan hacerse solo con la respuesta (código de estado, headers, cuerpo), o
   "no-automatizable-api" cuando requiera verificar bases de datos, Redis, Temporal u otros sistemas internos.
6. Responde ÚNICAMENTE con un objeto JSON válido que cumpla el esquema indicado, sin texto adicional."""

ESQUEMA = """{
  "historia": {"id": "HU-XXXX", "titulo": "...", "narrativa": "Como ... quiero ... para ..."},
  "flujo": ["1. ...", "2a. Si ... -> ...", "2b. Si ... -> ..."],
  "reglas": [
    {"id": "R1", "descripcion": "...", "fuentes": ["HU-XXXX/CA-1", "RN-..."],
     "ejemplos": [
       {"id": "R1-E1", "titulo": "...", "tipo": "positivo|negativo|limite",
        "tecnica": "particion-equivalencia|valores-limite|tabla-decision|transicion-estados|escenario|adivinacion-errores",
        "etiquetas": ["api|no-automatizable-api (opcional)"],
        "gherkin": {"dado": ["..."], "cuando": ["..."], "entonces": ["..."]}}
     ]}
  ],
  "preguntas": [{"id": "Q1", "pregunta": "...", "motivo": "..."}],
  "supuestos": ["..."]
}"""


def _bloque(titulo: str, hits: List[Hit], con_meta: bool = True) -> str:
    if not hits:
        return f"### {titulo}\n(sin resultados relevantes)\n"
    filas = []
    for h in hits:
        etiqueta = h.metadata.get("codigo") or h.id
        filas.append(f"- [{etiqueta}] (similitud {h.score:.2f}) {h.texto}" if con_meta else f"- {h.texto}")
    return f"### {titulo}\n" + "\n".join(filas) + "\n"


def construir_prompt(historia, reglas: List[Hit], escenarios: List[Hit], keywords: List[Hit],
                     glosario: List[Hit]) -> str:
    criterios = "\n".join(f"- [{c.id}] {c.texto}" for c in historia.criterios) or "(no se identificaron)"
    meta = " | ".join(x for x in (f"Proyecto: {historia.proyecto}" if historia.proyecto else "",
                                  f"Épica: {historia.epica}" if historia.epica else "",
                                  f"Puntos: {historia.puntos}" if historia.puntos else "") if x)
    return f"""## HISTORIA DE USUARIO ({historia.id}){(' — ' + meta) if meta else ''}
{historia.texto}

## CRITERIOS IDENTIFICADOS EN LA HU (citables como fuente)
{criterios}

## CONTEXTO RECUPERADO DE LA BASE DE DATOS VECTORIAL
{_bloque('Reglas de negocio relacionadas', reglas)}
{_bloque('Escenarios existentes similares (fw-yape-upi)', escenarios)}
{_bloque('CATÁLOGO DE KEYWORDS disponibles (reutilizar literalmente)', keywords, con_meta=False)}
{_bloque('Glosario', glosario, con_meta=False)}

## FORMATO DE SALIDA (JSON)
{ESQUEMA}
"""
