// Prueba de rendimiento: mutación registerUpiConsent del BFF UPI (HU-130).
//
// Ejemplos (desde la raíz del repositorio):
//   k6 run rendimiento/k6/registrar_consentimiento.js                         # PERFIL=smoke
//   k6 run -e PERFIL=carga -e RPS=20 -e DURACION=10m rendimiento/k6/registrar_consentimiento.js
//   bash rendimiento/k6/ejecutar.sh -e PERFIL=estres                           # carga el .env
//
// Cada iteración registra un consentimiento con un appId nuevo (Android/iOS según PLATAFORMA) y valida
// el código de estado, el header Content-Type, la ausencia de errores GraphQL y el consentId (UUID).
import http from 'k6/http';
import { check, sleep } from 'k6';
import { Rate, Trend, Counter } from 'k6/metrics';
import { BFF_URL, PLATAFORMA, PERFIL, PERFILES, TIMEOUT, PAUSA_S, P95_MS, P99_MS, MAX_TASA_ERROR } from './lib/config.js';
import { generarAppId, mutacionConsentimiento, obtenerToken } from './lib/upi.js';

const UUID = /^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$/;

const errores = new Rate('consentimiento_errores');
const duracion = new Trend('consentimiento_duracion', true);
const registrados = new Counter('consentimientos_registrados');

if (!PERFILES[PERFIL]) throw new Error(`PERFIL no válido: ${PERFIL} (use ${Object.keys(PERFILES).join(', ')})`);

export const options = {
  scenarios: { registrar_consentimiento: PERFILES[PERFIL] },
  thresholds: {
    'http_req_duration{name:registerUpiConsent}': [`p(95)<${P95_MS}`, `p(99)<${P99_MS}`],
    consentimiento_errores: [`rate<${MAX_TASA_ERROR}`],
    checks: [`rate>${1 - MAX_TASA_ERROR}`],
  },
  summaryTrendStats: ['avg', 'min', 'med', 'p(90)', 'p(95)', 'p(99)', 'max'],
};

export function setup() {
  return { token: obtenerToken() };
}

function plataforma() {
  if (PLATAFORMA === 'android' || PLATAFORMA === 'ios') return PLATAFORMA;
  return Math.random() < 0.5 ? 'android' : 'ios';
}

export default function (datos) {
  const p = plataforma();
  const res = http.post(BFF_URL, JSON.stringify({ query: mutacionConsentimiento(generarAppId(p)) }), {
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', Authorization: `Bearer ${datos.token}` },
    timeout: TIMEOUT,
    tags: { name: 'registerUpiConsent', plataforma: p },
  });
  let cuerpo = null;
  try { cuerpo = res.json(); } catch (e) { cuerpo = null; }
  const consentId = cuerpo && cuerpo.data && cuerpo.data.registerUpiConsent && cuerpo.data.registerUpiConsent.consentId;
  const ok = check(res, {
    'HTTP 200': (r) => r.status === 200,
    'Content-Type JSON': (r) => String(r.headers['Content-Type'] || '').includes('application/json'),
    'sin errores GraphQL': () => !!cuerpo && !(cuerpo.errors && cuerpo.errors.length),
    'consentId UUID': () => !!consentId && UUID.test(consentId),
  });
  errores.add(!ok);
  duracion.add(res.timings.duration, { plataforma: p });
  if (ok) registrados.add(1);
  if (PERFIL === 'smoke' || PERFIL === 'picos') sleep(PAUSA_S);
}

export function handleSummary(data) {
  // K6_RESUMEN: archivo JSON con el resumen completo (la carpeta debe existir; ejecutar.sh la crea)
  const salida = { stdout: textSummary(data) };
  if (__ENV.K6_RESUMEN) salida[__ENV.K6_RESUMEN] = JSON.stringify(data, null, 2);
  return salida;
}

// Resumen breve en consola sin depender de jslib remoto (la red puede no permitirlo).
function textSummary(data) {
  const m = data.metrics;
  const d = m['http_req_duration{name:registerUpiConsent}'] || m.http_req_duration;
  const v = (x) => (x === undefined ? '-' : Number(x).toFixed(1));
  const lineas = [
    '', `== registerUpiConsent | perfil ${PERFIL} | ${BFF_URL}`,
    `solicitudes: ${m.http_reqs ? m.http_reqs.values.count : 0} | registrados: ${m.consentimientos_registrados ? m.consentimientos_registrados.values.count : 0}`,
    `tasa de error: ${m.consentimiento_errores ? (m.consentimiento_errores.values.rate * 100).toFixed(2) : '-'} %`,
    d ? `duración ms -> avg ${v(d.values.avg)} | p90 ${v(d.values['p(90)'])} | p95 ${v(d.values['p(95)'])} | p99 ${v(d.values['p(99)'])} | max ${v(d.values.max)}` : '',
    'umbrales: ' + Object.entries(data.metrics).flatMap(([k, mm]) => Object.entries(mm.thresholds || {})
      .map(([t, r]) => `${k} ${t} ${r.ok ? 'OK' : 'FALLA'}`)).join(' | '),
    '',
  ];
  return lineas.join('\n');
}
