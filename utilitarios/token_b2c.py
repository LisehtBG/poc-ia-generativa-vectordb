"""Obtención del token de acceso para el BFF UPI desde Azure AD B2C (flujo usuario/contraseña).

Las credenciales NUNCA se escriben en el código ni en el repositorio: se leen de variables de entorno
o del archivo .env de la raíz (ignorado por git). Variables:

    B2C_TOKEN_URL              URL del endpoint de token (política B2C_1A_yape_personas_unlock_mobile)
    B2C_CLIENT_ID              client_id de la aplicación
    B2C_SUBSCRIPTION_KEY       extension_subscription_key
    B2C_USERNAME / B2C_PASSWORD  credenciales del yapero de pruebas
    B2C_DEVICE_UUID            extension_uuid (opcional; por defecto uno nuevo por ejecución)
    B2C_APP_CODE, B2C_XCHANNEL, B2C_CALLER_NAME  (opcionales: YP, 1, yapeapp)
    B2C_TOKEN_CAMPO            campo de la respuesta usado como Bearer (por defecto access_token, si no id_token)
    BFF_TOKEN                  si está definido se usa tal cual y no se llama al B2C

El token se guarda en .cache/token_b2c.json (ignorado por git) y se reutiliza hasta 60 s antes de expirar.

Uso por línea de comandos:
    python -m utilitarios.token_b2c            # imprime el token
    python -m utilitarios.token_b2c --header   # imprime "Authorization: Bearer ..."
    python -m utilitarios.token_b2c --info     # campos y expiración (sin mostrar el token)
"""
from __future__ import annotations

import argparse
import base64
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from datetime import datetime, timezone
from pathlib import Path

import genia.config  # noqa: F401  (carga el .env de la raíz en os.environ)

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "token_b2c.json"
MARGEN_S = 60


class TokenError(RuntimeError):
    pass


def _env(nombre: str, defecto: str = "") -> str:
    return os.environ.get(nombre, defecto).strip()


def _requerida(nombre: str) -> str:
    v = _env(nombre)
    if not v:
        raise TokenError(f"Falta la variable de entorno {nombre} (defínala en .env; ver .env.example).")
    return v


def _fecha_iso() -> str:
    """Fecha con milisegundos y zona horaria, p. ej. 2026-12-12T10:15:20.509-0500."""
    ahora = datetime.now(timezone.utc).astimezone()
    return ahora.strftime("%Y-%m-%dT%H:%M:%S.") + f"{ahora.microsecond // 1000:03d}" + ahora.strftime("%z")


def construir_solicitud() -> tuple[str, bytes]:
    """Devuelve (url con parámetros extension_*, cuerpo x-www-form-urlencoded)."""
    client_id = _requerida("B2C_CLIENT_ID")
    params = {
        "extension_xchannel": _env("B2C_XCHANNEL", "1"),
        "extension_appCode": _env("B2C_APP_CODE", "YP"),
        "extension_subscription_key": _requerida("B2C_SUBSCRIPTION_KEY"),
        "extension_uuid": _env("B2C_DEVICE_UUID") or str(uuid.uuid4()).upper(),
        "extension_request_id": str(uuid.uuid4()),
        "extension_request_date": _fecha_iso(),
        "extension_callerName": _env("B2C_CALLER_NAME", "yapeapp"),
    }
    url = _requerida("B2C_TOKEN_URL") + "?" + urllib.parse.urlencode(params)
    cuerpo = urllib.parse.urlencode({
        "client_id": client_id,
        "scope": f"openid {client_id}",
        "username": _requerida("B2C_USERNAME"),
        "password": _requerida("B2C_PASSWORD"),
        "grant_type": "password",
        "response_type": "id_token",
        "code_challenge_method": "S256",
    }).encode()
    return url, cuerpo


def _exp_jwt(token: str) -> float:
    """Lee el claim exp de un JWT sin validar la firma (solo para saber cuándo renovar)."""
    try:
        carga = token.split(".")[1]
        carga += "=" * (-len(carga) % 4)
        return float(json.loads(base64.urlsafe_b64decode(carga))["exp"])
    except Exception:
        return 0.0


def solicitar_token(timeout: int = 30) -> dict:
    """Llama al B2C y devuelve la respuesta JSON completa."""
    url, cuerpo = construir_solicitud()
    req = urllib.request.Request(url, data=cuerpo, method="POST",
                                 headers={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        detalle = e.read().decode(errors="replace")[:500]
        raise TokenError(f"El B2C respondió HTTP {e.code}: {detalle}") from e
    except urllib.error.URLError as e:
        raise TokenError(f"No se pudo conectar con el B2C: {e.reason}") from e


def _elegir_campo(resp: dict) -> str:
    campo = _env("B2C_TOKEN_CAMPO")
    for c in ([campo] if campo else ["access_token", "id_token"]):
        if resp.get(c):
            return c
    raise TokenError(f"La respuesta del B2C no trae token (campos: {sorted(resp)}).")


def obtener_token(forzar: bool = False) -> str:
    """Token Bearer para el BFF: BFF_TOKEN, la caché vigente o uno nuevo del B2C."""
    fijo = _env("BFF_TOKEN")
    if fijo:
        return fijo
    usuario = _env("B2C_USERNAME").lower()
    if not forzar and CACHE.exists():
        try:
            c = json.loads(CACHE.read_text(encoding="utf-8"))
            if c.get("usuario") == usuario and c.get("expira", 0) - MARGEN_S > time.time():
                return c["token"]
        except (ValueError, KeyError):
            pass
    resp = solicitar_token()
    campo = _elegir_campo(resp)
    token = resp[campo]
    expira = _exp_jwt(token) or time.time() + float(resp.get("expires_in") or resp.get("id_token_expires_in") or 300)
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps({"usuario": usuario, "campo": campo, "expira": expira, "token": token}),
                     encoding="utf-8")
    return token


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="token_b2c", description="Obtiene el token de acceso del BFF UPI")
    ap.add_argument("--header", action="store_true", help='imprime "Authorization: Bearer <token>"')
    ap.add_argument("--info", action="store_true", help="muestra campos y expiración sin imprimir el token")
    ap.add_argument("--forzar", action="store_true", help="ignora la caché y pide un token nuevo")
    a = ap.parse_args(argv)
    try:
        if a.info:
            resp = solicitar_token()
            campo = _elegir_campo(resp)
            exp = _exp_jwt(resp[campo])
            print(json.dumps({"campos": sorted(resp), "campo_usado": campo,
                              "expira": datetime.fromtimestamp(exp).isoformat() if exp else None,
                              "longitud_token": len(resp[campo])}, indent=2))
            return 0
        token = obtener_token(forzar=a.forzar)
    except TokenError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    print(f"Authorization: Bearer {token}" if a.header else token)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
