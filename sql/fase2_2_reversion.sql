-- =====================================================================
-- SILL · FASE 2 · REVERSIÓN (solo si hay que deshacer fase2_1_cambios.sql)
-- ---------------------------------------------------------------------
-- Deja la base como estaba antes de la Fase 2. No borra datos: solo
-- quita lo que se agregó (índices, columnas calculadas, vistas y
-- funciones) y restaura vw_movimientos a su definición original.
-- Si la app ya usa las funciones sill_*, primero hay que volver a la
-- versión anterior de la app.
-- =====================================================================

drop index if exists ux_llantas_posicion_ocupada;

drop function if exists sill_recalcular_costos_km(text[]);
drop function if exists sill_rotar_llantas(text, numeric, jsonb, text, text, text, text, date);
drop function if exists sill_desmontar_llanta(text, text, numeric, text, text, text, text, text, date);
drop function if exists sill_montar_llanta(text, text, text, numeric, text, text, text, text, date);
drop function if exists sill_siguiente_id(text, text, text, int);
drop function if exists sill_max_consecutivo(text, text, text);
drop function if exists sill_ancho_consecutivo(text, text, text);
drop function if exists sill_id_cliente(text);

drop view if exists vw_ultimo_movimiento_llanta;

-- vw_movimientos original (filtraba solo por tipo)
create or replace view vw_movimientos as
 select id_servicio as id_movimiento, orden_trabajo, planilla, id_llanta, fecha, tipo_servicio as tipo,
        vida, placa_vehiculo, posicion, kilometraje, nueva_disponibilidad, marca_reencauche,
        ref_reencauche, precio_reencauche, observaciones, operario, usuario_registro as usuario
   from servicios
  where tipo_servicio = any (array['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche']);

drop index if exists idx_servicios_fecha_dt;
drop index if exists idx_alineaciones_fecha_dt;
alter table servicios    drop column if exists fecha_dt;
alter table alineaciones drop column if exists fecha_dt;
drop function if exists sill_normalizar_posicion(text, boolean);
drop function if exists sill_parse_fecha(text);

drop index if exists idx_servicios_id_patron;
drop index if exists idx_alineaciones_id_patron;
drop index if exists idx_llantas_id_patron;
drop index if exists idx_vehiculos_id_patron;
drop index if exists idx_servicios_timestamp;
drop index if exists idx_servicios_mov_llanta_ts;
drop index if exists idx_servicios_mov_m;
drop index if exists idx_llantas_nit_disp;

notify pgrst, 'reload schema';
