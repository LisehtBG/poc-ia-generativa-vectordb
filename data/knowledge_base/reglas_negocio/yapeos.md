# Yapeos (envío de dinero)

> Proyecto: YAPE

> Datos de ejemplo para la PoC. Reemplazar por la documentación real de reglas de negocio de GPM CORE.

## RN-YP-001 Monto permitido por yapeo
El monto de un yapeo debe ser mayor a cero y no superar el límite por operación configurado para el usuario.
Si el monto está fuera del rango, se muestra el mensaje de error correspondiente y no se envía la solicitud.

## RN-YP-002 Destinatario afiliado
Solo se puede yapear a un destinatario afiliado a Yape (contacto o número de celular).
Si el número no está afiliado, se muestra el mensaje "El número no tiene Yape".

## RN-YP-003 Constancia de yapeo
Cuando el servicio de yapeo responde con éxito, se muestra la pantalla de constancia "¡Yapeaste!" con monto,
destinatario, fecha y hora, y el movimiento se registra en el listado de movimientos.

## RN-YP-004 Canales de yapeo
Un yapeo puede iniciarse desde: yapeo a contacto, yapeo a número de celular y pago con código QR.
Todos los canales comparten el mismo servicio de envío y las mismas validaciones de negocio.
