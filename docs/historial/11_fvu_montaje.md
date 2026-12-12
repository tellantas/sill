# 11 · Vista FVU, rechazo de reencauche y profundidad en el montaje

**SQL:** `sql/fase4_3_vista_fvu.sql` (Parte 2 ejecutada) · `sql/fase6_1_montaje_rechazo.sql` y su complemento `sql/fase6_1b_rechazo.sql` (reversión: `sql/fase6_1_reversion.sql`)
**App:** PR de la fase 6.1

## Objetivo
Tener un informe de fin de vida útil (FVU) por llanta, y que la app registre los dos datos que el informe necesita: la causa del FVU cuando la planta rechaza un reencauche y la profundidad real con la que arranca cada vida.

## Vista `vw_fvu` (una fila por llanta en FVU)
- Marca y referencia de la llanta y de cada reencauche (del catálogo, o del texto guardado).
- Registro de retiro, en este orden: rechazo de reencauche o desmontaje a FVU → desmontaje con comentario FVU → otro registro con comentario → último desmontaje. Placa, posición y km salen del último desmontaje cuando el retiro no los tiene.
- Código FVU, descripción y categoría (de `clasificacion_fvu`), y observaciones.
- km total y por vida (contador `km_llanta`), profundidad inicial/final y mm consumidos por vida, precios y costo/km por vida.
- Si la profundidad final de una vida es mayor que la inicial, los mm consumidos quedan en **0**. En producción fueron 38 llantas: la mayoría por diferencias de medición (≤ 3 mm). Seis tienen saltos grandes (posible reencauche sin registrar) y se enviaron al equipo para buscar las planillas (consulta R5).
- Costo/km total, mm por 1.000 km y km por mm. (Estaban en una segunda vista, `vw_fvu_informe`, que se eliminó porque no la usaba nada: sus columnas quedaron en `vw_fvu`.)

Resultado en producción: 1.400 llantas FVU; 1.398 toman el retiro del desmontaje con comentario. Los códigos FVU aún no están homologados; la vista toma la descripción del catálogo cuando exista.

## Cambios en la app (fase 6.1)
1. **Rechazo de reencauche → FVU** (Estado de Llantas › Aprobar Reencauches): antes una llanta rechazada en planta no pasaba realmente a FVU. Ahora se marca, se elige la clasificación FVU y se confirma. La llanta queda `FVU`, `estado_reencauche = 'rechazado'`, sin sumar vida, y queda el movimiento `rechazo_reencauche`.
2. **Profundidad obligatoria en el montaje**: se pide una sola profundidad (> 0 y ≤ 30 mm), porque una llanta al montar tiene el labrado parejo; la app la replica en `profundidad_1..3` del servicio `_S`. Así cada vida tiene su profundidad inicial medida y no depende del catálogo, que cambia según el país de fabricación.

## SQL principal
```sql
-- Montaje: nuevos parámetros (la base también los valida)
select sill_montar_llanta('ID', 'PLACA', 'POS', 120000, 17.5, 17.5, 17.5);

-- Rechazo de reencauche
select sill_rechazar_reencauche('ID', '61H', 'carcasa con separación', 'usuario');

-- Revisión
select origen_retiro, count(*) from vw_fvu group by 1;
```
`vw_movimientos` y `vw_ultimo_movimiento_llanta` incluyen el tipo `rechazo_reencauche` (estado resultante FVU).

## Orden de despliegue
1. Ejecutar `fase6_1_montaje_rechazo.sql` completo.
2. Ejecutar de nuevo la Parte 2 de `fase4_3_vista_fvu.sql`.
3. Hacer merge del PR enseguida (la app anterior no envía profundidades).

## Pendientes conocidos
- En producción, `fase6_1` creó el montaje pero no el rechazo; se completó con `fase6_1b_rechazo.sql`.
- La carga masiva de CSV no exige profundidades en los montajes.
- Homologar los códigos de `clasificacion_fvu`.
