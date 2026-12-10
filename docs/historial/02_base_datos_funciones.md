# 02 · Base de datos: índices, fecha real, vistas y funciones de montaje

**PR:** #12 y #13 · **SQL:** `sql/fase2_0_diagnostico.sql`, `sql/fase2_1_cambios.sql`, `sql/fase2_2_reversion.sql`

## Problema
- `servicios.fecha` es texto con dos formatos (dd/mm/aaaa y aaaa-mm-dd): no se podía filtrar ni ordenar por fecha.
- `vw_movimientos` mostraba dos veces cada montaje/desmontaje (registro `_M` y `_S`).
- Montar, desmontar y rotar eran varias escrituras sueltas: si una fallaba, los datos quedaban a medias.

## Cambio
- **Índices** para IDs, historial por fecha y último movimiento de cada llanta.
- **`fecha_dt`:** columna de fecha real calculada automáticamente desde el texto (`sill_parse_fecha`). Reconoce los dos formatos; queda vacía si el texto no es una fecha.
- **`vw_movimientos`:** todos los `_M` más los `_S` históricos que no tienen su `_M`.
- **`vw_ultimo_movimiento_llanta`:** último movimiento y estado resultante de cada llanta.
- **Funciones "todo o nada":** `sill_montar_llanta`, `sill_desmontar_llanta`, `sill_rotar_llantas`. La base valida disponibilidad y posición en el mismo instante y guarda todo o nada. La app las llama con `db.llamar_funcion`.
- **IDs:** `sill_siguiente_id` respeta el ancho existente (SI08_S053617 → SI08_S053618).

## SQL principal
```sql
-- Fecha real a partir del texto
alter table servicios    add column if not exists fecha_dt date generated always as (sill_parse_fecha(fecha)) stored;
alter table alineaciones add column if not exists fecha_dt date generated always as (sill_parse_fecha(fecha)) stored;

-- Filtrar por fecha real (cualquiera de los dos formatos del texto)
select count(*) from servicios where fecha_dt between date '2026-01-01' and date '2026-12-31';
```
Reversión completa: `sql/fase2_2_reversion.sql`.
