# Notas de avance

## 2026-12-12 – Automatización de API y rendimiento del BFF UPI (HU-130)

### Qué se hizo
- **Conexión a la UI de ChromaDB:** las variables de CORS del `docker-compose.yml` eran de Chroma 0.x; en Chroma 1.x
  la variable es `CHROMA_CORS_ALLOW_ORIGINS`. La UI (`localhost:8090`) necesita zoom al 80 % para mostrar la lista de
  colecciones.
- **CLI de genia:** `ingest` muestra dónde escribe (servidor o embebido); nuevos `embed` (vector para la UI) y filtros
  `--proyecto` / `--where` en `search`; se agregó `.env.example`.
- **Generación de casos (HU-130 versión BFF):** se ampliaron la base de conocimiento (RN-UPI-008..011) y el catálogo de
  keywords (módulo `api-bff`). El prompt (v1.2.0) pide etiquetar cada escenario como `@api` o `@no-automatizable-api`.
- **Utilitarios:** token Azure AD B2C (`utilitarios/token_b2c.py`) y appId por plataforma (`utilitarios/app_id.py`).
- **Pruebas de API:** behave sobre el `.feature` validado (`automatizacion/api/`), BFF simulado para trabajar sin VPN.
- **Rendimiento:** k6 con perfiles smoke / carga / estrés / picos configurables por variables de entorno.
- **Tests del framework:** se corrigieron 2 tests que dependían de `HU-1922.md` y `mock_HU-1922.json` (borrado y nunca
  subido, respectivamente); ahora usan sus propios datos en `tests/fixtures/`. Se agregaron 13 tests de utilitarios.

### Indicadores de la HU-130 (modo mock)
| Indicador | Valor |
|---|---|
| Escenarios generados | 21 (6 reglas, 6 preguntas) |
| Aceptados / editados / rechazados | 20 / 0 / 1 (R6-E2: supuesto sin sustento en la HU) |
| Aprovechamiento IA | 95,2 % |
| Reutilización de keywords | 99,2 % (1 keyword nueva, del escenario rechazado) |
| Automatizables por API | 15 de 20 validados |

> El borrador del modo mock fue redactado como respuesta pregrabada (no hay LLM configurado). Para medir la calidad
> del modelo hay que regenerar con `LLM_PROVIDER=anthropic` (u otro) y comparar.

### Casos automatizados (15, `@api`)
| Regla | Escenarios |
|---|---|
| R1 Registro exitoso y autorización | R1-E1 Android, R1-E2 iOS, R1-E3 sin token, R1-E4 token inválido |
| R2 Input según contrato | R2-E1 userIdType, R2-E2 walletId, R2-E3 consentType fuera del contrato, R2-E4 sin appId |
| R3 Formato de appId | R3-E1 16 caracteres (límite válido), R3-E2 17 caracteres, R3-E3 no alfanumérico, R3-E4 UUID no v7, R3-E5 vacío |
| R4 Consentimientos históricos | R4-E1 segundo registro con consentId distinto, R4-E3 intento inválido tras un registro previo |

Dependencias consideradas: R4-E1 y R4-E3 registran primero un consentimiento válido (paso
"el yapero registró previamente un consentimiento") y fallan con un mensaje claro si no hay token o appId.

### Casos excluidos (`@no-automatizable-api`)
| Escenario | Motivo |
|---|---|
| R4-E2 Solo el último consentimiento se usa en el onboarding activo | Requiere consultar device_manager |
| R5-E1 Registro en device_manager | Requiere acceso a la BD |
| R5-E2 Registro en Redis | Requiere acceso a Redis (clave no definida, Q5) |
| R5-E3 Sin registro en Redis ante appId inválido | Requiere acceso a Redis |
| R6-E1 Evento en la tabla de auditoría | Requiere acceso a la BD de auditoría |
| R6-E2 (rechazado en la revisión) | Supuesto no sustentado en la HU |

### Ejecuciones
| Qué | Resultado |
|---|---|
| Token B2C real (`token_b2c --info`) | OK: devuelve `access_token` e `id_token` (expira en ~1 h) |
| behave contra el BFF de staging | **No ejecutado:** `msupibff.stg.yape.tech` no es accesible desde internet (proxy: `Tunnel connection failed: 502`). Requiere VPN / red corporativa |
| behave contra el BFF simulado con el token real | 15 pasados, 0 fallidos, 5 excluidos |
| behave con token roto (control) | 13 fallan, solo pasan R1-E3 y R1-E4 (esperado) |
| k6 smoke contra el simulado | 25 solicitudes, 0 % error, umbrales OK |
| k6 carga (50 RPS, 20 s) contra el simulado, token real en `setup()` | 1.877 registros, 0 % error, p95 1,1 ms |
| k6 con token inválido (control) | 100 % error, umbrales `checks` y `consentimiento_errores` en FALLA (esperado) |
| `python -m unittest` | 25 tests OK |

Errores encontrados y corregidos durante la ejecución:
- Los casos R2 aceptaban cualquier error y pasaban también con un token inválido; ahora exigen un error de validación
  y no de autorización.
- El cliente mostraba un traceback sin explicación si no había conexión; ahora indica revisar la VPN o `BFF_URL`.
- k6 no crea carpetas para el resumen JSON y enviaba estadísticas de uso; `ejecutar.sh` define `K6_RESUMEN` y
  `K6_NO_USAGE_REPORT`.

### Pendientes
1. Ejecutar `behave` y `k6 smoke` contra staging desde la red corporativa y registrar los resultados.
2. Responder las preguntas Q1–Q6 con el equipo BFF (código HTTP del error de formato, respuesta sin token, regla exacta
   de appId Android/iOS, clave de Redis y tabla de auditoría, SLA de rendimiento).
3. Fijar los umbrales de k6 cuando exista el SLA (Q6).
4. Regenerar el borrador con un LLM real para medir su calidad frente al modo mock.
5. Automatizar R4-E2, R5 y R6 cuando haya acceso de lectura a device_manager, Redis y auditoría.
6. Configurar `.gitmodules` de `chromadb-ui` o quitarlo del repo (hoy es un submódulo sin URL).
7. Borrar el archivo `=0.5` de la raíz (salida accidental de `pip install chromadb>=0.5` sin comillas).

### Seguridad
- Las credenciales del B2C se pasaron por chat. No se guardaron en el repositorio: se leen de `.env` (ignorado por git).
  Se recomienda rotar la contraseña y la subscription key del usuario de pruebas.
