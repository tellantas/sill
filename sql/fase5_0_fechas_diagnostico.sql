-- =====================================================================
-- FASE 5 · PASO 0: DIAGNÓSTICO DE FECHAS (solo lectura, no cambia nada)
-- =====================================================================
-- "fecha" en servicios y alineaciones es texto con dos formatos
-- (dd/mm/aaaa y aaaa-mm-dd). Desde la fase 2 existe "fecha_dt", la fecha
-- real calculada a partir del texto. Antes de convertir "fecha" a tipo
-- fecha hay que saber cuántos registros hay en cada formato, si hay
-- textos que no se pueden convertir, si los pares _M/_S de un mismo
-- evento tienen fechas distintas y qué vistas y funciones usan la columna.
--
-- Ejecutar las consultas una por una.
-- =====================================================================

-- F1. Formatos de "fecha" en servicios y alineaciones
select 'servicios' as tabla,
       case when fecha is null or btrim(fecha) = '' then 'vacía'
            when btrim(fecha) ~ '^\d{1,2}/\d{1,2}/\d{4}$' then 'dd/mm/aaaa'
            when btrim(fecha) ~ '^\d{4}-\d{2}-\d{2}$' then 'aaaa-mm-dd'
            when btrim(fecha) ~ '^\d{4}-\d{2}-\d{2}[ T]' then 'aaaa-mm-dd con hora'
            else 'otro' end as formato,
       count(*) as registros,
       count(*) filter (where fecha_dt is null) as sin_fecha_real,
       min(fecha_dt) as desde, max(fecha_dt) as hasta
  from servicios group by 1, 2
union all
select 'alineaciones',
       case when fecha is null or btrim(fecha) = '' then 'vacía'
            when btrim(fecha) ~ '^\d{1,2}/\d{1,2}/\d{4}$' then 'dd/mm/aaaa'
            when btrim(fecha) ~ '^\d{4}-\d{2}-\d{2}$' then 'aaaa-mm-dd'
            when btrim(fecha) ~ '^\d{4}-\d{2}-\d{2}[ T]' then 'aaaa-mm-dd con hora'
            else 'otro' end,
       count(*), count(*) filter (where fecha_dt is null), min(fecha_dt), max(fecha_dt)
  from alineaciones group by 1, 2
 order by 1, 3 desc;

-- F2. Ejemplos de fechas que no se pudieron convertir o fuera de rango
select id_servicio, fecha, fecha_dt, "timestamp"
  from servicios
 where fecha_dt is null or fecha_dt < date '2010-01-01' or fecha_dt > current_date
 order by fecha_dt nulls first
 limit 50;

-- F3. Pares _M/_S del mismo evento (montaje, desmontaje, rotación):
--     cuántos tienen el mismo día escrito en formato distinto y cuántos
--     tienen días distintos
select m.tipo_servicio,
       count(*) as pares,
       count(*) filter (where m.fecha_dt = s.fecha_dt and m.fecha <> s.fecha) as mismo_dia_formato_distinto,
       count(*) filter (where m.fecha_dt is distinct from s.fecha_dt) as dia_distinto
  from servicios s
  join servicios m
    on m.id_llanta = s.id_llanta
   and m.tipo_servicio = s.tipo_servicio
   and m.kilometraje is not distinct from s.kilometraje
   and m.id_servicio ~ '(^|_)M[0-9]+'
   and m."timestamp" between s."timestamp" - interval '1 day' and s."timestamp" + interval '1 day'
 where s.tipo_servicio in ('montaje', 'desmontaje', 'rotacion')
   and s.id_servicio !~ '(^|_)M[0-9]+'
 group by 1
 order by 1;

-- F4. Ejemplos de pares _M/_S con días distintos
select s.id_servicio as id_s, s.fecha as fecha_s, m.id_servicio as id_m, m.fecha as fecha_m,
       s.id_llanta, s.tipo_servicio, s."timestamp" as hora_s, m."timestamp" as hora_m
  from servicios s
  join servicios m
    on m.id_llanta = s.id_llanta
   and m.tipo_servicio = s.tipo_servicio
   and m.kilometraje is not distinct from s.kilometraje
   and m.id_servicio ~ '(^|_)M[0-9]+'
   and m."timestamp" between s."timestamp" - interval '1 day' and s."timestamp" + interval '1 day'
 where s.tipo_servicio in ('montaje', 'desmontaje', 'rotacion')
   and s.id_servicio !~ '(^|_)M[0-9]+'
   and m.fecha_dt is distinct from s.fecha_dt
 limit 30;

-- F5. Vistas que usan las columnas fecha / fecha_dt (habrá que recrearlas)
select distinct t.relname as tabla, a.attname as columna, dc.relname as vista
  from pg_depend d
  join pg_rewrite r on r.oid = d.objid
  join pg_class dc on dc.oid = r.ev_class
  join pg_class t on t.oid = d.refobjid
  join pg_attribute a on a.attrelid = d.refobjid and a.attnum = d.refobjsubid
 where t.relname in ('servicios', 'alineaciones')
   and a.attname in ('fecha', 'fecha_dt')
   and dc.oid <> t.oid
 order by 1, 3;

-- F6. Funciones de la base que mencionan "fecha"
select p.proname as funcion
  from pg_proc p
 where p.pronamespace = 'public'::regnamespace
   and p.prosrc ~* 'fecha'
 order by 1;

-- F7. Otras columnas con fechas guardadas como texto
select table_name, column_name, data_type
  from information_schema.columns
 where table_schema = 'public'
   and (column_name ilike '%fecha%' or column_name ilike '%timestamp%')
   and table_name not like 'vw\_%'
 order by 1, 2;
