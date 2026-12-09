-- =====================================================================
-- SILL · FASE 3 · PASO 5: SEGUNDA CORRECCIÓN DE KILOMETRAJES
-- ---------------------------------------------------------------------
-- Usa las mismas tablas del paso 3 (km_correccion y km_correccion_respaldo).
-- Se ejecuta en 3 partes, UNA POR UNA:
--
--   PARTE 1 · PROPUESTAS  (no cambia datos de la app)
--     a) M1513: los km del 17/07/2022 (761.718) y del 20/07/2022 (768.334)
--        tienen un dígito final de más → 76.171 y 76.833 (revisado a mano:
--        la serie va 59.258 → 76.171 → 76.833 → 81.749).
--     b) Criterio fino: registros que se salen de la serie del vehículo por
--        más de 1.000 km (el criterio del paso 3 pedía +30 % y +20.000 km):
--        · pico (fino):  mayor que el siguiente, con anterior ≤ siguiente
--        · hueco (fino): menor que el anterior, con anterior ≤ siguiente
--        Propuesta por dígitos, igual que en el paso 3. Queda con
--        aplicar = false si no hay opción por dígitos, si hay más de 5, o
--        si el vecino también es sospechoso.
--   PARTE 2 · APLICAR (igual a la del paso 3). Al corregir, los triggers de
--     la fase 3 recalculan solos km_llanta, km totales, costos/km y el km
--     actual de los vehículos.
--   PARTE 3 · VERIFICAR (solo lectura): K7 y las llantas con más km.
--
-- Reversión de esta ronda: sql/fase3_5_reversion.sql
-- =====================================================================


-- =====================================================================
-- PARTE 1 · PROPUESTAS (desde aquí hasta "fin de la parte 1")
-- =====================================================================
-- a) M1513 (revisado a mano)
insert into km_correccion (sospecha, placa, fecha, fecha_dt, km_ant, km_original, km_sig,
                           km_esperado, km_propuesto, metodo, opciones, aplicar,
                           registros, tipos, ids_servicios, ids_alineaciones)
select 'pico (fino)', g.placa, min(g.fecha), g.fecha_dt, null, g.km, null, v.km_nuevo, v.km_nuevo,
       'quitar dígito (revisado: dos días seguidos con el mismo error)', v.km_nuevo::text, true,
       count(*), string_agg(distinct g.tipo, ', '),
       coalesce(array_agg(g.id order by g.id) filter (where g.tabla = 'servicios'), '{}'),
       coalesce(array_agg(g.id order by g.id) filter (where g.tabla = 'alineaciones'), '{}')
  from (values (date '2022-07-17', 761718::numeric, 76171::numeric),
               (date '2022-07-20', 768334::numeric, 76833::numeric)) v(fecha_dt, km, km_nuevo)
  join (select 'servicios' as tabla, id_servicio as id, placa_vehiculo as placa, fecha, fecha_dt,
               kilometraje as km, tipo_servicio as tipo
          from servicios where placa_vehiculo = 'M1513'
        union all
        select 'alineaciones', id_alineacion, placa_vehiculo, fecha, fecha_dt, kilometraje, 'alineacion'
          from alineaciones where placa_vehiculo = 'M1513') g
    on g.fecha_dt = v.fecha_dt and g.km = v.km
 group by g.placa, g.fecha_dt, g.km, v.km_nuevo
on conflict (placa, fecha_dt, km_original) do nothing;

-- b) Criterio fino
insert into km_correccion (sospecha, placa, fecha, fecha_dt, km_ant, km_original, km_sig,
                           km_esperado, km_propuesto, metodo, opciones, aplicar,
                           registros, tipos, ids_servicios, ids_alineaciones)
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
         string_agg(distinct tipo, ', ') as tipos,
         coalesce(array_agg(id order by id) filter (where tabla = 'servicios'), '{}')    as ids_servicios,
         coalesce(array_agg(id order by id) filter (where tabla = 'alineaciones'), '{}') as ids_alineaciones
    from km_vehiculo group by 1, 2, 3
),
serie as (
  select g.*,
         lag(km)        over w as km_ant,  lead(km)       over w as km_sig,
         lag(fecha_dt)  over w as f_ant,   lead(fecha_dt) over w as f_sig
    from grupos g
  window w as (partition by placa order by fecha_dt, ts nulls last, km)
),
marcado as (   -- criterio fino: se sale de la serie por más de 1.000 km
  select serie.*,
         case
           when km_ant is not null and km_sig is not null and km_ant <= km_sig
                and km > km_sig + 1000 then 'pico (fino)'
           when km_ant is not null and km_sig is not null and km_ant <= km_sig
                and km < km_ant - 1000 then 'hueco (fino)'
         end as sospecha
    from serie
),
-- Si el registro anterior o el siguiente también es sospechoso, la
-- propuesta no es confiable: queda con aplicar = false para revisión.
marcado2 as (
  select marcado.*,
         (lag(sospecha) over w is not null or lead(sospecha) over w is not null) as vecino_sospechoso
    from marcado
  window w as (partition by placa order by fecha_dt, ts nulls last, km)
),
sospechosos as (
  select m.*,
         km::bigint::text as s,
         round(case
           when km_ant is not null and km_sig is not null and f_sig > f_ant
             then km_ant + (km_sig - km_ant) * (fecha_dt - f_ant)::numeric / (f_sig - f_ant)
           when km_ant is not null and km_sig is not null then (km_ant + km_sig) / 2
           else coalesce(km_ant, km_sig)
         end) as km_esperado,
         -- rango aceptable para la propuesta
         case when km_ant is not null and km_sig is not null then least(km_ant, km_sig)
              when km_ant is null then 0.7 * km_sig else km_ant end        as km_min,
         case when km_ant is not null and km_sig is not null then greatest(km_ant, km_sig)
              when km_ant is null then km_sig else 1.3 * km_ant end        as km_max
    from marcado2 m
   where sospecha is not null
),
opciones as (
  -- quitar un dígito
  select o.placa, o.fecha_dt, o.km, 'quitar dígito' as metodo,
         (left(o.s, i - 1) || substr(o.s, i + 1)) as c
    from sospechosos o, generate_series(1, length(o.s)) i
  union all
  -- agregar un dígito
  select o.placa, o.fecha_dt, o.km, 'agregar dígito', left(o.s, i - 1) || d::text || substr(o.s, i)
    from sospechosos o, generate_series(1, length(o.s) + 1) i, generate_series(0, 9) d
  union all
  -- cambiar un dígito
  select o.placa, o.fecha_dt, o.km, 'cambiar dígito', left(o.s, i - 1) || d::text || substr(o.s, i + 1)
    from sospechosos o, generate_series(1, length(o.s)) i, generate_series(0, 9) d
   where d::text <> substr(o.s, i, 1)
  union all
  -- intercambiar dos dígitos vecinos
  select o.placa, o.fecha_dt, o.km, 'intercambiar dígitos',
         left(o.s, i - 1) || substr(o.s, i + 1, 1) || substr(o.s, i, 1) || substr(o.s, i + 2)
    from sospechosos o, generate_series(1, length(o.s) - 1) i
   where substr(o.s, i, 1) <> substr(o.s, i + 1, 1)
),
validas as (
  select distinct o.placa, o.fecha_dt, o.km, o.metodo, o.c::bigint as c,
         case when x.sospecha like 'pico%' then
                case o.metodo when 'quitar dígito' then 1 when 'cambiar dígito' then 2
                              when 'intercambiar dígitos' then 3 else 4 end
              else
                case o.metodo when 'agregar dígito' then 1 when 'cambiar dígito' then 2
                              when 'intercambiar dígitos' then 3 else 4 end
         end as prioridad,
         abs(o.c::bigint - x.km_esperado) as distancia
    from opciones o
    join sospechosos x on x.placa = o.placa and x.fecha_dt = o.fecha_dt and x.km = o.km
   where o.c <> '' and o.c::bigint > 0
     and o.c::bigint between x.km_min and x.km_max
),
mejor_metodo as (
  select distinct on (placa, fecha_dt, km) placa, fecha_dt, km, metodo, prioridad
    from validas order by placa, fecha_dt, km, prioridad
),
eleccion as (
  select mm.placa, mm.fecha_dt, mm.km, mm.metodo,
         (select v.c from validas v
           where v.placa = mm.placa and v.fecha_dt = mm.fecha_dt and v.km = mm.km and v.prioridad = mm.prioridad
           order by v.distancia, v.c limit 1) as km_propuesto,
         (select count(*) from validas v
           where v.placa = mm.placa and v.fecha_dt = mm.fecha_dt and v.km = mm.km and v.prioridad = mm.prioridad) as n_opciones,
         (select string_agg(v.c::text, ' / ' order by v.c) from validas v
           where v.placa = mm.placa and v.fecha_dt = mm.fecha_dt and v.km = mm.km and v.prioridad = mm.prioridad) as opciones
    from mejor_metodo mm
)
select x.sospecha, x.placa, x.fecha, x.fecha_dt, x.km_ant, x.km, x.km_sig,
       x.km_esperado,
       coalesce(e.km_propuesto, x.km_esperado),
       coalesce(e.metodo, 'sin sugerencia (km esperado por fecha)')
         || case when x.vecino_sospechoso then ' · REVISAR: el vecino también es sospechoso'
                 when e.km_propuesto is not null and (x.km_ant is null or x.km_sig is null)
                      and abs(e.km_propuesto - x.km_esperado) > 20000
                   then ' · REVISAR: extremo de la serie, lejos del vecino'
                 when e.n_opciones > 5 then ' · REVISAR: ' || e.n_opciones || ' opciones posibles'
                 else '' end,
       e.opciones,
       e.km_propuesto is not null and not x.vecino_sospechoso
         -- con más de 5 opciones la elección es poco segura
         and e.n_opciones <= 5
         -- al inicio o al final de la serie solo hay un vecino: se aplica
         -- solo si la propuesta queda a menos de 20.000 km de él
         and (x.km_ant is not null and x.km_sig is not null
              or abs(e.km_propuesto - x.km_esperado) <= 20000),
       x.n, x.tipos, x.ids_servicios, x.ids_alineaciones
  from sospechosos x
  left join eleccion e on e.placa = x.placa and e.fecha_dt = x.fecha_dt and e.km = x.km
on conflict (placa, fecha_dt, km_original) do nothing;

-- Resumen de las propuestas de esta ronda
select sospecha, metodo, aplicar, count(*) as grupos, sum(registros) as registros
  from km_correccion
 where aplicado_en is null and sospecha like '%(fino)'
 group by 1, 2, 3
 order by 1 desc, 3 desc, 2;
-- ======================== fin de la parte 1 ===========================


-- =====================================================================
-- PARTE 2 · APLICAR (desde "begin;" hasta "fin de la parte 2")
-- Antes, si estás de acuerdo con aceptar todo lo pendiente:
--   update km_correccion set aplicar = true where aplicado_en is null;
-- =====================================================================
begin;

-- 2.1 Respaldo de los valores actuales (solo si el km sigue siendo el original)
insert into km_correccion_respaldo (tabla, id_registro, columna, valor_anterior, valor_nuevo, id_correccion)
select 'servicios', s.id_servicio, 'kilometraje', s.kilometraje, c.km_propuesto, c.id
  from km_correccion c
  join servicios s on s.id_servicio = any (c.ids_servicios) and s.kilometraje = c.km_original
 where c.aplicar and c.aplicado_en is null and c.km_propuesto > 0
on conflict do nothing;

insert into km_correccion_respaldo (tabla, id_registro, columna, valor_anterior, valor_nuevo, id_correccion)
select 'alineaciones', a.id_alineacion, 'kilometraje', a.kilometraje, c.km_propuesto, c.id
  from km_correccion c
  join alineaciones a on a.id_alineacion = any (c.ids_alineaciones) and a.kilometraje = c.km_original
 where c.aplicar and c.aplicado_en is null and c.km_propuesto > 0
on conflict do nothing;

-- Llantas que siguen montadas desde un montaje con el km mal digitado:
-- su km_ultimo_montaje también se corrige (si no, el próximo desmontaje
-- calcularía mal los km recorridos).
insert into km_correccion_respaldo (tabla, id_registro, columna, valor_anterior, valor_nuevo, id_correccion)
select distinct on (l.id_llanta) 'llantas', l.id_llanta, 'km_ultimo_montaje', l.km_ultimo_montaje, c.km_propuesto, c.id
  from km_correccion c
  join servicios s on s.id_servicio = any (c.ids_servicios) and s.tipo_servicio = 'montaje'
  join llantas l   on l.id_llanta = s.id_llanta
                  and l.placa_actual = c.placa
                  and l.km_ultimo_montaje = c.km_original
 where c.aplicar and c.aplicado_en is null and c.km_propuesto > 0
 order by l.id_llanta, c.fecha_dt desc
on conflict do nothing;

-- 2.2 Correcciones
update servicios s set kilometraje = r.valor_nuevo
  from km_correccion_respaldo r join km_correccion c on c.id = r.id_correccion
 where r.tabla = 'servicios' and r.columna = 'kilometraje' and r.id_registro = s.id_servicio
   and c.aplicado_en is null;

update alineaciones a set kilometraje = r.valor_nuevo
  from km_correccion_respaldo r join km_correccion c on c.id = r.id_correccion
 where r.tabla = 'alineaciones' and r.columna = 'kilometraje' and r.id_registro = a.id_alineacion
   and c.aplicado_en is null;

update llantas l set km_ultimo_montaje = r.valor_nuevo
  from km_correccion_respaldo r join km_correccion c on c.id = r.id_correccion
 where r.tabla = 'llantas' and r.columna = 'km_ultimo_montaje' and r.id_registro = l.id_llanta
   and c.aplicado_en is null;

update km_correccion c set aplicado_en = now()
 where c.aplicado_en is null
   and exists (select 1 from km_correccion_respaldo r where r.id_correccion = c.id);

commit;

-- Resumen de lo aplicado
select r.tabla, r.columna, count(*) as registros_corregidos,
       count(distinct r.id_correccion) as grupos
  from km_correccion_respaldo r
 group by 1, 2
 order by 1;
-- ======================== fin de la parte 2 ===========================


-- =====================================================================
-- PARTE 3 · VERIFICAR (solo lectura, una por una)
-- =====================================================================
-- K7. Saltos imposibles que quedan (más de 20.000 km y más de 1.500 km/día)
with dias as (
  select placa, fecha_dt, max(km) as km
    from (select placa_vehiculo as placa, fecha_dt, kilometraje as km from servicios
           where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null
          union all
          select placa_vehiculo, fecha_dt, kilometraje from alineaciones
           where coalesce(placa_vehiculo, '') <> '' and kilometraje > 0 and fecha_dt is not null) x
   group by 1, 2
),
serie as (
  select d.*, lag(km) over w as km_ant, lag(fecha_dt) over w as fecha_ant
    from dias d window w as (partition by placa order by fecha_dt)
)
select placa, fecha_ant, km_ant, fecha_dt as fecha, km,
       km - km_ant as salto,
       round((km - km_ant) / greatest(fecha_dt - fecha_ant, 1)) as km_por_dia
  from serie
 where km - km_ant > 20000
   and (km - km_ant) / greatest(fecha_dt - fecha_ant, 1) > 1500
 order by salto desc;

-- Llantas con más km (después de la corrección)
select id_llanta, vida_actual, kilometros_totales
  from llantas
 order by kilometros_totales desc nulls last
 limit 15;
