-- =====================================================================
-- FASE 4 · PASO 1: HISTORIAL DE PROFUNDIDADES (vista para Power BI)
-- =====================================================================
-- Crea la vista vw_profundidades: una fila por cada medición de
-- profundidad registrada en servicios (servicio, montaje, desmontaje,
-- rotación...), con el desgaste ya calculado.
--
-- Criterios:
--   * Una profundidad en 0, vacía o mayor a 30 mm (error de digitación)
--     es "no medida": no cuenta en el
--     promedio. Un registro sin ninguna profundidad medida no aparece.
--   * profundidad_promedio = promedio de las profundidades medidas.
--   * Doble registro _M/_S: si los dos registros de un mismo evento traen
--     la misma medición (misma llanta, fecha, km y profundidades), se deja
--     una sola fila para no contar dos veces la medición.
--   * Orden de las mediciones: fecha real, hora y id (igual que km_llanta).
--   * mm_por_1000km solo se calcula con 1.000 km o más entre mediciones
--     (con pocos km el resultado se dispara y no es representativo).
--   * El desgaste se mide dentro de cada vida (al reencauchar la
--     profundidad vuelve a subir y empieza una vida nueva).
--
-- Columnas principales para Power BI:
--   es_ultima = true            → profundidad actual de cada llanta
--   es_ultima_vida = true       → última medición de cada vida
--   mm_desgaste / km_desde_anterior / mm_por_1000km
--                               → desgaste entre una medición y la anterior
--   profundidad_inicial_vida / mm_desgaste_vida / km_vida
--                               → desgaste acumulado en la vida
--
-- Es una vista: no guarda datos ni necesita triggers; siempre refleja lo
-- que hay en servicios. Reversión: drop view if exists vw_profundidades;
--
-- Cómo ejecutarlo: las PARTES 1 y 3 son consultas de revisión (se
-- ejecutan una por una). La PARTE 2 crea la vista (ejecutarla completa).
-- =====================================================================


-- =====================================================================
-- PARTE 1 · DIAGNÓSTICO (opcional, antes de crear la vista)
-- =====================================================================

-- P1. Registros con profundidad medida, por tipo de servicio
select tipo_servicio,
       count(*) as registros,
       count(*) filter (where coalesce(profundidad_1, 0) > 0
                           or coalesce(profundidad_2, 0) > 0
                           or coalesce(profundidad_3, 0) > 0) as con_profundidad,
       count(*) filter (where coalesce(profundidad_1, 0) > 0
                          and coalesce(profundidad_2, 0) > 0
                          and coalesce(profundidad_3, 0) > 0) as con_las_3
  from servicios
 group by tipo_servicio
 order by registros desc;

-- P2. Mediciones repetidas (misma llanta, fecha, km y profundidades),
--     normalmente el par _M/_S de un mismo evento
select count(*) as grupos_repetidos, sum(n - 1) as filas_que_se_quitan
  from (select count(*) as n
          from servicios
         where coalesce(profundidad_1, 0) > 0 or coalesce(profundidad_2, 0) > 0
            or coalesce(profundidad_3, 0) > 0
         group by id_llanta, fecha_dt, kilometraje,
                  profundidad_1, profundidad_2, profundidad_3
        having count(*) > 1) t;

-- P3. Valores fuera de lo normal (negativos o mayores a 30 mm)
select count(*) filter (where least(profundidad_1, profundidad_2, profundidad_3) < 0) as negativas,
       count(*) filter (where greatest(profundidad_1, profundidad_2, profundidad_3) > 30) as mayores_30
  from servicios;

-- P4. Registros con alguna profundidad mayor a 30 mm (para corregirlos en
--     la app; mientras tanto la vista toma ese valor como "no medido")
select id_servicio, id_llanta, fecha, tipo_servicio,
       profundidad_1, profundidad_2, profundidad_3
  from servicios
 where greatest(profundidad_1, profundidad_2, profundidad_3) > 30
 order by id_llanta, fecha_dt;

-- ============================ fin de la parte 1 ============================


-- =====================================================================
-- PARTE 2 · CREAR LA VISTA (ejecutar completa)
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
      from con_promedio c
    window w_vida as (partition by c.id_llanta, c.vida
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
       -- Desgaste desde la medición anterior de la misma vida
       o.profundidad_anterior,
       o.profundidad_anterior - o.profundidad_promedio as mm_desgaste,
       o.km_llanta - o.km_llanta_anterior as km_desde_anterior,
       case when o.km_llanta - o.km_llanta_anterior >= 1000
            then round((o.profundidad_anterior - o.profundidad_promedio) * 1000
                       / (o.km_llanta - o.km_llanta_anterior), 4) end as mm_por_1000km,
       -- Desgaste acumulado en la vida (desde su primera medición)
       o.profundidad_inicial_vida,
       o.profundidad_inicial_vida - o.profundidad_promedio as mm_desgaste_vida,
       o.km_llanta - o.km_llanta_inicial_vida as km_vida,
       case when o.km_llanta - o.km_llanta_inicial_vida >= 1000
            then round((o.profundidad_inicial_vida - o.profundidad_promedio) * 1000
                       / (o.km_llanta - o.km_llanta_inicial_vida), 4) end as mm_por_1000km_vida
  from ordenadas o
  left join llantas l on l.id_llanta = o.id_llanta;

comment on view vw_profundidades is
    'Historial de profundidades por llanta (una fila por medición). es_ultima = profundidad actual. Fase 4 paso 1.';

-- La vista no se expone a la API pública; solo la app (service_role)
-- y, si existe, el usuario de lectura de Power BI.
revoke all on vw_profundidades from anon, authenticated;
do $$
begin
    if exists (select 1 from pg_roles where rolname = 'powerbi_lector') then
        execute 'grant select on vw_profundidades to powerbi_lector';
    end if;
end $$;

commit;

notify pgrst, 'reload schema';

-- ============================ fin de la parte 2 ============================


-- =====================================================================
-- PARTE 3 · REVISIÓN (una consulta a la vez)
-- =====================================================================

-- R1. Resumen
select count(*) as mediciones,
       count(distinct id_llanta) as llantas,
       count(*) filter (where es_ultima) as llantas_con_profundidad_actual,
       round(avg(profundidad_promedio) filter (where es_ultima), 2) as promedio_actual_mm,
       count(*) filter (where mediciones < 3) as mediciones_incompletas,
       count(*) filter (where mm_desgaste < 0) as subidas_de_profundidad
  from vw_profundidades;

-- R2. Histograma de la profundidad actual (de 1 en 1 mm)
select floor(profundidad_promedio)::int as mm, count(*) as llantas
  from vw_profundidades
 where es_ultima
 group by 1
 order by 1;

-- R3. Ejemplo: historial de una llanta (cambiar el ID)
select id_servicio, fecha, tipo_servicio, vida, km_llanta, profundidad_1, profundidad_2,
       profundidad_3, profundidad_promedio, mm_desgaste, km_desde_anterior, mm_por_1000km, es_ultima
  from vw_profundidades
 where id_llanta = (select id_llanta from vw_profundidades
                     group by id_llanta order by count(*) desc limit 1)
 order by fecha_dt, "timestamp", id_servicio;

-- ============================ fin de la parte 3 ============================
