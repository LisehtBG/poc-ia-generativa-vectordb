"""Carga y fragmentación (chunking) de la base de conocimiento que se indexa en la BD vectorial.

Tipos de fragmento (metadato "tipo"):
- regla            -> reglas de negocio documentadas (una sección "## RN-..." por fragmento)
- escenario        -> escenarios Gherkin existentes en fw-yape-upi (uno por "Escenario:")
- keyword          -> pasos/palabras clave ya implementados en fw-yape-upi (ISO/IEC/IEEE 29119-5)
- glosario         -> términos del dominio
- escenario_validado -> escenarios aprobados en sesiones previas de Example Mapping (retroalimentación)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List


@dataclass
class Chunk:
    id: str
    texto: str
    metadata: Dict[str, str] = field(default_factory=dict)


def _slug(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9]+", "-", s).strip("-").lower()[:60]


def cargar_reglas(path: Path) -> List[Chunk]:
    chunks: List[Chunk] = []
    for f in sorted(path.glob("*.md")):
        texto = f.read_text(encoding="utf-8")
        m = re.search(r"^#\s+(.+)$", texto, re.M)
        funcionalidad = m.group(1).strip() if m else f.stem
        mp = re.search(r"^>?\s*Proyecto:\s*([\w-]+)", texto, re.M | re.I)
        proyecto = mp.group(1).upper() if mp else "GENERAL"
        for sec in re.split(r"^##\s+", texto, flags=re.M)[1:]:
            titulo, _, cuerpo = sec.partition("\n")
            cod = re.match(r"(RN-[A-Z0-9-]+)", titulo.strip())
            _id = cod.group(1) if cod else f"{f.stem}-{_slug(titulo)}"
            chunks.append(Chunk(
                id=_id,
                texto=f"[{funcionalidad}] {titulo.strip()}\n{cuerpo.strip()}",
                metadata={"tipo": "regla", "funcionalidad": funcionalidad, "fuente": f.name, "codigo": _id,
                          "proyecto": proyecto},
            ))
    return chunks


def cargar_features(path: Path, tipo: str = "escenario") -> List[Chunk]:
    chunks: List[Chunk] = []
    for f in sorted(path.glob("*.feature")):
        lineas = f.read_text(encoding="utf-8").splitlines()
        caracteristica, regla, actual, n = "", "", [], 0

        def cerrar():
            nonlocal actual, n
            if actual:
                n += 1
                titulo = actual[0].split(":", 1)[1].strip()
                chunks.append(Chunk(
                    id=f"{f.stem}#{n}",
                    texto=f"Característica: {caracteristica}\n" + (f"Regla: {regla}\n" if regla else "")
                    + "\n".join(actual),
                    metadata={"tipo": tipo, "fuente": f.name, "caracteristica": caracteristica,
                              "regla": regla, "escenario": titulo},
                ))
            actual = []

        for ln in lineas:
            s = ln.strip()
            if s.startswith("Característica:"):
                caracteristica = s.split(":", 1)[1].strip()
            elif s.startswith("Regla:"):
                cerrar()
                regla = s.split(":", 1)[1].strip()
            elif re.match(r"^(Escenario|Esquema del escenario):", s):
                cerrar()
                actual = [s]
            elif actual and s and not s.startswith("#") and not s.startswith("@"):
                actual.append(s)
        cerrar()
    return chunks


def cargar_keywords(path: Path) -> List[Chunk]:
    """Catálogo de pasos implementados. Formato por línea: - `Paso` | módulo | step definition"""
    chunks: List[Chunk] = []
    for f in sorted(path.glob("*.md")):
        for ln in f.read_text(encoding="utf-8").splitlines():
            m = re.match(r"^\s*-\s*`([^`]+)`\s*\|\s*([^|]+)\|\s*(.+)$", ln)
            if m:
                paso, modulo, stepdef = (x.strip() for x in m.groups())
                chunks.append(Chunk(
                    id=f"KW-{len(chunks) + 1:03d}",
                    texto=paso,
                    metadata={"tipo": "keyword", "modulo": modulo, "step_definition": stepdef, "fuente": f.name},
                ))
    return chunks


def cargar_glosario(path: Path) -> List[Chunk]:
    chunks: List[Chunk] = []
    if not path.exists():
        return chunks
    for ln in path.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\s*-\s*\*\*(.+?)\*\*\s*:\s*(.+)$", ln)
        if m:
            chunks.append(Chunk(id=f"GL-{_slug(m.group(1))}", texto=f"{m.group(1)}: {m.group(2)}",
                                metadata={"tipo": "glosario", "fuente": path.name}))
    return chunks


def cargar_base_conocimiento(kb_dir: Path) -> List[Chunk]:
    chunks: List[Chunk] = []
    chunks += cargar_reglas(kb_dir / "reglas_negocio")
    chunks += cargar_features(kb_dir / "features")
    chunks += cargar_keywords(kb_dir / "keywords")
    chunks += cargar_glosario(kb_dir / "glosario.md")
    return chunks


def lotes(it: List[Chunk], n: int = 64) -> Iterable[List[Chunk]]:
    for i in range(0, len(it), n):
        yield it[i:i + n]
