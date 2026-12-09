-- =====================================================================
-- SILL · FASE 3 · PASO 2: REVERSIÓN de fase3_2_catalogos.sql
-- ---------------------------------------------------------------------
-- Antes de ejecutarla, la app publicada debe ser la versión anterior a
-- los catálogos (la que llama sill_desmontar_llanta con p_razon_fvu).
-- OJO: borra las columnas id_reencauche1..3 y los ids que tengan.
-- =====================================================================

-- Desmontaje: versión anterior (razón FVU en texto libre)
drop function if exists sill_desmontar_llanta(text, text, numeric, text, text, text, text, text, text, date);

create or replace function sill_desmontar_llanta(
  p_id_llanta            text,
  p_nueva_disponibilidad text,
  p_kilometraje          numeric,
  p_razon_fvu            text default '',
  p_orden_trabajo        text default '',
  p_planilla             text default '',
  p_operario             text default '',
  p_usuario              text default 'sistema',
  p_fecha                date default current_date)
returns jsonb
language plpgsql
as $$
declare
  v_ll            llantas%rowtype;
  v_tipologia     text;
  v_prefijo       text;
  v_vida          smallint;
  v_km_recorridos numeric;
  v_total_km      numeric;
  v_disp          disponibilidad_llanta;
  v_estado_reenc  text;
  v_obs           text := '';
  v_id_m          text;
  v_id_s          text;
  v_ahora         timestamptz := now();
begin
  if coalesce(p_kilometraje, 0) <= 0 then
    raise exception 'Debes ingresar el kilometraje actual del vehículo';
  end if;
  if p_nueva_disponibilidad not in ('recambio', 'reencauche', 'FVU') then
    raise exception 'Nueva disponibilidad no válida: %', p_nueva_disponibilidad;
  end if;
  if p_nueva_disponibilidad = 'FVU' and coalesce(trim(p_razon_fvu), '') = '' then
    raise exception 'Debes especificar la razón del desecho';
  end if;

  select * into v_ll from llantas where id_llanta = p_id_llanta for update;
  if not found then
    raise exception 'No se encontró la llanta %', p_id_llanta;
  end if;
  if v_ll.disponibilidad <> 'al_piso' then
    raise exception 'La llanta % ya no está montada (estado actual: %)', p_id_llanta, v_ll.disponibilidad;
  end if;

  v_vida          := coalesce(v_ll.vida_actual, 1);
  v_km_recorridos := greatest(0, p_kilometraje - coalesce(v_ll.km_ultimo_montaje, 0));
  v_total_km      := coalesce(v_ll.kilometros_totales, 0) + v_km_recorridos;

  if p_nueva_disponibilidad = 'reencauche' then
    v_disp := 'reencauche'; v_estado_reenc := 'condicionada_planta';
  elsif p_nueva_disponibilidad = 'FVU' then
    v_disp := 'FVU'; v_estado_reenc := ''; v_obs := 'FVU: ' || p_razon_fvu;
  else
    v_disp := 'recambio'; v_estado_reenc := '';
  end if;

  update llantas
     set placa_actual = '', posicion_actual = '', kilometros_totales = v_total_km,
         disponibilidad = v_disp, estado_reencauche = v_estado_reenc, fecha_modificacion = v_ahora
   where id_llanta = p_id_llanta;

  select tipologia into v_tipologia from vehiculos where placa_vehiculo = v_ll.placa_actual;
  v_prefijo := sill_id_cliente(v_ll.nit_cliente);

  v_id_m := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_M', 3);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                         ref_reencauche, precio_reencauche, observaciones, operario, usuario_registro, "timestamp")
  values (v_id_m, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          'desmontaje', p_kilometraje, p_nueva_disponibilidad, '', '', 0, v_obs,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          coalesce(v_tipologia, ''), 'desmontaje', p_nueva_disponibilidad, p_kilometraje, false, '',
          0, 0, 0, false, false, false, false, false, false, '', v_obs,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s,
                            'km_recorridos', v_km_recorridos, 'kilometros_totales', v_total_km);
end;
$$;

-- vw_movimientos sin comentario_fvu (no se puede quitar una columna con
-- "create or replace": se recrea)
drop view if exists vw_movimientos;
create view vw_movimientos as
 select s.id_servicio as id_movimiento, s.orden_trabajo, s.planilla, s.id_llanta, s.fecha,
        s.tipo_servicio as tipo, s.vida, s.placa_vehiculo, s.posicion, s.kilometraje,
        s.nueva_disponibilidad, s.marca_reencauche, s.ref_reencauche, s.precio_reencauche,
        s.observaciones, s.operario, s.usuario_registro as usuario
   from servicios s
  where s.tipo_servicio = any (array['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche'])
    and (s.id_servicio ~ '(^|_)M[0-9]+'
         or not exists (select 1 from servicios m
                         where m.id_llanta = s.id_llanta and m.tipo_servicio = s.tipo_servicio
                           and m.kilometraje is not distinct from s.kilometraje
                           and m.id_servicio ~ '(^|_)M[0-9]+'
                           and m."timestamp" between s."timestamp" - interval '1 day'
                                                 and s."timestamp" + interval '1 day'));

-- Políticas de lectura creadas por fase3_2 (si se crearon)
drop policy if exists lectura_catalogo_catalogo_reencauche on catalogo_reencauche;
drop policy if exists lectura_catalogo_clasificacion_fvu on clasificacion_fvu;

-- Columnas id_reencauche1..3
alter table llantas drop constraint if exists fk_llantas_id_reencauche1;
alter table llantas drop constraint if exists fk_llantas_id_reencauche2;
alter table llantas drop constraint if exists fk_llantas_id_reencauche3;
alter table llantas drop column if exists id_reencauche1;
alter table llantas drop column if exists id_reencauche2;
alter table llantas drop column if exists id_reencauche3;

notify pgrst, 'reload schema';
