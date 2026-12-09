-- =====================================================================
-- SILL · FASE 3 · PASO 3: REVERSIÓN DE LA CORRECCIÓN DE KILOMETRAJES
-- ---------------------------------------------------------------------
-- Devuelve a su valor original todo lo que corrigió la PARTE 2 de
-- sql/fase3_3_correccion_km.sql (solo si el valor no se cambió después
-- desde la app) y borra las tablas km_correccion y km_correccion_respaldo.
-- Ejecutar completo.
-- =====================================================================
begin;

update servicios s set kilometraje = r.valor_anterior
  from km_correccion_respaldo r
 where r.tabla = 'servicios' and r.columna = 'kilometraje'
   and r.id_registro = s.id_servicio and s.kilometraje = r.valor_nuevo;

update alineaciones a set kilometraje = r.valor_anterior
  from km_correccion_respaldo r
 where r.tabla = 'alineaciones' and r.columna = 'kilometraje'
   and r.id_registro = a.id_alineacion and a.kilometraje = r.valor_nuevo;

update llantas l set km_ultimo_montaje = r.valor_anterior
  from km_correccion_respaldo r
 where r.tabla = 'llantas' and r.columna = 'km_ultimo_montaje'
   and r.id_registro = l.id_llanta and l.km_ultimo_montaje = r.valor_nuevo;

drop table if exists km_correccion_respaldo;
drop table if exists km_correccion;

commit;
