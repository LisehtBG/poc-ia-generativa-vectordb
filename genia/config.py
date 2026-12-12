"""Configuración central de la PoC (se lee de variables de entorno o de un archivo .env)."""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Carga un .env simple (CLAVE=valor) sin depender de python-dotenv."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = re.sub(r"\s+#.*$", "", value).strip()  # admite comentarios al final de la línea
        os.environ.setdefault(key.strip(), value.strip('"').strip("'"))


_load_dotenv(ROOT / ".env")


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Settings:
    # --- Base de datos vectorial ---
    # auto -> usa ChromaDB si está instalado; si no, el almacén vectorial local (numpy)
    vector_backend: str = field(default_factory=lambda: _env("VECTOR_BACKEND", "auto"))
    vector_path: Path = field(default_factory=lambda: Path(_env("VECTOR_PATH", str(ROOT / ".vectordb"))))
    collection: str = field(default_factory=lambda: _env("VECTOR_COLLECTION", "kb_pruebas_yape"))
    chroma_host: str = field(default_factory=lambda: _env("CHROMA_HOST", ""))  # vacío = modo embebido
    chroma_port: int = field(default_factory=lambda: int(_env("CHROMA_PORT", "8000")))

    # --- Embeddings ---
    # hashing (offline, sin descargas) | sentence-transformers | openai | azure_openai
    embedding_provider: str = field(default_factory=lambda: _env("EMBEDDING_PROVIDER", "hashing"))
    embedding_model: str = field(
        default_factory=lambda: _env("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
    )

    # --- LLM ---
    # mock (sin API, para demo) | anthropic | openai | azure_openai
    llm_provider: str = field(default_factory=lambda: _env("LLM_PROVIDER", "mock"))
    llm_model: str = field(default_factory=lambda: _env("LLM_MODEL", "claude-sonnet-5-5"))
    llm_temperature: float = field(default_factory=lambda: float(_env("LLM_TEMPERATURE", "0.2")))
    llm_max_tokens: int = field(default_factory=lambda: int(_env("LLM_MAX_TOKENS", "16000")))

    # --- Recuperación (RAG) ---
    top_k_reglas: int = field(default_factory=lambda: int(_env("TOP_K_REGLAS", "10")))
    top_k_features: int = field(default_factory=lambda: int(_env("TOP_K_FEATURES", "3")))
    top_k_keywords: int = field(default_factory=lambda: int(_env("TOP_K_KEYWORDS", "12")))
    min_score: float = field(default_factory=lambda: float(_env("MIN_SCORE", "0.05")))

    # --- Rutas ---
    kb_dir: Path = field(default_factory=lambda: Path(_env("KB_DIR", str(ROOT / "data" / "knowledge_base"))))
    fixtures_dir: Path = field(default_factory=lambda: ROOT / "data" / "fixtures")
    output_dir: Path = field(default_factory=lambda: Path(_env("OUTPUT_DIR", str(ROOT / "salidas"))))


settings = Settings()
