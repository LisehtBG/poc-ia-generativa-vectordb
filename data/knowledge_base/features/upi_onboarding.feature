# language: es
@upi @onboarding
Característica: Onboarding UPI

  Escenario: El yapero visualiza los términos y condiciones de UPI
    Dado el yapero "<usuario1>" inició el flujo de onboarding UPI
    Cuando el yapero llega a la pantalla "Términos y condiciones UPI"
    Entonces se muestra la pantalla "Términos y condiciones UPI"
    Y el botón "Continuar" está deshabilitado

  Escenario: Error del BFF al consultar el estado del onboarding
    Dado el yapero "<usuario1>" inició el flujo de onboarding UPI
    Y el BFF responde a la operación "getUpiOnboardingStatus" con el código HTTP "500"
    Cuando el yapero llega a la pantalla "Inicio UPI"
    Entonces se muestra el mensaje de error "<mensaje_error_controlado>"
    Y el flujo UPI no continúa
