# language: es
@yapeo
Característica: Yapeo a contacto

  Regla: RN-YP-003 Constancia de yapeo
    Escenario: Yapeo exitoso a un contacto
      Dado el usuario "<usuario1>" ha iniciado sesión en Yape
      Y el usuario "<usuario1>" tiene saldo disponible de "S/ 100"
      Cuando el usuario realiza un yapeo de "S/ 10" al destinatario "<usuario2>"
      Entonces se muestra la pantalla de constancia "¡Yapeaste!"
      Y el movimiento de "S/ 10" se visualiza en el listado de movimientos

  Regla: RN-ER-002 Error controlado
    Escenario: Yapeo con saldo insuficiente
      Dado el usuario "<usuario1>" ha iniciado sesión en Yape
      Y el usuario "<usuario1>" tiene saldo disponible de "S/ 5"
      Y el servicio de yapeo responde con "SALDO_INSUFICIENTE"
      Cuando el usuario realiza un yapeo de "S/ 10" al destinatario "<usuario2>"
      Entonces se muestra el mensaje de error "Saldo insuficiente"
      Y el movimiento de "S/ 10" no se visualiza en el listado de movimientos

  Regla: RN-ER-001 Timeout
    Escenario: Servicio de yapeo sin respuesta
      Dado el usuario "<usuario1>" ha iniciado sesión en Yape
      Y el servicio de yapeo no responde dentro de "30" segundos
      Cuando el usuario realiza un yapeo de "S/ 10" al destinatario "<usuario2>"
      Entonces se muestra la pantalla de carga
