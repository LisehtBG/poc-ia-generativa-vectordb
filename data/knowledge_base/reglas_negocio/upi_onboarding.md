# Onboarding UPI

> Proyecto: UPI

## RN-UPI-010 Aceptación explícita de términos y condiciones
El yapero debe aceptar explícitamente los términos y condiciones de UPI antes de continuar el onboarding.
Sin aceptación, el botón Continuar no habilita el avance y no se registra consentimiento.

## RN-UPI-011 Secuencia del onboarding
El onboarding UPI avanza paso a paso; un paso solo continúa cuando el paso anterior se completó con éxito
en el backend.

## RN-UPI-012 Registro de consentimiento por intento
El consentimiento puede registrarse varias veces en un mismo flujo: si el yapero sale del flujo y vuelve a
ingresar, o si el registro anterior terminó en timeout o error, se permite un nuevo envío que genera un nuevo
consentId. Dentro de un mismo intento no se envía más de un registro.
