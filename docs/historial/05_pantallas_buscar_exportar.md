# 05 · Pantallas con Buscar, menú Subir/Exportar y Power BI

**PR:** #16 · **Archivos:** `sill.py`, `db.py`

## Problema
Varias pantallas consultaban miles de filas apenas se abrían, aunque el usuario no las necesitara.

## Cambio
- **Botón Buscar:** Estado de llantas, Ver vehículos, Registro e historial de servicios y Editar/Eliminar no consultan nada hasta pulsar **Buscar**. Los filtros se aplican en el servidor y el resultado queda guardado en la sesión.
- **Gestión de llantas** sin "Ver llantas": la consulta de llantas queda solo en **Estado de llantas**.
- **Un solo menú "Subir / Exportar Datos":** exportación por cliente y rango de fechas (12 meses por defecto). Todo el historial, solo para el administrador; se lee por partes de 1.000 filas.
- **Reportes:** muestra el informe de Power BI configurado en la variable `POWERBI_EMBED` (Railway).
- Los usuarios nuevos se crean con `activo = true`.

## SQL
No aplica.

## Nota
Si el enlace de Power BI es de "Publicar en la web", el informe queda público para cualquiera que tenga el enlace.
