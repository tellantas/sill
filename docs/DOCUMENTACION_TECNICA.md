# Documentación técnica – SILL WEB

**Actualizada:** diciembre de 2026 (incluye los PR #10 a #19 y los SQL de las fases 2 a 5)

## 1. Arquitectura

| Componente | Descripción |
|---|---|
| `sill.py` | App Streamlit: pantallas, permisos y flujo de cada operación |
| `db.py` | Acceso a datos en Supabase (REST, supabase-py): lecturas, escrituras, IDs, carga CSV |
| `sql/` | Scripts de base de datos, ejecutados a mano en el SQL Editor de Supabase |
| `docs/historial/` | Un documento por cada cambio grande |
| Railway | Despliega automáticamente la rama `main` (`railway.json`) |

**Configuración** (variable de entorno o `st.secrets`, leídas con `leer_config`):
- `SUPABASE_URL` y `SUPABASE_KEY`: conexión a la base.
- `POWERBI_EMBED`: enlace del informe que muestra **Reportes**.

## 2. Modelo de datos

| Tabla / vista | Uso |
|---|---|
| `clientes` | Clientes (`id_cliente`, `nit`, `nombre_cliente`, `frentes`) |
| `vehiculos` | Vehículos. `kilometraje_actual` y `fecha_km_actual` los mantiene la base |
| `llantas` | Llantas: disponibilidad, vida, posición, precios y costos/km por vida, `id_reencauche1..3` |
| `servicios` | Servicios y movimientos. Cada movimiento se guarda dos veces, a propósito: `_M` y `_S` |
| `alineaciones` | Alineaciones por vehículo |
| `usuarios` | Usuarios: `nivel`, `clientes_asignados` (NIT separados por coma), `activo` |
| `catalogo_llantas`, `catalogo_tipologias`, `catalogo_reencauche`, `clasificacion_fvu` | Catálogos de los formularios |
| `vw_movimientos` | Movimientos sin duplicar (todos los `_M` + los `_S` sin gemelo). Columnas renombradas: `id_movimiento`, `tipo`, `usuario` |
| `vw_ultimo_movimiento_llanta` | Último movimiento y estado resultante de cada llanta |
| `vw_profundidades` | Historial de profundidades por medición (Power BI) |
| `vw_fvu` | Informe de fin de vida útil: retiro, causa FVU, km, profundidades, costos por vida, costo/km total y rendimiento (Power BI). No la usa la app |
| `vw_inventario`, `vw_servicios_detalle` | Vistas de informes (Power BI); no las usa la app |

**Columnas calculadas por la base** (la app no las escribe):
- `fecha_dt`: fecha real calculada desde el texto `fecha`; reconoce dd/mm/aaaa y aaaa-mm-dd.
- `servicios.km_llanta`: km acumulados de la llanta en todos los vehículos donde estuvo.
- `llantas.kilometros_totales` y `costo_km_vida1..4`.
- `vehiculos.kilometraje_actual` y `fecha_km_actual`.

**Valores oficiales de `tipo_servicio`:**
- Movimientos, sin tilde: `montaje`, `desmontaje`, `rotacion`, `aprobacion_reencauche`, `rechazo_reencauche`.
- Servicios, con tilde: `Inspección`, `Regrabación`, `Reparación`, `Balanceo`, `Despinche`, `Torqueo`. Si hay varios, van unidos con ", ".

## 3. Lógica en la base de datos

| Objeto | Función |
|---|---|
| `sill_montar_llanta`, `sill_desmontar_llanta`, `sill_rotar_llantas` | Operación completa o nada; validan disponibilidad y posición. El montaje exige la profundidad (> 0 y ≤ 30 mm): la app la pide una vez y la envía en `p_profundidad_1..3`, que se guardan en el `_S` |
| `sill_rechazar_reencauche` | Llanta `reencauche`/`condicionada_planta` → `FVU` (`estado_reencauche = 'rechazado'`); crea el `_M` `rechazo_reencauche` con el código FVU en `comentario_fvu` |
| `sill_siguiente_id`, `sill_max_consecutivo` | Consecutivos de IDs respetando el ancho existente |
| `sill_parse_fecha` | Texto → fecha (usada por `fecha_dt`) |
| `trg_servicios_validar_km`, `trg_alineaciones_validar_km` (BEFORE INSERT) | El km de un registro nuevo no puede ser menor que el último km del vehículo |
| `trg_servicios_km_insert/update/delete`, `trg_alineaciones_km_update/delete` | Recalculan `km_llanta`, km totales, costos/km y km actual del vehículo |

Para cambios masivos de **solo texto** (por ejemplo, la corrección de acentos) los triggers de km se apagan durante el `update`, porque no cambian ningún kilometraje.

## 4. `db.py` – funciones principales

**Lectura**
- `leer_hoja(nombre)` / `leer_hoja_fresco(nombre)`: tabla completa; la primera con caché de 120 s.
- `leer_filtrado(nombre, columnas, eq, in_, orden, desc, limite, rango, contiene)`: consulta filtrada en el servidor; `contiene` usa `ilike '%texto%'`.
- `leer_por_partes(...)`: generador de bloques de 1.000 filas (exportaciones grandes).
- `leer_registro(nombre, pk)`: una fila por llave.

**Escritura**
- `insertar_filas`, `actualizar_fila(nombre, pk, cambios)`, `guardar_filas`, `eliminar_fila`: escrituras puntuales; invalidan la caché.
- `escribir_hoja`: reescritura completa (upsert + borrado). Solo se usa en tablas pequeñas: usuarios (Mi Perfil, Gestión de Usuarios) y clientes.
- `llamar_funcion(nombre, parámetros)`: ejecuta funciones SQL (montaje, desmontaje, rotación).
- `siguiente_id`, `consecutivo_y_ancho`, `formatear_consecutivo`: IDs consecutivos.

**Carga CSV** (solo agrega, nunca modifica ni borra)
- `leer_csv_subido(archivo)`: lee UTF-8 o Windows-1252 (Excel) y detecta el separador `,` o `;`.
- `reparar_texto(valor)`: corrige la doble codificación (`Ã³` → `ó`, `ï¿½` → `�`) y las palabras conocidas con `�` (`S�` → `Sí`).
- `normalizar_tipo_servicio(valor)`: deja los nombres oficiales de `tipo_servicio`.
- `validar_carga_masiva(nombre, df)`: revisa IDs vacíos, repetidos o existentes, placa/NIT ya registrados, valores de enum y textos con `�` que no se pudieron corregir. En servicios aplica además `revisar_km_carga`: la regla de km del vehículo contra el archivo y la base (servicios y alineaciones); conserva por vehículo la subsecuencia más larga de km que no baja, omite el resto (`km_conflictos`, con motivo) y entrega las filas ordenadas por fecha y km para que la base las acepte. Devuelve las filas listas y los motivos de las omitidas.
- `agregar_registros(tabla, df)`: INSERT por lotes de 500.

## 5. `sill.py` – estructura

**Utilidades de pantalla**
- `pestanas(nombres, key)`: selector de sección que ejecuta solo la sección abierta (reemplaza `st.tabs`).
- `boton_buscar(clave, filtros)` + `resultado_busqueda(clave, consulta)`: las pantallas no consultan nada hasta pulsar **Buscar**; el resultado se guarda en la sesión.
- `avisar_y_recargar(clave, mensaje, limpiar)` / `mostrar_aviso(clave)`: mensaje de éxito después de recargar y limpieza de campos.
- `obtener_clientes_accesibles()`, `filas_de_clientes_accesibles(tabla, df)`: restringen a los clientes del usuario.

**Menú por nivel** (`main()`)

| Nivel | Menú |
|---|---|
| 1 Administrador | Clientes, Vehículos, Llantas, Estado de llantas, Servicios, Reportes, Subir/Exportar, Editar/Eliminar, Gestión de Usuarios, Mi Perfil |
| 2 Supervisor | Vehículos, Llantas, Estado de llantas, Servicios, Reportes, Subir/Exportar (sus clientes), Editar/Eliminar, Aprobar reencauches, Precios y Bandas (sus clientes), **Mis Operarios** (crear y editar), Mi Perfil |
| 3 Operario | Llantas, Estado de llantas, Servicios, Reportes, Exportar, Mi Perfil |
| 4 Admin Cliente | Vehículos, Llantas, Estado de llantas, Servicios, Reportes, Exportar, Editar/Eliminar, Mi Perfil |

**Módulos**
- `login()`: entra con usuario o ID; **rechaza usuarios con `activo = false`**.
- `servicios_integrados()`: Registro de servicio (`registrar_servicios`, búsqueda de llanta con `llantas_para_servicio`), Montaje, Desmontaje, Alineación y Rotación completa.
- `ver_llantas_disponibles()`: Estado de llantas, aprobación de reencauches (con catálogo), costos y precios. La pestaña **Precios y Bandas** es para niveles 1 y 2; el supervisor solo ve llantas de sus clientes. La asignación masiva aplica precio, banda o ambos. La banda de la vida N se guarda en `reencauche{N-1}` (texto) e `id_reencauche{N-1}` (catálogo), solo en llantas con `vida_actual >= N`. Solo se recalculan los costos/km cuando cambia el precio.
- `crear_llantas()`: el precio de vida 1 es opcional al crear una llanta nueva (`llanta_precio_nueva`, 0 por defecto). La llanta que llega reencauchada pide el precio de vida 2.
- `eliminar_corregir_datos()`: edición y borrado por tabla; `editar_rotaciones()` y `editar_alineaciones()`.
- `subir_exportar_datos()`: `subir_datos_csv()` (admin y supervisor) y `exportar_datos()` / `armar_csv_exportacion()` (CSV en UTF-8 con BOM, por partes).
- `reportes()`: informe de Power BI (`POWERBI_EMBED`).
- `mi_perfil()`: cada usuario cambia su usuario, nombre y contraseña.
- `gestion_usuarios()`:
  - Administrador: crear, ver, editar (incluye nivel, clientes y la casilla **Usuario activo**) y eliminar.
  - Supervisor: pestañas **Mis operarios** (`editar_operarios_supervisor()`) y **Crear operario** (`crear_operario_supervisor()`). Ve los operarios de `operarios_del_supervisor()`, es decir, aquellos cuyos clientes son todos suyos. Puede cambiarles usuario, nombre, contraseña, clientes (solo entre los suyos, con `_selector_clientes_supervisor()`) y activo. Crea usuarios siempre con nivel 3 mediante `insertar_filas` (INSERT de una fila). Al guardar se vuelve a comprobar con datos frescos que los clientes sean suyos.

## 6. Permisos

- `verificar_permiso(n)` permite el acceso cuando `nivel ≤ n`.
- Los niveles 2, 3 y 4 solo ven los clientes de `clientes_asignados`.
- La clave de la app omite RLS, así que el control de acceso está en la app. Las vistas nuevas no dan acceso a `anon`/`authenticated`.

## 7. Scripts SQL

| Archivo | Estado |
|---|---|
| `fase2_0` a `fase2_2` | Ejecutados (índices, `fecha_dt`, vistas, funciones) |
| `fase3_0` a `fase3_5` | Ejecutados (corrección de km, regla de km, catálogos). Las reversiones 3.3–3.5 ya no aplican: sus respaldos se borraron |
| `fase4_1_profundidades.sql` | Ejecutado (`vw_profundidades`) |
| `limpieza_1.sql` | Parte 2 ejecutada. **No ejecutar la Parte 3** |
| `fase5_0_fechas_diagnostico.sql` | Solo lectura (opcional) |
| `fase5_1_acentos.sql` | Partes 1 a 4 ejecutadas; falta la Parte 6 (borrar el respaldo) cuando se confirme |

## 8. Pendientes técnicos conocidos

- **Contraseñas sin cifrar** (`password_hash` guarda el texto plano).
- **Comentarios FVU con "false"** donde decía "NO".
- **15 profundidades mayores de 30 mm** por corregir.
- **Reencauches no registrados**, sospechados por saltos de profundidad.
- **Opcionales:**
  - índice único de posición por vehículo;
  - un solo registro `_M`/`_S`;
  - `fecha_dt` en `vw_movimientos`.
