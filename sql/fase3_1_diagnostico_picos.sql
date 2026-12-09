-- =====================================================================
-- SILL · FASE 3 · PASO 1: KILOMETRAJES MAL DIGITADOS (solo lectura)
-- ---------------------------------------------------------------------
-- No cambia nada. Ejecutar K4 y K5 UNA POR UNA y enviar los resultados.
--
-- Un registro es "sospechoso" cuando su km se sale de la serie del
-- vehículo comparado con el registro anterior y el siguiente:
--   · PICO:  mucho MAYOR que ambos (ej.: 2.224.609 entre 224.000 y 225.000,
--            un dígito de más). Es el caso grave: con la regla "el km no
--            puede bajar", un pico bloquearía el vehículo.
--   · HUECO: mucho MENOR que ambos (ej.: 22.460 entre 224.000 y 225.000).
-- "Mucho" = más de 30 % y más de 20.000 km de diferencia.
-- =====================================================================


-- ---------------------------------------------------------------------
-- K4. RESUMEN: cuántos registros sospechosos hay y cuántas "bajas"
--     quedarían si se corrigen
-- ---------------------------------------------------------------------
with
km_vehiculo as (
  select 'servicios' as tabla, id_servicio as id, placa_vehiculo as placa, fecha_dt, "timestamp" as ts, kilometraje as km
    from servicios
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
  union all
  select 'alineaciones', id_alineacion, placa_vehiculo, fecha_dt, "timestamp", kilometraje
    from alineaciones
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
),
-- Los registros del mismo vehículo, día y km cuentan como uno (así se
-- detecta también un km mal digitado en todas las llantas de un montaje)
grupos as (
  select placa, fecha_dt, km, min(ts) as ts, min(id) as id, count(*) as n
    from km_vehiculo group by 1, 2, 3
),
serie as (
  select g.*,
         lag(km)  over w as km_ant,
         lead(km) over w as km_sig
    from grupos g
  window w as (partition by placa order by fecha_dt, ts nulls last, km)
),
marcado as (
  select serie.*,
         case
           when km_ant is not null and km_sig is not null
                and km > 1.3 * greatest(km_ant, km_sig) and km - greatest(km_ant, km_sig) > 20000 then 'pico'
           when km_ant is null and km_sig is not null
                and km > 1.3 * km_sig and km - km_sig > 20000 then 'pico'
           when km_sig is null and km_ant is not null
                and km > 1.3 * km_ant and km - km_ant > 20000 then 'pico'
           when km_ant is not null and km_sig is not null
                and km < 0.7 * least(km_ant, km_sig) and least(km_ant, km_sig) - km > 20000 then 'hueco'
         end as sospecha
    from serie
),
-- Bajas por día SIN los registros sospechosos
limpio as (
  select placa, fecha_dt, min(km) as km_min, max(km) as km_max
    from marcado where sospecha is null group by 1, 2
),
bajas as (
  select placa, fecha_dt, km_min,
         max(km_max) over (partition by placa order by fecha_dt
                           rows between unbounded preceding and 1 preceding) as max_anterior
    from limpio
)
select orden, indicador, valor from (
  select 1 as orden, 'Registros con PICO (km mucho mayor que el anterior y el siguiente)' as indicador,
         (select coalesce(sum(n), 0) from marcado where sospecha = 'pico') as valor
  union all
  select 2, 'Vehículos con al menos un PICO',
         (select count(distinct placa) from marcado where sospecha = 'pico')
  union all
  select 3, 'Registros con HUECO (km mucho menor que el anterior y el siguiente)',
         (select coalesce(sum(n), 0) from marcado where sospecha = 'hueco')
  union all
  select 4, 'Vehículos con al menos un HUECO',
         (select count(distinct placa) from marcado where sospecha = 'hueco')
  union all
  select 5, 'Sin picos ni huecos: vehículos con algún día en que el km BAJA',
         (select count(distinct placa) from bajas where km_min < max_anterior)
  union all
  select 6, 'Sin picos ni huecos: días en que el km BAJA',
         (select count(*) from bajas where km_min < max_anterior)
  union all
  select 7, 'Sin picos ni huecos: días en que baja MÁS de 1.000 km',
         (select count(*) from bajas where max_anterior - km_min > 1000)
) r
order by orden;


-- ---------------------------------------------------------------------
-- K5. LISTA DE REGISTROS SOSPECHOSOS (para revisarlos y corregirlos)
-- ---------------------------------------------------------------------
-- km_probable: si al quitar un dígito el valor cae entre el anterior y
-- el siguiente, se muestra como sugerencia (solo informativo).
with
km_vehiculo as (
  select 'servicios' as tabla, id_servicio as id, placa_vehiculo as placa, fecha, fecha_dt,
         "timestamp" as ts, kilometraje as km, tipo_servicio as tipo
    from servicios
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
  union all
  select 'alineaciones', id_alineacion, placa_vehiculo, fecha, fecha_dt, "timestamp", kilometraje, 'alineacion'
    from alineaciones
   where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
),
grupos as (
  select placa, fecha_dt, km, min(ts) as ts, min(fecha) as fecha, count(*) as n,
         string_agg(distinct tabla, ', ') as tablas,
         string_agg(distinct tipo, ', ') as tipos,
         string_agg(id, ', ' order by id) as ids
    from km_vehiculo group by 1, 2, 3
),
serie as (
  select g.*, lag(km) over w as km_ant, lead(km) over w as km_sig
    from grupos g
  window w as (partition by placa order by fecha_dt, ts nulls last, km)
),
marcado as (
  select serie.*,
         case
           when km_ant is not null and km_sig is not null
                and km > 1.3 * greatest(km_ant, km_sig) and km - greatest(km_ant, km_sig) > 20000 then 'pico'
           when km_ant is null and km_sig is not null
                and km > 1.3 * km_sig and km - km_sig > 20000 then 'pico'
           when km_sig is null and km_ant is not null
                and km > 1.3 * km_ant and km - km_ant > 20000 then 'pico'
           when km_ant is not null and km_sig is not null
                and km < 0.7 * least(km_ant, km_sig) and least(km_ant, km_sig) - km > 20000 then 'hueco'
         end as sospecha
    from serie
)
select m.sospecha, m.placa, m.fecha, m.km_ant, m.km, m.km_sig,
       (select string_agg(c::text, ' / ')
          from (select distinct (left(m.km::bigint::text, i - 1) || substr(m.km::bigint::text, i + 1))::bigint as c
                  from generate_series(1, length(m.km::bigint::text)) i) x
         where m.sospecha = 'pico'
           and c between least(coalesce(m.km_ant, m.km_sig), coalesce(m.km_sig, m.km_ant))
                     and greatest(coalesce(m.km_ant, m.km_sig), coalesce(m.km_sig, m.km_ant))) as km_probable,
       m.n as registros, m.tablas, m.tipos, m.ids
  from marcado m
 where m.sospecha is not null
 order by m.sospecha desc, m.placa, m.fecha_dt;
