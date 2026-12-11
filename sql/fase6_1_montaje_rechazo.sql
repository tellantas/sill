-- =====================================================================
-- SILL · FASE 6 · PASO 1: PROFUNDIDAD EN EL MONTAJE Y RECHAZO DE REENCAUCHE
-- ---------------------------------------------------------------------
-- Ejecutar COMPLETO, una sola vez, JUSTO ANTES de hacer merge del PR
-- (la app anterior no envía profundidades y el montaje le fallaría).
-- Reversión: sql/fase6_1_reversion.sql
--
-- 1. sill_montar_llanta pide la profundidad (mm, mayor a 0 y hasta 30).
--    La app la mide una vez y la envía en los 3 parámetros (una llanta al
--    montar tiene el labrado parejo). Se guarda en el servicio de montaje
--    (_S): cada vida arranca con su profundidad real medida y no con la
--    del catálogo.
--
-- 2. sill_rechazar_reencauche: la planta no aprueba el reencauche y la
--    llanta pasa a FVU. Guarda un movimiento (_M) 'rechazo_reencauche'
--    con nueva disponibilidad FVU, el código de clasificacion_fvu en
--    comentario_fvu y la vida que tenía (no se suma vida). Sin placa ni
--    km, igual que la aprobación: no afecta km del vehículo ni contador.
--
-- 3. vw_movimientos y vw_ultimo_movimiento_llanta incluyen el tipo
--    'rechazo_reencauche' (estado resultante: FVU).
--
-- Después de ejecutar este archivo, ejecutar de nuevo la PARTE 2 de
-- sql/fase4_3_vista_fvu.sql (ya actualizada) para que vw_fvu tome el
-- rechazo como el registro de retiro.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. MONTAJE CON PROFUNDIDADES
-- ---------------------------------------------------------------------
-- Se borra la versión anterior: con dos versiones la API no sabe cuál usar
drop function if exists sill_montar_llanta(text, text, text, numeric, text, text, text, text, date);

create or replace function sill_montar_llanta(
  p_id_llanta     text,
  p_placa         text,
  p_posicion      text,
  p_kilometraje   numeric,
  p_profundidad_1 numeric default null,   -- interna (mm)
  p_profundidad_2 numeric default null,   -- centro (mm)
  p_profundidad_3 numeric default null,   -- externa (mm)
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
  if coalesce(p_profundidad_1, 0) <= 0 or coalesce(p_profundidad_2, 0) <= 0
     or coalesce(p_profundidad_3, 0) <= 0 then
    raise exception 'Debes medir e ingresar la profundidad de la llanta';
  end if;
  if greatest(p_profundidad_1, p_profundidad_2, p_profundidad_3) > 30 then
    raise exception 'Las profundidades no pueden ser mayores a 30 mm';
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

  -- Servicio (_S): historial de servicios, con la profundidad medida al montar
  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, p_placa, p_posicion, v_vida, coalesce(v_veh.tipologia, ''), 'montaje', 'al_piso',
          p_kilometraje, false, '', p_profundidad_1, p_profundidad_2, p_profundidad_3,
          false, false, false, false, false, false, '', '',
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s, 'posicion', v_pos);
end;
$$;


-- ---------------------------------------------------------------------
-- 2. RECHAZO DE REENCAUCHE → FVU
-- ---------------------------------------------------------------------
create or replace function sill_rechazar_reencauche(
  p_id_llanta     text,
  p_codigo_fvu    text,                 -- código de clasificacion_fvu (obligatorio)
  p_observaciones text default '',      -- comentario libre (opcional)
  p_usuario       text default 'sistema',
  p_fecha         date default current_date)
returns jsonb
language plpgsql
as $$
declare
  v_ll     llantas%rowtype;
  v_codigo text := coalesce(trim(p_codigo_fvu), '');
  v_id_m   text;
  v_ahora  timestamptz := now();
begin
  if v_codigo = '' then
    raise exception 'Debes elegir la clasificación del FVU';
  end if;
  if not exists (select 1 from clasificacion_fvu where codigo::text = v_codigo) then
    raise exception 'El código FVU % no existe en la clasificación', v_codigo;
  end if;

  select * into v_ll from llantas where id_llanta = p_id_llanta for update;
  if not found then
    raise exception 'No se encontró la llanta %', p_id_llanta;
  end if;
  if not (v_ll.disponibilidad = 'reencauche' and v_ll.estado_reencauche = 'condicionada_planta') then
    raise exception 'La llanta % ya no está pendiente de aprobación (estado actual: %)',
                    p_id_llanta, v_ll.disponibilidad;
  end if;

  update llantas
     set disponibilidad     = 'FVU',
         estado_reencauche  = 'rechazado',
         fecha_modificacion = v_ahora
   where id_llanta = p_id_llanta;

  v_id_m := sill_siguiente_id('servicios', 'id_servicio', sill_id_cliente(v_ll.nit_cliente) || '_M', 3);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                         ref_reencauche, precio_reencauche, observaciones, comentario_fvu,
                         operario, usuario_registro, "timestamp")
  values (v_id_m, '', '', to_char(p_fecha, 'YYYY-MM-DD'), p_id_llanta, '', '',
          coalesce(v_ll.vida_actual, 1), 'rechazo_reencauche', 0, 'FVU', '', '', 0,
          coalesce(trim(p_observaciones), ''), v_codigo,
          '', coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m);
end;
$$;


-- ---------------------------------------------------------------------
-- 3. VISTAS DE MOVIMIENTOS: el rechazo es un movimiento (no un servicio)
-- ---------------------------------------------------------------------
-- Mismas columnas que antes; solo se agrega el tipo 'rechazo_reencauche'.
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
  where s.tipo_servicio = any (array['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche', 'rechazo_reencauche'])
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
         when 'rechazo_reencauche'    then 'FVU'
       end                    as estado_resultante,
       s.kilometraje,
       s.operario,
       s.usuario_registro     as usuario,
       s."timestamp"
  from servicios s
 where s.tipo_servicio in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche',
                           'rechazo_reencauche')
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


-- ---------------------------------------------------------------------
-- 4. VERIFICACIÓN (ejecutar aparte)
-- ---------------------------------------------------------------------
-- Deben salir 2 filas, una por función, con sus parámetros nuevos
-- select p.proname, pg_get_function_arguments(p.oid)
--   from pg_proc p
--  where p.proname in ('sill_montar_llanta', 'sill_rechazar_reencauche');
