// Utilidades compartidas: appId por plataforma, mutación registerUpiConsent y token B2C.
// Replican las reglas de utilitarios/app_id.py y utilitarios/token_b2c.py (HU-130, RN-UPI-005/008).
import http from 'k6/http';
import crypto from 'k6/crypto';
import { B2C, BFF_TOKEN, APP_ID_FIJO } from './config.js';

const hex = (n) => crypto.hexEncode(crypto.randomBytes(n));

// UUID v4 (para extension_request_id / extension_uuid)
export function uuidv4() {
  const b = new Uint8Array(crypto.randomBytes(16));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

// UUID v7 (RFC 9562): 48 bits de timestamp en ms + aleatorio
export function uuidv7() {
  const b = new Uint8Array(crypto.randomBytes(16));
  let ms = Date.now();
  for (let i = 5; i >= 0; i--) { b[i] = ms % 256; ms = Math.floor(ms / 256); }
  b[6] = (b[6] & 0x0f) | 0x70;
  b[8] = (b[8] & 0x3f) | 0x80;
  const h = Array.from(b, (x) => x.toString(16).padStart(2, '0')).join('');
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}`;
}

// Android: 16 hexadecimales en minúscula (7075378f6ac0abc5). iOS: UUID v7 en mayúsculas.
export function generarAppId(plataforma) {
  if (APP_ID_FIJO[plataforma]) return APP_ID_FIJO[plataforma];
  return plataforma === 'ios' ? uuidv7().toUpperCase() : hex(8);
}

export function mutacionConsentimiento(appId) {
  return 'mutation { registerUpiConsent(upiCreateConsentInput: { ' +
    `appId: ${JSON.stringify(appId)}, userIdType: USER_ID_WALLET, walletId: YAPE, consentType: TERMS_AND_CONDITIONS` +
    ' }) { consentId } }';
}

function fechaIso() {
  const d = new Date();
  const off = -d.getTimezoneOffset();
  const pad = (n, l = 2) => String(Math.abs(n)).padStart(l, '0');
  const local = new Date(d.getTime() + off * 60000).toISOString().replace('Z', '');
  return `${local}${off >= 0 ? '+' : '-'}${pad(Math.floor(Math.abs(off) / 60))}${pad(Math.abs(off) % 60)}`;
}

// Token Bearer: BFF_TOKEN si existe; si no, se pide al B2C (una vez, en setup()).
export function obtenerToken() {
  if (BFF_TOKEN) return BFF_TOKEN;
  for (const [k, v] of Object.entries({ B2C_TOKEN_URL: B2C.url, B2C_CLIENT_ID: B2C.clientId,
    B2C_SUBSCRIPTION_KEY: B2C.subscriptionKey, B2C_USERNAME: B2C.username, B2C_PASSWORD: B2C.password })) {
    if (!v) throw new Error(`Falta ${k} (o defina BFF_TOKEN). Ver .env.example.`);
  }
  const params = {
    extension_xchannel: B2C.xchannel, extension_appCode: B2C.appCode,
    extension_subscription_key: B2C.subscriptionKey,
    extension_uuid: B2C.deviceUuid || uuidv4().toUpperCase(),
    extension_request_id: uuidv4(), extension_request_date: fechaIso(), extension_callerName: B2C.callerName,
  };
  const qs = Object.entries(params).map(([k, v]) => `${k}=${encodeURIComponent(v)}`).join('&');
  const res = http.post(`${B2C.url}?${qs}`, {
    client_id: B2C.clientId, scope: `openid ${B2C.clientId}`, username: B2C.username, password: B2C.password,
    grant_type: 'password', response_type: 'id_token', code_challenge_method: 'S256',
  }, { tags: { name: 'b2c_token' } });
  if (res.status !== 200) throw new Error(`El B2C respondió HTTP ${res.status}: ${String(res.body).slice(0, 300)}`);
  const cuerpo = res.json();
  const campo = B2C.campo || (cuerpo.access_token ? 'access_token' : 'id_token');
  if (!cuerpo[campo]) throw new Error('La respuesta del B2C no trae token.');
  return cuerpo[campo];
}
