-- =====================================================================
-- FASE 4 · PASO 3: VISTA DE FIN DE VIDA ÚTIL (vw_fvu)
-- =====================================================================
-- Una fila por llanta en FVU, con todo lo necesario para el informe:
--   · llanta (marca, referencia, dimensión) y sus reencauches (marca y
--     referencia de cada vida)
--   · retiro: fecha, vehículo, posición, km del vehículo, código y
--     descripción FVU (catálogo clasificacion_fvu; si el código no está en
--     el catálogo, el texto entre paréntesis del comentario). La columna
--     origen_retiro dice de qué registro salió (ver la CTE "retiro").
--   · km recorridos en total y por vida (contador km_llanta, fase 3.4)
--   · profundidades: inicial, final y mm consumidos por vida y en total
--     (vista vw_profundidades, fase 4.1)
--   · precios y costo/km por vida y total
--
-- De dónde sale cada dato:
--   llantas            marca, referencia, dimensión, vida_actual, precios,
--                      costo_km_vida1..4, kilometros_totales, reencauches
--   catalogo_reencauche marca y referencia del reencauche (id_reencauche1..3);
--                      si no hay id, se toma del texto reencauche1..3
--   servicios          km por vida (km_llanta) y el desmontaje a FVU
--   clasificacion_fvu  descripción y categoría del código FVU
--   vw_profundidades   profundidades sin duplicados ni valores imposibles
--   clientes           nombre del cliente
--
-- No cambia datos. Ejecutar:
--   PARTE 1  Diagnóstico (solo lectura, una consulta a la vez)
--   PARTE 2  Crear la vista (completa)
--   PARTE 3  Revisión (solo lectura)
-- Requiere vw_profundidades (fase4_1_profundidades.sql).
-- =====================================================================


-- =====================================================================
-- PARTE 1 · DIAGNÓSTICO
-- =====================================================================

-- D1. Llantas en FVU y cuántas tienen el desmontaje a FVU registrado
select count(*) as llantas_fvu,
       count(*) filter (where exists (
         select 1 from servicios s
          where s.id_llanta = l.id_llanta
            and s.tipo_servicio = 'desmontaje' and s.nueva_disponibilidad = 'FVU')) as con_desmontaje_fvu,
       count(*) filter (where coalesce(l.vida_actual, 1) > 1) as reencauchadas
  from llantas l
 where l.disponibilidad = 'FVU';

-- D2. Códigos FVU usados en los desmontajes y si existen en el catálogo
select upper(substring(btrim(s.comentario_fvu) from '^([^ (|]+)')) as codigo,
       c.descripcion is not null as en_catalogo,
       count(*) as desmontajes
  from servicios s
  left join clasificacion_fvu c
    on upper(c.codigo) = upper(substring(btrim(s.comentario_fvu) from '^([^ (|]+)'))
 where s.tipo_servicio = 'desmontaje' and s.nueva_disponibilidad = 'FVU'
 group by 1, 2
 order by 3 desc;

-- D3. Dónde está la información de retiro de las llantas en FVU
--     (registros con comentario FVU, por tipo de servicio y disponibilidad)
select s.tipo_servicio, nullif(s.nueva_disponibilidad, '') as nueva_disponibilidad,
       count(*) as registros, count(distinct s.id_llanta) as llantas
  from servicios s
  join llantas l on l.id_llanta = s.id_llanta and l.disponibilidad = 'FVU'
 where coalesce(btrim(s.comentario_fvu), '') <> ''
    or s.nueva_disponibilidad = 'FVU'
 group by 1, 2
 order by 3 desc;

-- ============================ fin de la parte 1 ============================


-- =====================================================================
-- PARTE 2 · CREAR LA VISTA (ejecutar completa)
-- =====================================================================
begin;

-- Si ya existían (versión anterior de este script), se recrean
drop view if exists vw_fvu_informe;
drop view if exists vw_fvu;

create or replace view vw_fvu as
with fvu as (
    -- Llantas en fin de vida útil
    select l.*
      from llantas l
     where l.disponibilidad = 'FVU'
),
retiro as (
    -- Registro del retiro de cada llanta. Como el historial no siempre marca
    -- el desmontaje a FVU, se toma en este orden de preferencia:
    --   1. desmontaje con nueva disponibilidad FVU, o rechazo de reencauche
    --      en planta (app desde fase6_1; sin placa ni km: salen del último
    --      desmontaje)
    --   2. el último desmontaje con comentario FVU (así está el historial)
    --   3. el último registro de otro tipo con comentario FVU
    --   4. el último desmontaje de la llanta
    -- (el _M y el _S de un mismo evento traen lo mismo)
    select distinct on (s.id_llanta)
           s.id_llanta, s.fecha, s.fecha_dt, s.placa_vehiculo, s.posicion,
           s.kilometraje, coalesce(s.vida, 1) as vida,
           case when s.tipo_servicio = 'rechazo_reencauche' then 'rechazo de reencauche'
                when s.tipo_servicio = 'desmontaje' and s.nueva_disponibilidad = 'FVU' then 'desmontaje FVU'
                when s.tipo_servicio = 'desmontaje' and coalesce(btrim(s.comentario_fvu), '') <> ''
                     then 'desmontaje con comentario FVU'
                when coalesce(btrim(s.comentario_fvu), '') <> '' then 'otro registro con comentario FVU'
                else 'último desmontaje' end as origen_retiro,
           -- Código: primera palabra de 2 a 4 letras/números con al menos un número
           -- ("61H (INFILTRACIÓN DE AIRE) | Obs: …" → 61H; "C01" → C01)
           case when substring(btrim(s.comentario_fvu) from '^([A-Za-z0-9]{2,4})(?=[[:space:](|]|$)') ~ '[0-9]'
                then upper(substring(btrim(s.comentario_fvu) from '^([A-Za-z0-9]{2,4})(?=[[:space:](|]|$)')) end
             as codigo_fvu,
           nullif(btrim(substring(s.comentario_fvu from '\(([^)]*)\)')), '') as texto_fvu,
           nullif(concat_ws(' | ',
                    nullif(btrim(substring(s.comentario_fvu from '[Oo]bs:[[:space:]]*(.*)$')), ''),
                    nullif(btrim(s.observaciones), '')), '') as observaciones
      from servicios s
      join fvu on fvu.id_llanta = s.id_llanta
     where (s.tipo_servicio = 'desmontaje' and s.nueva_disponibilidad = 'FVU')
        or s.tipo_servicio = 'rechazo_reencauche'
        or coalesce(btrim(s.comentario_fvu), '') <> ''
        or s.tipo_servicio = 'desmontaje'
     order by s.id_llanta,
              case when s.tipo_servicio = 'rechazo_reencauche' then 1
                   when s.tipo_servicio = 'desmontaje' and s.nueva_disponibilidad = 'FVU' then 1
                   when s.tipo_servicio = 'desmontaje' and coalesce(btrim(s.comentario_fvu), '') <> '' then 2
                   when coalesce(btrim(s.comentario_fvu), '') <> '' then 3
                   else 4 end,
              s.fecha_dt desc nulls last, s."timestamp" desc nulls last, s.id_servicio desc
),
ultimo_desmontaje as (
    -- Vehículo, posición y km del último desmontaje (cuando el registro del
    -- retiro no los tiene, p. ej. un reencauche rechazado en planta)
    select distinct on (s.id_llanta)
           s.id_llanta, s.placa_vehiculo, s.posicion, s.kilometraje
      from servicios s
      join fvu on fvu.id_llanta = s.id_llanta
     where s.tipo_servicio = 'desmontaje' and coalesce(s.placa_vehiculo, '') <> ''
     order by s.id_llanta, s.fecha_dt desc nulls last, s."timestamp" desc nulls last, s.id_servicio desc
),
km as (
    -- Km recorridos en cada vida (igual que el costo/km de la app)
    select s.id_llanta, coalesce(s.vida, 1) as vida,
           max(s.km_llanta) - min(s.km_llanta) as km,
           max(s.km_llanta) as km_llanta_max
      from servicios s
      join fvu on fvu.id_llanta = s.id_llanta
     where s.km_llanta is not null
     group by 1, 2
),
prof as (
    -- Profundidad inicial y final de cada vida (primera y última medición)
    select p.id_llanta, p.vida,
           max(p.profundidad_promedio) filter (where p.numero_medicion = 1) as inicial,
           max(p.profundidad_promedio) filter (where p.es_ultima_vida)      as final,
           count(*) as mediciones
      from vw_profundidades p
      join fvu on fvu.id_llanta = p.id_llanta
     group by 1, 2
),
reenc as (
    -- Marca y referencia de cada reencauche: catálogo, o el texto guardado
    -- ("marca, referencia, dimensión, rin") si no tiene id de catálogo
    select f.id_llanta, n.vida,
           coalesce(c.marca, nullif(btrim(split_part(n.texto, ',', 1)), '')) as marca,
           coalesce(c.referencia, nullif(btrim(split_part(n.texto, ',', 2)), '')) as referencia
      from fvu f
     cross join lateral (values (2, f.id_reencauche1, f.reencauche1),
                                (3, f.id_reencauche2, f.reencauche2),
                                (4, f.id_reencauche3, f.reencauche3)) as n(vida, id_cat, texto)
      left join catalogo_reencauche c on c.id = n.id_cat
)
select
    -- Llanta
    f.id_llanta,
    f.nit_cliente,
    cl.nombre_cliente,
    f.marca_llanta,
    f.referencia,
    f.dimension,
    -- Vidas y reencauches (vida 2 = reencauche 1, etc.)
    greatest(coalesce(f.vida_actual, 1),
             coalesce((select max(k.vida) from km k where k.id_llanta = f.id_llanta), 1)) as vidas,
    r2.marca as reencauche1_marca, r2.referencia as reencauche1_referencia,
    r3.marca as reencauche2_marca, r3.referencia as reencauche2_referencia,
    r4.marca as reencauche3_marca, r4.referencia as reencauche3_referencia,
    -- Retiro
    rt.origen_retiro,
    rt.fecha      as fecha_fvu,
    rt.fecha_dt   as fecha_fvu_dt,
    rt.vida       as vida_retiro,
    coalesce(nullif(rt.placa_vehiculo, ''), ud.placa_vehiculo) as placa_retiro,
    coalesce(nullif(rt.posicion, ''), ud.posicion)             as posicion_retiro,
    coalesce(nullif(rt.kilometraje, 0), ud.kilometraje)        as km_vehiculo_retiro,
    rt.codigo_fvu,
    coalesce(cf.descripcion, rt.texto_fvu) as descripcion_fvu,
    cf.categoria  as categoria_fvu,
    rt.observaciones as observaciones_fvu,
    -- Kilómetros
    coalesce(nullif(f.kilometros_totales, 0),
             (select max(k.km_llanta_max) from km k where k.id_llanta = f.id_llanta)) as km_total,
    k1.km as km_vida1, k2.km as km_vida2, k3.km as km_vida3, k4.km as km_vida4,
    -- Profundidades (mm, promedio de las 3 medidas). Si la final es mayor
    -- que la inicial (diferencia de medición o reencauche sin registrar),
    -- los mm consumidos quedan en 0; R4 lista esos casos.
    p1.inicial as prof_inicial_vida1, p1.final as prof_final_vida1, greatest(p1.inicial - p1.final, 0) as mm_consumidos_vida1,
    p2.inicial as prof_inicial_vida2, p2.final as prof_final_vida2, greatest(p2.inicial - p2.final, 0) as mm_consumidos_vida2,
    p3.inicial as prof_inicial_vida3, p3.final as prof_final_vida3, greatest(p3.inicial - p3.final, 0) as mm_consumidos_vida3,
    p4.inicial as prof_inicial_vida4, p4.final as prof_final_vida4, greatest(p4.inicial - p4.final, 0) as mm_consumidos_vida4,
    (select sum(greatest(p.inicial - p.final, 0)) from prof p where p.id_llanta = f.id_llanta) as mm_consumidos_total,
    (select sum(p.mediciones) from prof p where p.id_llanta = f.id_llanta)          as mediciones,
    -- Precios y costo/km (costo por vida = el que calcula la base, fase 3.4)
    f.precio_vida1, f.precio_vida2, f.precio_vida3, f.precio_vida4,
    coalesce(f.precio_vida1, 0) + coalesce(f.precio_vida2, 0)
      + coalesce(f.precio_vida3, 0) + coalesce(f.precio_vida4, 0) as precio_total,
    nullif(f.costo_km_vida1, 0) as costo_km_vida1,
    nullif(f.costo_km_vida2, 0) as costo_km_vida2,
    nullif(f.costo_km_vida3, 0) as costo_km_vida3,
    nullif(f.costo_km_vida4, 0) as costo_km_vida4
from fvu f
left join clientes cl on cl.nit = f.nit_cliente
left join retiro rt   on rt.id_llanta = f.id_llanta
left join ultimo_desmontaje ud on ud.id_llanta = f.id_llanta
left join clasificacion_fvu cf on upper(cf.codigo) = rt.codigo_fvu
left join reenc r2 on r2.id_llanta = f.id_llanta and r2.vida = 2
left join reenc r3 on r3.id_llanta = f.id_llanta and r3.vida = 3
left join reenc r4 on r4.id_llanta = f.id_llanta and r4.vida = 4
left join km k1 on k1.id_llanta = f.id_llanta and k1.vida = 1
left join km k2 on k2.id_llanta = f.id_llanta and k2.vida = 2
left join km k3 on k3.id_llanta = f.id_llanta and k3.vida = 3
left join km k4 on k4.id_llanta = f.id_llanta and k4.vida = 4
left join prof p1 on p1.id_llanta = f.id_llanta and p1.vida = 1
left join prof p2 on p2.id_llanta = f.id_llanta and p2.vida = 2
left join prof p3 on p3.id_llanta = f.id_llanta and p3.vida = 3
left join prof p4 on p4.id_llanta = f.id_llanta and p4.vida = 4;

-- Costo/km total y rendimiento: se agregan en una segunda vista para no
-- repetir las expresiones de arriba
create or replace view vw_fvu_informe as
select v.*,
       case when v.km_total > 0 and v.precio_total > 0
            then round(v.precio_total / v.km_total, 2) end as costo_km_total,
       case when v.km_total >= 1000 and v.mm_consumidos_total > 0
            then round(v.mm_consumidos_total * 1000 / v.km_total, 4) end as mm_por_1000km_total,
       case when v.mm_consumidos_total > 0
            then round(v.km_total / v.mm_consumidos_total, 0) end as km_por_mm_total
  from vw_fvu v;

comment on view vw_fvu is
    'Llantas en FVU: reencauches, retiro, km, profundidades y costos por vida. Fase 4 paso 3.';
comment on view vw_fvu_informe is
    'vw_fvu + costo/km total y rendimiento (mm por 1.000 km, km por mm). Usar esta en Power BI.';

-- Igual que vw_profundidades: sin acceso por la API pública
revoke all on vw_fvu, vw_fvu_informe from anon, authenticated;
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'powerbi_lector') then
    execute 'grant select on vw_fvu, vw_fvu_informe to powerbi_lector';
  end if;
end $$;

commit;

-- ============================ fin de la parte 2 ============================


-- =====================================================================
-- PARTE 3 · REVISIÓN (solo lectura)
-- =====================================================================

-- R1. Resumen general
select count(*) as llantas_fvu,
       count(*) filter (where origen_retiro = 'desmontaje FVU')    as con_desmontaje_fvu,
       count(*) filter (where origen_retiro = 'rechazo de reencauche') as rechazo_reencauche,
       count(*) filter (where origen_retiro = 'desmontaje con comentario FVU')    as desmontaje_con_comentario,
       count(*) filter (where origen_retiro = 'otro registro con comentario FVU') as otro_con_comentario,
       count(*) filter (where origen_retiro = 'último desmontaje') as solo_ultimo_desmontaje,
       count(*) filter (where origen_retiro is null)               as sin_registro_retiro,
       count(*) filter (where descripcion_fvu is null) as sin_descripcion_fvu,
       round(avg(km_total))                            as km_promedio,
       round(avg(vidas), 2)                            as vidas_promedio,
       round(avg(mm_consumidos_total), 2)              as mm_consumidos_promedio,
       round(avg(costo_km_total), 2)                   as costo_km_promedio
  from vw_fvu_informe;

-- R2. Por causa de FVU
select codigo_fvu, descripcion_fvu, count(*) as llantas,
       round(avg(km_total)) as km_promedio, round(avg(costo_km_total), 2) as costo_km_promedio
  from vw_fvu_informe
 group by 1, 2
 order by 3 desc;

-- R3. Por marca y referencia de la llanta
select marca_llanta, referencia, count(*) as llantas,
       round(avg(km_total)) as km_promedio,
       round(avg(km_por_mm_total)) as km_por_mm_promedio,
       round(avg(costo_km_total), 2) as costo_km_promedio
  from vw_fvu_informe
 group by 1, 2
 order by 3 desc;

-- R4. Casos para revisar: profundidad final mayor que la inicial en
--     alguna vida (en la vista quedan con 0 mm consumidos; suele ser una
--     diferencia de medición o un reencauche no registrado) o km total en 0
select id_llanta, vidas, km_total,
       prof_inicial_vida1 - prof_final_vida1 as diferencia_vida1,
       prof_inicial_vida2 - prof_final_vida2 as diferencia_vida2,
       prof_inicial_vida3 - prof_final_vida3 as diferencia_vida3,
       prof_inicial_vida4 - prof_final_vida4 as diferencia_vida4
  from vw_fvu_informe
 where km_total is null or km_total = 0
    or least(prof_inicial_vida1 - prof_final_vida1, prof_inicial_vida2 - prof_final_vida2,
             prof_inicial_vida3 - prof_final_vida3, prof_inicial_vida4 - prof_final_vida4) < 0
 order by id_llanta;

-- R5. Reporte para el equipo: historial de mediciones de las llantas con
--     un salto grande de profundidad dentro de la misma vida (posible
--     reencauche sin registrar), con planilla y orden de trabajo para
--     buscar el soporte físico. salto_mm > 0 = la profundidad SUBIÓ.
--     Exportar el resultado a CSV.
select p.id_llanta, l.nit_cliente, c.nombre_cliente,
       p.vida, p.numero_medicion, p.fecha, s.planilla, s.orden_trabajo,
       p.tipo_servicio, p.placa_vehiculo, p.posicion, s.operario,
       p.km_llanta, p.profundidad_1, p.profundidad_2, p.profundidad_3,
       p.profundidad_promedio,
       -p.mm_desgaste as salto_mm
  from vw_profundidades p
  join servicios s on s.id_servicio = p.id_servicio
  join llantas l on l.id_llanta = p.id_llanta
  left join clientes c on c.nit = l.nit_cliente
 where p.id_llanta in ('SI06_LL0562_41888', 'SI06_LL0565_41891', 'SI06_LL1016_42393',
                       'SI06_LL1111_42496', 'SI06_LL1752_43184', 'SI08_LL0092_61771')
 order by p.id_llanta, p.vida, p.numero_medicion;
