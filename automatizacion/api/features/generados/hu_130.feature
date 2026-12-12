# language: es
@HU-130 @generado-ia
Característica: Crear Api para registrar el consentimiento del yapero en base de datos
  Como usuario
  quiero implementar el BFF encargado de registrar el consentimiento del yapero en base de datos
  para dejar trazabilidad explícita de que el yapero aceptó

  Regla: R1 - Con un token válido y un input conforme al contrato, el BFF registra el consentimiento y devuelve un consentId en formato UUID

    @R1-E1 @positivo @particion-equivalencia @api
    Escenario: Registro exitoso desde Android
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces el código de estado HTTP es "200"
      Y el header "Content-Type" de la respuesta contiene "application/json"
      Y la respuesta no contiene errores GraphQL
      Y la respuesta contiene un consentId con formato UUID

    @R1-E2 @positivo @particion-equivalencia @api
    Escenario: Registro exitoso desde iOS
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "iOS" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces el código de estado HTTP es "200"
      Y el header "Content-Type" de la respuesta contiene "application/json"
      Y la respuesta no contiene errores GraphQL
      Y la respuesta contiene un consentId con formato UUID

    @R1-E3 @negativo @particion-equivalencia @api
    Escenario: Sin token de acceso no se registra el consentimiento
      Dado no se envía el token de acceso
      Y el dispositivo "Android" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la solicitud es rechazada por falta de autorización
      Y la respuesta no contiene consentId

    @R1-E4 @negativo @adivinacion-errores @api
    Escenario: Con un token inválido no se registra el consentimiento
      Dado se envía el token de acceso "token-invalido"
      Y el dispositivo "Android" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la solicitud es rechazada por falta de autorización
      Y la respuesta no contiene consentId

  Regla: R2 - El input upiCreateConsentInput solo acepta los campos y valores del contrato (USER_ID_WALLET, YAPE, TERMS_AND_CONDITIONS)

    @R2-E1 @negativo @particion-equivalencia @api
    Escenario: userIdType con un valor fuera del contrato
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Y el input de consentimiento tiene el campo "userIdType" con el valor "VALOR_INVALIDO"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene errores GraphQL
      Y la respuesta no contiene consentId

    @R2-E2 @negativo @particion-equivalencia @api
    Escenario: walletId con un valor fuera del contrato
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Y el input de consentimiento tiene el campo "walletId" con el valor "VALOR_INVALIDO"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene errores GraphQL
      Y la respuesta no contiene consentId

    @R2-E3 @negativo @particion-equivalencia @api
    Escenario: consentType con un valor fuera del contrato
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Y el input de consentimiento tiene el campo "consentType" con el valor "VALOR_INVALIDO"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene errores GraphQL
      Y la respuesta no contiene consentId

    @R2-E4 @negativo @particion-equivalencia @api
    Escenario: Input sin el campo appId
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el input de consentimiento no tiene el campo "appId"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene errores GraphQL
      Y la respuesta no contiene consentId

  Regla: R3 - Si el appId no cumple el formato de su plataforma, el BFF responde status 400 'Constraint Violation' (Invalid appId format) y no genera consentId

    @R3-E1 @limite @valores-limite @api
    Escenario: Android: appId de 16 caracteres (máximo permitido)
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo tiene el appId "7075378f6ac0abc5"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces el código de estado HTTP es "200"
      Y el header "Content-Type" de la respuesta contiene "application/json"
      Y la respuesta no contiene errores GraphQL
      Y la respuesta contiene un consentId con formato UUID

    @R3-E2 @limite @valores-limite @api
    Escenario: Android: appId de 17 caracteres (supera el máximo)
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo tiene el appId "7075378f6ac0abc5a"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta tiene status "400" y title "Constraint Violation"
      Y la respuesta contiene la violación del campo "registerConsent.consentDto.appId" con el mensaje "Invalid appId format"
      Y la respuesta no contiene consentId

    @R3-E3 @negativo @particion-equivalencia @api
    Escenario: Android: appId con caracteres no alfanuméricos
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo tiene el appId "7075378f-6ac0_ab"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta tiene status "400" y title "Constraint Violation"
      Y la respuesta contiene la violación del campo "registerConsent.consentDto.appId" con el mensaje "Invalid appId format"
      Y la respuesta no contiene consentId

    @R3-E4 @negativo @particion-equivalencia @api
    Escenario: iOS: appId UUID que no es versión 7
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo tiene el appId "9150C631-6E0F-4C3B-AFC1-23B103E8CFF7"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta tiene status "400" y title "Constraint Violation"
      Y la respuesta contiene la violación del campo "registerConsent.consentDto.appId" con el mensaje "Invalid appId format"
      Y la respuesta no contiene consentId

    @R3-E5 @limite @valores-limite @api
    Escenario: appId vacío
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo tiene el appId ""
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta tiene status "400" y title "Constraint Violation"
      Y la respuesta contiene la violación del campo "registerConsent.consentDto.appId" con el mensaje "Invalid appId format"
      Y la respuesta no contiene consentId

  Regla: R4 - Un yapero puede registrar múltiples consentimientos: cada registro genera un consentId nuevo y solo el último se usa en el onboarding activo

    @R4-E1 @positivo @transicion-estados @api
    Escenario: Un segundo registro genera un consentId distinto
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Y el yapero registró previamente un consentimiento
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces el código de estado HTTP es "200"
      Y el header "Content-Type" de la respuesta contiene "application/json"
      Y la respuesta no contiene errores GraphQL
      Y la respuesta contiene un consentId con formato UUID
      Y el consentId es distinto al del consentimiento anterior

    @R4-E3 @negativo @transicion-estados @api
    Escenario: Tras un registro previo, un intento con appId inválido no genera un nuevo consentId
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Y el yapero registró previamente un consentimiento
      Y el dispositivo tiene el appId "7075378f6ac0abc5a"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta tiene status "400" y title "Constraint Violation"
      Y la respuesta no contiene consentId

    @R4-E2 @positivo @transicion-estados @no-automatizable-api
    Escenario: Solo el último consentimiento se usa en el onboarding activo
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Y el yapero registró previamente un consentimiento
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene un consentId con formato UUID
      Y el último consentimiento del yapero es el usado en el onboarding activo

  Regla: R5 - El consentimiento registrado queda persistido en la BD device_manager y en Redis, como inicio del onboarding

    @R5-E1 @positivo @escenario @no-automatizable-api
    Escenario: El consentimiento queda registrado en device_manager
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene un consentId con formato UUID
      Y el consentimiento se registra en la BD "device_manager" con el consentId de la respuesta

    @R5-E2 @positivo @escenario @no-automatizable-api
    Escenario: El consentimiento queda registrado en Redis
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene un consentId con formato UUID
      Y el registro en REDIS "<clave_onboarding_upi>" existe

    @R5-E3 @negativo @particion-equivalencia @no-automatizable-api
    Escenario: Con appId inválido no se crea el registro en Redis
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo tiene el appId "7075378f6ac0abc5a"
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta no contiene consentId
      Y el registro en REDIS "<clave_onboarding_upi>" no existe

  Regla: R6 - Cada registro de consentimiento ingesta un evento en la tabla de auditoría

    @R6-E1 @positivo @escenario @no-automatizable-api
    Escenario: El registro exitoso genera un evento de auditoría
      Dado el yapero "<usuario1>" tiene un token de acceso válido
      Y el dispositivo "Android" tiene un appId válido
      Cuando se envía la mutación "registerUpiConsent" al BFF
      Entonces la respuesta contiene un consentId con formato UUID
      Y se registra un evento en la tabla de auditoría de consentimientos
