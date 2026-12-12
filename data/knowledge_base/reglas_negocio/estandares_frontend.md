# Estándares de Front End para integraciones con el BFF

> Proyecto: GENERAL (aplica a todos los proyectos)

## RN-FE-001 Llamadas síncronas y estado de carga
Las llamadas al BFF que condicionan el avance de un flujo se realizan de forma síncrona: se muestra un
indicador de carga y se bloquean las acciones del usuario hasta recibir la respuesta.

## RN-FE-002 Manejo de errores del BFF
Ante errores 4XX, 5XX, timeout o una respuesta GraphQL con el arreglo errors, el Front End muestra un mensaje
de error controlado, oculta el indicador de carga y no avanza en el flujo.

## RN-FE-003 Prevención de envíos duplicados
Las acciones que envían información al backend deben protegerse contra reintentos involuntarios (doble tap):
el botón se deshabilita tras el primer toque mientras la solicitud está en curso.

## RN-FE-004 Datos sensibles
El Front End no persiste información sensible (identificadores de consentimiento, datos personales, tokens)
en almacenamiento local, caché ni logs.

## RN-FE-005 Tiempo máximo de espera
Las llamadas al BFF tienen un tiempo máximo de espera configurable por operación; al superarlo se trata como
error de timeout.
