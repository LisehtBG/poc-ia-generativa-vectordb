# Catálogo de palabras clave (steps) implementadas en fw-yape-upi

> Formato: - `paso` | módulo | step definition (Ruby). Datos de ejemplo para la PoC; generar desde
> `features/step_definitions` del repositorio real.

- `el usuario "{usuario}" ha iniciado sesión en Yape` | autenticacion | step_definitions/login_steps.rb
- `el usuario "{usuario}" tiene saldo disponible de "{monto}"` | cuentas | step_definitions/cuentas_steps.rb
- `el destinatario "{destinatario}" está afiliado a Yape` | contactos | step_definitions/contactos_steps.rb
- `el servicio de yapeo responde con "{codigo}"` | mock | step_definitions/mock_steps.rb
- `el servicio de yapeo no responde dentro de "{segundos}" segundos` | mock | step_definitions/mock_steps.rb
- `el usuario realiza un yapeo de "{monto}" al destinatario "{destinatario}"` | yapeo | step_definitions/yapeo_steps.rb
- `el usuario realiza un pago con QR de "{monto}" al destinatario "{destinatario}"` | qr | step_definitions/qr_steps.rb
- `el usuario realiza un yapeo a número de "{monto}" al celular "{celular}"` | yapeo | step_definitions/yapeo_steps.rb
- `el usuario realiza una recarga de "{monto}" al número "{celular}" del operador "{operador}"` | recargas | step_definitions/recargas_steps.rb
- `el usuario cierra la aplicación y vuelve a ingresar` | app | step_definitions/app_steps.rb
- `el usuario consulta el listado de movimientos` | movimientos | step_definitions/movimientos_steps.rb
- `el usuario selecciona la opción "{opcion}"` | ui | step_definitions/ui_steps.rb
- `transcurren "{minutos}" minutos` | utilitarios | step_definitions/reloj_steps.rb
- `se muestra la pantalla de carga` | ui | step_definitions/ui_steps.rb
- `se muestra la alerta "{titulo}"` | ui | step_definitions/ui_steps.rb
- `no se muestra la alerta "{titulo}"` | ui | step_definitions/ui_steps.rb
- `se muestra la pantalla de constancia "{titulo}"` | ui | step_definitions/ui_steps.rb
- `se muestra el home` | ui | step_definitions/ui_steps.rb
- `se muestra el mensaje de error "{mensaje}"` | ui | step_definitions/ui_steps.rb
- `el movimiento de "{monto}" se visualiza en el listado de movimientos` | movimientos | step_definitions/movimientos_steps.rb
- `el movimiento de "{monto}" no se visualiza en el listado de movimientos` | movimientos | step_definitions/movimientos_steps.rb
- `el registro en REDIS "{clave}" existe` | redis | step_definitions/redis_steps.rb
- `el registro en REDIS "{clave}" no existe` | redis | step_definitions/redis_steps.rb
- `el yapeo se registra en COSMOS con estado "{estado}"` | cosmos | step_definitions/cosmos_steps.rb
- `el saldo disponible es "{monto}"` | cuentas | step_definitions/cuentas_steps.rb

## Módulo UPI (Front End + interceptor de llamadas al BFF)
- `el yapero "{usuario}" inició el flujo de onboarding UPI` | upi | step_definitions/upi_steps.rb
- `el yapero llega a la pantalla "{pantalla}"` | upi | step_definitions/upi_steps.rb
- `el yapero acepta los términos y condiciones de UPI` | upi | step_definitions/upi_steps.rb
- `el yapero no acepta los términos y condiciones de UPI` | upi | step_definitions/upi_steps.rb
- `el yapero presiona el botón "{boton}"` | ui | step_definitions/ui_steps.rb
- `el botón "{boton}" está deshabilitado` | ui | step_definitions/ui_steps.rb
- `se muestra la pantalla "{pantalla}"` | ui | step_definitions/ui_steps.rb
- `se muestra el indicador de carga` | ui | step_definitions/ui_steps.rb
- `no se muestra el indicador de carga` | ui | step_definitions/ui_steps.rb
- `el BFF responde a la operación "{operacion}" con el código HTTP "{codigo}"` | mock_bff | step_definitions/bff_mock_steps.rb
- `el BFF responde a la operación "{operacion}" con el consentId "{consentId}"` | mock_bff | step_definitions/bff_mock_steps.rb
- `el BFF no responde a la operación "{operacion}" dentro de "{segundos}" segundos` | mock_bff | step_definitions/bff_mock_steps.rb
- `se envía al BFF la operación "{operacion}"` | interceptor_bff | step_definitions/bff_interceptor_steps.rb
- `no se envía al BFF la operación "{operacion}"` | interceptor_bff | step_definitions/bff_interceptor_steps.rb
- `la operación "{operacion}" se envía "{veces}" vez al BFF` | interceptor_bff | step_definitions/bff_interceptor_steps.rb
- `el input de "{operacion}" contiene exactamente los campos "{campos}"` | interceptor_bff | step_definitions/bff_interceptor_steps.rb
- `el campo "{campo}" del input de "{operacion}" tiene el valor "{valor}"` | interceptor_bff | step_definitions/bff_interceptor_steps.rb
- `el flujo UPI continúa al paso "{paso}"` | upi | step_definitions/upi_steps.rb
- `el flujo UPI no continúa` | upi | step_definitions/upi_steps.rb

## Módulo API BFF UPI (automatizado en este repositorio con behave)
- `el yapero "{usuario}" tiene un token de acceso válido` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `no se envía el token de acceso` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `se envía el token de acceso "{token}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el dispositivo "{plataforma}" tiene un appId válido` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el dispositivo tiene el appId "{appId}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el input de consentimiento tiene el campo "{campo}" con el valor "{valor}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el input de consentimiento no tiene el campo "{campo}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el yapero registró previamente un consentimiento` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `se envía la mutación "registerUpiConsent" al BFF` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el código de estado HTTP es "{codigo}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el header "{header}" de la respuesta contiene "{valor}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la respuesta contiene un consentId con formato UUID` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la respuesta no contiene consentId` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la respuesta no contiene errores GraphQL` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la respuesta contiene errores GraphQL` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la respuesta tiene status "{status}" y title "{title}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la respuesta contiene la violación del campo "{campo}" con el mensaje "{mensaje}"` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `la solicitud es rechazada por falta de autorización` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el consentId es distinto al del consentimiento anterior` | api-bff | automatizacion/api/features/steps/bff_steps.py
- `el tiempo de respuesta es menor a "{milisegundos}" milisegundos` | api-bff | automatizacion/api/features/steps/bff_steps.py

## Módulo verificación interna UPI (requiere acceso a BD / Redis; fuera de las pruebas de API)
- `el consentimiento se registra en la BD "device_manager" con el consentId de la respuesta` | device-manager | (pendiente)
- `se registra un evento en la tabla de auditoría de consentimientos` | auditoria | (pendiente)
- `el último consentimiento del yapero es el usado en el onboarding activo` | device-manager | (pendiente)

