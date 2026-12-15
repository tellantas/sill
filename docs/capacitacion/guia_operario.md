# Guía de uso para operarios

## Sistema Integrado de Llantas (SILL)

**Versión:** 1.0 · **Fecha:** diciembre de 2026 · **Nivel de acceso:** 3 (Operario)

---

## 1. Qué puede hacer un operario

| Puede | No puede |
|---|---|
| Registrar llantas nuevas o que llegan reencauchadas | Crear o editar clientes y vehículos |
| Registrar servicios, montajes, desmontajes, alineaciones y rotaciones | Aprobar reencauches ni asignar precios o bandas |
| Consultar el estado y el costo/km de las llantas | Corregir o eliminar registros guardados |
| Ver reportes y exportar datos de sus clientes | Subir archivos CSV ni gestionar usuarios |
| Cambiar su usuario, nombre y contraseña en **Mi Perfil** | Ver clientes que no tiene asignados |

Si se equivoca al guardar un registro, **no lo repita**: avise a su supervisor para que lo corrija en **Editar/Eliminar Datos**.

## 2. Entrar y salir

1. Abra en el navegador la dirección de SILL.
2. Escriba su **usuario** (o su ID de usuario) y su **contraseña**.
3. Pulse **Iniciar Sesión**.

[[00_login|Pantalla de inicio de sesión]]

Al entrar verá en la barra izquierda su nombre, su nivel y el **menú**. Para salir pulse **Cerrar Sesión**. Cierre siempre la sesión en un equipo compartido.

[[01_menu_operario|Menú del operario. Al entrar se abre Gestión de Llantas]]

- **Usuario o contraseña incorrectos:** revise los datos. Si sigue fallando, avise a su supervisor.
- **Este usuario está desactivado:** su supervisor o el administrador bloqueó el acceso. Pídale que lo reactive.

## 3. Antes de guardar cualquier operación

- Verifique **placa, ID de llanta, posición y kilometraje**.
- El **kilometraje del vehículo nunca puede bajar**. Si el sistema dice "El vehículo va en X km", revise el odómetro o la planilla; no invente un valor.
- Escriba la **orden de trabajo** y la **planilla** cuando las tenga: son las que permiten encontrar después el papel original.
- Elija su nombre en **Operario**.
- Espere el **mensaje verde** de confirmación antes de seguir. No cierre ni recargue la página mientras guarda.

## 4. Servicios

Entre a **🛠️ Servicios**. Arriba están las secciones **Registro de Servicio**, **Montaje**, **Desmontaje**, **Alineación** y **Rotación Completa**. Si tiene más de un cliente, aparece primero el selector de **Cliente**.

### 4.1 Registrar un servicio (inspección, torqueo, reparación…)

1. En **🔎 Llanta**, escriba la **placa** del vehículo o el **ID** de la llanta (o parte de él) y pulse **Enter**.
2. Escriba la **Orden de Trabajo** y la **Planilla**.
3. En **ID Llanta** elija la llanta. Debajo aparece su ficha: posición, vida, km actual del vehículo y el último servicio.
4. Revise la **Fecha del Servicio** y escriba el **Kilometraje**.
5. Escriba las tres **profundidades** (interna, centro y externa) en mm.
6. Marque los trabajos hechos: balanceo, reparación, despinche, regrabación, torqueo o inspección. Si usó insumos, regístrelos.
7. Elija el **Operario** y pulse **💾 Registrar Servicio**.

[[o02_servicio|Registro de servicio: búsqueda por placa, profundidades y trabajos realizados]]

- La posición **no se cambia aquí**: para mover llantas use **Rotación Completa**.
- Una llanta desmontada (por ejemplo, en recambio) también admite servicios; se guarda sin placa, posición ni kilometraje.
- Las llantas en **FVU** no aparecen.
- Debajo del formulario está el **Historial de Servicios**: elija los filtros y pulse **Buscar**.

### 4.2 Montar una llanta

1. Abra **🔧 Montaje** y escriba la **Orden de Trabajo** y la **Planilla**.
2. **1️⃣ Seleccione el vehículo.** El recuadro azul muestra el km actual y las **posiciones ocupadas**.
3. **2️⃣ Seleccione la llanta** disponible (nueva, recambio o reencauche aprobado).
4. **3️⃣ Escriba la posición** de montaje. No use una posición ocupada.
5. **4️⃣ Escriba el kilometraje** del vehículo (mayor que cero y no menor que el actual).
6. **5️⃣ Mida la llanta y escriba la profundidad** en mm. Es **obligatoria** y se escribe una sola vez. Mida la llanta real; no copie la del catálogo.
7. Elija el **Operario** y pulse **🔧 Montar Llanta**.

[[o03_montaje|Montaje: vehículo, llanta, posición, kilometraje y profundidad medida]]

### 4.3 Desmontar una llanta

1. Abra **🔽 Desmontaje**. Puede filtrar por **🚛 Vehículo** para encontrar la llanta más rápido.
2. Escriba la **Orden de Trabajo** y la **Planilla**.
3. Seleccione la **llanta a desmontar** y la **nueva disponibilidad**:
   - **recambio:** queda de repuesto, se puede volver a montar.
   - **reencauche:** va a la planta; luego el supervisor aprueba o rechaza el reencauche.
   - **FVU:** fin de vida útil. Debe elegir la **clasificación FVU** del catálogo.
4. Escriba el **kilometraje** actual del vehículo y, si hace falta, observaciones.
5. Elija el **Operario** y pulse **🔽 Desmontar Llanta**.

[[o04_desmontaje|Desmontaje a recambio]]

[[o04b_desmontaje_fvu|Desmontaje a FVU: la clasificación FVU es obligatoria y muestra la descripción del daño]]

### 4.4 Registrar una alineación

1. Abra **📐 Alineación** → **Nueva Alineación**.
2. Escriba la orden de trabajo y la planilla, elija el vehículo, la fecha y el kilometraje, y anote observaciones.
3. Elija el **Operario** y pulse **💾 Registrar Alineación**.

[[o05_alineacion|Registro de alineación]]

En **Historial de Alineaciones** puede consultar las anteriores.

### 4.5 Rotación completa (cambiar llantas de posición)

1. Abra **🔄 Rotación Completa** y escriba la orden de trabajo y la planilla.
2. Elija el vehículo (debe tener al menos dos llantas montadas) y escriba el kilometraje.
3. En **Asignar nuevas posiciones**, escriba la nueva posición de cada llanta que se mueve.
4. Revise que no haya posiciones repetidas y que al menos una cambie (si no, el botón queda inactivo).
5. Elija el **Operario** y pulse **🔄 Ejecutar Rotación**.

[[o06_rotacion|Rotación completa: la columna Nueva Posición empieza con la posición actual]]

## 5. Registrar una llanta

1. Entre a **⚙️ Gestión de Llantas**.
2. Elija **Cliente** y **Frente**, luego **Marca**, **Diseño (referencia)** y **Dimensión**.
3. Si tiene el dato, escriba el **precio** (opcional; se puede asignar después).
4. Deje vacío **ID Llanta (opcional)** para que el sistema genere el ID, salvo que deba conservar un número ya marcado en la llanta.
5. Pulse **💾 Registrar Llanta** y anote el **ID** que aparece en el mensaje verde.

Si la llanta **llega ya reencauchada**, marque **♻️ ¿La llanta es un reencauche?** y elija la banda del catálogo: se crea en vida 2, lista para montar.

## 6. Consultar llantas

En **🔍 Estado de Llantas** → **Ver Todas**, elija los filtros (frente, disponibilidad, placa o ID) y pulse **Buscar**. La tabla muestra disponibilidad, vehículo, posición, vida y kilómetros.

[[o07_estado|Inventario de llantas después de pulsar Buscar]]

En **Análisis de Costos** puede ver el costo por kilómetro de una llanta.

## 7. Exportar datos y reportes

- **📥 Exportar Datos:** elija los datos (servicios, llantas, vehículos…), el cliente y el rango de fechas (por defecto, los últimos 12 meses) y pulse **Preparar archivo**. El CSV se abre en Excel con tildes correctas. No comparta los archivos con personas no autorizadas.
- **📊 Reportes y Análisis:** muestra el tablero de Power BI.

[[o08_exportar|Exportar datos]]

## 8. Mi perfil

En **🔑 Mi Perfil** puede cambiar su **nombre de usuario**, su **nombre completo** y su **contraseña** (escríbala dos veces; deje el campo vacío para conservar la actual). Pulse **Guardar Cambios**. No comparta su contraseña.

[[o09_perfil|Mi Perfil]]

## 9. Mensajes frecuentes

| Mensaje o situación | Qué hacer |
|---|---|
| "El vehículo va en X km… El kilometraje no puede ser menor" | Revise el odómetro o la planilla. Si el km anterior está mal, avise al supervisor. |
| "Debes medir e ingresar la profundidad de la llanta" | En el montaje la profundidad es obligatoria: mida la llanta. |
| La posición ya está ocupada | Desmonte primero la llanta de esa posición o elija otra. |
| No aparece la llanta para montar | Debe estar en llanta nueva, recambio o reencauche aprobado, y ser de su cliente. |
| No aparece un vehículo o un cliente | No lo tiene asignado: avise a su supervisor. |
| "No tienes permisos suficientes" | La operación es del supervisor o del administrador. |
| Error de conexión | Revise internet y recargue una vez. Si sigue, tome una captura y avise. |
| Guardé un dato equivocado | No lo registre de nuevo: pida al supervisor que lo corrija. |
