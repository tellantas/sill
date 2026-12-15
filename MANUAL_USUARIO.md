# Manual básico de usuario

## Sistema Integrado de Llantas (SILL)

**Versión:** 1.4  
**Fecha:** diciembre de 2026  
**Dirigido a:** administradores, supervisores, operarios y administradores de cliente

---

## 1. Objetivo

Este manual explica cómo utilizar las funciones principales de SILL: administrar clientes, vehículos y llantas; registrar servicios, montajes, desmontajes, alineaciones y rotaciones; consultar el estado de la flota; generar reportes y exportar información.

Las opciones visibles dependen del nivel de acceso y de los clientes asignados a cada usuario.

## 2. Acceso al sistema

1. Abra en el navegador la dirección de SILL suministrada por el administrador.
2. Escriba su **Usuario o ID usuario** (por ejemplo `admin` o `ADM001`; el ID no distingue mayúsculas).
3. Escriba su **Contraseña**.
4. Seleccione **Iniciar Sesión**.

Si aparece el mensaje **Usuario, ID usuario o contraseña incorrectos**, verifique los datos e intente nuevamente. Si el problema continúa, contacte al administrador del sistema.

Si aparece **Este usuario está desactivado**, el administrador bloqueó temporalmente su acceso. Solicite que lo reactive.

### Cerrar sesión

Seleccione **Cerrar Sesión** en la barra lateral. Cierre siempre la sesión cuando utilice un equipo compartido.

## 3. Niveles de acceso

| Nivel | Rol | Opciones principales visibles |
|---|---|---|
| 1 | Administrador | Clientes, vehículos, llantas, estado de llantas, servicios, reportes, subir/exportar datos, edición de datos y usuarios |
| 2 | Supervisor | Vehículos, llantas, estado de llantas, servicios, reportes, subir/exportar datos de sus clientes, edición de datos (incluye precios y reencauches de cada llanta), aprobación de reencauches, asignación de precios y bandas de sus clientes y **Mis Operarios** (crear y editar operarios) |
| 3 | Operario | Registro de llantas, estado de llantas (consulta y costos), servicios (registro, montaje, desmontaje, alineación y rotación), reportes, exportación y Mi Perfil, solo de sus clientes |
| 4 | Admin Cliente | Vehículos, llantas, estado de llantas, servicios, reportes, exportación y edición de datos de los clientes asignados |

Los usuarios de nivel 2, 3 y 4 únicamente pueden consultar los clientes que les hayan sido asignados. Si aparece un mensaje de permisos insuficientes, solicite al administrador que revise el nivel y los clientes asignados.

## 4. Navegación general

Después de iniciar sesión encontrará en la barra lateral:

- El nombre del usuario conectado.
- El selector **Menú Principal**.
- La sección **Información de Permisos**.
- El botón **Cerrar Sesión**.

Seleccione una opción del menú para cambiar de módulo. Los formularios muestran un mensaje de confirmación cuando la operación se completa correctamente.

Las pantallas de consulta (Estado de llantas, Ver vehículos, historial de servicios y Editar/Eliminar) no muestran información al abrirlas: elija los filtros y pulse **Buscar**. El resultado se conserva mientras no cambie los filtros.

## 5. Gestión de clientes

Esta opción está destinada al administrador.

### Crear un cliente

1. Ingrese a **Gestión de Clientes**.
2. Abra la pestaña **Crear Cliente**.
3. Digite el **NIT** de 10 dígitos, sin puntos ni guiones.
4. Digite el **Nombre del Cliente**.
5. Indique el **Número de Frentes**.
6. Escriba el nombre de cada frente solicitado.
7. Seleccione **Guardar Cliente**.

El sistema no permite guardar un NIT repetido, un nombre vacío o frentes sin nombre.

### Consultar clientes

1. Abra la pestaña **Ver Clientes**.
2. Localice el cliente por nombre o NIT.
3. Despliegue el registro para consultar sus datos y frentes.

## 6. Gestión de vehículos

### Registrar un vehículo

1. Ingrese a **Gestión de Vehículos**.
2. Abra **Registrar Vehículo**.
3. Seleccione el **Cliente**.
4. Complete **Marca**, **Línea**, **Tipología** y **Placa del Vehículo**.
5. Seleccione el **Frente** y el **Estado**.
6. Digite el **Kilometraje Inicial**.
7. Seleccione el método de **Cálculo de Kilómetros**.
8. Deje vacío **ID Vehículo** para que el sistema lo genere automáticamente, salvo que deba conservar un identificador existente.
9. Seleccione **Registrar Vehículo**.

La placa no puede estar registrada previamente.

### Consultar vehículos

Abra la pestaña **Ver Vehículos**, elija los filtros y pulse **Buscar** para revisar los vehículos de los clientes disponibles para su usuario.

El sistema mantiene el **kilometraje actual** de cada vehículo con el último registro. Un servicio, montaje o alineación nuevo no puede tener un kilometraje menor que el actual (sí igual).

## 7. Gestión de llantas

### Registrar una llanta

1. Ingrese a **Gestión de Llantas**.
2. Abra **Registrar Llanta**.
3. Seleccione el **Cliente** y el **Frente**.
4. Complete **Marca de Llanta**, **Diseño** y **Dimensión**.
5. Si tiene el dato, escriba el **Precio de la llanta (opcional)**. Puede dejarlo en 0 y asignarlo después en **Estado de Llantas → Precios y Bandas**, por ejemplo de forma masiva cuando llegue la factura.
6. Deje vacío **ID Llanta** para que el sistema lo genere automáticamente, salvo que deba conservar un identificador existente.
7. Seleccione **Registrar Llanta**.

**Llanta que llega ya reencauchada:** marque **¿La llanta es un reencauche?**. La llanta se crea en **vida 2**, con el reencauche aprobado y disponible para montar. Elija la banda del **catálogo de reencauches** y, si la conoce, la **marca del casco original**. El **precio del reencauche (vida 2)** puede quedar en 0 si la flota entregó la llanta ya reencauchada. En este caso no se usan la marca, el diseño ni la dimensión de arriba.

El sistema muestra un mensaje verde con el ID asignado y limpia el campo **ID Llanta**; cliente, frente, marca, diseño y dimensión se conservan para registrar la siguiente llanta. No se permite repetir un **ID Llanta** opcional dentro del mismo cliente.

### Consultar el estado de las llantas

Ingrese a **Estado de Llantas** y utilice las siguientes pestañas:

- **Ver Todas:** filtre por cliente, frente o disponibilidad y pulse **Buscar**. Esta es la consulta de inventario de llantas.
- **Aprobar Reencauches:** seleccione las llantas autorizadas, elija marca, referencia, dimensión y rin del **catálogo de reencauche** e ingrese el precio.
  - **Rechazar (la planta no aprueba el reencauche):** marque las llantas, abra **Rechazar seleccionadas → FVU**, elija la **clasificación FVU**, escriba observaciones si hace falta, marque la confirmación y pulse **Rechazar y enviar a FVU**. La llanta queda en **FVU** sin sumar vida y entra al informe de fin de vida útil.
- **Análisis de Costos:** consulte y recalcule el costo por kilómetro de una llanta.
- **Precios y Bandas:** registre o actualice los precios por vida y la banda de reencauche de las llantas.
  - **Asignación masiva:** filtre por cliente, marca, referencia, dimensión, vida actual o disponibilidad. En **¿Qué asignar?** elija **Precio**, **Banda de reencauche** o **Precio y banda**. Elija la vida, el precio o la banda del catálogo de reencauches, marque las llantas (o use **Seleccionar las llantas filtradas**) y pulse **Aplicar a seleccionadas**.
  - La banda solo se asigna a las vidas 2, 3 y 4, y solo a llantas que ya llegaron a esa vida. Las demás llantas marcadas se omiten y el sistema indica cuántas.
  - **Editar precios llanta por llanta:** despliegue esta sección para cambiar precios individuales en la tabla.
  - Al guardar, los costos/km de las llantas modificadas se recalculan automáticamente.

La aprobación de reencauches y la asignación de precios y bandas las hacen el administrador y el supervisor (este, solo de sus clientes). El supervisor también puede cambiar el precio de cada vida y el reencauche (banda) de cada vida de una llanta en **Editar/Eliminar Datos → Llantas**.

## 8. Servicios

Ingrese a **Servicios**. El módulo contiene las pestañas **Registro de Servicio**, **Montaje**, **Desmontaje**, **Alineación** y **Rotación Completa**.

Arriba de las pestañas está el selector de **Cliente**, que filtra vehículos y llantas en todas ellas (no aparece si el usuario tiene un solo cliente). En **Registro de Servicio** y **Desmontaje** también puede filtrar por **Vehículo** para encontrar la llanta más rápido.

Al guardar cualquier operación aparece un mensaje verde con el resultado y el formulario se limpia, conservando la orden de trabajo, la planilla y los datos que suelen repetirse (por ejemplo, el vehículo en montaje o la fecha y el kilometraje en registro de servicio).

### Registrar un servicio

1. Abra **Registro de Servicio**.
2. Ingrese la **Orden de Trabajo** y la **Planilla**, cuando correspondan.
3. Escriba el **ID de la llanta** (o parte de él) o la **placa** del vehículo y seleccione la llanta en la lista de coincidencias.
4. Seleccione la **Fecha del Servicio**.
5. Confirme el **Kilometraje**. La posición de la llanta se muestra solo como referencia y no se puede cambiar desde este formulario.
6. Registre las profundidades interna, central y externa.
7. Marque los trabajos realizados: balanceo, reparación, despinche, regrabación, torqueo o inspección.
8. Si corresponde, registre los insumos utilizados.
9. Seleccione o escriba el **Operario**.
10. Seleccione **Registrar Servicio**.

Las llantas montadas deben tener posición asignada y kilometraje. También se puede registrar un servicio a una llanta **desmontada** (por ejemplo, una regrabación a una llanta en recambio): se guarda sin placa, sin posición y sin kilometraje. Las llantas en **FVU** no aparecen. Los cambios de posición se hacen únicamente en **Rotación Completa**.

Debajo del formulario está el **historial de servicios**: elija los filtros y pulse **Buscar**.

### Montar una llanta

1. Abra **Montaje**.
2. Ingrese la orden de trabajo y la planilla, cuando correspondan.
3. Seleccione el vehículo.
4. Seleccione una llanta disponible.
5. Digite la posición de montaje.
6. Registre el kilometraje actual del vehículo.
7. **Mida y registre la profundidad** de la llanta en mm. Es obligatoria; se digita una sola vez y el sistema la guarda en las 3 profundidades del servicio.
8. Seleccione o escriba el operario.
9. Seleccione **Montar Llanta**.

No utilice una posición que ya esté ocupada. El kilometraje debe ser mayor que cero. La profundidad debe ser mayor que 0 y hasta 30 mm: se mide la llanta real, no se copia la profundidad del catálogo (cambia según el país de fabricación).

### Desmontar una llanta

1. Abra **Desmontaje**.
2. Ingrese la orden de trabajo y la planilla, cuando correspondan.
3. Seleccione la llanta montada.
4. Seleccione la nueva disponibilidad: **recambio**, **reencauche** o **FVU**.
5. Registre el kilometraje actual del vehículo.
6. Cuando seleccione **FVU**, elija la **clasificación FVU** del catálogo y, si hace falta, escriba un comentario.
7. Seleccione o escriba el operario.
8. Seleccione **Desmontar Llanta**.

### Registrar una alineación

1. Abra **Alineación** y luego **Nueva Alineación**.
2. Ingrese la orden de trabajo y la planilla, cuando correspondan.
3. Seleccione el vehículo.
4. Registre la fecha, el kilometraje y las observaciones.
5. Seleccione o escriba el operario.
6. Seleccione **Registrar Alineación**.

Use **Historial de Alineaciones** para consultar registros anteriores y filtrarlos por vehículo.

### Ejecutar una rotación completa

1. Abra **Rotación Completa**.
2. Ingrese la orden de trabajo y la planilla, cuando correspondan.
3. Seleccione un vehículo activo con al menos dos llantas montadas.
4. Registre el kilometraje actual.
5. En **Asignar nuevas posiciones**, indique la nueva posición de cada llanta.
6. Verifique que no existan posiciones repetidas y que al menos una posición haya cambiado.
7. Seleccione o escriba el operario.
8. Seleccione **Ejecutar Rotación**.

## 9. Reportes y exportación

**Reportes y Análisis** muestra el informe de Power BI configurado por el administrador. Si aún no está configurado, aparece un aviso.

### Exportar información

1. Ingrese a **Subir / Exportar Datos** (o **Exportar Datos**, según su nivel) y abra **Exportar**.
2. Seleccione el conjunto requerido: servicios, llantas, vehículos, clientes o movimientos.
3. Elija el cliente y el rango de fechas (por defecto, los últimos 12 meses). Solo el administrador puede exportar todo el historial.
4. Seleccione el botón del archivo CSV que aparece en pantalla y guárdelo en una ubicación autorizada.

El archivo se abre en Excel con tildes y ñ correctas.

Los archivos exportados pueden contener información operativa o personal. No los comparta con personas no autorizadas.

## 10. Corrección y eliminación de datos

Los usuarios autorizados pueden ingresar a **Editar/Eliminar Datos** y seleccionar una de estas pestañas. Las pestañas Vehículos, Llantas, Servicios, Rotaciones, Alineaciones y Movimientos tienen su propio filtro de **Cliente**:

- **Vehículos**
- **Llantas**
- **Servicios** (solo servicios de mantenimiento; las rotaciones y movimientos se editan en sus pestañas)
- **Rotaciones**
- **Alineaciones**
- **Clientes**
- **Movimientos** (montajes, desmontajes, aprobaciones y rechazos de reencauche)

Elija los filtros, pulse **Buscar**, seleccione el registro, modifique los campos necesarios y pulse **Guardar Cambios**. Para eliminarlo, pulse **Eliminar** y confirme la operación cuando el sistema lo solicite.

La eliminación puede afectar historiales y relaciones entre registros. Antes de eliminar información, confirme que seleccionó el registro correcto. Prefiera corregir el registro cuando sea posible.

Los movimientos se generan automáticamente al montar, desmontar, rotar o aprobar el reencauche de una llanta; no se crean desde un formulario independiente.

### Editar o eliminar una rotación

Cada rotación de una llanta guarda un servicio y un movimiento. En la pestaña **Rotaciones** se editan los dos a la vez:

1. Filtre por vehículo o llanta y seleccione la rotación.
2. Corrija la fecha, el kilometraje, la posición anterior, la posición nueva, la orden de trabajo, la planilla o el operario.
3. Pulse **Guardar Cambios**.

Si es la rotación más reciente de la llanta, al cambiar la posición nueva también se actualiza la posición actual de la llanta. El sistema no permite asignar una posición ocupada por otra llanta del mismo vehículo.

Al eliminar una rotación se borran el servicio y el movimiento. Si es la más reciente de la llanta y la posición anterior está libre, puede marcar **Devolver la llanta a la posición…** para dejarla donde estaba.

## 11. Carga de archivos CSV

Esta función está destinada al administrador y al supervisor. El supervisor solo puede cargar vehículos, llantas, servicios y movimientos **de sus clientes**; las demás filas se omiten y se indica cuántas.

1. Ingrese a **Subir / Exportar Datos** y abra **Subir CSV**.
2. Seleccione el **Tipo de Datos**: clientes (solo administrador), vehículos, llantas, servicios o movimientos.
3. Seleccione el archivo CSV.
4. Revise la vista previa y el bloque **Revisión antes de agregar**: registros actuales, cuántos se agregarán y el total esperado.
5. Seleccione **Agregar N registros nuevos**.

La carga **solo agrega**: nunca modifica ni borra los datos existentes. Se omiten (y se listan) las filas cuyo ID ya existe en el sistema, las que tienen el ID repetido dentro del mismo archivo y las que no tienen ID. Además, igual que en el registro manual:

- **Clientes:** se omiten los que no tienen **NIT** o cuyo NIT ya está registrado o repetido en el archivo.
- **Vehículos:** se omiten los que no tienen **placa** o cuya placa ya está registrada o repetida en el archivo, aunque traigan otro ID. Las placas se guardan en mayúsculas.
- **Vehículos, columna `estado`:** solo admite `no_asignado`, `activo` o `fuera_de_servicio` (se aceptan mayúsculas y espacios, p. ej. "Fuera de servicio"). Las filas con otro valor se omiten y se indica cuál fue.
- **Llantas, columna `disponibilidad`:** solo admite `llanta_nueva`, `al_piso`, `recambio`, `reencauche` o `FVU` (se acepta en minúsculas, p. ej. "fvu").
- **Llantas, servicios y movimientos:** solo se compara el ID, porque un dato repetido puede ser legítimo (por ejemplo, un servicio que se volvió a ejecutar). Las columnas del archivo que no existen en la tabla se ignoran. Al terminar se muestra el total antes y después de la carga.
- **Servicios y movimientos, kilometraje del vehículo:** el sistema no permite que el km de un vehículo baje. Antes de guardar se revisa el archivo contra el historial: el mismo día puede tener varios km (se guardan de menor a mayor), pero se **omiten** las filas con un km menor que un registro anterior del mismo vehículo. Se conserva la mayor cantidad posible de filas por vehículo, así que un km mal digitado (por ejemplo, un dígito de más) se omite sin bloquear el resto. Las filas omitidas se pueden ver y **descargar en CSV** para corregirlas y volver a subirlas.

**Codificación y tildes:**
- Se aceptan archivos guardados desde Excel ("CSV" o "CSV UTF-8") con separador coma o punto y coma.
- Las palabras dañadas conocidas se corrigen solas (por ejemplo, "S�" → "Sí").
- En `tipo_servicio` se usan los nombres oficiales: los servicios con tilde (Inspección, Regrabación…) y los movimientos sin tilde (`montaje`, `desmontaje`, `rotacion`, `aprobacion_reencauche`, `rechazo_reencauche`).
- Las filas con letras dañadas (�) que no se pueden corregir se omiten con aviso. Corrija el archivo y guárdelo como **CSV UTF-8**.

El archivo debe incluir la columna de ID de la tabla (`id_cliente`, `id_vehiculo`, `id_llanta`, `id_servicio` o `id_movimiento`). Utilice **Cancelar** si la estructura o la información no son correctas.

## 12. Gestión de usuarios

La gestión completa está destinada al administrador. El supervisor tiene la opción **Mis Operarios**, para crear y editar operarios de sus clientes (ver más abajo).

### Crear un usuario

1. Ingrese a **Gestión de Usuarios**.
2. Abra **Crear Usuario**.
3. Complete el nombre de usuario, nombre completo y contraseña.
4. Seleccione el nivel de acceso.
5. Para supervisor, operario o admin cliente, asigne al menos un cliente.
6. Seleccione **Crear Usuario**.

### Consultar o modificar usuarios

- Use **Ver Usuarios** para consultar niveles y clientes asignados.
- Use **Editar/Eliminar** para actualizar los datos o retirar un usuario.
- Para bloquear temporalmente a un usuario sin borrarlo (por ejemplo, un empleado que sale por un tiempo), desmarque **Usuario activo (puede iniciar sesión)** y guarde. Para devolverle el acceso, vuelva a marcarla. En **Ver Usuarios** los usuarios desactivados aparecen con 🔒.
- No es posible editar desde esta sección el mismo usuario que tiene la sesión abierta.

### Mis Operarios (supervisor)

**Crear un operario**

1. Ingrese a **Mis Operarios** y abra **Crear operario**.
2. Escriba el nombre de usuario, el nombre completo y la contraseña (dos veces).
3. Elija uno o más clientes. Solo aparecen los clientes asignados a usted.
4. Seleccione **Crear Operario**. El usuario queda con nivel 3 (Operario) y activo.

**Editar un operario**

1. Ingrese a **Mis Operarios** y abra **Mis operarios**. Aparecen los operarios cuyos clientes están todos asignados a usted.
2. Seleccione el operario.
3. Cambie el nombre de usuario, el nombre completo, la contraseña (escríbala dos veces) o los clientes (solo entre los suyos).
4. Para bloquear temporalmente al operario, desmarque **Operario activo (puede iniciar sesión)**.
5. Seleccione **Guardar Cambios**.

El nivel de un usuario y los supervisores, administradores y admin cliente solo los gestiona el administrador. Si un operario tiene además un cliente que no es suyo, el supervisor no lo ve.

Asigne únicamente los permisos y clientes necesarios para las funciones de cada persona.

## 13. Mi perfil

Ingrese a **Mi Perfil** para cambiar su **nombre de usuario**, su **nombre completo** o su **contraseña** (escríbala dos veces; deje el campo vacío para conservar la actual). Seleccione **Guardar Cambios**. El nivel de acceso no se puede cambiar desde aquí.

## 14. Configuración y catálogos (administrador)

Estas tareas no se hacen desde las pantallas de la app:

- **Catálogos:** las listas de marcas, diseños y dimensiones de llantas (`catalogo_llantas`), bandas de reencauche (`catalogo_reencauche`), clasificación FVU (`clasificacion_fvu`) y tipologías de vehículo (`catalogo_tipologias`) se mantienen en Supabase. Lo que se agregue allí aparece de inmediato en las listas de la app.
- **Reporte de Power BI:** se configura con la variable `POWERBI_EMBED` en Railway (el enlace de publicación o el código `<iframe>` completo).
- **Cambios masivos de datos:** se hacen con SQL en el editor de Supabase, siempre con respaldo y reversión, después de revisarlos.

## 15. Recomendaciones de uso

- Verifique placa, llanta, posición y kilometraje antes de guardar una operación.
- No cierre ni actualice la pestaña mientras el sistema está guardando información.
- Evite que varias personas modifiquen simultáneamente el mismo registro.
- No comparta su usuario ni contraseña.
- Cierre sesión al terminar.
- Exporte únicamente la información necesaria y protéjala según las políticas de la empresa.

## 16. Solución básica de problemas

### No puedo iniciar sesión

Revise usuario (o ID usuario) y contraseña. Si aparece **Este usuario está desactivado**, solicite al administrador que lo reactive. Si el error continúa, solicite al administrador que confirme que el usuario existe.

### No aparece un cliente o un vehículo

El usuario puede no tener asignado el cliente correspondiente. Solicite al administrador revisar la asignación.

### Aparece “No tienes permisos suficientes”

La acción requiere un nivel de acceso superior. Solicite la operación a un supervisor o administrador.

### No aparece una llanta para montaje

Verifique que la llanta pertenezca al cliente seleccionado y tenga una disponibilidad compatible con montaje.

### No puedo registrar un servicio

Si la llanta está montada, verifique que tenga posición asignada (si no la tiene, asígnela en **Rotación Completa**) y que el kilometraje no sea menor que el kilometraje actual del vehículo. Las llantas en FVU no admiten servicios.

### No puedo ejecutar una rotación

Confirme que el vehículo esté activo, tenga al menos dos llantas montadas, no existan posiciones repetidas y haya al menos un cambio de posición.

### El sistema muestra un error de conexión o no carga información

Compruebe la conexión a internet y actualice la página una vez. Si el problema continúa, tome una captura del mensaje, anote la operación que estaba realizando y repórtelo al administrador.

---

**Fin del manual básico de usuario de SILL.**