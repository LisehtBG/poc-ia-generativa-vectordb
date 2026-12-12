"""Pruebas unitarias de utilitarios (appId, token B2C) y del cliente/BFF simulado (sin red)."""
import os
import sys
import unittest
import urllib.parse
import uuid
from pathlib import Path
from unittest import mock

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))

from automatizacion.api.bff_cliente import construir_mutacion  # noqa: E402
from automatizacion.api.mock_bff import resolver  # noqa: E402
from utilitarios import token_b2c  # noqa: E402
from utilitarios.app_id import es_app_id_valido, generar_app_id, uuid7  # noqa: E402

JWT = "a.b.c"


class TestAppId(unittest.TestCase):
    def test_android_16_hex_minusculas(self):
        a = generar_app_id("android")
        self.assertRegex(a, r"^[0-9a-f]{16}$")
        self.assertTrue(es_app_id_valido("AND", a))

    def test_ios_uuid_v7_mayusculas(self):
        i = generar_app_id("ios")
        self.assertEqual(i, i.upper())
        self.assertEqual(uuid.UUID(i).version, 7)
        self.assertTrue(es_app_id_valido("ios", i))

    def test_ejemplos_de_la_hu(self):
        self.assertTrue(es_app_id_valido("android", "7075378f6ac0abc5"))
        self.assertTrue(es_app_id_valido("ios", "D25117F6-9832-77C6-9AE0-0CAA42A0D51B"))

    def test_formatos_invalidos(self):
        self.assertFalse(es_app_id_valido("android", "7075378f6ac0abc5a"))  # 17 caracteres
        self.assertFalse(es_app_id_valido("android", "7075378f-6ac0_ab"))
        self.assertFalse(es_app_id_valido("android", ""))
        self.assertFalse(es_app_id_valido("ios", "9150C631-6E0F-4C3B-AFC1-23B103E8CFF7"))  # v4
        with self.assertRaises(ValueError):
            generar_app_id("windows")

    def test_uuid7_ordenado_en_el_tiempo(self):
        self.assertLess(uuid7().int >> 80, (uuid7().int >> 80) + 1)


class TestTokenB2C(unittest.TestCase):
    ENV = {"B2C_TOKEN_URL": "https://b2c.example/token", "B2C_CLIENT_ID": "cid", "B2C_SUBSCRIPTION_KEY": "sk",
           "B2C_USERNAME": "user@x.com", "B2C_PASSWORD": "a+b=", "B2C_DEVICE_UUID": "DEV-1"}

    def test_construye_solicitud_sin_perder_caracteres(self):
        with mock.patch.dict(os.environ, self.ENV, clear=False):
            url, cuerpo = token_b2c.construir_solicitud()
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        self.assertEqual(q["extension_subscription_key"], ["sk"])
        self.assertEqual(q["extension_uuid"], ["DEV-1"])
        self.assertEqual(q["extension_appCode"], ["YP"])
        f = urllib.parse.parse_qs(cuerpo.decode())
        self.assertEqual(f["password"], ["a+b="])  # el '+' no se convierte en espacio
        self.assertEqual(f["scope"], ["openid cid"])
        self.assertEqual(f["grant_type"], ["password"])

    def test_falta_variable(self):
        with mock.patch.dict(os.environ, {"B2C_CLIENT_ID": "", "BFF_TOKEN": ""}, clear=False):
            with self.assertRaises(token_b2c.TokenError):
                token_b2c.construir_solicitud()

    def test_bff_token_fijo_no_llama_al_b2c(self):
        with mock.patch.dict(os.environ, {"BFF_TOKEN": "fijo"}), \
                mock.patch.object(token_b2c, "solicitar_token", side_effect=AssertionError):
            self.assertEqual(token_b2c.obtener_token(), "fijo")


class TestBFFSimulado(unittest.TestCase):
    BASE = {"appId": "7075378f6ac0abc5", "userIdType": "USER_ID_WALLET", "walletId": "YAPE",
            "consentType": "TERMS_AND_CONDITIONS"}

    def q(self, **cambios):
        campos = {**self.BASE, **cambios}
        return construir_mutacion({k: v for k, v in campos.items() if v is not None})

    def test_mutacion_respeta_el_contrato(self):
        self.assertIn('appId: "7075378f6ac0abc5", userIdType: USER_ID_WALLET', self.q())

    def test_registro_exitoso(self):
        st, body = resolver(self.q(), f"Bearer {JWT}")
        self.assertEqual(st, 200)
        uuid.UUID(body["data"]["registerUpiConsent"]["consentId"])

    def test_sin_token(self):
        self.assertEqual(resolver(self.q(), "")[0], 401)

    def test_appid_invalido(self):
        _, body = resolver(self.q(appId="7075378f6ac0abc5a"), f"Bearer {JWT}")
        self.assertEqual(body["data"]["title"], "Constraint Violation")

    def test_enum_y_campo_faltante(self):
        self.assertIn("errors", resolver(self.q(walletId="PLIN"), f"Bearer {JWT}")[1])
        self.assertIn("errors", resolver(self.q(appId=None), f"Bearer {JWT}")[1])


if __name__ == "__main__":
    unittest.main()
