-- =====================================================================
-- SILL · FASE 6 · PASO 1b: RECHAZO DE REENCAUCHE (complemento)
-- ---------------------------------------------------------------------
-- Las secciones 2 y 3 de fase6_1_montaje_rechazo.sql, solas. Para cuando
-- el montaje con profundidad ya quedó creado pero el rechazo no.
-- Se puede ejecutar más de una vez. Ejecutar COMPLETO, SIN seleccionar
-- texto en el editor (con texto seleccionado solo se ejecuta esa parte).
-- Reversión: sql/fase6_1_reversion.sql
-- =====================================================================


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
-- VERIFICACIÓN (ejecutar aparte, una consulta a la vez)
-- ---------------------------------------------------------------------
-- V1. Deben salir 2 filas
-- select p.proname, pg_get_function_arguments(p.oid)
--   from pg_proc p
--  where p.proname in ('sill_montar_llanta', 'sill_rechazar_reencauche');

-- V2. Las dos vistas deben decir true
-- select viewname, definition like '%rechazo_reencauche%' as incluye_rechazo
--   from pg_views
--  where viewname in ('vw_movimientos', 'vw_ultimo_movimiento_llanta');
