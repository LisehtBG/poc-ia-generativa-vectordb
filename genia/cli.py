"""Interfaz de línea de comandos.

    python -m genia.cli ingest [--reset]          (opcional: 'generate' indexa automáticamente)
    python -m genia.cli search "texto" [--tipo regla|escenario|keyword|glosario] [-k 5]
    python -m genia.cli generate data/historias/HU-130.md          (único insumo: la historia de usuario)
    python -m genia.cli review --dir salidas/HU-1922 [--decisiones archivo.json | --interactivo]
    python -m genia.cli export --dir salidas/HU-1922 --destino ../fw-yape-upi/features/generados
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path

from .config import settings


def _hu_id(ruta: Path, texto: str) -> str:
    m = re.search(r"HU[- ]?(\d+)", texto) or re.search(r"HU[- ]?(\d+)", ruta.stem)
    return f"HU-{m.group(1)}" if m else ruta.stem


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="genia", description="Generación asistida por IA con BD vectorial (RAG)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("ingest", help="Indexa la base de conocimiento en la BD vectorial")
    p.add_argument("--kb", type=Path, default=None)
    p.add_argument("--reset", action="store_true")

    p = sub.add_parser("search", help="Búsqueda semántica en la BD vectorial")
    p.add_argument("texto")
    p.add_argument("--tipo", default=None, help="regla | keyword | escenario | glosario")
    p.add_argument("--proyecto", default=None, help="Con --tipo regla: UPI, YAPE... (incluye GENERAL)")
    p.add_argument("--where", default=None, help='Filtro Chroma en JSON, p. ej. \'{"fuente": "alertas_ui.md"}\'')
    p.add_argument("-k", type=int, default=5)

    p = sub.add_parser("embed", help="Imprime el embedding de un texto en JSON (para pegarlo en una UI de Chroma)")
    p.add_argument("texto")
    p.add_argument("--salida", type=Path, default=None, help="Guarda el JSON en un archivo en vez de imprimirlo")

    p = sub.add_parser("generate", help="Genera el borrador de reglas/escenarios para una HU")
    p.add_argument("hu", type=Path, nargs="?", help="Archivo .md/.txt con la historia de usuario (copiada de Jira)")
    p.add_argument("--hu", dest="hu_opt", type=Path, default=None, help=argparse.SUPPRESS)
    p.add_argument("--out", type=Path, default=None)

    p = sub.add_parser("review", help="Aplica la validación del Example Mapping y re-indexa lo aprobado")
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--decisiones", type=Path, default=None)
    p.add_argument("--interactivo", action="store_true")
    p.add_argument("--no-reindexar", action="store_true")

    p = sub.add_parser("export", help="Copia validado.feature al proyecto fw-yape-upi")
    p.add_argument("--dir", type=Path, required=True)
    p.add_argument("--destino", type=Path, required=True)

    a = ap.parse_args(argv)

    if a.cmd == "ingest":
        from .generator import Componente
        comp = Componente()
        if comp.store.backend == "chroma":
            destino = (f"servidor {settings.chroma_host}:{settings.chroma_port}" if settings.chroma_host
                       else f"embebido en {settings.vector_path}")
        else:
            destino = str(settings.vector_path)
        print(f"Backend vectorial: {comp.store.backend} ({destino}) | colección: {settings.collection} | "
              f"embeddings: {comp.embedder.name}")
        print(json.dumps(comp.ingest(a.kb, reset=a.reset), ensure_ascii=False, indent=2))

    elif a.cmd == "search":
        from .generator import Componente
        where = json.loads(a.where) if a.where else None
        for h in Componente().buscar(a.texto, a.tipo, a.k, proyecto=a.proyecto, where=where):
            print(f"{h.score:.3f}  [{h.metadata.get('tipo')}] {h.metadata.get('codigo') or h.id}: "
                  f"{h.texto.splitlines()[0][:110]}")

    elif a.cmd == "embed":
        from .embeddings import get_embedder
        emb = get_embedder()
        vec = [round(float(x), 6) for x in emb.embed_one(a.texto)]
        texto = json.dumps(vec)
        if a.salida:
            a.salida.write_text(texto, encoding="utf-8")
            print(f"Embedding ({emb.name}, {len(vec)} dimensiones) guardado en {a.salida}")
        else:
            print(texto)

    elif a.cmd == "generate":
        from .generator import Componente
        ruta = a.hu or a.hu_opt
        if ruta is None:
            ap.error("indique el archivo de la historia de usuario, p. ej.: generate data/historias/HU-130.md")
        historia = ruta.read_text(encoding="utf-8")
        hu = _hu_id(ruta, historia)
        out = a.out or settings.output_dir / hu
        b = Componente().generar(historia, salida=out, nombre_archivo=ruta.name)
        md = b["metadatos"]
        n = sum(len(r["ejemplos"]) for r in b["reglas"])
        if md.get("bd_vectorial_reindexada"):
            print("Base de conocimiento indexada en la BD vectorial (había cambios o estaba vacía).")
        print(f"Borrador generado para {hu} con {md['modelo']} (proyecto: {md['proyecto']}) -> {out}")
        print(f"  criterios leídos de la HU: {len(md['criterios_hu'])} | reglas: {len(b['reglas'])} | "
              f"escenarios: {n} | preguntas: {len(b.get('preguntas', []))}")
        print(f"  reutilización de keywords: {md['verificacion_keywords']['porcentaje_reutilizacion']} %")
        for adv in md["advertencias"]:
            print(f"  ⚠ {adv}")
        print("Siguiente paso: validar el borrador en la sesión de Example Mapping y ejecutar 'review'.")

    elif a.cmd == "review":
        from .review import finalizar
        m = finalizar(a.dir, a.decisiones, a.interactivo, reindexar=not a.no_reindexar)
        print(json.dumps(m, ensure_ascii=False, indent=2))

    elif a.cmd == "export":
        src = a.dir / "validado.feature"
        if not src.exists():
            print("Primero ejecute 'review'.", file=sys.stderr)
            return 1
        a.destino.mkdir(parents=True, exist_ok=True)
        b = json.loads((a.dir / "validado.json").read_text(encoding="utf-8"))
        dst = a.destino / f"{b['historia']['id'].lower().replace('-', '_')}.feature"
        shutil.copy(src, dst)
        print(f"Exportado a {dst}")
    return 0


def _run() -> int:
    from .llm import LLMError
    try:
        return main()
    except (LLMError, RuntimeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(_run())
