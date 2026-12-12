# Manejo de errores y tiempos de espera

> Proyecto: YAPE

## RN-ER-001 Solicitud sin respuesta (timeout)
Si el servicio de yapeo no responde dentro del tiempo máximo de espera, la aplicación deja de mostrar la
pantalla de carga y el resultado de la operación queda desconocido para el usuario.

## RN-ER-002 Error controlado del servicio
Si el servicio responde con un error controlado (por ejemplo, saldo insuficiente), se muestra el mensaje de
error y la operación no se registra como movimiento.

## RN-ER-003 Sin reintento automático
La aplicación no reintenta automáticamente operaciones monetarias; cualquier reintento lo inicia el usuario.

## RN-ER-004 Datos temporales en caché
Los datos temporales de una operación se almacenan en REDIS con un tiempo de vida (TTL) configurable y se
eliminan al vencer el TTL o cuando la operación se confirma.
