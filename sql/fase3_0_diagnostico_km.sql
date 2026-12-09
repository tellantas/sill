-- =====================================================================
-- SILL · FASE 3 · PASO 0: DIAGNÓSTICO DE KILOMETRAJES (solo lectura)
-- ---------------------------------------------------------------------
-- No cambia nada. Son 3 consultas (K1, K2 y K3): el SQL Editor de
-- Supabase solo muestra el resultado de la última, así que hay que
-- ejecutarlas UNA POR UNA (seleccionar el texto de la consulta y Run)
-- y enviar cada resultado.
--
-- Sirven para preparar dos reglas nuevas:
--   1. El kilometraje de un VEHÍCULO no puede bajar (puede repetirse).
--   2. Cada LLANTA lleva su propio contador de km (km_llanta) que
--      suma lo rodado en todos los vehículos donde estuvo montada.
--
-- Montajes y desmontajes: se usan los registros de la vista de
-- movimientos (los _M y los _S que no tienen un _M gemelo), para no
-- contar dos veces el mismo evento.
-- =====================================================================


-- ---------------------------------------------------------------------
-- K1. RESUMEN (una tabla con todos los indicadores)
-- ---------------------------------------------------------------------
with
-- Kilometrajes de cada vehículo (servicios + alineaciones), por día
km_vehiculo as (
  select placa_vehiculo as placa, fecha_dt, kilometraje as km
    from servicios
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
  union all
  select placa_vehiculo, fecha_dt, kilometraje
    from alineaciones
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
),
por_dia as (
  select placa, fecha_dt, min(km) as km_min, max(km) as km_max
    from km_vehiculo group by 1, 2
),
-- Un día "baja" si su menor km es menor que el mayor km de los días anteriores
bajas as (
  select placa, fecha_dt, km_min,
         max(km_max) over (partition by placa order by fecha_dt
                           rows between unbounded preceding and 1 preceding) as max_anterior
    from por_dia
),
max_vehiculo as (
  select placa, max(km_max) as km_max from por_dia group by 1
),
-- Montajes y desmontajes sin duplicar
mov as (
  select s.id_servicio, s.id_llanta, s.tipo_servicio as tipo, s.placa_vehiculo as placa,
         s.kilometraje as km, s.vida, s.fecha_dt, s."timestamp" as ts
    from servicios s
   where s.tipo_servicio in ('montaje', 'desmontaje') and s.id_llanta is not null
     and (s.id_servicio ~ '(^|_)M[0-9]+'
          or not exists (select 1 from servicios m
                          where m.id_llanta = s.id_llanta and m.tipo_servicio = s.tipo_servicio
                            and m.kilometraje is not distinct from s.kilometraje
                            and m.id_servicio ~ '(^|_)M[0-9]+'
                            and m."timestamp" between s."timestamp" - interval '1 day'
                                                  and s."timestamp" + interval '1 day'))
),
seq as (
  select mov.*,
         lag(tipo)  over w as tipo_ant,
         lag(km)    over w as km_ant,
         lag(placa) over w as placa_ant
    from mov
  window w as (partition by id_llanta order by fecha_dt nulls last, ts nulls last, id_servicio)
),
-- Tramo = un montaje seguido de su desmontaje en el mismo vehículo
tramos as (
  select id_llanta, vida, placa, km - km_ant as km_tramo
    from seq
   where tipo = 'desmontaje' and tipo_ant = 'montaje' and placa is not distinct from placa_ant
),
suma_tramos as (
  select id_llanta, sum(km_tramo) as km from tramos where km_tramo >= 0 group by 1
),
vehiculos_por_vida as (
  select id_llanta, vida, count(distinct placa) as n_vehiculos
    from mov where tipo = 'montaje' and coalesce(placa, '') <> '' group by 1, 2
)
select orden, indicador, valor from (
  select 1 as orden, 'Servicios totales' as indicador, (select count(*) from servicios) as valor
  union all
  select 2, 'Servicios con km 0 o vacío (sin contar aprobaciones de reencauche)',
         (select count(*) from servicios
           where coalesce(kilometraje, 0) = 0 and tipo_servicio <> 'aprobacion_reencauche')
  union all
  select 3, 'Vehículos registrados', (select count(*) from vehiculos)
  union all
  select 4, 'Vehículos con kilometraje_actual en 0 o vacío',
         (select count(*) from vehiculos where coalesce(kilometraje_actual, 0) = 0)
  union all
  select 5, 'Vehículos con kilometraje_actual menor que su mayor km registrado',
         (select count(*) from vehiculos v join max_vehiculo m on m.placa = v.placa_vehiculo
           where coalesce(v.kilometraje_actual, 0) < m.km_max)
  union all
  select 6, 'Vehículos con al menos un día en que el km BAJA',
         (select count(distinct placa) from bajas where km_min < max_anterior)
  union all
  select 7, 'Días (vehículo + fecha) en que el km BAJA',
         (select count(*) from bajas where km_min < max_anterior)
  union all
  select 8, 'Llantas que han estado montadas en más de un vehículo',
         (select count(*) from (select id_llanta from mov where tipo = 'montaje' and coalesce(placa, '') <> ''
                                 group by 1 having count(distinct placa) > 1) x)
  union all
  select 9, 'Llantas con más de un vehículo en la MISMA vida (costo/km mal calculado hoy)',
         (select count(distinct id_llanta) from vehiculos_por_vida where n_vehiculos > 1)
  union all
  select 10, 'Desmontajes con su montaje previo en el mismo vehículo (tramos completos)',
         (select count(*) from tramos)
  union all
  select 11, 'Desmontajes SIN montaje previo en el mismo vehículo',
         (select count(*) from seq where tipo = 'desmontaje'
             and not (tipo_ant = 'montaje' and placa is not distinct from placa_ant))
  union all
  select 12, 'Tramos con km negativos (km al desmontar menor que al montar)',
         (select count(*) from tramos where km_tramo < 0)
  union all
  select 13, 'Llantas cuyo kilometros_totales difiere en más de 1 km de la suma de sus tramos',
         (select count(*) from llantas l join suma_tramos t using (id_llanta)
           where abs(coalesce(l.kilometros_totales, 0) - t.km) > 1)
  union all
  select 14, 'Llantas montadas (al_piso) con km_ultimo_montaje en 0 o vacío',
         (select count(*) from llantas where disponibilidad = 'al_piso' and coalesce(km_ultimo_montaje, 0) = 0)
) r
order by orden;


-- ---------------------------------------------------------------------
-- K2. LOS 30 VEHÍCULOS CON MÁS DÍAS EN QUE EL KM BAJA
-- ---------------------------------------------------------------------
-- caida_maxima: cuánto bajó el km respecto al mayor km de días anteriores.
-- ejemplo_fecha / ejemplo_km: el día con la mayor caída.
with
km_vehiculo as (
  select placa_vehiculo as placa, fecha_dt, kilometraje as km
    from servicios
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
  union all
  select placa_vehiculo, fecha_dt, kilometraje
    from alineaciones
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
),
por_dia as (
  select placa, fecha_dt, min(km) as km_min, max(km) as km_max from km_vehiculo group by 1, 2
),
bajas as (
  select placa, fecha_dt, km_min,
         max(km_max) over (partition by placa order by fecha_dt
                           rows between unbounded preceding and 1 preceding) as max_anterior
    from por_dia
)
select b.placa,
       v.nit_cliente,
       count(*)                                         as dias_con_baja,
       max(b.max_anterior - b.km_min)                   as caida_maxima,
       (array_agg(b.fecha_dt order by b.max_anterior - b.km_min desc))[1] as ejemplo_fecha,
       (array_agg(b.km_min   order by b.max_anterior - b.km_min desc))[1] as ejemplo_km,
       (array_agg(b.max_anterior order by b.max_anterior - b.km_min desc))[1] as km_maximo_antes,
       (select max(km_max) from por_dia p where p.placa = b.placa) as km_maximo_registrado
  from bajas b
  left join vehiculos v on v.placa_vehiculo = b.placa
 where b.km_min < b.max_anterior
 group by b.placa, v.nit_cliente
 order by dias_con_baja desc, caida_maxima desc
 limit 30;


-- ---------------------------------------------------------------------
-- K3. 30 LLANTAS QUE CAMBIARON DE VEHÍCULO EN LA MISMA VIDA
-- ---------------------------------------------------------------------
-- km_metodo_actual: lo que usa hoy el costo/km (km máx − km mín de los
--                   servicios de esa vida, mezclando vehículos).
-- km_por_tramos:    lo que realmente rodó la llanta (suma de cada
--                   montaje → desmontaje).
with
mov as (
  select s.id_servicio, s.id_llanta, s.tipo_servicio as tipo, s.placa_vehiculo as placa,
         s.kilometraje as km, s.vida, s.fecha_dt, s."timestamp" as ts
    from servicios s
   where s.tipo_servicio in ('montaje', 'desmontaje') and s.id_llanta is not null
     and (s.id_servicio ~ '(^|_)M[0-9]+'
          or not exists (select 1 from servicios m
                          where m.id_llanta = s.id_llanta and m.tipo_servicio = s.tipo_servicio
                            and m.kilometraje is not distinct from s.kilometraje
                            and m.id_servicio ~ '(^|_)M[0-9]+'
                            and m."timestamp" between s."timestamp" - interval '1 day'
                                                  and s."timestamp" + interval '1 day'))
),
seq as (
  select mov.*, lag(tipo) over w as tipo_ant, lag(km) over w as km_ant, lag(placa) over w as placa_ant
    from mov
  window w as (partition by id_llanta order by fecha_dt nulls last, ts nulls last, id_servicio)
),
tramos as (
  select id_llanta, vida, sum(km - km_ant) as km
    from seq
   where tipo = 'desmontaje' and tipo_ant = 'montaje' and placa is not distinct from placa_ant
     and km >= km_ant
   group by 1, 2
),
varias as (
  select id_llanta, vida, string_agg(distinct placa, ', ') as vehiculos
    from mov where tipo = 'montaje' and coalesce(placa, '') <> ''
   group by 1, 2 having count(distinct placa) > 1
),
metodo_actual as (
  select id_llanta, vida, count(*) as n_servicios, max(kilometraje) - min(kilometraje) as km
    from servicios
   where id_llanta is not null
   group by 1, 2
)
select v.id_llanta, v.vida, v.vehiculos,
       a.n_servicios,
       a.km                 as km_metodo_actual,
       t.km                 as km_por_tramos,
       l.kilometros_totales as km_totales_llanta,
       case v.vida when 1 then l.costo_km_vida1 when 2 then l.costo_km_vida2
                   when 3 then l.costo_km_vida3 else l.costo_km_vida4 end as costo_km_actual
  from varias v
  join metodo_actual a using (id_llanta, vida)
  left join tramos t using (id_llanta, vida)
  join llantas l on l.id_llanta = v.id_llanta
 order by abs(a.km - coalesce(t.km, 0)) desc
 limit 30;
