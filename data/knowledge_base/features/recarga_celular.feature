# language: es
@recargas
Característica: Recarga de celular

  Escenario: Recarga exitosa
    Dado el usuario "<usuario1>" ha iniciado sesión en Yape
    Cuando el usuario realiza una recarga de "S/ 20" al número "<celular>" del operador "<operador>"
    Entonces se muestra la pantalla de constancia "¡Recarga exitosa!"
