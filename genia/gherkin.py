"""Utilidades Gherkin: renderizado del borrador a .feature (español) y verificación de reutilización
de palabras clave del catálogo de fw-yape-upi (ISO/IEC/IEEE 29119-5, keyword-driven testing)."""
from __future__ import annotations

import re
from typing import Dict, List, Tuple

from .embeddings import normalizar

_PARAM = re.compile(r'"[^"]*"|<[^>]+>|\{[^}]+\}|\b\d+(?:[.,]\d+)?\b')
_PREFIJO = re.compile(r"^(dado|dada|dados|dadas|cuando|entonces|y|pero|given|when|then|and|but)\s+", re.I)


def patron(paso: str) -> str:
    """Normaliza un paso: sin palabra Gherkin inicial, parámetros reemplazados por {}."""
    s = _PREFIJO.sub("", paso.strip())
    s = _PARAM.sub(" {} ", s)
    return re.sub(r"\s+", " ", normalizar(s).replace("<", " ").replace(">", " ")).strip()


def pasos_de(ejemplo: Dict) -> List[Tuple[str, str]]:
    g = ejemplo.get("gherkin", {})
    out = []
    for clave, kw in (("dado", "Dado"), ("cuando", "Cuando"), ("entonces", "Entonces")):
        for i, paso in enumerate(g.get(clave, []) or []):
            out.append((kw if i == 0 else "Y", paso))
    return out


def verificar_keywords(borrador: Dict, catalogo: List[str]) -> Dict:
    """Marca cada paso como 'reutiliza' (existe en el catálogo) o 'nuevo' (keyword a implementar)."""
    patrones = {patron(k): k for k in catalogo}
    total = reutilizados = 0
    nuevos: Dict[str, str] = {}
    for regla in borrador.get("reglas", []):
        for ej in regla.get("ejemplos", []):
            detalle = []
            for kw, paso in pasos_de(ej):
                total += 1
                p = patron(paso)
                if p in patrones:
                    reutilizados += 1
                    detalle.append({"paso": paso, "estado": "reutiliza", "keyword": patrones[p]})
                else:
                    nuevos.setdefault(p, paso)  # una keyword nueva por patrón, aunque cambien los valores
                    detalle.append({"paso": paso, "estado": "nuevo"})
            ej["verificacion_keywords"] = detalle
    return {
        "pasos_totales": total,
        "pasos_reutilizados": reutilizados,
        "porcentaje_reutilizacion": round(100 * reutilizados / total, 1) if total else 0.0,
        "keywords_nuevas": sorted(nuevos.values()),
    }


def a_feature(borrador: Dict, solo_aprobados: bool = False) -> str:
    h = borrador["historia"]
    tags = f"@{h['id']} @generado-ia" + ("" if solo_aprobados else " @borrador")
    lineas = ["# language: es", tags, f"Característica: {h.get('titulo', h['id'])}"]
    if h.get("narrativa"):
        lineas += ["  " + ln for ln in h["narrativa"].strip().splitlines()]
    lineas.append("")
    for regla in borrador.get("reglas", []):
        ejemplos = [e for e in regla.get("ejemplos", [])
                    if not solo_aprobados or e.get("revision", {}).get("decision") in ("aceptado", "editado")]
        if not ejemplos:
            continue
        lineas.append(f"  Regla: {regla['id']} - {regla['descripcion']}")
        for ej in ejemplos:
            extra = [f"@{ej['id']}", f"@{ej.get('tipo', 'positivo')}"]
            if ej.get("tecnica"):
                extra.append("@" + re.sub(r"\s+", "-", ej["tecnica"].lower()))
            # etiquetas adicionales (p. ej. @api, @no-automatizable-api) para filtrar la ejecución
            extra += ["@" + re.sub(r"\s+", "-", t.lstrip("@")) for t in ej.get("etiquetas", []) or []]
            lineas.append("")
            lineas.append("    " + " ".join(extra))
            lineas.append(f"    Escenario: {ej['titulo']}")
            for kw, paso in pasos_de(ej):
                lineas.append(f"      {kw} {paso}")
        lineas.append("")
    return "\n".join(lineas).rstrip() + "\n"


def a_example_map_md(borrador: Dict) -> str:
    """Vista del borrador con la estructura del Example Mapping (historia, reglas, ejemplos, preguntas)."""
    h = borrador["historia"]
    out = [f"# Borrador de Example Mapping (generado por IA) - {h['id']}", "",
           "> Estado: **BORRADOR — pendiente de validación en la sesión de Example Mapping**", "",
           f"## 🟨 Historia\n{h.get('narrativa', h.get('titulo', ''))}", ""]
    if borrador.get("flujo"):
        out += ["## Flujo propuesto (derivado de la HU)"] + [f"- {p}" for p in borrador["flujo"]] + [""]
    out.append("## 🟦 Reglas y 🟩 ejemplos")
    for r in borrador.get("reglas", []):
        fuentes = ", ".join(r.get("fuentes", [])) or "sin fuente (validar)"
        out.append(f"\n### {r['id']}. {r['descripcion']}\n*Fuentes:* {fuentes}")
        for e in r.get("ejemplos", []):
            out.append(f"- **{e['id']}** ({e.get('tipo', '')}, {e.get('tecnica', '')}): {e['titulo']}")
    out.append("\n## 🟥 Preguntas para la sesión")
    for q in borrador.get("preguntas", []):
        out.append(f"- **{q['id']}**: {q['pregunta']}" + (f" — _{q['motivo']}_" if q.get("motivo") else ""))
    criterios = borrador.get("metadatos", {}).get("criterios_hu", {})
    if criterios:
        out.append("\n## Criterios de la HU (fuentes citables)")
        out += [f"- **{k}**: {v}" for k, v in criterios.items()]
    if borrador.get("supuestos"):
        out.append("\n## Supuestos del modelo (confirmar)")
        out += [f"- {s}" for s in borrador["supuestos"]]
    return "\n".join(out) + "\n"
