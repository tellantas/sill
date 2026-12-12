-- =====================================================================
-- SILL · FASE 6 · PASO 3: CORRECCIÓN DE LA VIDA EN EL HISTORIAL
-- ---------------------------------------------------------------------
-- Hallazgo (fase6_2, S1): en unas 3.000 llantas el reencauche SÍ está
-- registrado en la llanta (vida_actual = 2), pero los servicios de ANTES
-- del reencauche también quedaron con vida 2. Se ve como un salto de
-- profundidad (≈4 mm → 18 mm) dentro de la misma vida.
--
-- Corrección automática, solo cuando no hay duda ("automatica"):
--   · un único salto de 8 mm o más en esa vida,
--   · la vida del salto es la vida actual de la llanta (≥ 2),
--   · la llanta no tiene registros de la vida anterior,
--   · el registro con labrado nuevo es de un día posterior al gastado.
-- Entonces los registros de esa vida hasta el día del registro gastado
-- (sin contar la aprobación del reencauche) pasan a la vida anterior.
-- Lo demás queda "revisar" y va al informe del equipo (consulta T1).
--
-- Solo cambia servicios.vida. km_llanta no depende de la vida; los
-- costos/km por vida se recalculan al final para esas llantas.
--
--   PARTE 1  Vista de trabajo y diagnóstico (una consulta a la vez)
--   PARTE 2  Corrección (ejecutar COMPLETA, sin texto seleccionado)
--   PARTE 3  Verificación
--   PARTE 4  Reversión (solo si hace falta)
--   PARTE 5  Limpieza (cuando se confirme)
-- =====================================================================


-- =====================================================================
-- PARTE 1 · VISTA DE TRABAJO Y DIAGNÓSTICO
-- =====================================================================

-- 1A. Vista de trabajo: un registro por salto de profundidad (ejecutar primero)
create or replace view diag_saltos_vida as
with med as (
    select p.id_llanta, p.vida, p.id_servicio, p.profundidad_promedio,
           lag(p.id_servicio)          over w as id_servicio_ant,
           lag(p.profundidad_promedio) over w as prof_ant
      from vw_profundidades p
    window w as (partition by p.id_llanta, p.vida order by p.numero_medicion)
),
saltos as (
    select m.*, m.profundidad_promedio - m.prof_ant as salto_mm
      from med m
     where m.profundidad_promedio - m.prof_ant >= 8
),
por_vida as (
    select id_llanta, vida, count(*) as n from saltos group by 1, 2
)
select s.id_llanta, l.nit_cliente, l.vida_actual, l.disponibilidad,
       s.vida, s.id_servicio_ant, s.id_servicio, s.prof_ant, s.profundidad_promedio, s.salto_mm,
       a.fecha_dt as fecha_antes_dt, d.fecha_dt as fecha_despues_dt,
       pv.n as saltos_en_vida,
       case
         when s.vida < 2 and coalesce(l.vida_actual, 1) < 2
              then 'revisar: reencauche no registrado (la llanta sigue en vida 1)'
         when s.vida < 2 then 'revisar: salto en vida 1 y la llanta ya está en otra vida'
         when pv.n > 1 then 'revisar: más de un salto en la misma vida'
         when coalesce(l.vida_actual, 1) <> s.vida then 'revisar: la vida actual de la llanta es otra'
         when a.fecha_dt is null or d.fecha_dt is null or d.fecha_dt <= a.fecha_dt
              then 'revisar: fechas iguales o vacías'
         when exists (select 1 from servicios x
                       where x.id_llanta = s.id_llanta and x.vida = s.vida - 1)
              then 'revisar: ya tiene registros de la vida anterior'
         else 'automatica'
       end as grupo
  from saltos s
  join por_vida pv on pv.id_llanta = s.id_llanta and pv.vida = s.vida
  join llantas l on l.id_llanta = s.id_llanta
  join servicios a on a.id_servicio = s.id_servicio_ant
  join servicios d on d.id_servicio = s.id_servicio;

revoke all on diag_saltos_vida from anon, authenticated;

-- 1B. Resumen por grupo
select grupo, count(*) as saltos, count(distinct id_llanta) as llantas
  from diag_saltos_vida
 group by 1
 order by 1;

-- 1C. Registros de servicios que cambiarían de vida (grupo automática)
select v.vida as vida_hoy, v.vida - 1 as vida_nueva,
       count(*) as registros, count(distinct s.id_llanta) as llantas
  from diag_saltos_vida v
  join servicios s on s.id_llanta = v.id_llanta and s.vida = v.vida
 where v.grupo = 'automatica'
   and s.fecha_dt <= v.fecha_antes_dt
   and s.tipo_servicio <> 'aprobacion_reencauche'
 group by 1, 2
 order by 1;

-- 1D. Ejemplo: historial de 3 llantas del grupo automática (vida hoy → vida nueva)
select s.id_llanta, s.fecha, s.tipo_servicio, s.vida as vida_hoy,
       case when s.fecha_dt <= v.fecha_antes_dt and s.tipo_servicio <> 'aprobacion_reencauche'
            then v.vida - 1 else s.vida end as vida_nueva,
       s.profundidad_1, s.profundidad_2, s.profundidad_3, s.km_llanta
  from (select * from diag_saltos_vida where grupo = 'automatica' order by id_llanta limit 3) v
  join servicios s on s.id_llanta = v.id_llanta
 order by s.id_llanta, s.fecha_dt, s."timestamp", s.id_servicio;

-- ============================ fin de la parte 1 ============================


-- =====================================================================
-- PARTE 2 · CORRECCIÓN (ejecutar completa)
-- =====================================================================
begin;

create table if not exists respaldo_vidas (
    id_servicio      text primary key,
    id_llanta        text not null,
    vida_anterior    smallint,
    vida_nueva       smallint not null,
    fecha_correccion timestamptz not null default now()
);

-- Registros a corregir (se guardan antes de cambiar nada)
insert into respaldo_vidas (id_servicio, id_llanta, vida_anterior, vida_nueva)
select s.id_servicio, s.id_llanta, s.vida, v.vida - 1
  from diag_saltos_vida v
  join servicios s on s.id_llanta = v.id_llanta and s.vida = v.vida
 where v.grupo = 'automatica'
   and s.fecha_dt <= v.fecha_antes_dt
   and s.tipo_servicio <> 'aprobacion_reencauche'
on conflict (id_servicio) do nothing;

-- Solo cambia la vida: no se recalcula km de vehículos ni de llantas
alter table servicios disable trigger user;

update servicios s
   set vida = r.vida_nueva
  from respaldo_vidas r
 where r.id_servicio = s.id_servicio
   and s.vida is distinct from r.vida_nueva;

alter table servicios enable trigger user;

-- Costos/km por vida de las llantas corregidas
select sill_recalcular_costos_km(array(select distinct id_llanta from respaldo_vidas)) as llantas_recalculadas;

commit;

-- ============================ fin de la parte 2 ============================


-- =====================================================================
-- PARTE 3 · VERIFICACIÓN (una consulta a la vez)
-- =====================================================================

-- 3A. Registros y llantas corregidas
select vida_anterior, vida_nueva, count(*) as registros, count(distinct id_llanta) as llantas
  from respaldo_vidas
 group by 1, 2
 order by 1;

-- 3B. Resumen por grupo otra vez: "automatica" debe quedar en 0
select grupo, count(*) as saltos, count(distinct id_llanta) as llantas
  from diag_saltos_vida
 group by 1
 order by 1;

-- 3C. Informe FVU: llantas que ahora tienen profundidad en la vida 1
select count(*) as llantas_fvu,
       count(*) filter (where prof_inicial_vida1 is not null) as con_profundidad_vida1,
       round(avg(mm_consumidos_total), 2) as mm_consumidos_promedio
  from vw_fvu;


-- =====================================================================
-- T1 · INFORME PARA EL EQUIPO: casos "revisar" (exportar a CSV)
-- =====================================================================
select v.grupo, v.id_llanta, c.nombre_cliente, v.disponibilidad as disponibilidad_actual,
       v.vida_actual, v.vida as vida_registrada,
       a.fecha as fecha_antes, a.planilla as planilla_antes, a.orden_trabajo as ot_antes,
       a.tipo_servicio as tipo_antes, a.placa_vehiculo as placa_antes, a.posicion as pos_antes,
       a.operario as operario_antes, v.prof_ant as prof_antes,
       d.fecha as fecha_despues, d.planilla as planilla_despues, d.orden_trabajo as ot_despues,
       d.tipo_servicio as tipo_despues, d.placa_vehiculo as placa_despues, d.posicion as pos_despues,
       d.operario as operario_despues, v.profundidad_promedio as prof_despues, v.salto_mm
  from diag_saltos_vida v
  join servicios a on a.id_servicio = v.id_servicio_ant
  join servicios d on d.id_servicio = v.id_servicio
  left join clientes c on c.nit = v.nit_cliente
 where v.grupo <> 'automatica'
 order by v.grupo, c.nombre_cliente, v.id_llanta, v.vida, v.fecha_despues_dt;


-- =====================================================================
-- PARTE 4 · REVERSIÓN (ejecutar completa, solo si hace falta)
-- =====================================================================
-- begin;
-- alter table servicios disable trigger user;
-- update servicios s
--    set vida = r.vida_anterior
--   from respaldo_vidas r
--  where r.id_servicio = s.id_servicio;
-- alter table servicios enable trigger user;
-- select sill_recalcular_costos_km(array(select distinct id_llanta from respaldo_vidas));
-- commit;


-- =====================================================================
-- PARTE 5 · LIMPIEZA (cuando el equipo confirme que todo está bien)
-- =====================================================================
-- drop view if exists diag_saltos_vida;
-- drop table if exists respaldo_vidas;
