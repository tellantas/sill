-- =====================================================================
-- SILL · FASE 3 · PASO 5: REVERSIÓN DE LA SEGUNDA CORRECCIÓN
-- ---------------------------------------------------------------------
-- Devuelve a su valor original solo lo corregido en el paso 5 (filas de
-- km_correccion con sospecha "... (fino)"), si no se cambió después desde
-- la app, y borra esas propuestas. Lo del paso 3 queda como está.
-- Los triggers recalculan solos km_llanta, km totales, costos/km y el km
-- actual de los vehículos. Ejecutar COMPLETO.
-- =====================================================================
begin;

update servicios s set kilometraje = r.valor_anterior
  from km_correccion_respaldo r join km_correccion c on c.id = r.id_correccion
 where c.sospecha like '%(fino)' and r.tabla = 'servicios' and r.columna = 'kilometraje'
   and r.id_registro = s.id_servicio and s.kilometraje = r.valor_nuevo;

update alineaciones a set kilometraje = r.valor_anterior
  from km_correccion_respaldo r join km_correccion c on c.id = r.id_correccion
 where c.sospecha like '%(fino)' and r.tabla = 'alineaciones' and r.columna = 'kilometraje'
   and r.id_registro = a.id_alineacion and a.kilometraje = r.valor_nuevo;

update llantas l set km_ultimo_montaje = r.valor_anterior
  from km_correccion_respaldo r join km_correccion c on c.id = r.id_correccion
 where c.sospecha like '%(fino)' and r.tabla = 'llantas' and r.columna = 'km_ultimo_montaje'
   and r.id_registro = l.id_llanta and l.km_ultimo_montaje = r.valor_nuevo;

delete from km_correccion_respaldo r using km_correccion c
 where c.id = r.id_correccion and c.sospecha like '%(fino)';
delete from km_correccion where sospecha like '%(fino)';

commit;
