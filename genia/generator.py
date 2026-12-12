"""Orquestación del componente: indexación (ingest), recuperación (RAG) y generación del borrador."""
from __future__ import annotations

import csv
import hashlib
import json
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

from .config import settings
from .embeddings import get_embedder
from .gherkin import a_example_map_md, a_feature, verificar_keywords
from .historia import Historia, leer_historia
from .knowledge import Chunk, cargar_base_conocimiento, lotes
from .llm import LLMError, extraer_json, get_llm
from .prompts import PROMPT_VERSION, SYSTEM, construir_prompt
from .vectorstore import Hit, get_store

TIPOS_VALIDOS = {"positivo", "negativo", "limite"}


class Componente:
    def __init__(self):
        self.embedder = get_embedder()
        self.store = get_store(self.embedder.name)

    # ------------------------------------------------------------------ indexación
    def indexar(self, chunks: List[Chunk]) -> int:
        n = 0
        for lote in lotes(chunks):
            vecs = self.embedder.embed([c.texto for c in lote])
            self.store.upsert([c.id for c in lote], [c.texto for c in lote], vecs, [c.metadata for c in lote])
            n += len(lote)
        return n

    def ingest(self, kb_dir: Optional[Path] = None, reset: bool = False) -> Dict[str, int]:
        if reset:
            self.store.reset()
        chunks = cargar_base_conocimiento(kb_dir or settings.kb_dir)
        self.indexar(chunks)
        resumen: Dict[str, int] = {}
        for c in chunks:
            resumen[c.metadata["tipo"]] = resumen.get(c.metadata["tipo"], 0) + 1
        resumen["total_en_coleccion"] = self.store.count()
        marca = Path(settings.vector_path) / f"{settings.collection}.kb_sha256"
        marca.parent.mkdir(parents=True, exist_ok=True)
        marca.write_text(self._huella_kb(kb_dir or settings.kb_dir))
        return resumen

    def _huella_kb(self, kb_dir: Path) -> str:
        h = hashlib.sha256()
        for f in sorted(kb_dir.rglob("*")):
            if f.is_file():
                h.update(str(f.relative_to(kb_dir)).encode())
                h.update(f.read_bytes())
        return h.hexdigest()

    def asegurar_indice(self, kb_dir: Optional[Path] = None) -> bool:
        """Indexa la base de conocimiento si la BD vectorial está vacía o si los archivos cambiaron.
        No borra la colección: conserva los escenarios validados (retroalimentación)."""
        kb_dir = kb_dir or settings.kb_dir
        marca = Path(settings.vector_path) / f"{settings.collection}.kb_sha256"
        huella = self._huella_kb(kb_dir)
        if self.store.count() > 0 and marca.exists() and marca.read_text() == huella:
            return False
        self.ingest(kb_dir)
        marca.parent.mkdir(parents=True, exist_ok=True)
        marca.write_text(huella)
        return True

    # ------------------------------------------------------------------ recuperación
    def buscar(self, texto: str, tipo: Optional[str] = None, k: int = 5,
               proyecto: Optional[str] = None, where: Optional[Dict] = None) -> List[Hit]:
        if where is None and tipo:
            where = self._where(tipo, proyecto)
        hits = self.store.query(self.embedder.embed_one(texto), k=k, where=where)
        return [h for h in hits if h.score >= settings.min_score]

    @staticmethod
    def _where(tipo: str, proyecto: Optional[str]) -> Dict:
        if tipo == "regla" and proyecto:
            return {"$and": [{"tipo": tipo}, {"proyecto": {"$in": [proyecto, "GENERAL"]}}]}
        return {"tipo": tipo}

    def buscar_multi(self, consultas: List[str], tipos: List[str], k: int,
                     proyecto: Optional[str] = None) -> List[Hit]:
        """Recuperación multi-consulta: cada fragmento de la HU/flujo se consulta por separado y se
        conserva la mejor similitud de cada documento (mejora el recall frente a una sola consulta)."""
        mejores: Dict[str, Hit] = {}
        for q in consultas:
            vec = self.embedder.embed_one(q)
            for tipo in tipos:
                for h in self.store.query(vec, k=k, where=self._where(tipo, proyecto)):
                    if h.score >= settings.min_score and (h.id not in mejores or h.score > mejores[h.id].score):
                        mejores[h.id] = h
        return sorted(mejores.values(), key=lambda h: -h.score)[:k]

    @staticmethod
    def _consultas(texto: str) -> List[str]:
        frag = [ln.strip(" -\t") for ln in texto.splitlines() if len(ln.strip()) >= 25]
        return [texto] + frag

    def recuperar_contexto(self, consulta: str, proyecto: Optional[str] = None) -> Dict[str, List[Hit]]:
        qs = self._consultas(consulta)
        return {
            "reglas": self.buscar_multi(qs, ["regla"], settings.top_k_reglas, proyecto),
            "escenarios": self.buscar_multi(qs, ["escenario", "escenario_validado"], settings.top_k_features),
            "keywords": self.buscar_multi(qs, ["keyword"], settings.top_k_keywords),
            "glosario": self.buscar_multi(qs, ["glosario"], 4),
        }

    # ------------------------------------------------------------------ generación
    def generar(self, historia_texto: str, salida: Optional[Path] = None, nombre_archivo: str = "") -> Dict:
        """Genera el borrador a partir de la historia de usuario (único insumo)."""
        t0 = time.perf_counter()
        historia: Historia = leer_historia(historia_texto, nombre_archivo)
        reindexado = self.asegurar_indice()
        consulta = "\n".join([historia.titulo, historia.narrativa] + [c.texto for c in historia.criterios]) \
            if historia.criterios else historia.texto
        ctx = self.recuperar_contexto(consulta, historia.proyecto)
        prompt = construir_prompt(historia, ctx["reglas"], ctx["escenarios"], ctx["keywords"], ctx["glosario"])
        hu_id = historia.id
        llm = get_llm()
        t1 = time.perf_counter()
        crudo = llm.generar(SYSTEM, prompt, hu_id=hu_id)
        t2 = time.perf_counter()
        try:
            borrador = extraer_json(crudo)
        except (LLMError, json.JSONDecodeError) as e:
            raise LLMError(f"No se pudo interpretar la respuesta del modelo: {e}\n---\n{crudo[:800]}") from e

        h = borrador.setdefault("historia", {})
        h["id"] = historia.id
        if not h.get("titulo") or h.get("titulo") == historia.id:
            h["titulo"] = historia.titulo
        if not h.get("narrativa"):
            h["narrativa"] = historia.narrativa
        kb = cargar_base_conocimiento(settings.kb_dir)
        fuentes_hu = set(historia.fuentes())
        advertencias = validar_borrador(borrador, {h.metadata.get("codigo") or h.id for h in ctx["reglas"]} | fuentes_hu,
                                        {c.id for c in kb if c.metadata["tipo"] == "regla"} | fuentes_hu)
        citadas = {f for r in borrador.get("reglas", []) for f in r.get("fuentes", [])}
        for c in historia.criterios:
            if c.id.split("/")[-1].startswith("CA") and c.id not in citadas:
                advertencias.append(f"{c.id}: criterio de aceptación sin regla que lo cubra ({c.texto[:70]}).")
        catalogo = [c.texto for c in kb if c.metadata["tipo"] == "keyword"]
        kw = verificar_keywords(borrador, catalogo)

        borrador["estado"] = "borrador"
        borrador["metadatos"] = {
            "generado_en": datetime.now().isoformat(timespec="seconds"),
            "modelo": llm.nombre,
            "prompt_version": PROMPT_VERSION,
            "proyecto": historia.proyecto or "(sin filtro)",
            "epica": historia.epica,
            "puntos": historia.puntos,
            "criterios_hu": historia.fuentes(),
            "bd_vectorial_reindexada": reindexado,
            "embeddings": self.embedder.name,
            "vector_backend": self.store.backend,
            "tiempo_recuperacion_s": round(t1 - t0, 3),
            "tiempo_llm_s": round(t2 - t1, 3),
            "contexto_recuperado": {k: [{"id": h.metadata.get("codigo") or h.id, "score": round(h.score, 3)}
                                        for h in v] for k, v in ctx.items()},
            "verificacion_keywords": kw,
            "advertencias": advertencias,
        }
        if salida:
            escribir_salidas(borrador, prompt, Path(salida))
        return borrador


def validar_borrador(b: Dict, fuentes_contexto: set, fuentes_kb: Optional[set] = None) -> List[str]:
    """Controles de calidad automáticos previos a la revisión humana (mitigan alucinaciones)."""
    adv: List[str] = []
    fuentes_kb = fuentes_kb if fuentes_kb is not None else fuentes_contexto
    if not b.get("reglas"):
        adv.append("El borrador no contiene reglas.")
    for r in b.get("reglas", []):
        fuentes = r.get("fuentes") or []
        if not fuentes:
            adv.append(f"{r.get('id')}: regla sin fuente; confirmar en la sesión.")
        for f in fuentes:
            if f not in fuentes_kb:
                adv.append(f"{r.get('id')}: la fuente '{f}' no existe en la base de conocimiento (posible alucinación).")
            elif f not in fuentes_contexto:
                adv.append(f"{r.get('id')}: la fuente '{f}' existe pero no fue parte del contexto enviado; verificar.")
        tipos = {e.get("tipo") for e in r.get("ejemplos", [])}
        if not r.get("ejemplos"):
            adv.append(f"{r.get('id')}: regla sin ejemplos.")
        elif tipos <= {"positivo"}:
            adv.append(f"{r.get('id')}: solo tiene ejemplos positivos; falta un caso negativo o de límite.")
        for e in r.get("ejemplos", []):
            if e.get("tipo") not in TIPOS_VALIDOS:
                adv.append(f"{e.get('id')}: tipo de ejemplo no válido '{e.get('tipo')}'.")
            g = e.get("gherkin", {})
            if not (g.get("dado") and g.get("cuando") and g.get("entonces")):
                adv.append(f"{e.get('id')}: escenario incompleto (requiere Dado/Cuando/Entonces).")
    return adv


def escribir_salidas(b: Dict, prompt: str, carpeta: Path) -> None:
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "borrador.json").write_text(json.dumps(b, ensure_ascii=False, indent=2), encoding="utf-8")
    (carpeta / "borrador.feature").write_text(a_feature(b), encoding="utf-8")
    (carpeta / "example_map_borrador.md").write_text(a_example_map_md(b), encoding="utf-8")
    (carpeta / "prompt_enviado.md").write_text(f"# SYSTEM\n{SYSTEM}\n\n# USER\n{prompt}", encoding="utf-8")
    escribir_trazabilidad(b, carpeta / "trazabilidad.csv")


def escribir_trazabilidad(b: Dict, ruta: Path) -> None:
    """Matriz HU -> regla -> fuente -> escenario (evidencia de trazabilidad, ISO/IEC/IEEE 29119-3)."""
    with ruta.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["historia", "regla", "descripcion_regla", "fuentes", "escenario", "titulo", "tipo",
                    "tecnica_29119_4", "pasos_nuevos", "estado", "decision_revision"])
        for r in b.get("reglas", []):
            for e in r.get("ejemplos", []):
                nuevos = sum(1 for p in e.get("verificacion_keywords", []) if p["estado"] == "nuevo")
                w.writerow([b["historia"]["id"], r["id"], r["descripcion"], ";".join(r.get("fuentes", [])),
                            e["id"], e["titulo"], e.get("tipo", ""), e.get("tecnica", ""), nuevos,
                            b.get("estado", ""), e.get("revision", {}).get("decision", "")])
