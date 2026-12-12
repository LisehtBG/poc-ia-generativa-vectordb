"""Pruebas unitarias de la PoC (ejecutar con: python -m unittest discover -s tests -v)."""
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ))
TMP = tempfile.mkdtemp()
os.environ.update({"VECTOR_BACKEND": "local", "VECTOR_PATH": TMP, "LLM_PROVIDER": "mock",
                   "EMBEDDING_PROVIDER": "hashing", "OUTPUT_DIR": os.path.join(TMP, "salidas")})

from genia.config import settings  # noqa: E402
from genia.embeddings import HashingEmbedder  # noqa: E402
from genia.generator import Componente, validar_borrador  # noqa: E402
from genia.gherkin import a_feature, patron, verificar_keywords  # noqa: E402
from genia.knowledge import cargar_base_conocimiento  # noqa: E402
from genia.llm import extraer_json  # noqa: E402

FIX = RAIZ / "tests" / "fixtures"  # HU-130 versión Front End + respuesta mock y decisiones de ejemplo
settings.fixtures_dir = FIX
from genia.review import finalizar  # noqa: E402
from genia.vectorstore import LocalStore  # noqa: E402

KB = RAIZ / "data" / "knowledge_base"


class TestEmbeddings(unittest.TestCase):
    def test_normalizado_y_similitud(self):
        e = HashingEmbedder()
        v = e.embed(["yapeo duplicado al mismo destinatario", "yapeo repetido al mismo destinatario",
                     "recarga de celular operador"])
        self.assertAlmostEqual(float((v[0] ** 2).sum()), 1.0, places=4)
        self.assertGreater(float(v[0] @ v[1]), float(v[0] @ v[2]))


class TestVectorStore(unittest.TestCase):
    def test_upsert_query_filtro(self):
        e = HashingEmbedder()
        s = LocalStore(Path(tempfile.mkdtemp()), "t", e.name)
        textos = ["alerta de yapeo duplicado", "recarga de celular", "timeout del servicio de yapeo"]
        s.upsert(["a", "b", "c"], textos, e.embed(textos),
                 [{"tipo": "regla"}, {"tipo": "regla"}, {"tipo": "escenario"}])
        hits = s.query(e.embed_one("yapeo duplicado"), k=2, where={"tipo": "regla"})
        self.assertEqual(hits[0].id, "a")
        self.assertTrue(all(h.metadata["tipo"] == "regla" for h in hits))
        s.upsert(["a"], ["alerta modificada"], e.embed(["alerta modificada"]), [{"tipo": "regla"}])
        self.assertEqual(s.count(), 3)


class TestConocimiento(unittest.TestCase):
    def test_carga_kb(self):
        tipos = {c.metadata["tipo"] for c in cargar_base_conocimiento(KB)}
        self.assertEqual(tipos, {"regla", "escenario", "keyword", "glosario"})


class TestGherkin(unittest.TestCase):
    def test_patron_ignora_parametros(self):
        self.assertEqual(patron('Cuando el usuario realiza un yapeo de "S/ 10" al destinatario "<u2>"'),
                         patron('el usuario realiza un yapeo de "{monto}" al destinatario "{destinatario}"'))

    def test_verificar_keywords(self):
        b = {"reglas": [{"ejemplos": [{"gherkin": {"dado": ['el usuario "x" ha iniciado sesión en Yape'],
                                                   "cuando": ["hace algo inexistente"],
                                                   "entonces": ["se muestra el home"]}}]}]}
        r = verificar_keywords(b, ['el usuario "{usuario}" ha iniciado sesión en Yape', "se muestra el home"])
        self.assertEqual(r["pasos_reutilizados"], 2)
        self.assertEqual(r["keywords_nuevas"], ["hace algo inexistente"])

    def test_extraer_json_con_bloque_de_codigo(self):
        self.assertEqual(extraer_json('```json\n{"a": 1}\n```'), {"a": 1})


class TestValidacion(unittest.TestCase):
    def test_detecta_alucinacion_y_falta_de_negativos(self):
        b = {"reglas": [{"id": "R1", "fuentes": ["RN-X"], "ejemplos": [
            {"id": "E1", "tipo": "positivo", "gherkin": {"dado": ["a"], "cuando": ["b"], "entonces": ["c"]}}]}]}
        adv = validar_borrador(b, {"RN-A"}, {"RN-A"})
        self.assertTrue(any("alucinación" in a for a in adv))
        self.assertTrue(any("solo tiene ejemplos positivos" in a for a in adv))


class TestFlujoCompleto(unittest.TestCase):
    def test_ingest_generate_review(self):
        comp = Componente()
        res = comp.ingest(KB, reset=True)
        self.assertGreater(res["total_en_coleccion"], 40)
        out = Path(TMP) / "salidas" / "HU-130-flujo"
        historia = (FIX / "HU-130.md").read_text(encoding="utf-8")
        b = comp.generar(historia, salida=out, nombre_archivo="HU-130.md")
        self.assertTrue(b["flujo"])
        self.assertEqual(b["estado"], "borrador")
        self.assertTrue((out / "borrador.feature").read_text(encoding="utf-8").startswith("# language: es"))
        m = finalizar(out, FIX / "decisiones_HU-130_ejemplo.json")
        self.assertEqual(m["escenarios_rechazados"], 1)
        validado = (out / "validado.feature").read_text(encoding="utf-8")
        self.assertNotIn("@R7-E2", validado)          # rechazado en la revisión
        self.assertIn('el botón "Continuar"', validado)  # editado en la revisión
        hits = Componente().buscar("errores GraphQL del BFF", "escenario_validado", 3)
        self.assertTrue(hits)

    def test_hu130_filtro_por_proyecto(self):
        comp = Componente()
        comp.ingest(KB, reset=True)
        historia = (FIX / "HU-130.md").read_text(encoding="utf-8")
        b = comp.generar(historia, salida=Path(TMP) / "salidas" / "HU-130", nombre_archivo="HU-130.md")
        self.assertEqual(b["metadatos"]["epica"], "Onboarding")
        self.assertIn("HU-130/CA-1", b["metadatos"]["criterios_hu"])
        # todos los criterios de aceptación quedan cubiertos por alguna regla
        self.assertFalse([a for a in b["metadatos"]["advertencias"] if "sin regla que lo cubra" in a])
        self.assertEqual(b["metadatos"]["proyecto"], "UPI")
        reglas = [r["id"] for r in b["metadatos"]["contexto_recuperado"]["reglas"]]
        self.assertTrue(reglas)
        self.assertTrue(all(r.startswith(("RN-UPI", "RN-FE")) for r in reglas), reglas)
        self.assertTrue(any(q["id"] == "Q1" and "appId" in q["pregunta"] for q in b["preguntas"]))
        nuevas = b["metadatos"]["verificacion_keywords"]["keywords_nuevas"]
        self.assertTrue(any("plataforma" in k for k in nuevas), nuevas)

    def test_feature_solo_aprobados(self):
        b = json.loads((FIX / "mock_HU-130.json").read_text(encoding="utf-8"))
        self.assertIn("@borrador", a_feature(b))
        self.assertNotIn("Escenario", a_feature(b, solo_aprobados=True))


class TestHistoria(unittest.TestCase):
    def test_lee_formato_jira_sin_vinetas(self):
        from genia.historia import leer_historia
        h = leer_historia("""* Proyecto UPI
* historia: HU-200,
* Epica: Onboarding
* Puntos: 3
* Título: FE: Mostrar estado

Como
yapero,
quiero
ver el estado,
para
continuar.

Criterios de Aceptación

Se muestra el estado del onboarding.

Si el BFF falla muestra el siguiente error:
{
  "data": { "status": 500 }
}

Consideraciones Técnicas

Manejar loading.
""")
        self.assertEqual((h.id, h.proyecto, h.epica, h.puntos), ("HU-200", "UPI", "Onboarding", "3"))
        self.assertEqual(h.titulo, "FE: Mostrar estado")
        self.assertTrue(h.narrativa.startswith("Como yapero"))
        ids = [c.id for c in h.criterios]
        self.assertEqual(ids, ["HU-200/CA-1", "HU-200/CA-2", "HU-200/CT-1"])
        self.assertIn('"status": 500', h.criterios[1].texto)

    def test_indexacion_automatica(self):
        comp = Componente()
        comp.store.reset()
        self.assertTrue(comp.asegurar_indice(KB))
        self.assertFalse(comp.asegurar_indice(KB))  # sin cambios no vuelve a indexar


def tearDownModule():
    shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    unittest.main()
