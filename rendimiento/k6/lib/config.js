// Configuración de las pruebas de rendimiento del BFF UPI.
// Todos los parámetros se leen de variables de entorno (k6 -e NOMBRE=valor, o el .env vía ejecutar.sh).

const env = (nombre, defecto) => (__ENV[nombre] !== undefined && __ENV[nombre] !== '' ? __ENV[nombre] : defecto);

export const BFF_URL = env('BFF_URL', 'https://msupibff.stg.yape.tech/graphql');
export const PLATAFORMA = env('PLATAFORMA', 'mixto').toLowerCase(); // android | ios | mixto
export const PERFIL = env('PERFIL', 'smoke').toLowerCase(); // smoke | carga | estres | picos
export const TIMEOUT = env('BFF_TIMEOUT', '30s');
export const PAUSA_S = Number(env('PAUSA_S', '1')); // think time entre iteraciones (perfiles por VUs)

// Umbrales (criterios de aceptación de rendimiento; ver pregunta Q6 de la HU-130)
export const P95_MS = Number(env('P95_MS', '1000'));
export const P99_MS = Number(env('P99_MS', '2000'));
export const MAX_TASA_ERROR = Number(env('MAX_TASA_ERROR', '0.01'));

// Carga
const VUS = Number(env('VUS', '10'));
const DURACION = env('DURACION', '5m');
const RAMPA = env('RAMPA', '1m');
const RPS = Number(env('RPS', '10'));
const RPS_MAX = Number(env('RPS_MAX', String(RPS * 3)));

export const PERFILES = {
  // humo: verifica que el script y el entorno funcionan
  smoke: { executor: 'constant-vus', vus: 1, duration: env('DURACION', '1m') },
  // carga: tasa constante de solicitudes por segundo (RPS) durante DURACION, tras una rampa
  carga: {
    executor: 'ramping-arrival-rate', startRate: 1, timeUnit: '1s',
    preAllocatedVUs: VUS, maxVUs: VUS * 5,
    stages: [{ target: RPS, duration: RAMPA }, { target: RPS, duration: DURACION }, { target: 0, duration: '30s' }],
  },
  // estrés: sube por escalones hasta RPS_MAX para encontrar el punto de quiebre
  estres: {
    executor: 'ramping-arrival-rate', startRate: 1, timeUnit: '1s',
    preAllocatedVUs: VUS, maxVUs: VUS * 10,
    stages: [
      { target: RPS, duration: RAMPA }, { target: RPS, duration: DURACION },
      { target: Math.round((RPS + RPS_MAX) / 2), duration: RAMPA }, { target: Math.round((RPS + RPS_MAX) / 2), duration: DURACION },
      { target: RPS_MAX, duration: RAMPA }, { target: RPS_MAX, duration: DURACION },
      { target: 0, duration: '1m' },
    ],
  },
  // picos: subida brusca de usuarios concurrentes
  picos: {
    executor: 'ramping-vus', startVUs: 0,
    stages: [{ target: VUS, duration: '30s' }, { target: VUS * 5, duration: '10s' }, { target: VUS * 5, duration: '1m' },
      { target: VUS, duration: '10s' }, { target: 0, duration: '30s' }],
  },
};

export const B2C = {
  url: env('B2C_TOKEN_URL', ''),
  clientId: env('B2C_CLIENT_ID', ''),
  subscriptionKey: env('B2C_SUBSCRIPTION_KEY', ''),
  username: env('B2C_USERNAME', ''),
  password: env('B2C_PASSWORD', ''),
  deviceUuid: env('B2C_DEVICE_UUID', ''),
  appCode: env('B2C_APP_CODE', 'YP'),
  xchannel: env('B2C_XCHANNEL', '1'),
  callerName: env('B2C_CALLER_NAME', 'yapeapp'),
  campo: env('B2C_TOKEN_CAMPO', ''),
};
export const BFF_TOKEN = env('BFF_TOKEN', '');
export const APP_ID_FIJO = { android: env('APP_ID_ANDROID', ''), ios: env('APP_ID_IOS', '') };
