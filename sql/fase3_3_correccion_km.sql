-- =====================================================================
-- SILL · FASE 3 · PASO 3: CORRECCIÓN DE KILOMETRAJES MAL DIGITADOS
-- ---------------------------------------------------------------------
-- Se ejecuta en 3 partes, UNA POR UNA, en este orden:
--
--   PARTE 1 · PROPUESTAS  (no cambia ningún dato de la app)
--             Crea la tabla km_correccion con una fila por cada grupo
--             sospechoso de K5 (vehículo + día + km) y su km propuesto.
--             → Revisas la tabla en el Table Editor de Supabase.
--   PARTE 2 · APLICAR     (cambia servicios, alineaciones y llantas)
--             Corrige solo las filas con aplicar = true. Guarda cada valor
--             original en km_correccion_respaldo para poder deshacer
--             (sql/fase3_3_reversion.sql).
--   PARTE 3 · VERIFICAR   (solo lectura)
--             K6: bajas de km que siguen después de la corrección.
--
-- Cómo se propone el km correcto (en este orden de preferencia):
--   PICO  (km de más):   quitar un dígito → cambiar un dígito → intercambiar dos
--   HUECO (km de menos): agregar un dígito → cambiar un dígito → intercambiar dos
-- El resultado debe quedar entre el km anterior y el siguiente del vehículo.
-- Si hay varias opciones, se elige la más cercana al km esperado por fecha
-- (interpolación entre el registro anterior y el siguiente).
-- Queda con aplicar = false (para que lo decidas tú) cuando:
--   · ninguna opción cuadra (se propone el km esperado por fecha),
--   · hay más de 5 opciones posibles,
--   · el registro vecino también es sospechoso, o
--   · está al inicio/final de la serie y la propuesta se aleja más de
--     20.000 km de su único vecino.
-- En el Table Editor puedes cambiar km_propuesto y marcar aplicar.
-- Para aceptar en bloque las propuestas por dígitos pendientes:
--   update km_correccion set aplicar = true
--    where aplicado_en is null and metodo not like 'sin sugerencia%';
-- =====================================================================


-- =====================================================================
-- PARTE 1 · PROPUESTAS (desde aquí hasta el primer "fin de la parte 1")
-- =====================================================================
create table if not exists km_correccion (
  id               serial primary key,
  sospecha         text not null,              -- pico | hueco
  placa            text not null,
  fecha            text,
  fecha_dt         date not null,
  km_ant           numeric,                    -- km del registro anterior del vehículo
  km_original      numeric not null,           -- km digitado (el sospechoso)
  km_sig           numeric,                    -- km del registro siguiente
  km_esperado      numeric,                    -- interpolado por fecha (referencia)
  km_propuesto     numeric,                    -- el valor que se escribirá (editable)
  metodo           text,
  opciones         text,                       -- todas las opciones del mismo método
  aplicar          boolean not null default false,
  registros        integer,
  tipos            text,
  ids_servicios    text[] not null default '{}',
  ids_alineaciones text[] not null default '{}',
  aplicado_en      timestamptz,
  creado_en        timestamptz not null default now(),
  unique (placa, fecha_dt, km_original)
);

create table if not exists km_correccion_respaldo (
  tabla          text not null,               -- servicios | alineaciones | llantas
  id_registro    text not null,
  columna        text not null,               -- kilometraje | km_ultimo_montaje
  valor_anterior numeric,
  valor_nuevo    numeric,
  id_correccion  integer not null references km_correccion (id),
  aplicado_en    timestamptz not null default now(),
  primary key (tabla, id_registro, columna)
);

-- Tablas internas: con RLS y sin políticas, la app y la API no las ven
-- (solo el SQL Editor y el Table Editor de Supabase).
alter table km_correccion          enable row level security;
alter table km_correccion_respaldo enable row level security;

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
marcado as (   -- mismo criterio de K4/K5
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
         case when x.sospecha = 'pico' then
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

-- Resumen de las propuestas
select sospecha, metodo, aplicar, count(*) as grupos, sum(registros) as registros
  from km_correccion
 where aplicado_en is null
 group by 1, 2, 3
 order by 1 desc, 3 desc, 2;
-- ======================== fin de la parte 1 ===========================


-- =====================================================================
-- PARTE 2 · APLICAR (desde "begin;" hasta el resumen final de la parte 2)
-- Corrige las filas de km_correccion con aplicar = true que aún no se
-- han aplicado. Se puede volver a ejecutar: lo ya aplicado no se repite.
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
-- PARTE 3 · VERIFICAR (solo lectura)
-- 1) Vuelve a ejecutar K4 de sql/fase3_1_diagnostico_picos.sql.
-- 2) Ejecuta K6 (abajo) y descarga el CSV: son las bajas de más de
--    1.000 km que quedan, con el contexto para entender su causa.
-- =====================================================================
-- K6. BAJAS DE KM QUE QUEDAN (más de 1.000 km)
--   km_dia_ant / km_dia / km_dia_sig: km del día anterior, del día y del siguiente
--   max_anterior / fecha_max: el km más alto antes de ese día y cuándo fue
--   dias_hasta_superar: días hasta que el vehículo vuelve a pasar de
--                       max_anterior (vacío = nunca: es un "escalón")
--   pendiente_revision: el día tiene un grupo de km_correccion sin aplicar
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
dias as (
  select placa, fecha_dt, min(km) as km_min, max(km) as km_max, count(*) as registros
    from km_vehiculo group by 1, 2
),
serie as (
  select d.*,
         lag(km_max)  over w as km_dia_ant,
         lead(km_min) over w as km_dia_sig,
         max(km_max)  over (partition by placa order by fecha_dt
                            rows between unbounded preceding and 1 preceding) as max_anterior
    from dias d
  window w as (partition by placa order by fecha_dt)
),
bajas as (
  select * from serie where max_anterior - km_min > 1000
)
select b.placa, b.fecha_dt as fecha, b.registros,
       b.km_dia_ant, b.km_min as km_dia, b.km_dia_sig,
       b.max_anterior,
       (select max(d.fecha_dt) from dias d
         where d.placa = b.placa and d.fecha_dt < b.fecha_dt and d.km_max = b.max_anterior) as fecha_max,
       b.max_anterior - b.km_min as baja,
       (select min(d.fecha_dt) from dias d
         where d.placa = b.placa and d.fecha_dt > b.fecha_dt and d.km_max > b.max_anterior) - b.fecha_dt
         as dias_hasta_superar,
       exists (select 1 from km_correccion c
                where c.placa = b.placa and c.fecha_dt = b.fecha_dt and c.aplicado_en is null) as pendiente_revision
  from bajas b
 order by b.placa, b.fecha_dt;
