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
En Android, appId es una cadena alfanumérica de máximo 16 caracteres. En iOS, appId es un UUID versión 7.
El appId es el identificador del dispositivo celular. El Front End envía el appId del dispositivo sin
modificarlo; la validación del formato la realiza el BFF.

## RN-UPI-006 Respuesta del registro de consentimiento
La respuesta exitosa de la mutación registerUpiConsent devuelve data.registerUpiConsent.consentId con un
identificador en formato UUID.

## RN-UPI-007 Error por formato inválido de appId
Si appId no cumple el formato de su plataforma, el BFF responde con status 400 y title "Constraint Violation",
con una violación en el campo registerConsent.consentDto.appId y el mensaje "Invalid appId format". No se genera
consentId.
