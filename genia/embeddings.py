"""Proveedores de embeddings.

- HashingEmbedder: 100 % offline y determinista (n-gramas de palabras y caracteres proyectados
  con hashing). Sirve para la demo y para entornos sin salida a internet.
- SentenceTransformerEmbedder: modelo multilingüe local (recomendado para español).
- OpenAIEmbedder / AzureOpenAIEmbedder: embeddings vía API.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import re
import unicodedata
import urllib.request
from typing import List, Sequence

import numpy as np

from .config import settings


def normalizar(texto: str) -> str:
    texto = unicodedata.normalize("NFKD", texto.lower())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9ñ<>\s]", " ", texto)


_STOP = set(
    "el la los las un una unos unas de del al a y o que en con por para se su sus es lo le "
    "les como mas pero si no ya este esta estos estas ese esa eso the and".split()
)


class Embedder:
    name: str = "base"
    dim: int = 0

    def embed(self, textos: Sequence[str]) -> np.ndarray:  # pragma: no cover - interfaz
        raise NotImplementedError

    def embed_one(self, texto: str) -> np.ndarray:
        return self.embed([texto])[0]


class HashingEmbedder(Embedder):
    def __init__(self, dim: int = 1024):
        self.dim = dim
        self.name = f"hashing-{dim}"

    def _features(self, texto: str) -> List[str]:
        palabras = [p for p in normalizar(texto).split() if p not in _STOP]
        feats = [f"w:{p}" for p in palabras]
        feats += [f"b:{a}_{b}" for a, b in zip(palabras, palabras[1:])]
        for p in palabras:
            p2 = f"#{p}#"
            feats += [f"c:{p2[i:i + 4]}" for i in range(max(1, len(p2) - 3))]
        return feats

    def embed(self, textos: Sequence[str]) -> np.ndarray:
        out = np.zeros((len(textos), self.dim), dtype=np.float32)
        for fila, texto in enumerate(textos):
            conteo: dict[int, float] = {}
            for f in self._features(texto):
                h = hashlib.md5(f.encode("utf-8")).digest()
                idx = int.from_bytes(h[:4], "little") % self.dim
                signo = 1.0 if h[4] & 1 else -1.0
                peso = 1.0 if f.startswith("w:") else (1.5 if f.startswith("b:") else 0.5)
                conteo[idx] = conteo.get(idx, 0.0) + signo * peso
            for idx, v in conteo.items():
                out[fila, idx] = math.copysign(math.log1p(abs(v)), v)
            n = np.linalg.norm(out[fila])
            if n > 0:
                out[fila] /= n
        return out


class SentenceTransformerEmbedder(Embedder):
    def __init__(self, model: str):
        from sentence_transformers import SentenceTransformer  # import perezoso

        self._model = SentenceTransformer(model)
        self.dim = int(self._model.get_sentence_embedding_dimension())
        self.name = f"st-{model}"

    def embed(self, textos: Sequence[str]) -> np.ndarray:
        return np.asarray(self._model.encode(list(textos), normalize_embeddings=True), dtype=np.float32)


class _HttpEmbedder(Embedder):
    def _post(self, url: str, headers: dict, body: dict) -> dict:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())

    @staticmethod
    def _norm(m: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(m, axis=1, keepdims=True)
        n[n == 0] = 1
        return (m / n).astype(np.float32)


class OpenAIEmbedder(_HttpEmbedder):
    def __init__(self, model: str):
        self.model = model if model.startswith("text-embedding") else "text-embedding-3-small"
        self.base = os.environ.get("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        self.key = os.environ["OPENAI_API_KEY"]
        self.name = f"openai-{self.model}"

    def embed(self, textos: Sequence[str]) -> np.ndarray:
        data = self._post(
            f"{self.base}/embeddings",
            {"Authorization": f"Bearer {self.key}", "Content-Type": "application/json"},
            {"model": self.model, "input": list(textos)},
        )
        m = np.array([d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"])])
        self.dim = m.shape[1]
        return self._norm(m)


class AzureOpenAIEmbedder(_HttpEmbedder):
    def __init__(self):
        self.endpoint = os.environ["AZURE_OPENAI_ENDPOINT"].rstrip("/")
        self.deployment = os.environ["AZURE_OPENAI_EMBEDDING_DEPLOYMENT"]
        self.version = os.environ.get("AZURE_OPENAI_API_VERSION", "2024-10-21")
        self.key = os.environ["AZURE_OPENAI_API_KEY"]
        self.name = f"azure-{self.deployment}"

    def embed(self, textos: Sequence[str]) -> np.ndarray:
        url = f"{self.endpoint}/openai/deployments/{self.deployment}/embeddings?api-version={self.version}"
        data = self._post(url, {"api-key": self.key, "Content-Type": "application/json"}, {"input": list(textos)})
        m = np.array([d["embedding"] for d in sorted(data["data"], key=lambda d: d["index"])])
        self.dim = m.shape[1]
        return self._norm(m)


def get_embedder() -> Embedder:
    p = settings.embedding_provider.lower()
    if p == "hashing":
        return HashingEmbedder()
    if p in ("sentence-transformers", "st"):
        return SentenceTransformerEmbedder(settings.embedding_model)
    if p == "openai":
        return OpenAIEmbedder(settings.embedding_model)
    if p == "azure_openai":
        return AzureOpenAIEmbedder()
    raise ValueError(f"EMBEDDING_PROVIDER no soportado: {p}")
