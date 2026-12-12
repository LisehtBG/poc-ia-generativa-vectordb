# Contrato UPI-BFF (apartado consent)

> Proyecto: UPI
>
> Datos de ejemplo para la PoC, construidos a partir de la HU-130. Reemplazar por el contrato UPI-BFF oficial.

## RN-UPI-001 Operación de registro de consentimiento
El registro del consentimiento se realiza mediante la mutación GraphQL registerUpiConsent del BFF, con el
argumento upiCreateConsentInput. La respuesta exitosa devuelve el identificador consentId.

## RN-UPI-002 Campos del input de consentimiento
El input upiCreateConsentInput contiene exactamente los campos appId, userIdType, walletId y consentType.
No se admiten campos adicionales.

## RN-UPI-003 Valores permitidos del consentimiento
userIdType toma el valor USER_ID_WALLET, walletId toma el valor YAPE y consentType toma el valor
TERMS_AND_CONDITIONS para el consentimiento de términos y condiciones de UPI. appId corresponde al
identificador de la aplicación configurado para el canal (ver RN-UPI-005).

## RN-UPI-004 Mapeo sin transformación
El Front End solo mapea y envía los valores definidos en el contrato; no transforma, no infiere ni completa
campos por su cuenta.

## RN-UPI-005 Formato de appId por plataforma
En Android, appId es una cadena alfanumérica de máximo 16 caracteres (ejemplo: 7075378f6ac0abc5, 16 caracteres
hexadecimales en minúscula). En iOS, appId es un UUID versión 7 en mayúsculas (ejemplo:
D25117F6-9832-77C6-9AE0-0CAA42A0D51B). El appId es el identificador del dispositivo celular. El Front End envía el appId del dispositivo sin
modificarlo; la validación del formato la realiza el BFF.

## RN-UPI-006 Respuesta del registro de consentimiento
La respuesta exitosa de la mutación registerUpiConsent devuelve data.registerUpiConsent.consentId con un
identificador en formato UUID.

## RN-UPI-007 Error por formato inválido de appId
Si appId no cumple el formato de su plataforma, el BFF responde con status 400 y title "Constraint Violation",
con una violación en el campo registerConsent.consentDto.appId y el mensaje "Invalid appId format". No se genera
consentId.

## RN-UPI-008 Endpoint y autenticación del BFF UPI
La mutación registerUpiConsent se envía por HTTP POST al endpoint GraphQL del BFF UPI
(staging: https://msupibff.stg.yape.tech/graphql) con el header Authorization: Bearer <token>. El token se obtiene
del Azure AD B2C de Yape (política B2C_1A_yape_personas_unlock_mobile) con las credenciales del yapero. Sin token
o con un token inválido el BFF no registra el consentimiento.

## RN-UPI-009 Persistencia del consentimiento
Al registrar el consentimiento, el BFF lo guarda en la base de datos device_manager y en Redis, porque es el inicio
del onboarding UPI.

## RN-UPI-010 Auditoría del consentimiento
Cada registro de consentimiento genera un registro en la tabla de auditoría.

## RN-UPI-011 Consentimientos históricos
Un yapero puede tener múltiples consentimientos históricos: cada registro genera un consentId nuevo. Solo el último
consentimiento es el usado para el onboarding activo.

