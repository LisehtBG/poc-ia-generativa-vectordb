"""Step definitions (keywords) del módulo api-bff para la mutación registerUpiConsent.

Corresponden al catálogo de keywords (data/knowledge_base/keywords/catalogo_keywords.md, módulo api-bff):
el generador reutiliza estos pasos literalmente al proponer escenarios para el BFF (ISO/IEC/IEEE 29119-5).
Solo validan lo que devuelve el BFF (código de estado, headers y cuerpo); las verificaciones en BD, Redis o
Temporal quedan fuera (etiqueta @no-automatizable-api).
"""
import re

from behave import step

from automatizacion.api.bff_cliente import construir_mutacion, enviar
from utilitarios.app_id import app_id_para_pruebas
from utilitarios.token_b2c import obtener_token

UUID = re.compile(r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$")
CODIGOS_NO_AUTORIZADO = {"UNAUTHENTICATED", "UNAUTHORIZED", "FORBIDDEN"}


def _enviar(context):
    campos = {k: v for k, v in context.campos.items() if v is not None}
    context.query = construir_mutacion(campos)
    context.respuesta = enviar(context.query, context.token, context.bff_url)
    context.historial.append((context.query, context.token, context.respuesta))
    return context.respuesta


def _resp(context):
    assert context.respuesta is not None, "No se envió ninguna solicitud al BFF en este escenario."
    return context.respuesta


def _detalle(r):
    return f"HTTP {r.status} en {r.ms:.0f} ms. Cuerpo: {r.texto[:600]}"


# ------------------------------------------------------------------ precondiciones (Dado)
@step('el yapero "{usuario}" tiene un token de acceso válido')
def token_valido(context, usuario):
    # <usuario1> = el yapero de pruebas configurado en B2C_USERNAME / B2C_PASSWORD (o BFF_TOKEN)
    context.token = obtener_token()


@step("no se envía el token de acceso")
def sin_token(context):
    context.token = None


@step('se envía el token de acceso "{token}"')
def token_fijo(context, token):
    context.token = token


@step('el dispositivo "{plataforma}" tiene un appId válido')
def app_id_valido(context, plataforma):
    context.campos["appId"] = app_id_para_pruebas(plataforma)


@step('el dispositivo tiene el appId "{app_id}"')
def app_id_fijo(context, app_id):
    context.campos["appId"] = app_id


@step('el dispositivo tiene el appId ""')
def app_id_vacio(context):
    context.campos["appId"] = ""


@step('el input de consentimiento tiene el campo "{campo}" con el valor "{valor}"')
def campo_con_valor(context, campo, valor):
    context.campos[campo] = valor


@step('el input de consentimiento no tiene el campo "{campo}"')
def sin_campo(context, campo):
    context.campos[campo] = None


@step("el yapero registró previamente un consentimiento")
def consentimiento_previo(context):
    # Dependencia: requiere token y appId válidos definidos en los pasos anteriores.
    assert context.token and context.campos.get("appId"), \
        "Precondición: defina antes el token y un appId válido."
    r = _enviar(context)
    assert r.consent_id, f"No se pudo registrar el consentimiento previo. {_detalle(r)}"
    context.consent_previo = r.consent_id


# ------------------------------------------------------------------ acción (Cuando)
@step('se envía la mutación "registerUpiConsent" al BFF')
def enviar_mutacion(context):
    _enviar(context)


# ------------------------------------------------------------------ validaciones (Entonces)
@step('el código de estado HTTP es "{codigo:d}"')
def codigo_http(context, codigo):
    r = _resp(context)
    assert r.status == codigo, f"Se esperaba HTTP {codigo}. {_detalle(r)}"


@step('el header "{header}" de la respuesta contiene "{valor}"')
def header_contiene(context, header, valor):
    r = _resp(context)
    assert valor.lower() in r.header(header).lower(), \
        f"El header {header} es {r.header(header)!r}; se esperaba que contenga {valor!r}."


@step("la respuesta contiene un consentId con formato UUID")
def consent_id_uuid(context):
    r = _resp(context)
    assert r.consent_id and UUID.match(r.consent_id), f"consentId ausente o sin formato UUID. {_detalle(r)}"


@step("la respuesta no contiene consentId")
def sin_consent_id(context):
    r = _resp(context)
    assert not r.consent_id, f"No se esperaba consentId y se recibió {r.consent_id}. {_detalle(r)}"


@step("la respuesta no contiene errores GraphQL")
def sin_errores(context):
    r = _resp(context)
    assert r.cuerpo is not None, f"La respuesta no es JSON. {_detalle(r)}"
    assert not r.errores, f"La respuesta contiene errores GraphQL. {_detalle(r)}"


def _es_rechazo_autorizacion(r):
    codigos = {str((e.get("extensions") or {}).get("code", "")).upper() for e in r.errores}
    mensajes = " ".join(str(e.get("message", "")) for e in r.errores).lower()
    return r.status in (401, 403) or bool(codigos & CODIGOS_NO_AUTORIZADO) or \
        any(p in mensajes for p in ("unauthorized", "unauthenticated", "forbidden"))


@step("la respuesta contiene errores GraphQL")
def con_errores(context):
    r = _resp(context)
    assert not _es_rechazo_autorizacion(r), \
        f"La solicitud fue rechazada por autorización, no por validación del input. {_detalle(r)}"
    assert r.errores or r.status == 400, f"Se esperaban errores GraphQL de validación. {_detalle(r)}"


def _error_contrato(r):
    """Error de negocio según el contrato (RN-UPI-007): {"data": {"status", "title", "violations"}}.
    Si el BFF lo devuelve dentro de errors[].extensions, también se acepta (pregunta Q1 de la HU)."""
    if "status" in r.data or "title" in r.data:
        return r.data
    for e in r.errores:
        ext = e.get("extensions") or {}
        if "status" in ext or "title" in ext:
            return ext
    return {}


@step('la respuesta tiene status "{status:d}" y title "{title}"')
def status_title(context, status, title):
    r = _resp(context)
    err = _error_contrato(r)
    assert str(err.get("status")) == str(status) and err.get("title") == title, \
        f"Se esperaba status {status} y title {title!r}. {_detalle(r)}"


@step('la respuesta contiene la violación del campo "{campo}" con el mensaje "{mensaje}"')
def violacion(context, campo, mensaje):
    r = _resp(context)
    violaciones = _error_contrato(r).get("violations") or []
    assert any(v.get("field") == campo and v.get("message") == mensaje for v in violaciones), \
        f"No se encontró la violación {campo}: {mensaje}. {_detalle(r)}"


@step("la solicitud es rechazada por falta de autorización")
def no_autorizado(context):
    # La HU no define la forma del rechazo (pregunta Q2): se acepta HTTP 401/403 o un error GraphQL de autenticación.
    r = _resp(context)
    assert _es_rechazo_autorizacion(r), f"Se esperaba un rechazo por autorización. {_detalle(r)}"


@step("el consentId es distinto al del consentimiento anterior")
def consent_distinto(context):
    r = _resp(context)
    assert context.consent_previo, "Precondición: no hay consentimiento previo en el escenario."
    assert r.consent_id and r.consent_id != context.consent_previo, \
        f"El consentId {r.consent_id} no es distinto del anterior {context.consent_previo}."


@step('el tiempo de respuesta es menor a "{ms:d}" milisegundos')
def tiempo_respuesta(context, ms):
    r = _resp(context)
    assert r.ms < ms, f"La respuesta tardó {r.ms:.0f} ms (límite {ms} ms)."
