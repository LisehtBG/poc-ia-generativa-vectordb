"""Base de datos vectorial.

Dos implementaciones con la misma interfaz:
- ChromaStore: ChromaDB (embebido con PersistentClient, o servidor con HttpClient).
- LocalStore: almacén vectorial local en numpy + JSON (similitud coseno exacta), útil cuando
  no se puede instalar ChromaDB o para pruebas unitarias.

Los embeddings se calculan fuera del almacén (genia.embeddings) y se pasan explícitamente,
así el comportamiento es idéntico en ambos backends y no depende de descargas de modelos.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

import numpy as np

from .config import settings


@dataclass
class Hit:
    id: str
    texto: str
    metadata: Dict[str, Any]
    score: float  # similitud coseno (1 = idéntico)


def _match(meta: Dict[str, Any], where: Optional[Dict[str, Any]]) -> bool:
    if not where:
        return True
    if "$and" in where:
        return all(_match(meta, w) for w in where["$and"])
    for k, cond in where.items():
        v = meta.get(k)
        if isinstance(cond, dict):
            if "$in" in cond and v not in cond["$in"]:
                return False
            if "$eq" in cond and v != cond["$eq"]:
                return False
            if "$ne" in cond and v == cond["$ne"]:
                return False
        elif v != cond:
            return False
    return True


class VectorStore:
    backend = "base"

    def upsert(self, ids: Sequence[str], textos: Sequence[str], embeddings: np.ndarray,
               metadatas: Sequence[Dict[str, Any]]) -> None:  # pragma: no cover
        raise NotImplementedError

    def query(self, embedding: np.ndarray, k: int = 5, where: Optional[Dict[str, Any]] = None) -> List[Hit]:
        raise NotImplementedError  # pragma: no cover

    def count(self) -> int:  # pragma: no cover
        raise NotImplementedError

    def reset(self) -> None:  # pragma: no cover
        raise NotImplementedError


class LocalStore(VectorStore):
    backend = "local"

    def __init__(self, path: Path, collection: str, embedder_name: str):
        self.dir = Path(path) / collection
        self.dir.mkdir(parents=True, exist_ok=True)
        self.meta_file = self.dir / "items.json"
        self.vec_file = self.dir / "vectors.npy"
        self.embedder_name = embedder_name
        self._load()

    def _load(self) -> None:
        if self.meta_file.exists():
            data = json.loads(self.meta_file.read_text(encoding="utf-8"))
            if data.get("embedder") != self.embedder_name:
                raise RuntimeError(
                    f"La colección fue indexada con '{data.get('embedder')}' y ahora se usa "
                    f"'{self.embedder_name}'. Ejecute 'ingest --reset'."
                )
            self.items = data["items"]
            self.vectors = np.load(self.vec_file) if self.vec_file.exists() else np.zeros((0, 0), np.float32)
        else:
            self.items, self.vectors = [], np.zeros((0, 0), np.float32)

    def _save(self) -> None:
        self.meta_file.write_text(
            json.dumps({"embedder": self.embedder_name, "items": self.items}, ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        np.save(self.vec_file, self.vectors)

    def upsert(self, ids, textos, embeddings, metadatas) -> None:
        index = {it["id"]: i for i, it in enumerate(self.items)}
        emb = np.asarray(embeddings, dtype=np.float32)
        if self.vectors.size == 0:
            self.vectors = np.zeros((0, emb.shape[1]), np.float32)
        for _id, txt, vec, meta in zip(ids, textos, emb, metadatas):
            if _id in index:
                i = index[_id]
                self.items[i] = {"id": _id, "texto": txt, "metadata": meta}
                self.vectors[i] = vec
            else:
                index[_id] = len(self.items)
                self.items.append({"id": _id, "texto": txt, "metadata": meta})
                self.vectors = np.vstack([self.vectors, vec[None, :]])
        self._save()

    def query(self, embedding, k=5, where=None) -> List[Hit]:
        if not self.items:
            return []
        sims = self.vectors @ np.asarray(embedding, dtype=np.float32)
        orden = np.argsort(-sims)
        hits: List[Hit] = []
        for i in orden:
            it = self.items[int(i)]
            if _match(it["metadata"], where):
                hits.append(Hit(it["id"], it["texto"], it["metadata"], float(sims[int(i)])))
                if len(hits) >= k:
                    break
        return hits

    def count(self) -> int:
        return len(self.items)

    def reset(self) -> None:
        self.items, self.vectors = [], np.zeros((0, 0), np.float32)
        for f in (self.meta_file, self.vec_file):
            if f.exists():
                f.unlink()


class ChromaStore(VectorStore):
    backend = "chroma"

    def __init__(self, path: Path, collection: str, embedder_name: str):
        import chromadb  # import perezoso: dependencia opcional

        if settings.chroma_host:
            self.client = chromadb.HttpClient(host=settings.chroma_host, port=settings.chroma_port)
        else:
            self.client = chromadb.PersistentClient(path=str(path))
        self.name = collection
        self.embedder_name = embedder_name
        self._open()

    def _open(self) -> None:
        self.col = self.client.get_or_create_collection(
            name=self.name,
            metadata={"hnsw:space": "cosine", "embedder": self.embedder_name},
        )
        stored = (self.col.metadata or {}).get("embedder")
        if stored and stored != self.embedder_name:
            raise RuntimeError(
                f"La colección fue indexada con '{stored}' y ahora se usa '{self.embedder_name}'. "
                "Ejecute 'ingest --reset'."
            )

    @staticmethod
    def _clean(meta: Dict[str, Any]) -> Dict[str, Any]:
        # Chroma solo admite str, int, float y bool en metadatos
        return {k: (v if isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False))
                for k, v in meta.items() if v is not None}

    def upsert(self, ids, textos, embeddings, metadatas) -> None:
        self.col.upsert(
            ids=list(ids),
            documents=list(textos),
            embeddings=np.asarray(embeddings, dtype=np.float32).tolist(),
            metadatas=[self._clean(m) for m in metadatas],
        )

    def query(self, embedding, k=5, where=None) -> List[Hit]:
        if self.col.count() == 0:
            return []
        res = self.col.query(
            query_embeddings=[np.asarray(embedding, dtype=np.float32).tolist()],
            n_results=min(k, self.col.count()),
            where=where or None,
            include=["documents", "metadatas", "distances"],
        )
        return [
            Hit(i, d, m or {}, 1.0 - float(dist))
            for i, d, m, dist in zip(res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0])
        ]

    def count(self) -> int:
        return self.col.count()

    def reset(self) -> None:
        try:
            self.client.delete_collection(self.name)
        except Exception:
            pass
        self._open()


def get_store(embedder_name: str) -> VectorStore:
    backend = settings.vector_backend.lower()
    if backend in ("auto", "chroma"):
        try:
            return ChromaStore(settings.vector_path, settings.collection, embedder_name)
        except ImportError:
            if backend == "chroma":
                raise RuntimeError("VECTOR_BACKEND=chroma pero 'chromadb' no está instalado (pip install chromadb)")
    return LocalStore(settings.vector_path, settings.collection, embedder_name)
