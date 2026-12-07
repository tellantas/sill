-- =====================================================================
-- SILL · FASE 2 · PASO 0: DIAGNÓSTICO (solo lectura, no cambia nada)
-- ---------------------------------------------------------------------
-- Ejecutar en el SQL Editor de Supabase ANTES de fase2_1_cambios.sql.
-- Cada consulta es independiente: se pueden ejecutar una por una y
-- enviar el resultado de cada una.
-- =====================================================================


-- D1. ¿Cómo se distinguen los movimientos (_M) de los servicios (_S)?
--     La vista vw_movimientos filtra solo por tipo, por eso montaje,
--     desmontaje y rotación aparecen dos veces (_M y _S). La corrección
--     propuesta deja en la vista solo los IDs con "_M" + números.
--     Aquí se ve cuántos registros caen en cada grupo; los de la clase
--     'otro' saldrían de la vista con la corrección.
select tipo_servicio,
       case when id_servicio ~ '(^|_)M[0-9]+' then 'movimiento (_M)'
            when id_servicio ~ '_S[0-9]+'     then 'servicio (_S)'
            else 'otro' end                     as clase,
       count(*)                                 as registros,
       min(id_servicio)                         as ejemplo_min,
       max(id_servicio)                         as ejemplo_max
from servicios
where tipo_servicio in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche')
group by 1, 2
order by 1, 2;


-- D2. Ejemplos de IDs de movimiento con formato distinto (clase 'otro' de D1)
select id_servicio, tipo_servicio, fecha, id_llanta
from servicios
where tipo_servicio in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche')
  and id_servicio !~ '(^|_)M[0-9]+'
  and id_servicio !~ '_S[0-9]+'
limit 30;


-- D3. Formatos de la columna fecha (texto) en servicios y alineaciones.
--     La Fase 2 agrega una columna de tipo fecha calculada a partir de este
--     texto; los formatos 'otro' quedarían sin fecha calculada.
select 'servicios' as tabla,
       case when fecha ~ '^\d{1,2}/\d{1,2}/\d{4}$'  then 'dd/mm/aaaa'
            when fecha ~ '^\d{4}-\d{1,2}-\d{1,2}'   then 'aaaa-mm-dd'
            else 'otro' end as formato,
       count(*) as registros, min(fecha) as ejemplo_min, max(fecha) as ejemplo_max
from servicios group by 1, 2
union all
select 'alineaciones',
       case when fecha ~ '^\d{1,2}/\d{1,2}/\d{4}$'  then 'dd/mm/aaaa'
            when fecha ~ '^\d{4}-\d{1,2}-\d{1,2}'   then 'aaaa-mm-dd'
            else 'otro' end,
       count(*), min(fecha), max(fecha)
from alineaciones group by 1, 2
order by 1, 2;


-- D4. Llantas montadas que comparten vehículo y posición (no debería pasar).
--     Si sale alguna fila, hay que corregirla antes de crear la protección
--     contra posiciones duplicadas (paso opcional al final de fase2_1).
select placa_actual,
       upper(trim(regexp_replace(posicion_actual, '^(\d+)\.0+$', '\1'))) as posicion,
       count(*)                                    as llantas,
       string_agg(id_llanta, ', ' order by id_llanta) as ids
from llantas
where disponibilidad = 'al_piso'
group by 1, 2
having count(*) > 1;


-- D5. Llantas montadas sin placa o sin posición, servicios sin llanta y sin timestamp
select 'llantas al_piso sin placa'    as revision, count(*) from llantas   where disponibilidad = 'al_piso' and coalesce(trim(placa_actual), '') = ''
union all
select 'llantas al_piso sin posición',             count(*) from llantas   where disponibilidad = 'al_piso' and coalesce(trim(posicion_actual), '') = ''
union all
select 'servicios sin id_llanta',                  count(*) from servicios where coalesce(trim(id_llanta), '') = ''
union all
select 'servicios sin timestamp',                  count(*) from servicios where "timestamp" is null;


-- D6. Seguridad: ¿las tablas tienen RLS activo y qué políticas existen?
--     Las funciones nuevas se ejecutan con los mismos permisos de quien
--     las llama (la llave que usa la app), así que no amplían el acceso.
select c.relname as tabla, c.relrowsecurity as rls_activo
from pg_class c join pg_namespace n on n.oid = c.relnamespace
where n.nspname = 'public' and c.relkind = 'r'
order by 1;

select tablename, policyname, roles, cmd
from pg_policies where schemaname = 'public'
order by 1, 2;


-- D7. Configuración de idioma de la base (afecta cómo se usan los índices de texto)
select datname, datcollate from pg_database where datname = current_database();
