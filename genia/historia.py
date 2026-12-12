"""Interpretación de la historia de usuario: único insumo del framework.

A partir del texto de la HU (copiado de Jira, en .md o .txt) se obtienen:
- metadatos: id, proyecto, épica, puntos y título;
- narrativa (Como / quiero / para);
- criterios de aceptación (CA-n), consideraciones técnicas (CT-n) y de QA (QA-n), cada uno con un
  identificador citable (p. ej. HU-130/CA-3) que el borrador usa como fuente (trazabilidad, 29119-3).

El parser es tolerante: acepta viñetas (-, *, •, 1.) o líneas sin viñeta, títulos con o sin ":" y bloques
JSON/GraphQL dentro de un criterio (se adjuntan al criterio anterior).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(c for c in s if not unicodedata.combining(c))


SECCIONES = [  # (prefijo del id, patrones del título de la sección)
    ("CA", ("criterios de aceptacion", "criterio de aceptacion", "acceptance criteria")),
    ("CT", ("consideraciones tecnicas", "consideracion tecnica", "notas tecnicas")),
    ("QA", ("consideraciones de qa", "consideraciones qa", "notas de qa")),
]
OTRAS = ("descripcion", "request", "response", "contrato")
_VINETA = re.compile(r"^\s*(?:[-*•▪◦]|\d+[.)])\s+")


@dataclass
class Criterio:
    id: str
    texto: str


@dataclass
class Historia:
    id: str
    titulo: str = ""
    proyecto: Optional[str] = None
    epica: str = ""
    puntos: str = ""
    narrativa: str = ""
    texto: str = ""
    criterios: List[Criterio] = field(default_factory=list)

    def fuentes(self) -> Dict[str, str]:
        return {c.id: c.texto for c in self.criterios}


def _seccion(linea: str) -> Optional[str]:
    """Devuelve el prefijo (CA/CT/QA), 'OTRA' si es otro título conocido o None si no es un título."""
    t = _norm(linea).strip(" #*:-\t")
    if len(t) > 45:
        return None
    for pref, pats in SECCIONES:
        if any(t.startswith(p) for p in pats):
            return pref
    if any(t.startswith(p) for p in OTRAS):
        return "OTRA"
    return None


def _meta(texto: str, clave: str) -> str:
    m = re.search(rf"(?im)(?:^|\|)[\s*•-]*{clave}\s*:?\s*([^|\n]+)", texto)
    return m.group(1).strip() if m else ""


def leer_historia(texto: str, nombre_archivo: str = "") -> Historia:
    norm = _norm(texto)
    m = re.search(r"\bHU[- _]?(\d+)", texto, re.I) or re.search(r"HU[- _]?(\d+)", nombre_archivo, re.I)
    hu_id = f"HU-{m.group(1)}" if m else (Path(nombre_archivo).stem or "HU-SIN-ID")

    proyecto = _meta(texto, "proyecto")
    proyecto = re.split(r"[\s|,]", proyecto)[0].upper() if proyecto else None
    titulo = _meta(texto, "t[ií]tulo")
    if not titulo:
        mt = re.search(r"\bHU[- _]?\d+\s*[-:–]\s*(.+)", texto, re.I)
        titulo = mt.group(1).strip() if mt else hu_id

    # narrativa: "Como ... quiero ... para ..." (con o sin saltos de línea)
    mn = re.search(r"(?is)\bcomo\b\s*,?\s*(.+?)\bquiero\b\s*,?\s*(.+?)\bpara\b\s*,?\s*(.+?)(?:\n\s*\n|$)", texto)
    narrativa = ""
    if mn:
        partes = [re.sub(r"\s+", " ", p).strip(" ,.") for p in mn.groups()]
        narrativa = f"Como {partes[0]}\nquiero {partes[1]}\npara {partes[2]}"

    # criterios por sección
    criterios: List[Criterio] = []
    actual: Optional[str] = None
    contador: Dict[str, int] = {}
    profundidad = 0  # llaves abiertas de un bloque JSON/GraphQL
    vinetas_en_seccion = False
    for linea in texto.splitlines():
        s = linea.strip()
        if profundidad > 0 or (s.startswith(("{", "}", '"', "[", "]")) and criterios and actual):
            if actual and criterios and criterios[-1].id.split("/")[-1].startswith(actual):
                criterios[-1].texto += " " + s
            profundidad += s.count("{") + s.count("[") - s.count("}") - s.count("]")
            profundidad = max(profundidad, 0)
            continue
        sec = _seccion(s)
        if sec:
            actual = None if sec == "OTRA" else sec
            vinetas_en_seccion = False
            continue
        if not actual or not s:
            continue
        cuerpo = _VINETA.sub("", s)
        con_vineta = bool(_VINETA.match(linea))
        indentada = linea[:1] in (" ", "\t")
        previo = criterios[-1] if criterios and criterios[-1].id.split("/")[-1].startswith(actual) else None
        # sub-viñeta indentada, o línea sin viñeta que continúa un criterio con viñeta (texto partido)
        if previo and ((con_vineta and indentada) or (not con_vineta and vinetas_en_seccion)):
            previo.texto += " " + cuerpo
        else:
            contador[actual] = contador.get(actual, 0) + 1
            criterios.append(Criterio(f"{hu_id}/{actual}-{contador[actual]}", cuerpo))
            vinetas_en_seccion = con_vineta
        profundidad = cuerpo.count("{") + cuerpo.count("[") - cuerpo.count("}") - cuerpo.count("]")
        profundidad = max(profundidad, 0)

    return Historia(id=hu_id, titulo=titulo, proyecto=proyecto or None, epica=_meta(texto, "[ée]pica"),
                    puntos=_meta(texto, "puntos"), narrativa=narrativa, texto=texto.strip(),
                    criterios=criterios)
