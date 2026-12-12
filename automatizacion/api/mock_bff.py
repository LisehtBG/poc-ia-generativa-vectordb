"""BFF UPI simulado (solo para desarrollo de las pruebas, NO reemplaza al BFF real).

Implementa la mutación registerUpiConsent según el contrato documentado en la base de conocimiento
(RN-UPI-001..008) y los supuestos del borrador de la HU-130, para verificar la automatización sin VPN:
- sin token o con un token que no tiene formato JWT -> HTTP 401
- enum o campo inválido/faltante -> HTTP 200 con errors[] (validación de esquema GraphQL)
- appId con formato inválido -> HTTP 200 con data {status 400, title "Constraint Violation", violations}
- caso válido -> HTTP 200 con data.registerUpiConsent.consentId (UUID nuevo en cada registro)

Uso:  python -m automatizacion.api.mock_bff        (puerto MOCK_BFF_PORT, por defecto 8085)
      BFF_URL=http://localhost:8085/graphql behave
"""
from __future__ import annotations

import json
import os
import re
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from utilitarios.app_id import es_app_id_valido

CAMPOS = {"appId", "userIdType", "walletId", "consentType"}
ENUMS = {"userIdType": {"USER_ID_WALLET"}, "walletId": {"YAPE"}, "consentType": {"TERMS_AND_CONDITIONS"}}
_INPUT = re.compile(r"upiCreateConsentInput\s*:\s*\{(.*?)\}", re.S)
_CAMPO = re.compile(r'(\w+)\s*:\s*("(?:[^"\\]|\\.)*"|\w+)')
_UUID = re.compile(r"^[0-9A-Fa-f]{8}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{4}-[0-9A-Fa-f]{12}$")


def _error_gql(mensaje: str) -> dict:
    return {"errors": [{"message": mensaje, "extensions": {"code": "GRAPHQL_VALIDATION_FAILED"}}], "data": None}


def resolver(query: str, autorizacion: str) -> tuple[int, dict]:
    token = autorizacion[7:].strip() if autorizacion.lower().startswith("bearer ") else ""
    if token.count(".") != 2:
        return 401, {"errors": [{"message": "Unauthorized", "extensions": {"code": "UNAUTHENTICATED"}}]}
    m = _INPUT.search(query or "")
    if "registerUpiConsent" not in (query or "") or not m:
        return 200, _error_gql("Operación no soportada por el BFF simulado")
    campos = {k: json.loads(v) if v.startswith('"') else v for k, v in _CAMPO.findall(m.group(1))}
    extra = set(campos) - CAMPOS
    if extra:
        return 200, _error_gql(f"Field '{sorted(extra)[0]}' is not defined by type 'UpiCreateConsentInput'")
    faltan = CAMPOS - set(campos)
    if faltan:
        return 200, _error_gql(f"Field '{sorted(faltan)[0]}' of required type was not provided")
    for k, validos in ENUMS.items():
        if campos[k] not in validos:
            return 200, _error_gql(f"Enum '{k}' cannot represent value: {campos[k]}")
    app_id = campos["appId"]
    plataforma = "ios" if _UUID.match(app_id or "") else "android"
    if not es_app_id_valido(plataforma, app_id):
        return 200, {"data": {"status": 400, "title": "Constraint Violation", "violations": [
            {"field": "registerConsent.consentDto.appId", "message": "Invalid appId format"}]}}
    return 200, {"data": {"registerUpiConsent": {"consentId": str(uuid.uuid4())}}}


class _Handler(BaseHTTPRequestHandler):
    def do_POST(self):  # noqa: N802
        largo = int(self.headers.get("Content-Length") or 0)
        try:
            query = json.loads(self.rfile.read(largo) or b"{}").get("query", "")
        except ValueError:
            query = ""
        status, cuerpo = resolver(query, self.headers.get("Authorization", ""))
        datos = json.dumps(cuerpo).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *args):  # silencioso
        pass


def main() -> int:
    puerto = int(os.environ.get("MOCK_BFF_PORT", "8085"))
    print(f"BFF simulado en http://localhost:{puerto}/graphql (Ctrl+C para detener)")
    ThreadingHTTPServer(("0.0.0.0", puerto), _Handler).serve_forever()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
