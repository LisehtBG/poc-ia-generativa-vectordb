"""Generación y validación del appId (identificador del dispositivo) por plataforma.

Regla (HU-130 / RN-UPI-005):
- Android: cadena alfanumérica de máximo 16 caracteres. Formato real: 16 hexadecimales en minúscula,
  p. ej. 7075378f6ac0abc5.
- iOS: UUID versión 7 en mayúsculas, p. ej. D25117F6-9832-77C6-9AE0-0CAA42A0D51B.

Uso por línea de comandos:
    python -m utilitarios.app_id android
    python -m utilitarios.app_id ios -n 3
"""
from __future__ import annotations

import argparse
import os
import re
import secrets
import time
import uuid

PLATAFORMAS = ("android", "ios")

_ANDROID = re.compile(r"^[A-Za-z0-9]{1,16}$")
_IOS = re.compile(r"^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-7[0-9A-Fa-f]{3}-[89ABab][0-9A-Fa-f]{3}-[0-9A-Fa-f]{12}$")


def _plataforma(valor: str) -> str:
    p = valor.strip().lower()
    if p in ("and", "android"):
        return "android"
    if p in ("ios", "iphone"):
        return "ios"
    raise ValueError(f"Plataforma no soportada: {valor!r} (use android o ios)")


def uuid7() -> uuid.UUID:
    """UUID versión 7 (RFC 9562): 48 bits de timestamp en ms + bits aleatorios.
    Se implementa aquí porque uuid.uuid7() solo existe desde Python 3.14."""
    ms = time.time_ns() // 1_000_000
    rand_a = secrets.randbits(12)
    rand_b = secrets.randbits(62)
    valor = (ms & ((1 << 48) - 1)) << 80 | 0x7 << 76 | rand_a << 64 | 0b10 << 62 | rand_b
    return uuid.UUID(int=valor)


def generar_app_id(plataforma: str) -> str:
    """Genera un appId válido para la plataforma (android | ios)."""
    if _plataforma(plataforma) == "android":
        return secrets.token_hex(8)  # 16 caracteres hexadecimales en minúscula
    return str(uuid7()).upper()


def es_app_id_valido(plataforma: str, app_id: str) -> bool:
    """Valida el formato del appId según la plataforma (misma regla que aplica el BFF según el contrato)."""
    patron = _ANDROID if _plataforma(plataforma) == "android" else _IOS
    return bool(patron.match(app_id or ""))


def app_id_para_pruebas(plataforma: str) -> str:
    """appId fijo desde el entorno (APP_ID_ANDROID / APP_ID_IOS) o uno nuevo si no está definido.
    Fijarlo permite repetir una prueba con el mismo dispositivo."""
    p = _plataforma(plataforma)
    return os.environ.get(f"APP_ID_{p.upper()}") or generar_app_id(p)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="app_id", description="Genera appId válidos por plataforma")
    ap.add_argument("plataforma", help="android | ios")
    ap.add_argument("-n", type=int, default=1, help="cantidad a generar")
    a = ap.parse_args(argv)
    for _ in range(a.n):
        print(generar_app_id(a.plataforma))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
