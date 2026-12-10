# 08 · Limpieza de tablas y revisión de fechas

**SQL:** `sql/limpieza_1.sql` (Parte 2 ejecutada), `sql/fase5_0_fechas_diagnostico.sql` (solo lectura)

## Limpieza
Se borraron las tablas de respaldo de las fases 3.3 a 3.5, que ya no se necesitaban. Con eso ya no se pueden ejecutar las reversiones de esas fases.
```sql
drop table if exists km_correccion, km_correccion_respaldo,
                     respaldo_fase3_4_llantas, respaldo_fase3_4_vehiculos;
```
**Se conservan:** `vw_inventario` y `vw_servicios_detalle` (se usan en informes) y `fin_vida_util`. La Parte 3 de `limpieza_1.sql`, que borraría esas vistas, **no se ejecuta**.

## Fechas
Decisión: **no se convierte** la columna `fecha`. Para reportes se usa `fecha_dt` (ver documento 02).
- Reconoce dd/mm/aaaa y aaaa-mm-dd; queda vacía si el texto no es una fecha.
- No detecta fechas con día y mes intercambiados.
- `vw_movimientos` no incluye `fecha_dt` (se puede agregar si el equipo lo pide).

Diagnóstico opcional, solo lectura: consultas F1 (formatos) y F3 (pares `_M`/`_S` con fechas distintas) de `fase5_0_fechas_diagnostico.sql`.
