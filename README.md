# PoC – Componente de IA generativa con base de datos vectorial (RAG)

Prueba de concepto del **paso 2 de la parte estratégica** del framework de la tesis:
*generación asistida por IA generativa de un borrador de reglas y escenarios*, que luego se valida
en la sesión de **Example Mapping** (paso 3), se exporta a **fw-yape-upi** (Ruby + Cucumber) y, para las
historias de BFF, se **automatiza como pruebas de API** (behave) y de **rendimiento** (k6) en este repositorio.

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
                   │               └──────────────► re-indexa escenarios aprobados en la BD vectorial
                   ▼
   automatizacion/api (behave, @api)  ·  rendimiento/k6 (k6)  ──► BFF UPI
```

Contenido:
1. [Configurar el proyecto y sus dependencias](#1-configurar-el-proyecto-y-sus-dependencias)
2. [Generar los casos de prueba con la base de datos vectorial](#2-generar-los-casos-de-prueba-con-la-base-de-datos-vectorial)
3. [Ejecutar las pruebas automatizadas de API](#3-ejecutar-las-pruebas-automatizadas-de-api)
4. [Configurar y ejecutar las pruebas de rendimiento con k6](#4-configurar-y-ejecutar-las-pruebas-de-rendimiento-con-k6)

---

## 1. Configurar el proyecto y sus dependencias

Requisitos: Python 3.10+, Git. Opcionales: Docker (servidor ChromaDB y su UI) y k6 (rendimiento).

```bash
git clone https://github.com/LisehtBG/poc-ia-generativa-vectordb.git
cd poc-ia-generativa-vectordb
python -m venv .venv
source .venv/Scripts/activate        # Git Bash en Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements.txt      # numpy, chromadb, behave
cp .env.example .env                 # complete los valores (ver tabla)
```

> En Windows instale paquetes con comillas: `pip install "chromadb>=0.5"`. Sin comillas, el `>` redirige la salida a
> un archivo llamado `=0.5`.

Variables principales del `.env` (el archivo está en `.gitignore`: **nunca suba credenciales**):

| Variable | Uso |
|---|---|
| `VECTOR_BACKEND`, `CHROMA_HOST`, `CHROMA_PORT` | BD vectorial: `auto`/`chroma`/`local`; `CHROMA_HOST=localhost` para usar el servidor de Docker |
| `EMBEDDING_PROVIDER` | `hashing` (offline, léxico) o `sentence-transformers` (semántico, recomendado) |
| `LLM_PROVIDER`, `LLM_MODEL`, `ANTHROPIC_API_KEY` | `mock` (respuesta pregrabada) o un LLM real |
| `BFF_URL` | Endpoint GraphQL del BFF UPI (staging por defecto) |
| `B2C_TOKEN_URL`, `B2C_CLIENT_ID`, `B2C_SUBSCRIPTION_KEY`, `B2C_USERNAME`, `B2C_PASSWORD` | Token de acceso (Azure AD B2C) |
| `BFF_TOKEN` | Token fijo (opcional; si está, no se llama al B2C) |
| `APP_ID_ANDROID`, `APP_ID_IOS` | appId fijos (opcional; por defecto se genera uno válido por prueba) |

### Servidor ChromaDB y UI (opcional)

```bash
docker compose up -d          # Chroma 1.x en http://localhost:8000 (CORS habilitado para UIs web)
```

En `.env`: `VECTOR_BACKEND=chroma` y `CHROMA_HOST=localhost`; luego `python -m genia.cli ingest --reset`.
`ingest` indica dónde escribió: `chroma (servidor localhost:8000)` o `embebido en .vectordb`.
En la UI use tenant `default_tenant`, base `default_database` y la colección `kb_pruebas_yape`.
Para buscar desde la UI en modo *raw vector* use el mismo modelo de embeddings del proyecto:
`python -m genia.cli embed "texto" | clip` (Git Bash) y pegue el vector en *Embedding JSON*.

### Utilitarios (`utilitarios/`)

```bash
python -m utilitarios.token_b2c --info     # verifica las credenciales (no imprime el token)
python -m utilitarios.token_b2c            # imprime el token (se guarda en .cache/, ignorado por git)
python -m utilitarios.token_b2c --header   # "Authorization: Bearer ..."
python -m utilitarios.app_id android       # 16 hexadecimales en minúscula, p. ej. 7075378f6ac0abc5
python -m utilitarios.app_id ios -n 3      # UUID v7 en mayúsculas, p. ej. D25117F6-9832-77C6-9AE0-0CAA42A0D51B
```

---

## 2. Generar los casos de prueba con la base de datos vectorial

El framework recibe **solo el archivo de la historia de usuario** (texto copiado de Jira, `.md` o `.txt`). De él
obtiene metadatos (id, proyecto, épica), la narrativa y los **criterios citables** (`HU-130/CA-n`, `CT-n`, `QA-n`).
`generate` indexa sola la base de conocimiento cuando está vacía o cambió.

```bash
python -m genia.cli ingest --reset                       # (opcional) reindexa data/knowledge_base/
python -m genia.cli search "consentimiento" --tipo regla --proyecto UPI -k 5   # qué recupera el RAG
python -m genia.cli generate data/historias/HU-130.md     # borrador -> salidas/HU-130/
python -m genia.cli review --dir salidas/HU-130 --decisiones data/fixtures/decisiones_HU-130_ejemplo.json
python -m genia.cli export --dir salidas/HU-130 --destino automatizacion/api/features/generados
```

- Sesión de Example Mapping real: `review --dir salidas/HU-130 --interactivo` (aceptar / editar / rechazar).
- Para historias de UI exporte a `../fw-yape-upi/features/generados`; para historias de BFF, a
  `automatizacion/api/features/generados` (se ejecutan con behave).
- Cada escenario del borrador lleva etiquetas de técnica (29119-4) y, en historias de API, `@api` (validable con la
  respuesta del BFF) o `@no-automatizable-api` (requiere BD, Redis o Temporal).
- Búsqueda con filtros de Chroma: `search "texto" --where '{"tipo": {"$in": ["regla", "keyword"]}}'`.

**Modo `mock`:** sin LLM configurado, la respuesta es **pregrabada** (`data/fixtures/mock_HU-130.json`); no mide la
calidad de un modelo real. Para otras HU arma un borrador básico. Con un LLM real:

```bash
# .env
LLM_PROVIDER=anthropic           # o azure_openai / openai
LLM_MODEL=claude-sonnet-5-5
ANTHROPIC_API_KEY=...
EMBEDDING_PROVIDER=sentence-transformers   # pip install sentence-transformers; luego ingest --reset
```

### Salidas por historia (`salidas/HU-XXXX/`)

| Archivo | Contenido |
|---|---|
| `borrador.json` / `borrador.feature` | Propuesta del modelo con metadatos (modelo, versión de prompt, contexto recuperado, tiempos, advertencias). |
| `example_map_borrador.md` | Vista para proyectar en la sesión (historia, reglas, ejemplos, preguntas, supuestos). |
| `prompt_enviado.md` | Prompt exacto enviado (auditoría y versionado). |
| `decisiones.json` | Decisión por escenario (aceptado / editado / rechazado) y respuestas a las preguntas. |
| `validado.feature` | Solo escenarios aprobados. |
| `trazabilidad.csv`, `metricas.json` | Evidencia de trazabilidad e indicadores (Tabla 7 de la tesis). |

---

## 3. Ejecutar las pruebas automatizadas de API

Los escenarios validados de la HU-130 (`automatizacion/api/features/generados/hu_130.feature`) se ejecutan con
**behave** contra la mutación `registerUpiConsent`. Solo validan la respuesta del BFF (código de estado, headers y
cuerpo); los escenarios `@no-automatizable-api` se excluyen por defecto (`behave.ini`).

```bash
# Requisitos: .env con BFF_URL y credenciales B2C (o BFF_TOKEN). Staging requiere red corporativa / VPN.
python -m utilitarios.token_b2c --info        # 1) verificar el token
behave                                        # 2) ejecutar los 15 escenarios @api
behave --tags=R3-E2                           # un escenario
behave --tags=@negativo                       # por tipo / técnica (@valores-limite, @particion-equivalencia...)
behave -f plain --no-capture                  # salida detallada
```

Resultados: consola, `reportes/api/junit/` (JUnit para CI) y `reportes/api/evidencias/<escenario>.json`
(request/response de cada escenario, sin el token: evidencia 29119-3).

**Sin VPN — BFF simulado:** para desarrollar o depurar las pruebas sin acceso a staging. Implementa el contrato
documentado y los supuestos de la HU; **no reemplaza** la ejecución contra el BFF real.

```bash
python -m automatizacion.api.mock_bff                       # terminal 1 (puerto 8085)
BFF_URL=http://localhost:8085/graphql behave                # terminal 2
```

Estructura:

```
utilitarios/
  token_b2c.py     token de acceso Azure AD B2C (credenciales por .env, caché en .cache/)
  app_id.py        appId por plataforma (Android 16 hex / iOS UUID v7) y su validación
automatizacion/api/
  bff_cliente.py   cliente GraphQL del BFF (construye la mutación según el contrato)
  mock_bff.py      BFF simulado para desarrollo
  features/
    generados/hu_130.feature   escenarios generados y validados (exportados por genia)
    steps/bff_steps.py         keywords del módulo api-bff (catálogo de la base de conocimiento)
    environment.py             hooks: estado por escenario y evidencias
behave.ini         configuración (rutas, exclusión @no-automatizable-api, JUnit)
```

---

## 4. Configurar y ejecutar las pruebas de rendimiento con k6

Instale k6 (<https://grafana.com/docs/k6/latest/set-up/install-k6/>): `winget install k6 --source winget` en Windows,
`brew install k6` en macOS. El script `rendimiento/k6/registrar_consentimiento.js` obtiene el token una vez en
`setup()` (o usa `BFF_TOKEN`), registra un consentimiento por iteración con un appId nuevo y valida HTTP 200,
`Content-Type` JSON, ausencia de errores GraphQL y `consentId` UUID.

```bash
bash rendimiento/k6/ejecutar.sh                                   # carga el .env; PERFIL=smoke
bash rendimiento/k6/ejecutar.sh -e PERFIL=carga -e RPS=20 -e DURACION=10m
bash rendimiento/k6/ejecutar.sh -e PERFIL=estres -e RPS=10 -e RPS_MAX=50
bash rendimiento/k6/ejecutar.sh -e PERFIL=picos -e VUS=20
k6 run -e BFF_URL=http://localhost:8085/graphql -e BFF_TOKEN=a.b.c rendimiento/k6/registrar_consentimiento.js  # contra el BFF simulado
```

| Variable | Defecto | Descripción |
|---|---|---|
| `PERFIL` | `smoke` | `smoke` (1 VU), `carga` (RPS constante), `estres` (escalones hasta `RPS_MAX`), `picos` (subida brusca de VUs) |
| `RPS`, `RPS_MAX` | `10`, `3×RPS` | Solicitudes por segundo (perfiles `carga` y `estres`) |
| `VUS` | `10` | Usuarios virtuales pre-asignados / base de `picos` |
| `DURACION`, `RAMPA` | `5m`, `1m` | Duración de cada meseta y de cada rampa |
| `PLATAFORMA` | `mixto` | `android`, `ios` o `mixto` (50 / 50) |
| `P95_MS`, `P99_MS`, `MAX_TASA_ERROR` | `1000`, `2000`, `0.01` | Umbrales: si se superan, k6 termina con error |
| `PAUSA_S`, `BFF_TIMEOUT` | `1`, `30s` | Think time (smoke/picos) y timeout por solicitud |
| `K6_RESUMEN` | `reportes/k6/resumen_<fecha>.json` | Resumen completo en JSON (lo define `ejecutar.sh`) |

> Los umbrales por defecto son provisionales: la HU-130 no define el SLA (pregunta Q6). El token del B2C dura
> aproximadamente 1 hora; para pruebas más largas renueve `BFF_TOKEN`. Cada iteración crea un consentimiento real
> en el ambiente: coordine con el equipo antes de correr `carga` o `estres` en staging.

---

## Alineación con ISO/IEC/IEEE 29119

| Parte | Cómo la aplica la PoC |
|---|---|
| 29119-2 (procesos) | El borrador alimenta el diseño de pruebas; la validación humana es obligatoria antes de ejecutar. |
| 29119-3 (documentación) | `trazabilidad.csv` (historia → regla → fuente → escenario → decisión) y evidencias de ejecución por escenario. |
| 29119-4 (técnicas) | Partición de equivalencia, valores límite, tabla de decisión, transición de estados; cada escenario se etiqueta con su técnica. |
| 29119-5 (keyword-driven) | Los pasos generados se comparan con el catálogo de keywords; las keywords `api-bff` están implementadas en `bff_steps.py`. |

## Base de conocimiento (`data/knowledge_base/`)

Los archivos incluidos son **datos de ejemplo**. Para el piloto reemplácelos por los reales:
`reglas_negocio/*.md` (`## RN-XXX-NNN Título`, con `> Proyecto: UPI`), `features/*.feature`,
`keywords/*.md` (`- \`paso\` | módulo | step_definition`) y `glosario.md`.

## Estructura de `genia/`

```
config.py  embeddings.py  vectorstore.py  knowledge.py  prompts.py  llm.py
generator.py  gherkin.py  review.py  historia.py  cli.py (ingest · search · embed · generate · review · export)
```

## Pruebas del propio framework

```bash
python -m unittest discover -s tests -v
```

## Limitaciones conocidas

- Con `EMBEDDING_PROVIDER=hashing` la búsqueda es léxica (n-gramas); para el piloto use embeddings semánticos.
- El borrador siempre requiere revisión humana; los controles automáticos señalan riesgos pero no garantizan corrección.
- El BFF de staging (`msupibff.stg.yape.tech`) solo es accesible desde la red corporativa / VPN.
- Los escenarios que verifican device_manager, Redis o la tabla de auditoría requieren acceso a esos sistemas y no
  se automatizan por API.
- No envíe datos personales ni de clientes al LLM: la base de conocimiento debe contener solo documentación funcional.
