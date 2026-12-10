-- =====================================================================
-- FASE 4 · PASO 2: CICLOS DE DESGASTE EN vw_profundidades
-- =====================================================================
-- Ajuste a la vista creada en fase4_1_profundidades.sql.
--
-- Problema: hay llantas cuya profundidad SUBE de golpe sin que cambie la
-- vida (p. ej. de 1,33 a 18 mm en un montaje): un reencauche o un cambio
-- de llanta que no quedó registrado. El desgaste acumulado de la vida
-- quedaba mal (la profundidad inicial era la de antes del salto).
--
-- Cambio: si la profundidad promedio sube 5 mm o más respecto a la
-- medición anterior de la misma vida, empieza un nuevo CICLO. Las
-- columnas de desgaste se calculan dentro de cada ciclo:
--   numero_medicion, profundidad_anterior, mm_desgaste, km_desde_anterior,
--   mm_por_1000km, profundidad_inicial_vida, mm_desgaste_vida, km_vida,
--   mm_por_1000km_vida  → ahora por vida y ciclo
--   (sin saltos, el ciclo es 1 y todo queda igual que antes).
-- Subidas menores a 5 mm se consideran diferencias normales de medición.
--
-- Columnas nuevas (al final):
--   ciclo                  1, 2, 3... dentro de cada vida
--   es_salto               true en la medición donde empieza un ciclo nuevo
--   disponibilidad_actual  disponibilidad de la llanta hoy (para dejar
--                          fuera las FVU al ver la profundidad actual)
--
-- Las columnas existentes no cambian de nombre ni de tipo: los informes de
-- Power BI que ya usan la vista siguen funcionando.
--
-- Cómo ejecutarlo: PARTE 1 completa; PARTE 2, consultas una por una.
-- Reversión: volver a ejecutar la parte 2 de fase4_1_profundidades.sql
-- (requiere antes: drop view vw_profundidades;).
-- =====================================================================


-- =====================================================================
-- PARTE 1 · ACTUALIZAR LA VISTA (ejecutar completa)
-- =====================================================================
begin;

create or replace view vw_profundidades as
with medidas as (
    -- Profundidades medidas (0, vacía, negativa o mayor a 30 mm = no medida)
    select s.id_servicio, s.id_llanta, s.placa_vehiculo, s.posicion,
           coalesce(s.vida, 1) as vida, s.tipo_servicio, s.fecha, s.fecha_dt,
           s."timestamp", s.kilometraje, s.km_llanta,
           case when s.profundidad_1 > 0 and s.profundidad_1 <= 30 then s.profundidad_1 end as profundidad_1,
           case when s.profundidad_2 > 0 and s.profundidad_2 <= 30 then s.profundidad_2 end as profundidad_2,
           case when s.profundidad_3 > 0 and s.profundidad_3 <= 30 then s.profundidad_3 end as profundidad_3
      from servicios s
     where (s.profundidad_1 > 0 and s.profundidad_1 <= 30)
        or (s.profundidad_2 > 0 and s.profundidad_2 <= 30)
        or (s.profundidad_3 > 0 and s.profundidad_3 <= 30)
),
unicas as (
    -- Una sola fila por medición repetida (par _M/_S del mismo evento)
    select distinct on (id_llanta, fecha_dt, kilometraje,
                        profundidad_1, profundidad_2, profundidad_3) *
      from medidas
     order by id_llanta, fecha_dt, kilometraje,
              profundidad_1, profundidad_2, profundidad_3, "timestamp", id_servicio
),
con_promedio as (
    select u.*,
           (u.profundidad_1 is not null)::int + (u.profundidad_2 is not null)::int
             + (u.profundidad_3 is not null)::int as mediciones,
           round(((coalesce(u.profundidad_1, 0) + coalesce(u.profundidad_2, 0)
                   + coalesce(u.profundidad_3, 0))
                  / ((u.profundidad_1 is not null)::int + (u.profundidad_2 is not null)::int
                     + (u.profundidad_3 is not null)::int))::numeric, 2) as profundidad_promedio
      from unicas u
),
saltos as (
    -- Salto: la profundidad SUBE 5 mm o más respecto a la medición anterior
    -- de la misma vida (reencauche o cambio de llanta no registrado)
    select c.*,
           case when c.profundidad_promedio - lag(c.profundidad_promedio) over (
                         partition by c.id_llanta, c.vida
                         order by c.fecha_dt nulls first, c."timestamp" nulls first, c.id_servicio)
                     >= 5 then 1 else 0 end as salto
      from con_promedio c
),
ciclos as (
    -- Ciclo: tramo de la vida entre saltos (1 si no hubo saltos)
    select s.*,
           1 + sum(s.salto) over (partition by s.id_llanta, s.vida
                                  order by s.fecha_dt nulls first, s."timestamp" nulls first, s.id_servicio
                                  rows between unbounded preceding and current row) as ciclo
      from saltos s
),
ordenadas as (
    select c.*,
           row_number() over w_vida as numero_medicion,
           row_number() over (partition by c.id_llanta
                              order by c.fecha_dt desc nulls last, c."timestamp" desc nulls last,
                                       c.id_servicio desc) = 1 as es_ultima,
           row_number() over (partition by c.id_llanta, c.vida
                              order by c.fecha_dt desc nulls last, c."timestamp" desc nulls last,
                                       c.id_servicio desc) = 1 as es_ultima_vida,
           lag(c.profundidad_promedio) over w_vida as profundidad_anterior,
           lag(c.km_llanta) over w_vida as km_llanta_anterior,
           first_value(c.profundidad_promedio) over w_vida as profundidad_inicial_vida,
           first_value(c.km_llanta) over w_vida as km_llanta_inicial_vida
      from ciclos c
    window w_vida as (partition by c.id_llanta, c.vida, c.ciclo
                      order by c.fecha_dt nulls first, c."timestamp" nulls first, c.id_servicio)
)
select o.id_servicio,
       o.id_llanta,
       l.nit_cliente,
       l.marca_llanta,
       l.referencia,
       l.dimension,
       o.placa_vehiculo,
       o.posicion,
       o.vida,
       o.tipo_servicio,
       o.fecha,
       o.fecha_dt,
       o."timestamp",
       o.kilometraje,
       o.km_llanta,
       o.profundidad_1,
       o.profundidad_2,
       o.profundidad_3,
       o.mediciones,
       o.profundidad_promedio,
       o.numero_medicion,
       o.es_ultima,
       o.es_ultima_vida,
       -- Desgaste desde la medición anterior del mismo ciclo
       o.profundidad_anterior,
       o.profundidad_anterior - o.profundidad_promedio as mm_desgaste,
       o.km_llanta - o.km_llanta_anterior as km_desde_anterior,
       case when o.km_llanta - o.km_llanta_anterior >= 1000
            then round((o.profundidad_anterior - o.profundidad_promedio) * 1000
                       / (o.km_llanta - o.km_llanta_anterior), 4) end as mm_por_1000km,
       -- Desgaste acumulado en el ciclo (desde su primera medición)
       o.profundidad_inicial_vida,
       o.profundidad_inicial_vida - o.profundidad_promedio as mm_desgaste_vida,
       o.km_llanta - o.km_llanta_inicial_vida as km_vida,
       case when o.km_llanta - o.km_llanta_inicial_vida >= 1000
            then round((o.profundidad_inicial_vida - o.profundidad_promedio) * 1000
                       / (o.km_llanta - o.km_llanta_inicial_vida), 4) end as mm_por_1000km_vida,
       -- Columnas nuevas (fase 4.2)
       o.ciclo,
       o.salto = 1 as es_salto,
       l.disponibilidad as disponibilidad_actual
  from ordenadas o
  left join llantas l on l.id_llanta = o.id_llanta;

comment on view vw_profundidades is
    'Historial de profundidades por llanta (una fila por medición). es_ultima = profundidad actual; ciclo = tramo de la vida entre saltos de profundidad. Fase 4 pasos 1 y 2.';

revoke all on vw_profundidades from anon, authenticated;
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'powerbi_lector') then
        execute 'grant select on vw_profundidades to powerbi_lector';
    end if;
end $$;

commit;

notify pgrst, 'reload schema';

-- ============================ fin de la parte 1 ============================


-- =====================================================================
-- PARTE 2 · REVISIÓN (una consulta a la vez)
-- =====================================================================

-- S1. Saltos: cuántas llantas tienen uno o más ciclos nuevos
select count(*) as saltos,
       count(distinct id_llanta) as llantas_con_salto,
       count(*) filter (where tipo_servicio = 'montaje') as en_montaje,
       round(avg(profundidad_promedio - profundidad_anterior_real), 2) as subida_promedio_mm
  from (select v.*,
               lag(profundidad_promedio) over (partition by id_llanta, vida
                                               order by fecha_dt, "timestamp", id_servicio) as profundidad_anterior_real
          from vw_profundidades v) t
 where es_salto;

-- S2. Lista de saltos (para revisar si falta registrar un reencauche o
--     si se reutilizó el ID de una llanta)
select id_llanta, nit_cliente, vida, ciclo, fecha, tipo_servicio, placa_vehiculo,
       km_llanta, profundidad_promedio as profundidad_despues
  from vw_profundidades
 where es_salto
 order by nit_cliente, id_llanta, fecha_dt;

-- S3. Histograma de la profundidad actual SIN las llantas FVU
select floor(profundidad_promedio)::int as mm, count(*) as llantas
  from vw_profundidades
 where es_ultima and coalesce(disponibilidad_actual::text, '') <> 'FVU'
 group by 1
 order by 1;

-- S4. Desgaste por ciclo terminado o en curso (para validar mm/1.000 km)
with fin_ciclo as (
    select distinct on (id_llanta, vida, ciclo) *
      from vw_profundidades
     order by id_llanta, vida, ciclo, numero_medicion desc
)
select count(*) as ciclos,
       round(avg(mm_desgaste_vida), 2) as mm_desgastados_promedio,
       round(avg(km_vida)) as km_promedio,
       round(percentile_cont(0.5) within group (order by mm_por_1000km_vida)::numeric, 4) as mediana_mm_por_1000km
  from fin_ciclo
 where km_vida >= 10000;

-- ============================ fin de la parte 2 ============================
