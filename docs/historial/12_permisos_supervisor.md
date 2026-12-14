# 12 · Permisos del supervisor: precios, reencauches y operarios

**PR:** pendiente de número · **SQL:** ninguno (los permisos por nivel están solo en la app)

## Necesidad
Con el uso diario de la app, el equipo pidió que el supervisor (nivel 2) pueda:
1. Editar llantas: cambiar y asignar el reencauche (banda) y los precios. Además, pedir el precio al crear la llanta, de forma opcional, para poder asignarlo después de forma masiva cuando llegue la factura.
2. Crear y editar operarios.

## Revisión antes del cambio
| Permiso | Estado anterior | Cambio |
|---|---|---|
| Asignar el reencauche (banda) al aprobar | Sí, en Estado de Llantas → Aprobar Reencauches | Sin cambio |
| Cambiar el reencauche (banda) de cada vida de una llanta | Sí, en Editar/Eliminar Datos → Llantas | Sin cambio |
| Cambiar precios de una llanta | Sí, en Editar/Eliminar Datos → Llantas | Sin cambio |
| Asignación de Precios (masiva y en tabla) | No: solo administrador | Se habilita para el supervisor, con solo sus clientes |
| Precio al crear la llanta | No se pedía (quedaba en 0) | Campo opcional "Precio de la llanta" (vida 1) |
| Crear operarios | No | Pestaña **Crear operario** en Mis Operarios |
| Editar operarios | Solo usuario, nombre y contraseña | Además clientes (solo los suyos) y activo |

## Reglas del supervisor sobre operarios
- Solo crea usuarios de nivel 3. No puede crear supervisores, administradores ni admin cliente, ni cambiar el nivel.
- Solo asigna clientes que tiene asignados; se valida de nuevo al guardar.
- Solo ve los operarios cuyos clientes son todos suyos.
- La creación es un INSERT de una fila (`insertar_filas`). No reescribe la tabla de usuarios.

## Pruebas (base local con copia de usuarios)
- Supervisor con dos clientes: el selector muestra solo esos dos; exige al menos un cliente; crea el operario con nivel 3, activo y su cliente; rechaza un usuario repetido.
- Edita los clientes del operario (solo los suyos) y lo desactiva. Otro supervisor no ve ese operario.
- El supervisor entra a Asignación de Precios; el operario sigue bloqueado.
- La llanta creada con precio guarda `precio_vida1`; sin precio queda en 0; la llanta reencauchada no pide precio de vida 1.
- Las pruebas anteriores de usuarios y de usuarios inactivos siguen pasando. La única diferencia es la esperada: ahora el supervisor sí puede editar los clientes de sus operarios.
