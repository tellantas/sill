# Guía de uso para supervisores

## Sistema Integrado de Llantas (SILL)

**Versión:** 1.0 · **Fecha:** diciembre de 2026 · **Nivel de acceso:** 2 (Supervisor)

---

## 1. Qué puede hacer un supervisor

El supervisor hace todo lo del operario y además administra la flota, los datos y los operarios **de sus clientes**.

| Puede (solo con sus clientes) | No puede |
|---|---|
| Registrar vehículos y llantas | Crear o editar clientes |
| Registrar servicios, montajes, desmontajes, alineaciones y rotaciones | Ver clientes que no tiene asignados |
| Aprobar o rechazar reencauches | Crear supervisores, administradores o admin cliente |
| Asignar precios y bandas de reencauche, una por una o de forma masiva | Cambiar el nivel de un usuario |
| Corregir y eliminar registros en **Editar/Eliminar Datos** | Exportar todo el historial sin rango de fechas |
| Subir archivos CSV y exportar datos | |
| Crear y editar operarios en **Mis Operarios** | |

[[s01_menu|Menú del supervisor. Al entrar se abre Gestión de Vehículos]]

Las tareas de registro diario (servicios, montaje, desmontaje, alineación, rotación, registro de llantas y consultas) se hacen igual que en la **Guía de uso para operarios**. Esta guía explica las tareas propias del supervisor.

## 2. Registrar un vehículo

1. Entre a **🚛 Gestión de Vehículos** → **Registrar Vehículo**.
2. Elija el **Cliente** y el **Frente**, y escriba **Marca**, **Línea** y **Placa**.
3. Elija la **Tipología** y el **Estado** (**activo** para que aparezca en servicios y montajes).
4. Escriba el **Kilometraje Inicial** y elija el **Cálculo de Kilómetros**.
5. Deje vacío **ID Vehículo (opcional)** para que el sistema lo genere y pulse **💾 Registrar Vehículo**.

[[s08_vehiculo|Registro de vehículo]]

La placa no se puede repetir. En **Ver Vehículos** elija los filtros y pulse **Buscar**.

## 3. Aprobar o rechazar reencauches

Las llantas desmontadas a **reencauche** quedan pendientes hasta que la planta responde. Entre a **🔍 Estado de Llantas** → **✅ Aprobar Reencauches**.

**Aprobar:**

1. En **Datos del Reencauche** elija la banda del catálogo: marca, referencia, dimensión y rin.
2. Escriba el **Precio Reencauche**.
3. Marque las llantas aprobadas con esos mismos datos y pulse **✅ Aprobar Seleccionadas**. La llanta pasa a la vida siguiente y queda disponible para montar.

**Rechazar (la planta no aprueba el reencauche):**

1. Marque las llantas y abra **❌ Rechazar seleccionadas → FVU**.
2. Elija la **clasificación FVU**, escriba observaciones si hace falta y marque la confirmación.
3. Pulse **Rechazar y enviar a FVU**. La llanta queda en FVU sin sumar vida y entra al informe de fin de vida útil.

[[s02_aprobar|Aprobar reencauches: datos de la banda, precio y llantas pendientes]]

## 4. Precios y bandas de reencauche

### 4.1 Asignación masiva (por ejemplo, al llegar la factura)

Entre a **🔍 Estado de Llantas** → **💲 Precios y Bandas**.

1. Elija el **Cliente** y pulse **Buscar**.
2. Filtre por **marca**, **referencia**, **dimensión**, **vida actual** o **disponibilidad**.
3. En **¿Qué asignar?** elija **Precio**, **Banda de reencauche** o **Precio y banda**.
4. Elija la **vida** a la que aplica. La banda solo aplica a las vidas 2, 3 y 4.
5. Escriba el **precio** o elija la **banda** del catálogo (o ambos).
6. Marque las llantas en la tabla o use **Seleccionar las N llantas filtradas**.
7. Lea el resumen al lado del botón y pulse **✅ Aplicar a seleccionadas**.

[[s03_precios_bandas|Precio y banda de vida 2 para las llantas filtradas. El aviso indica las llantas que se omiten porque aún están en vida 1]]

- La banda de una vida solo se asigna a llantas que **ya llegaron** a esa vida. Las demás se omiten y el sistema dice cuáles.
- Al cambiar precios, el **costo/km** se recalcula solo.
- Para ajustar llanta por llanta, despliegue **✏️ Editar precios llanta por llanta**, cambie los valores en la tabla y guarde.

### 4.2 Precio al registrar la llanta

En **⚙️ Gestión de Llantas** el campo **Precio de la llanta** es opcional. Si aún no tiene la factura, déjelo en 0 y asígnelo después de forma masiva.

### 4.3 Corregir la banda o el precio de una sola llanta

1. Entre a **✏️ Editar/Eliminar Datos** → **⚙️ Llantas**.
2. Escriba el ID (o parte) o elija la placa y pulse **Buscar**. Seleccione la llanta.
3. Corrija los precios por vida. Para la banda, marque **Cambiar reencauche de la vida N** y elija la nueva del catálogo.
4. Pulse **💾 Guardar Cambios**.

[[s06_editar_llanta|Corrección de precios y de la banda de una llanta]]

## 5. Corregir o eliminar registros

En **✏️ Editar/Eliminar Datos** están las pestañas **Vehículos**, **Llantas**, **Servicios**, **Rotaciones**, **Alineaciones** y **Movimientos** (montajes, desmontajes, aprobaciones y rechazos de reencauche).

1. Elija los filtros y pulse **Buscar**.
2. Seleccione el registro, corrija los campos y pulse **💾 Guardar Cambios**.
3. Para borrarlo, pulse **🗑️ Eliminar**. Prefiera **corregir** antes que eliminar: borrar afecta el historial y los costos.

- En **Rotaciones** se corrigen a la vez el servicio y el movimiento de la rotación. Si es la última de la llanta, cambiar la posición nueva también mueve la llanta.
- Cuando un operario le reporte un error, corríjalo aquí; no le pida que lo registre de nuevo.

## 6. Subir archivos CSV

1. Entre a **📤 Subir / Exportar Datos** → **📤 Subir CSV**.
2. Elija el **tipo de datos** (vehículos, llantas, servicios o movimientos) y el archivo (CSV de Excel, con coma o punto y coma).
3. Revise la vista previa y el bloque **Revisión antes de agregar**.
4. Pulse **Agregar N registros nuevos**.

[[s07_subir_csv|Subir CSV]]

- La carga **solo agrega**: nunca modifica ni borra. Se omiten los IDs que ya existen, los repetidos y las filas sin ID. Solo se cargan filas de **sus clientes**.
- **Kilometraje:** se omiten las filas con un km menor que un registro anterior del mismo vehículo. Descargue el CSV de **filas omitidas**, corríjalas y vuelva a subirlas.
- Si aparecen letras dañadas (�), guarde el archivo como **CSV UTF-8** y súbalo otra vez.

## 7. Mis operarios

Entre a **👥 Mis Operarios**.

### 7.1 Crear un operario

1. Abra **➕ Crear operario**.
2. Escriba el **nombre de usuario** (por ejemplo, nombre.apellido), el **nombre completo** y la **contraseña** dos veces.
3. Elija uno o más **clientes**. Solo aparecen los suyos.
4. Pulse **💾 Crear Operario**. Queda con nivel 3, activo, y el sistema le asigna un ID.

[[s05_crear_operario|Crear operario]]

Entregue el usuario y la contraseña al operario en persona y pídale que la cambie en **Mi Perfil**.

### 7.2 Editar o bloquear un operario

1. Abra **✏️ Mis operarios** y seleccione el operario de la lista.
2. Cambie el usuario, el nombre, la contraseña o los **clientes** (solo entre los suyos).
3. Para bloquearlo sin borrarlo (vacaciones, retiro temporal), desmarque **Operario activo (puede iniciar sesión)**. Para devolverle el acceso, vuelva a marcarla.
4. Pulse **💾 Guardar Cambios**.

[[s04_mis_operarios|Lista de operarios y edición. La columna activo muestra Sí o No]]

Solo ve los operarios cuyos clientes son **todos** suyos. Para cambiar el nivel de un usuario o gestionar otros supervisores, pida ayuda al administrador.

## 8. Buenas prácticas del supervisor

- Revise a diario los reencauches pendientes y responda apenas la planta confirme.
- Cargue precios y bandas al recibir cada factura; así el costo/km queda al día.
- Corrija los errores que reporten los operarios lo antes posible y deje constancia de la planilla.
- Desactive de inmediato a los operarios que se retiran.
- Exporte solo la información necesaria y protéjala.
