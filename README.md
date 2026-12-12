# PoC – Componente de IA generativa con base de datos vectorial (RAG)

Prueba de concepto del **paso 2 de la parte estratégica** del framework de la tesis:
*generación asistida por IA generativa de un borrador de reglas y escenarios*, que luego se valida
en la sesión de **Example Mapping** (paso 3) y se exporta a **fw-yape-upi** (Ruby + Cucumber).

```
Historia de usuario ──► [Recuperación semántica] ◄── BD vectorial (ChromaDB)
                                   │                     reglas · features · keywords · glosario
                                   ▼                     escenarios validados (retroalimentación)
                         LLM (Claude / Azure OpenAI / OpenAI)
                                   │  borrador JSON (reglas, ejemplos Gherkin, preguntas)
                                   ▼
                 Controles automáticos (fuentes, casos negativos, keywords)
                                   ▼
          Example Mapping: aceptar / editar / rechazar  ──► validado.feature ──► fw-yape-upi
                                   └──────────────► re-indexa escenarios aprobados en la BD vectorial
```

## Alineación con ISO/IEC/IEEE 29119

| Parte | Cómo la aplica la PoC |
|---|---|
| 29119-2 (procesos) | El borrador alimenta la actividad de diseño de pruebas; la validación humana es obligatoria antes de ejecutar. |
| 29119-3 (documentación) | `trazabilidad.csv`: historia → regla → fuente → escenario → decisión de revisión. |
| 29119-4 (técnicas) | El prompt exige partición de equivalencia, valores límite, tabla de decisión, transición de estados; cada escenario se etiqueta con su técnica. |
| 29119-5 (keyword-driven) | Cada paso generado se compara con el catálogo de keywords de fw-yape-upi; se reporta el % de reutilización y las keywords nuevas. |

Las métricas de `metricas.json` corresponden a los indicadores de la variable independiente de la Tabla 7
(aprovechamiento de escenarios generados por IA, trazabilidad de reglas a fuentes, reutilización de keywords).

## Único insumo: la historia de usuario

El framework recibe **solo el archivo de la historia de usuario** (texto copiado de Jira, en `.md` o `.txt`).
De ese archivo se obtiene automáticamente:

- **Metadatos:** id (`HU-130`), proyecto, épica, puntos y título. El proyecto filtra las reglas de la BD vectorial.
- **Narrativa:** Como / quiero / para.
- **Criterios citables:** cada criterio de aceptación (`HU-130/CA-n`), consideración técnica (`HU-130/CT-n`) y
  de QA (`HU-130/QA-n`). El borrador debe cubrir todos los criterios de aceptación; si alguno queda sin regla,
  se muestra una advertencia.
- **Flujo:** el modelo lo deriva de la HU y lo incluye en el borrador (sección "Flujo propuesto").

Las secciones se reconocen por sus títulos (`Criterios de aceptación`, `Consideraciones técnicas`,
`Consideraciones de QA`), con o sin viñetas. Los bloques JSON/GraphQL dentro de un criterio se adjuntan a él.

Además, `generate` **indexa automáticamente** la base de conocimiento cuando la BD vectorial está vacía o cuando
cambió algún archivo de `data/knowledge_base/`, sin borrar los escenarios ya validados. El comando `ingest`
queda como opción para forzar una reindexación (`ingest --reset`).

## Ejecución rápida (sin credenciales)

Requiere Python 3.10+ y `numpy`.

```bash
pip install -r requirements.txt        # numpy (+ chromadb recomendado)
cp .env.example .env                   # por defecto: LLM_PROVIDER=mock, EMBEDDING_PROVIDER=hashing

python -m genia.cli generate data/historias/HU-130.md
python -m genia.cli review --dir salidas/HU-130 --decisiones data/fixtures/decisiones_HU-130_ejemplo.json
python -m genia.cli export --dir salidas/HU-130 --destino ../fw-yape-upi/features/generados

python -m unittest discover -s tests -v
```

Para la sesión de Example Mapping real use `review --dir salidas/HU-130 --interactivo`.

En modo `mock` la respuesta del LLM es **pregrabada** para las historias de ejemplo (`data/fixtures/mock_HU-130.json`
y `mock_HU-1922.json`); no mide la calidad de un modelo real. Para cualquier otra HU, el modo `mock` arma solo un
borrador básico (una regla por criterio de aceptación); para escenarios completos conecte un LLM real.

## Historias de ejemplo

| Archivo | Proyecto | Descripción |
|---|---|---|
| `data/historias/HU-130.md` | UPI (Onboarding) | FE envía el consentimiento del yapero al BFF (`registerUpiConsent`). |
| `data/historias/HU-1922.md` | YAPE (Yapeos) | Validación "¿Quieres volver a yapear?" para evitar yapeos duplicados. |

Cada archivo de `reglas_negocio/` declara su proyecto con una línea `> Proyecto: UPI` (sin esa línea se considera
GENERAL y aplica a todos los proyectos).

## Agregar una nueva historia

1. Copie la HU de Jira en `data/historias/HU-XXX.md` (incluya la línea `Proyecto: ...`).
2. Si la HU usa reglas de negocio o keywords que aún no existen, agréguelas en `data/knowledge_base/`
   (se indexan solas en el siguiente `generate`).
3. `python -m genia.cli generate data/historias/HU-XXX.md`
4. `python -m genia.cli review --dir salidas/HU-XXX --interactivo`
5. `python -m genia.cli export --dir salidas/HU-XXX --destino ../fw-yape-upi/features/generados`

## Uso con un LLM real y ChromaDB

```bash
pip install chromadb sentence-transformers
# .env
VECTOR_BACKEND=chroma
EMBEDDING_PROVIDER=sentence-transformers          # modelo multilingüe local (recomendado para español)
LLM_PROVIDER=anthropic                            # o azure_openai / openai
LLM_MODEL=claude-sonnet-5
ANTHROPIC_API_KEY=...
```

- Para compartir la BD vectorial entre el equipo o en CI: `docker compose up -d` y `CHROMA_HOST=localhost`.
- Si cambia el proveedor de embeddings, ejecute `ingest --reset` (la colección guarda con qué modelo fue indexada).
- `VECTOR_BACKEND=local` usa un almacén en numpy (búsqueda coseno exacta) cuando no se puede instalar ChromaDB.

## Salidas por historia (`salidas/HU-XXXX/`)

| Archivo | Contenido |
|---|---|
| `borrador.json` / `borrador.feature` | Propuesta del modelo con metadatos (modelo, versión de prompt, contexto recuperado, tiempos, advertencias). |
| `example_map_borrador.md` | Vista para proyectar en la sesión (historia, reglas, ejemplos, preguntas, supuestos). |
| `prompt_enviado.md` | Prompt exacto enviado (auditoría y versionado). |
| `decisiones.json` | Decisión por escenario (aceptado / editado / rechazado) y respuestas a las preguntas. |
| `validado.feature` | Solo escenarios aprobados, listo para fw-yape-upi. |
| `trazabilidad.csv`, `metricas.json` | Evidencia de trazabilidad e indicadores. |

## Base de conocimiento (`data/knowledge_base/`)

Los archivos incluidos son **datos de ejemplo**. Para el piloto reemplácelos por:

- `reglas_negocio/*.md`: una sección `## RN-XXX-NNN Título` por regla.
- `features/*.feature`: los features reales de fw-yape-upi.
- `keywords/*.md`: catálogo `- \`paso\` | módulo | step_definition` (puede generarse a partir de `features/step_definitions`).
- `glosario.md`: `- **término**: definición`.

## Estructura

```
genia/
  config.py       configuración (.env)
  embeddings.py   hashing offline · sentence-transformers · OpenAI · Azure OpenAI
  vectorstore.py  ChromaDB (embebido/servidor) · almacén local numpy
  knowledge.py    carga y fragmentación de la base de conocimiento
  prompts.py      prompt versionado (técnicas 29119-4, esquema JSON)
  llm.py          Anthropic · OpenAI · Azure OpenAI · mock (sin dependencias, urllib)
  generator.py    ingest, recuperación multi-consulta (RAG), generación, controles, trazabilidad
  gherkin.py      .feature en español, verificación de keywords (29119-5)
  review.py       validación del Example Mapping, métricas y retroalimentación a la BD vectorial
  historia.py     lectura de la HU: metadatos, narrativa y criterios citables (CA/CT/QA)
  cli.py          comandos generate · review · export (y ingest · search opcionales)
```

## Limitaciones conocidas

- Con `EMBEDDING_PROVIDER=hashing` la búsqueda es léxica (n-gramas); para el piloto use embeddings semánticos.
- El borrador siempre requiere revisión humana; los controles automáticos señalan riesgos pero no garantizan corrección.
- No envíe datos personales ni de clientes al LLM: la base de conocimiento debe contener solo documentación funcional.
