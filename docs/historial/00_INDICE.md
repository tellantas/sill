# Historial de cambios de diseño – SILL WEB

Registro interno para seguimiento de calidad. Cada documento resume un cambio grande: qué se hizo, por qué y los SQL principales. El detalle completo está en los archivos `sql/` del repositorio y en los PR de GitHub.

| # | Cambio | PR / SQL | Estado |
|---|---|---|---|
| 01 | [Rendimiento: escrituras y lecturas puntuales](01_rendimiento.md) | PR #10, #11 | En producción |
| 02 | [Base de datos: índices, fecha real, vistas y funciones de montaje](02_base_datos_funciones.md) | PR #12, #13 · `fase2_*` | En producción |
| 03 | [Catálogos de reencauche y FVU](03_catalogos.md) | PR #14 · `fase3_2_*` | En producción |
| 04 | [Kilometrajes: corrección, regla del vehículo y km por llanta](04_kilometrajes.md) | PR #15 · `fase3_0` a `fase3_5` | En producción |
| 05 | [Pantallas con Buscar, Subir/Exportar y Power BI](05_pantallas_buscar_exportar.md) | PR #16 | En producción |
| 06 | [Registro de servicio por búsqueda y permisos del supervisor](06_registro_servicio_supervisor.md) | PR #17 | En producción |
| 07 | [Historial de profundidades](07_profundidades.md) | `fase4_1_profundidades.sql` | En producción |
| 08 | [Limpieza de tablas y revisión de fechas](08_limpieza_fechas.md) | `limpieza_1.sql` · `fase5_0` | En producción |
| 09 | [Acentos dañados](09_acentos.md) | PR #18 · `fase5_1_acentos.sql` | En producción |
| 10 | [Usuarios iniciales, operarios del supervisor y usuarios inactivos](10_usuarios.md) | PR #19 · SQL de usuarios | En producción |
| 11 | [Vista FVU, rechazo de reencauche y profundidad en el montaje](11_fvu_montaje.md) | `fase4_3_vista_fvu.sql` · PR (fase 6.1) · `fase6_1_*` | En producción |
| 12 | [Permisos del supervisor: precios, bandas de reencauche y operarios](12_permisos_supervisor.md) | PR #22 | En producción |
| 13 | [Documentos de capacitación](13_capacitacion.md) | Solo documentación | Entregado |

Reglas de trabajo usadas en todos los cambios:
- Los SQL se ejecutan a mano en el SQL Editor de Supabase, por partes y una consulta a la vez.
- Todo SQL que cambia datos guarda un respaldo y trae su reversión.
- Solo se abre PR cuando cambia la app; los cambios solo de SQL se guardan en la rama sin PR.
- El doble registro `_M` (movimiento) + `_S` (servicio) es intencional.
