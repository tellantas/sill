-- =====================================================================
-- LIMPIEZA 1: TABLAS Y VISTAS QUE YA NO SE NECESITAN
-- =====================================================================
-- Ejecutar ANTES de la fase 4 (vw_profundidades).
--
-- Se pueden borrar sin afectar la app ni los triggers (ninguna función
-- las usa; solo los scripts de reversión):
--   km_correccion, km_correccion_respaldo
--       Registro y respaldo de las correcciones de km (fases 3.3 y 3.5).
--       Al borrarlas ya no se pueden ejecutar fase3_3_reversion.sql ni
--       fase3_5_reversion.sql.
--   respaldo_fase3_4_llantas, respaldo_fase3_4_vehiculos
--       Valores anteriores a la fase 3.4. Al borrarlas, fase3_4_reversion.sql
--       ya no puede restaurar esos valores.
--
-- Hay que revisar antes de borrar:
--   vw_servicios_detalle y cualquier objeto marcado "REVISAR" en P1.
--   No los creó ningún script del repositorio y la app no los usa, pero
--   pueden estar conectados a Power BI. Si un informe de Power BI los usa,
--   el informe falla al actualizar.
--
-- Opcional: antes de borrar, descargar las tablas en CSV desde el Table
-- Editor de Supabase (botón "Export") para conservar el registro.
--
-- Cómo ejecutarlo:
--   PARTE 1: consultas de revisión, una por una.
--   PARTE 2: borra las 4 tablas de respaldo (ejecutar completa).
--   PARTE 3: borra vw_servicios_detalle y vw_inventario (solo después de
--            revisar P1 y P2 y confirmar que Power BI no las usa).
--   fin_vida_util (tabla vacía del diseño original) se mantiene.
-- =====================================================================


-- =====================================================================
-- PARTE 1 · INVENTARIO (una consulta a la vez)
-- =====================================================================

-- P1. Todas las tablas y vistas del esquema public: qué es cada una,
--     su tamaño y qué vistas dependen de ella
with objetos as (
    select c.oid, c.relname as nombre,
           case c.relkind when 'v' then 'vista' when 'm' then 'vista materializada' else 'tabla' end as tipo,
           pg_total_relation_size(c.oid) as bytes
      from pg_class c
      join pg_namespace n on n.oid = c.relnamespace
     where n.nspname = 'public' and c.relkind in ('r', 'p', 'v', 'm')
)
select o.nombre,
       o.tipo,
       s.n_live_tup as filas,
       pg_size_pretty(o.bytes) as tamano,
       case
           when o.nombre in ('clientes', 'vehiculos', 'llantas', 'servicios', 'usuarios', 'alineaciones')
                then 'app: datos (NO borrar)'
           when o.nombre in ('catalogo_llantas', 'catalogo_reencauche', 'catalogo_tipologias', 'clasificacion_fvu')
                then 'app: catálogo (NO borrar)'
           when o.nombre = 'vw_movimientos'
                then 'app: vista de movimientos (NO borrar)'
           when o.nombre = 'vw_profundidades'
                then 'Power BI: profundidades (NO borrar)'
           when o.nombre = 'vw_ultimo_movimiento_llanta'
                then 'fase 2: estado por último movimiento (mantener: mejora pendiente)'
           when o.nombre in ('km_correccion', 'km_correccion_respaldo')
                then 'BORRAR: registro de corrección de km (fases 3.3 y 3.5)'
           when o.nombre like 'respaldo_fase3_4_%'
                then 'BORRAR: respaldo para revertir la fase 3.4'
           else 'REVISAR: no lo creó ningún script del repositorio'
       end as que_es,
       (select string_agg(distinct dc.relname, ', ')
          from pg_depend d
          join pg_rewrite r on r.oid = d.objid
          join pg_class dc on dc.oid = r.ev_class
         where d.refobjid = o.oid and dc.oid <> o.oid) as vistas_que_dependen
  from objetos o
  left join pg_stat_user_tables s on s.relid = o.oid
 order by que_es, o.nombre;

-- P2. Definición de las vistas que no creó ningún script del repositorio
--     (para conservarla antes de borrar, o para saber de dónde viene)
select viewname, definition
  from pg_views
 where schemaname = 'public'
   and viewname not in ('vw_movimientos', 'vw_profundidades', 'vw_ultimo_movimiento_llanta');

-- ============================ fin de la parte 1 ============================


-- =====================================================================
-- PARTE 2 · BORRAR LOS RESPALDOS DE LAS FASES 3.3, 3.4 Y 3.5 (completa)
-- =====================================================================
begin;

drop table if exists km_correccion_respaldo;
drop table if exists km_correccion;
drop table if exists respaldo_fase3_4_llantas;
drop table if exists respaldo_fase3_4_vehiculos;

commit;

-- ============================ fin de la parte 2 ============================


-- =====================================================================
-- PARTE 3 · BORRAR vw_servicios_detalle y vw_inventario
--           (solo después de confirmar que Power BI no las usa)
-- =====================================================================
-- Sin "cascade": si otra vista depende de ellas, Postgres no las borra y
-- muestra el error (nada se pierde).
drop view if exists vw_servicios_detalle;
drop view if exists vw_inventario;

notify pgrst, 'reload schema';

-- ============================ fin de la parte 3 ============================
