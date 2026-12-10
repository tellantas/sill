# 03 · Catálogos de reencauche y FVU

**PR:** #14 · **SQL:** `sql/fase3_2_catalogos.sql`, `sql/fase3_2_reversion.sql`

## Problema
La marca/referencia del reencauche y la razón de fin de vida útil (FVU) se escribían a mano, con muchas variantes del mismo dato.

## Cambio
- **Aprobación de reencauche:** marca, referencia, dimensión y rin se eligen de `catalogo_reencauche`. La llanta guarda `id_reencauche1..3` (llave al catálogo) y el texto en `reencauche1..3`.
- **Crear llanta:** opción "es un reencauche" (vida 2 y precio de vida 2).
- **Desmontaje FVU:** la causa se elige de `clasificacion_fvu`; el código va en `comentario_fvu` y el comentario libre en `observaciones`.
- `vw_movimientos` agrega la columna `comentario_fvu`.

## SQL principal
```sql
-- El script crea id_reencauche1..3 con el mismo tipo que catalogo_reencauche.id
-- y llave foránea al catálogo. Consulta de verificación:
select id_llanta, id_reencauche1, reencauche1 from llantas where id_reencauche1 is not null limit 20;
```
Reversión: `sql/fase3_2_reversion.sql`.
