# language: es
@movimientos
Característica: Movimientos en el home

  Escenario: Movimiento confirmado al volver a ingresar
    Dado el usuario "<usuario1>" ha iniciado sesión en Yape
    Y el servicio de yapeo no responde dentro de "30" segundos
    Y el usuario realiza un yapeo de "S/ 10" al destinatario "<usuario2>"
    Cuando el servicio de yapeo responde con "EXITO"
    Y el usuario cierra la aplicación y vuelve a ingresar
    Entonces el movimiento de "S/ 10" se visualiza en el listado de movimientos
