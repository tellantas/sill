-- =====================================================================
-- SILL · FASE 3 · PASO 4: REGLA DE KM DEL VEHÍCULO Y CONTADOR POR LLANTA
-- ---------------------------------------------------------------------
-- Ejecutar COMPLETO, una sola vez, ANTES de desplegar la app nueva.
-- Reversión: sql/fase3_4_reversion.sql
--
-- 1. REGLA DEL VEHÍCULO (servicios y alineaciones nuevos)
--    El km de un registro nuevo no puede ser menor que el último km del
--    vehículo hasta esa fecha (sí puede ser igual). Si es un registro de
--    hoy, se compara con vehiculos.kilometraje_actual.
--    · Solo aplica a INSERT: las ediciones de la app son correcciones.
--    · Registros sin placa o con km 0 (llanta sin montar, aprobación de
--      reencauche) no se validan.
--    vehiculos.kilometraje_actual = km del último día registrado
--    (y fecha_km_actual = ese día). Se mantiene solo.
--
-- 2. CONTADOR DE KM POR LLANTA (servicios.km_llanta)
--    km acumulados por la llanta en cada registro, aunque cambie de
--    vehículo. Se calcula por "tramos": un tramo es la serie de registros
--    seguidos de la llanta en el mismo vehículo, hasta un desmontaje.
--    · Dentro del tramo suma lo que avanza el km del vehículo (nunca resta:
--      una baja cuenta 0).
--    · Sin montar (sin placa), al cambiar de vehículo o después de un
--      desmontaje el contador queda CONGELADO.
--    llantas.kilometros_totales = último km_llanta (incluye el tramo en curso).
--    Costo/km por vida = precio de la vida / (km_llanta máx − mín de la vida).
--    Se recalcula solo después de cada alta, edición o borrado de servicios.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. COLUMNAS E ÍNDICES
-- ---------------------------------------------------------------------
alter table servicios add column if not exists km_llanta numeric;
alter table vehiculos add column if not exists fecha_km_actual date;

create index if not exists idx_servicios_placa_fecha_dt    on servicios    (placa_vehiculo, fecha_dt);
create index if not exists idx_alineaciones_placa_fecha_dt on alineaciones (placa_vehiculo, fecha_dt);
create index if not exists idx_servicios_llanta_fecha_dt   on servicios    (id_llanta, fecha_dt);


-- ---------------------------------------------------------------------
-- 2. FUNCIONES
-- ---------------------------------------------------------------------
-- 2.1 Formato de km para mensajes: 478575 → 478.575
create or replace function sill_formato_km(p_km numeric)
returns text
language sql immutable
as $$
  select replace(to_char(round(coalesce(p_km, 0)), 'FM999,999,999,990'), ',', '.')
$$;


-- 2.2 Costos/km por vida con km_llanta (p_ids null = todas las llantas)
create or replace function sill_recalcular_costos_km(p_ids text[] default null)
returns integer
language plpgsql
as $$
declare
  v_filas integer;
begin
  with km as (
    select id_llanta, vida, count(*) as n, max(km_llanta) - min(km_llanta) as km
      from servicios
     where (p_ids is null or id_llanta = any (p_ids)) and vida between 1 and 4
       and km_llanta is not null
     group by id_llanta, vida
  ),
  calc as (
    select l.id_llanta,
           least(coalesce(l.vida_actual, 1) + 1, 4) as vmax,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida1 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 1), 0) as c1,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida2 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 2), 0) as c2,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida3 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 3), 0) as c3,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida4 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 4), 0) as c4
      from llantas l
     where p_ids is null or l.id_llanta = any (p_ids)
  )
  update llantas l
     set costo_km_vida1 = case when c.vmax >= 1 then c.c1 else l.costo_km_vida1 end,
         costo_km_vida2 = case when c.vmax >= 2 then c.c2 else l.costo_km_vida2 end,
         costo_km_vida3 = case when c.vmax >= 3 then c.c3 else l.costo_km_vida3 end,
         costo_km_vida4 = case when c.vmax >= 4 then c.c4 else l.costo_km_vida4 end
    from calc c
   where c.id_llanta = l.id_llanta;
  get diagnostics v_filas = row_count;
  return v_filas;
end;
$$;


-- 2.3 Contador km_llanta, kilometros_totales y costos (p_ids null = todas)
create or replace function sill_recalcular_km_llanta(p_ids text[] default null)
returns integer
language plpgsql
as $$
declare
  v_filas integer;
begin
  with base as (
    select id_servicio, id_llanta, coalesce(trim(placa_vehiculo), '') as placa, tipo_servicio,
           nullif(kilometraje, 0) as km, km_llanta, fecha_dt, "timestamp" as ts
      from servicios
     where coalesce(id_llanta, '') <> ''
       and (p_ids is null or id_llanta = any (p_ids))
  ),
  marcado as (   -- 1 = empieza un tramo nuevo
    select b.*,
           case when b.placa <> ''
                 and b.placa = lag(b.placa) over w
                 and lag(b.tipo_servicio) over w is distinct from 'desmontaje'
                then 0 else 1 end as nuevo_tramo
      from base b
    window w as (partition by id_llanta order by fecha_dt nulls first, ts nulls first, id_servicio)
  ),
  tramos as (
    select m.*,
           sum(nuevo_tramo) over (partition by id_llanta
                                  order by fecha_dt nulls first, ts nulls first, id_servicio
                                  rows unbounded preceding) as tramo
      from marcado m
  ),
  avance as (    -- lo que sube el km respecto al máximo anterior del tramo
    select t.*,
           greatest(0, t.km - max(t.km) over (partition by id_llanta, tramo
                                               order by fecha_dt nulls first, ts nulls first, id_servicio
                                               rows between unbounded preceding and 1 preceding)) as km_avance
      from tramos t
  ),
  calc as (
    select id_servicio, km_llanta,
           sum(coalesce(km_avance, 0)) over (partition by id_llanta
                                             order by fecha_dt nulls first, ts nulls first, id_servicio
                                             rows unbounded preceding) as km_nuevo
      from avance
  )
  update servicios s
     set km_llanta = c.km_nuevo
    from calc c
   where s.id_servicio = c.id_servicio
     and s.km_llanta is distinct from c.km_nuevo;
  get diagnostics v_filas = row_count;

  update llantas l
     set kilometros_totales = t.total
    from (select id_llanta, max(km_llanta) as total
            from servicios
           where coalesce(id_llanta, '') <> '' and (p_ids is null or id_llanta = any (p_ids))
           group by id_llanta) t
   where l.id_llanta = t.id_llanta
     and l.kilometros_totales is distinct from t.total;

  perform sill_recalcular_costos_km(p_ids);
  return v_filas;
end;
$$;


-- 2.4 kilometraje_actual de los vehículos = km del último día registrado
--     (p_placas null = todos)
create or replace function sill_recalcular_km_vehiculo(p_placas text[] default null)
returns integer
language plpgsql
as $$
declare
  v_filas integer;
begin
  with km as (
    select placa_vehiculo as placa, fecha_dt, kilometraje as km
      from servicios
     where kilometraje > 0 and fecha_dt is not null and coalesce(placa_vehiculo, '') <> ''
       and (p_placas is null or placa_vehiculo = any (p_placas))
    union all
    select placa_vehiculo, fecha_dt, kilometraje
      from alineaciones
     where kilometraje > 0 and fecha_dt is not null and coalesce(placa_vehiculo, '') <> ''
       and (p_placas is null or placa_vehiculo = any (p_placas))
  ),
  ultimo as (
    select distinct on (placa) placa, fecha_dt, km
      from (select placa, fecha_dt, max(km) as km from km group by 1, 2) d
     order by placa, fecha_dt desc
  ),
  nuevo as (
    select v.placa_vehiculo,
           coalesce(u.km, v.kilometraje_inicial, 0) as km,
           u.fecha_dt
      from vehiculos v
      left join ultimo u on u.placa = v.placa_vehiculo
     where p_placas is null or v.placa_vehiculo = any (p_placas)
  )
  update vehiculos v
     set kilometraje_actual = n.km,
         fecha_km_actual    = n.fecha_dt
    from nuevo n
   where v.placa_vehiculo = n.placa_vehiculo
     and (v.kilometraje_actual is distinct from n.km or v.fecha_km_actual is distinct from n.fecha_dt);
  get diagnostics v_filas = row_count;
  return v_filas;
end;
$$;


-- 2.5 Regla: el km de un vehículo no puede bajar (antes de cada INSERT)
create or replace function sill_validar_km_vehiculo()
returns trigger
language plpgsql
as $$
declare
  v_fecha  date;
  v_f1     date;
  v_f2     date;
  v_ultima date;
  v_km     numeric;
begin
  if coalesce(trim(new.placa_vehiculo), '') = '' or coalesce(new.kilometraje, 0) <= 0 then
    return new;    -- llanta sin montar / registro sin km: no se valida
  end if;
  v_fecha := sill_parse_fecha(new.fecha);
  if v_fecha is null then
    return new;
  end if;

  -- Bloquea el vehículo: dos registros simultáneos se validan uno tras otro
  perform 1 from vehiculos where placa_vehiculo = new.placa_vehiculo for update;
  if not found then
    return new;
  end if;

  select max(fecha_dt) into v_f1 from servicios
   where placa_vehiculo = new.placa_vehiculo and kilometraje > 0 and fecha_dt <= v_fecha;
  select max(fecha_dt) into v_f2 from alineaciones
   where placa_vehiculo = new.placa_vehiculo and kilometraje > 0 and fecha_dt <= v_fecha;
  v_ultima := greatest(v_f1, v_f2);

  if v_ultima is not null then
    select max(km) into v_km from (
      select kilometraje as km from servicios
       where placa_vehiculo = new.placa_vehiculo and fecha_dt = v_ultima and kilometraje > 0
      union all
      select kilometraje from alineaciones
       where placa_vehiculo = new.placa_vehiculo and fecha_dt = v_ultima and kilometraje > 0) x;

    if new.kilometraje < v_km then
      raise exception 'El vehículo % va en % km (registro del %). El kilometraje no puede ser menor: se ingresó % km.',
        new.placa_vehiculo, sill_formato_km(v_km), to_char(v_ultima, 'DD/MM/YYYY'), sill_formato_km(new.kilometraje)
        using errcode = 'check_violation';
    end if;
  end if;

  update vehiculos
     set kilometraje_actual = new.kilometraje,
         fecha_km_actual    = v_fecha
   where placa_vehiculo = new.placa_vehiculo
     and (fecha_km_actual is null or v_fecha > fecha_km_actual
          or (v_fecha = fecha_km_actual and new.kilometraje > coalesce(kilometraje_actual, 0)));
  return new;
end;
$$;


-- 2.6 Recalcular después de altas, ediciones y borrados (por sentencia)
--     pg_trigger_depth() > 1: el propio recálculo actualiza servicios y
--     no debe volver a dispararse.
create or replace function sill_trg_servicios_insert()
returns trigger
language plpgsql
as $$
begin
  if pg_trigger_depth() > 1 then return null; end if;
  perform sill_recalcular_km_llanta(array(
    select distinct id_llanta from nuevas where coalesce(id_llanta, '') <> ''));
  return null;
end;
$$;

create or replace function sill_trg_servicios_update()
returns trigger
language plpgsql
as $$
begin
  if pg_trigger_depth() > 1 then return null; end if;
  perform sill_recalcular_km_llanta(array(
    select id_llanta from nuevas where coalesce(id_llanta, '') <> ''
    union
    select id_llanta from viejas where coalesce(id_llanta, '') <> ''));
  perform sill_recalcular_km_vehiculo(array(
    select placa_vehiculo from nuevas where coalesce(placa_vehiculo, '') <> ''
    union
    select placa_vehiculo from viejas where coalesce(placa_vehiculo, '') <> ''));
  return null;
end;
$$;

create or replace function sill_trg_servicios_delete()
returns trigger
language plpgsql
as $$
begin
  if pg_trigger_depth() > 1 then return null; end if;
  perform sill_recalcular_km_llanta(array(
    select distinct id_llanta from viejas where coalesce(id_llanta, '') <> ''));
  perform sill_recalcular_km_vehiculo(array(
    select distinct placa_vehiculo from viejas where coalesce(placa_vehiculo, '') <> ''));
  return null;
end;
$$;

create or replace function sill_trg_alineaciones_update()
returns trigger
language plpgsql
as $$
begin
  if pg_trigger_depth() > 1 then return null; end if;
  perform sill_recalcular_km_vehiculo(array(
    select placa_vehiculo from nuevas where coalesce(placa_vehiculo, '') <> ''
    union
    select placa_vehiculo from viejas where coalesce(placa_vehiculo, '') <> ''));
  return null;
end;
$$;

create or replace function sill_trg_alineaciones_delete()
returns trigger
language plpgsql
as $$
begin
  if pg_trigger_depth() > 1 then return null; end if;
  perform sill_recalcular_km_vehiculo(array(
    select distinct placa_vehiculo from viejas where coalesce(placa_vehiculo, '') <> ''));
  return null;
end;
$$;


-- 2.7 Desmontaje: los km recorridos y totales salen del contador km_llanta
--     (misma firma que la versión de fase3_2; solo cambia el cálculo)
create or replace function sill_desmontar_llanta(
  p_id_llanta            text,
  p_nueva_disponibilidad text,      -- 'recambio' | 'reencauche' | 'FVU'
  p_kilometraje          numeric,
  p_codigo_fvu           text default '',   -- código de clasificacion_fvu (obligatorio si es FVU)
  p_observaciones        text default '',   -- comentario libre (opcional)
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
  v_km_inicio     numeric;
  v_km_recorridos numeric;
  v_total_km      numeric;
  v_disp          disponibilidad_llanta;
  v_estado_reenc  text;
  v_codigo        text := '';
  v_obs           text := coalesce(trim(p_observaciones), '');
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
  if p_nueva_disponibilidad = 'FVU' then
    v_codigo := coalesce(trim(p_codigo_fvu), '');
    if v_codigo = '' then
      raise exception 'Debes elegir la clasificación del FVU';
    end if;
    if not exists (select 1 from clasificacion_fvu where codigo::text = v_codigo) then
      raise exception 'El código FVU % no existe en la clasificación', v_codigo;
    end if;
  end if;

  select * into v_ll from llantas where id_llanta = p_id_llanta for update;
  if not found then
    raise exception 'No se encontró la llanta %', p_id_llanta;
  end if;
  if v_ll.disponibilidad <> 'al_piso' then
    raise exception 'La llanta % ya no está montada (estado actual: %)', p_id_llanta, v_ll.disponibilidad;
  end if;

  v_vida := coalesce(v_ll.vida_actual, 1);

  -- Contador al momento del último montaje de la llanta en este vehículo
  select km_llanta into v_km_inicio
    from servicios
   where id_llanta = p_id_llanta and tipo_servicio = 'montaje'
     and placa_vehiculo = v_ll.placa_actual and km_llanta is not null
   order by fecha_dt desc nulls last, "timestamp" desc nulls last, id_servicio desc
   limit 1;

  if p_nueva_disponibilidad = 'reencauche' then
    v_disp := 'reencauche'; v_estado_reenc := 'condicionada_planta';
  elsif p_nueva_disponibilidad = 'FVU' then
    v_disp := 'FVU'; v_estado_reenc := '';
  else
    v_disp := 'recambio'; v_estado_reenc := '';
  end if;

  update llantas
     set placa_actual       = '',
         posicion_actual    = '',
         disponibilidad     = v_disp,
         estado_reencauche  = v_estado_reenc,
         fecha_modificacion = v_ahora
   where id_llanta = p_id_llanta;

  select tipologia into v_tipologia from vehiculos where placa_vehiculo = v_ll.placa_actual;
  v_prefijo := sill_id_cliente(v_ll.nit_cliente);

  -- Movimiento (_M)
  v_id_m := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_M', 3);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                         ref_reencauche, precio_reencauche, observaciones, comentario_fvu,
                         operario, usuario_registro, "timestamp")
  values (v_id_m, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          'desmontaje', p_kilometraje, p_nueva_disponibilidad, '', '', 0, v_obs, v_codigo,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  -- Servicio (_S)
  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, observaciones, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          coalesce(v_tipologia, ''), 'desmontaje', p_nueva_disponibilidad, p_kilometraje, false, '',
          0, 0, 0, false, false, false, false, false, false, '', v_codigo, v_obs,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  -- Los triggers ya recalcularon km_llanta y kilometros_totales
  select km_llanta into v_total_km from servicios where id_servicio = v_id_s;
  v_total_km      := coalesce(v_total_km, 0);
  v_km_recorridos := case when v_km_inicio is not null then greatest(0, v_total_km - v_km_inicio)
                          else greatest(0, p_kilometraje - coalesce(v_ll.km_ultimo_montaje, 0)) end;

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s,
                            'km_recorridos', v_km_recorridos, 'kilometros_totales', v_total_km);
end;
$$;


-- ---------------------------------------------------------------------
-- 3. CÁLCULO INICIAL (antes de crear los triggers)
-- ---------------------------------------------------------------------
-- Respaldo de los valores que se recalculan (para la reversión)
create table if not exists respaldo_fase3_4_llantas as
  select id_llanta, kilometros_totales, costo_km_vida1, costo_km_vida2, costo_km_vida3, costo_km_vida4
    from llantas;
create table if not exists respaldo_fase3_4_vehiculos as
  select placa_vehiculo, kilometraje_actual from vehiculos;
alter table respaldo_fase3_4_llantas   enable row level security;
alter table respaldo_fase3_4_vehiculos enable row level security;

select sill_recalcular_km_llanta(null);
select sill_recalcular_km_vehiculo(null);


-- ---------------------------------------------------------------------
-- 4. TRIGGERS
-- ---------------------------------------------------------------------
drop trigger if exists trg_servicios_validar_km on servicios;
create trigger trg_servicios_validar_km
  before insert on servicios
  for each row execute function sill_validar_km_vehiculo();

drop trigger if exists trg_alineaciones_validar_km on alineaciones;
create trigger trg_alineaciones_validar_km
  before insert on alineaciones
  for each row execute function sill_validar_km_vehiculo();

drop trigger if exists trg_servicios_km_insert on servicios;
create trigger trg_servicios_km_insert
  after insert on servicios
  referencing new table as nuevas
  for each statement execute function sill_trg_servicios_insert();

drop trigger if exists trg_servicios_km_update on servicios;
create trigger trg_servicios_km_update
  after update on servicios
  referencing old table as viejas new table as nuevas
  for each statement execute function sill_trg_servicios_update();

drop trigger if exists trg_servicios_km_delete on servicios;
create trigger trg_servicios_km_delete
  after delete on servicios
  referencing old table as viejas
  for each statement execute function sill_trg_servicios_delete();

drop trigger if exists trg_alineaciones_km_update on alineaciones;
create trigger trg_alineaciones_km_update
  after update on alineaciones
  referencing old table as viejas new table as nuevas
  for each statement execute function sill_trg_alineaciones_update();

drop trigger if exists trg_alineaciones_km_delete on alineaciones;
create trigger trg_alineaciones_km_delete
  after delete on alineaciones
  referencing old table as viejas
  for each statement execute function sill_trg_alineaciones_delete();


-- Que la API de Supabase vea de inmediato los cambios
notify pgrst, 'reload schema';


-- ---------------------------------------------------------------------
-- 5. RESUMEN (lo que muestra Supabase al terminar)
-- ---------------------------------------------------------------------
select
  (select count(*) from servicios where km_llanta is not null)                     as servicios_con_km_llanta,
  (select count(*) from llantas where kilometros_totales > 0)                      as llantas_con_km,
  (select round(avg(kilometros_totales)) from llantas where kilometros_totales > 0) as km_promedio_por_llanta,
  (select max(kilometros_totales) from llantas)                                    as km_maximo_llanta,
  (select count(*) from vehiculos where kilometraje_actual > 0)                    as vehiculos_con_km_actual,
  (select count(*) from pg_trigger where tgname like 'trg_%_km%' and not tgisinternal) as triggers_creados;
