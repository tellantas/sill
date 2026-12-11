-- =====================================================================
-- SILL · FASE 6 · PASO 1: REVERSIÓN
-- ---------------------------------------------------------------------
-- Devuelve el montaje sin profundidades (versión de fase2_1) y borra la
-- función de rechazo de reencauche, y las vistas de movimientos
-- quedan como antes (sin el tipo rechazo_reencauche). Ejecutar COMPLETO y volver a
-- desplegar la app anterior. Los registros ya guardados no se tocan.
-- =====================================================================
begin;

drop function if exists sill_rechazar_reencauche(text, text, text, text, date);
drop function if exists sill_montar_llanta(text, text, text, numeric, numeric, numeric, numeric,
                                           text, text, text, text, date);

create or replace function sill_montar_llanta(
  p_id_llanta     text,
  p_placa         text,
  p_posicion      text,
  p_kilometraje   numeric,
  p_orden_trabajo text default '',
  p_planilla      text default '',
  p_operario      text default '',
  p_usuario       text default 'sistema',
  p_fecha         date default current_date)
returns jsonb
language plpgsql
as $$
declare
  v_ll       llantas%rowtype;
  v_veh      vehiculos%rowtype;
  v_pos      text;
  v_ocupante text;
  v_prefijo  text;
  v_vida     smallint;
  v_id_m     text;
  v_id_s     text;
  v_ahora    timestamptz := now();
begin
  if coalesce(trim(p_posicion), '') = '' then
    raise exception 'Debes especificar la posición';
  end if;
  if coalesce(p_kilometraje, 0) <= 0 then
    raise exception 'Debes ingresar el kilometraje actual del vehículo';
  end if;

  select * into v_veh from vehiculos where placa_vehiculo = p_placa;
  if not found then
    raise exception 'No existe el vehículo %', p_placa;
  end if;

  -- Un montaje a la vez por vehículo (evita dos llantas en la misma posición)
  perform pg_advisory_xact_lock(hashtext('sill_placa:' || p_placa));

  select * into v_ll from llantas where id_llanta = p_id_llanta for update;
  if not found then
    raise exception 'No se encontró la llanta %', p_id_llanta;
  end if;
  if v_ll.nit_cliente is distinct from v_veh.nit_cliente then
    raise exception 'La llanta % no es del mismo cliente que el vehículo %', p_id_llanta, p_placa;
  end if;
  if not (v_ll.disponibilidad in ('llanta_nueva', 'recambio')
          or (v_ll.disponibilidad = 'reencauche' and v_ll.estado_reencauche = 'aprobado')) then
    raise exception 'La llanta % ya no está disponible (estado actual: %)', p_id_llanta, v_ll.disponibilidad;
  end if;

  v_pos := sill_normalizar_posicion(p_posicion);
  select id_llanta into v_ocupante
    from llantas
   where disponibilidad = 'al_piso' and placa_actual = p_placa
     and sill_normalizar_posicion(posicion_actual) = v_pos
   limit 1;
  if found then
    raise exception 'La posición % ya está ocupada por la llanta %', v_pos, v_ocupante;
  end if;

  v_vida := coalesce(v_ll.vida_actual, 1);

  update llantas
     set disponibilidad     = 'al_piso',
         placa_actual       = p_placa,
         posicion_actual    = p_posicion,
         estado_reencauche  = '',
         km_ultimo_montaje  = p_kilometraje,
         fecha_modificacion = v_ahora
   where id_llanta = p_id_llanta;

  v_prefijo := sill_id_cliente(v_veh.nit_cliente);

  -- Movimiento (_M): historial de movimientos
  v_id_m := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_M', 3);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                         ref_reencauche, precio_reencauche, observaciones, operario, usuario_registro, "timestamp")
  values (v_id_m, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
          p_id_llanta, p_placa, p_posicion, v_vida, 'montaje', p_kilometraje, '', '', '', 0, '',
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  -- Servicio (_S): historial de servicios
  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, p_placa, p_posicion, v_vida, coalesce(v_veh.tipologia, ''), 'montaje', 'al_piso',
          p_kilometraje, false, '', 0, 0, 0, false, false, false, false, false, false, '', '',
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s, 'posicion', v_pos);
end;
$$;


-- Vistas de movimientos sin el tipo rechazo_reencauche
create or replace view vw_movimientos as
 select s.id_servicio as id_movimiento,
        s.orden_trabajo,
        s.planilla,
        s.id_llanta,
        s.fecha,
        s.tipo_servicio as tipo,
        s.vida,
        s.placa_vehiculo,
        s.posicion,
        s.kilometraje,
        s.nueva_disponibilidad,
        s.marca_reencauche,
        s.ref_reencauche,
        s.precio_reencauche,
        s.observaciones,
        s.operario,
        s.usuario_registro as usuario,
        s.comentario_fvu
   from servicios s
  where s.tipo_servicio = any (array['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche'])
    and (s.id_servicio ~ '(^|_)M[0-9]+'
         or not exists (
              select 1
                from servicios m
               where m.id_llanta = s.id_llanta
                 and m.tipo_servicio = s.tipo_servicio
                 and m.kilometraje is not distinct from s.kilometraje
                 and m.id_servicio ~ '(^|_)M[0-9]+'
                 and m."timestamp" between s."timestamp" - interval '1 day'
                                       and s."timestamp" + interval '1 day'));

create or replace view vw_ultimo_movimiento_llanta as
select distinct on (s.id_llanta)
       s.id_llanta,
       s.id_servicio          as id_movimiento,
       s.tipo_servicio        as tipo,
       s.fecha,
       s.fecha_dt,
       s.placa_vehiculo,
       s.posicion,
       s.nueva_disponibilidad,
       case s.tipo_servicio
         when 'montaje'               then 'al_piso'
         when 'rotacion'              then 'al_piso'
         when 'desmontaje'            then coalesce(nullif(s.nueva_disponibilidad, ''),
                                                    nullif(s.disponibilidad, ''))
         when 'aprobacion_reencauche' then 'recambio'
       end                    as estado_resultante,
       s.kilometraje,
       s.operario,
       s.usuario_registro     as usuario,
       s."timestamp"
  from servicios s
 where s.tipo_servicio in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche')
   and s.id_llanta is not null
   and (s.id_servicio ~ '(^|_)M[0-9]+'
        or not exists (
             select 1
               from servicios m
              where m.id_llanta = s.id_llanta
                and m.tipo_servicio = s.tipo_servicio
                and m.kilometraje is not distinct from s.kilometraje
                and m.id_servicio ~ '(^|_)M[0-9]+'
                and m."timestamp" between s."timestamp" - interval '1 day'
                                      and s."timestamp" + interval '1 day'))
 order by s.id_llanta,
          s.fecha_dt desc nulls last,
          s."timestamp" desc nulls last,
          (s.id_servicio ~ '(^|_)M[0-9]+') desc,
          s.id_servicio desc;

commit;
