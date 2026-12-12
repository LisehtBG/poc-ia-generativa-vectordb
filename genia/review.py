"""Revisión humana del borrador (rol del Example Mapping) y retroalimentación de la BD vectorial.

Cada ejemplo recibe una decisión: aceptado | editado | rechazado. Solo lo aceptado/editado pasa a
validado.feature (que se copia a fw-yape-upi) y se re-indexa como 'escenario_validado', de modo que
las siguientes generaciones aprenden de lo que el equipo aprobó.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Dict, Optional

from .generator import Componente, escribir_trazabilidad
from .gherkin import a_feature, pasos_de
from .knowledge import Chunk

DECISIONES = {"a": "aceptado", "e": "editado", "r": "rechazado"}


def plantilla_decisiones(borrador: Dict) -> Dict:
    return {
        "revisores": ["QA", "PO", "DEV"],
        "decisiones": {e["id"]: {"decision": "aceptado", "comentario": "", "gherkin": None}
                       for r in borrador["reglas"] for e in r["ejemplos"]},
        "preguntas_respondidas": {q["id"]: "" for q in borrador.get("preguntas", [])},
        "reglas_nuevas_de_la_sesion": [],
    }


def revisar_interactivo(borrador: Dict) -> Dict:
    dec = plantilla_decisiones(borrador)
    for r in borrador["reglas"]:
        print(f"\n=== {r['id']}: {r['descripcion']}  (fuentes: {', '.join(r.get('fuentes', []))})")
        for e in r["ejemplos"]:
            print(f"\n  {e['id']} [{e.get('tipo')}] {e['titulo']}")
            for kw, p in pasos_de(e):
                print(f"     {kw} {p}")
            op = ""
            while op not in DECISIONES:
                op = input("  (a)ceptar / (e)ditar / (r)echazar: ").strip().lower()[:1]
            dec["decisiones"][e["id"]]["decision"] = DECISIONES[op]
            dec["decisiones"][e["id"]]["comentario"] = input("  comentario (opcional): ").strip()
    for q in borrador.get("preguntas", []):
        dec["preguntas_respondidas"][q["id"]] = input(f"\n{q['id']} {q['pregunta']}\n  respuesta: ").strip()
    return dec


def aplicar_revision(borrador: Dict, dec: Dict) -> Dict:
    for r in borrador["reglas"]:
        for e in r["ejemplos"]:
            d = dec["decisiones"].get(e["id"], {"decision": "rechazado"})
            if d.get("gherkin"):
                e["gherkin"] = d["gherkin"]
            e["revision"] = {"decision": d["decision"], "comentario": d.get("comentario", "")}
    for q in borrador.get("preguntas", []):
        q["respuesta"] = dec.get("preguntas_respondidas", {}).get(q["id"], "")
    borrador["estado"] = "validado"
    borrador.setdefault("metadatos", {})["validado_en"] = datetime.now().isoformat(timespec="seconds")
    borrador["metadatos"]["revisores"] = dec.get("revisores", [])
    return borrador


def metricas(borrador: Dict) -> Dict:
    ejemplos = [e for r in borrador["reglas"] for e in r["ejemplos"]]
    cuenta = {k: sum(1 for e in ejemplos if e.get("revision", {}).get("decision") == k)
              for k in ("aceptado", "editado", "rechazado")}
    total = len(ejemplos) or 1
    reglas_cubiertas = sum(1 for r in borrador["reglas"]
                           if any(e.get("revision", {}).get("decision") in ("aceptado", "editado")
                                  for e in r["ejemplos"]))
    kw = borrador.get("metadatos", {}).get("verificacion_keywords", {})
    return {
        "historia": borrador["historia"]["id"],
        "escenarios_generados": len(ejemplos),
        **{f"escenarios_{k}s": v for k, v in cuenta.items()},
        "pct_aceptacion_sin_cambios": round(100 * cuenta["aceptado"] / total, 1),
        "pct_aprovechamiento_ia": round(100 * (cuenta["aceptado"] + cuenta["editado"]) / total, 1),
        "reglas_propuestas": len(borrador["reglas"]),
        "reglas_con_escenario_validado": reglas_cubiertas,
        "pct_reutilizacion_keywords": kw.get("porcentaje_reutilizacion"),
        "keywords_nuevas_a_implementar": len(kw.get("keywords_nuevas", [])),
        "preguntas_generadas": len(borrador.get("preguntas", [])),
    }


def finalizar(carpeta: Path, decisiones: Optional[Path] = None, interactivo: bool = False,
              reindexar: bool = True) -> Dict:
    borrador = json.loads((carpeta / "borrador.json").read_text(encoding="utf-8"))
    if interactivo:
        dec = revisar_interactivo(borrador)
        (carpeta / "decisiones.json").write_text(json.dumps(dec, ensure_ascii=False, indent=2), encoding="utf-8")
    elif decisiones:
        dec = json.loads(Path(decisiones).read_text(encoding="utf-8"))
    else:
        ruta = carpeta / "decisiones.json"
        if not ruta.exists():
            ruta.write_text(json.dumps(plantilla_decisiones(borrador), ensure_ascii=False, indent=2),
                            encoding="utf-8")
            raise SystemExit(f"Se creó la plantilla {ruta}. Complétela en la sesión de Example Mapping y "
                             "vuelva a ejecutar 'review'.")
        dec = json.loads(ruta.read_text(encoding="utf-8"))

    val = aplicar_revision(borrador, dec)
    (carpeta / "validado.json").write_text(json.dumps(val, ensure_ascii=False, indent=2), encoding="utf-8")
    (carpeta / "validado.feature").write_text(a_feature(val, solo_aprobados=True), encoding="utf-8")
    escribir_trazabilidad(val, carpeta / "trazabilidad.csv")
    m = metricas(val)
    (carpeta / "metricas.json").write_text(json.dumps(m, ensure_ascii=False, indent=2), encoding="utf-8")

    if reindexar:
        comp = Componente()
        chunks = []
        for r in val["reglas"]:
            for e in r["ejemplos"]:
                if e["revision"]["decision"] in ("aceptado", "editado"):
                    pasos = "\n".join(f"{kw} {p}" for kw, p in pasos_de(e))
                    chunks.append(Chunk(
                        id=f"VAL-{val['historia']['id']}-{e['id']}",
                        texto=f"Característica: {val['historia'].get('titulo')}\nRegla: {r['descripcion']}\n"
                              f"Escenario: {e['titulo']}\n{pasos}",
                        metadata={"tipo": "escenario_validado", "historia": val["historia"]["id"],
                                  "regla": r["descripcion"], "escenario": e["titulo"]},
                    ))
        comp.indexar(chunks)
        m["reindexados_en_bd_vectorial"] = len(chunks)
    return m
