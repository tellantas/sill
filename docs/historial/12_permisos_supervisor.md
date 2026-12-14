# 12 · Permisos del supervisor: precios, bandas de reencauche y operarios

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
| Asignación de Precios (masiva y en tabla) | No: solo administrador | Se habilita para el supervisor, con solo sus clientes. La pestaña pasa a llamarse **Precios y Bandas** |
| Asignación masiva de bandas de reencauche | No existía | En la misma asignación masiva: **¿Qué asignar?** Precio, Banda o ambos |
| Precio al crear la llanta | No se pedía (quedaba en 0) | Campo opcional "Precio de la llanta" (vida 1) |
| Crear operarios | No | Pestaña **Crear operario** en Mis Operarios |
| Editar operarios | Solo usuario, nombre y contraseña | Además clientes (solo los suyos) y activo |

## Asignación masiva de bandas
- La banda se elige del catálogo de reencauches (marca → referencia → dimensión → rin), igual que al aprobar un reencauche.
- Solo aplica a las vidas 2, 3 y 4. La banda de la vida N se guarda en `reencauche{N-1}` y en `id_reencauche{N-1}`, las mismas columnas que usa la edición llanta por llanta.
- Solo se asigna a llantas que ya están en esa vida o en una posterior. Las demás llantas marcadas se omiten y se avisa cuántas son.
- Con "Precio y banda" ambos datos se guardan en la misma operación. Los costos/km se recalculan solo cuando cambia el precio.
- No modifica los movimientos de aprobación ya registrados, igual que la edición llanta por llanta.

## Reglas del supervisor sobre operarios
- Solo crea usuarios de nivel 3. No puede crear supervisores, administradores ni admin cliente, ni cambiar el nivel.
- Solo asigna clientes que tiene asignados; se valida de nuevo al guardar.
- Solo ve los operarios cuyos clientes son todos suyos.
- La creación es un INSERT de una fila (`insertar_filas`). No reescribe la tabla de usuarios.

## Pruebas (base local con copia de usuarios)
- Supervisor con dos clientes: el selector muestra solo esos dos; exige al menos un cliente; crea el operario con nivel 3, activo y su cliente; rechaza un usuario repetido.
- Edita los clientes del operario (solo los suyos) y lo desactiva. Otro supervisor no ve ese operario.
- El supervisor entra a Asignación de Precios; el operario sigue bloqueado.
- Bandas: solo banda (vidas 2 a 4, sin pedir precio), con aviso y omisión de la llanta en vida 1; precio y banda juntos; solo precio sigue aplicando a vida 1; vida 4 sin llantas válidas da error.
- La llanta creada con precio guarda `precio_vida1`; sin precio queda en 0; la llanta reencauchada no pide precio de vida 1.
- Las pruebas anteriores de usuarios y de usuarios inactivos siguen pasando. La única diferencia es la esperada: ahora el supervisor sí puede editar los clientes de sus operarios.
