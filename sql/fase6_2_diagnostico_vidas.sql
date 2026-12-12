-- =====================================================================
-- SILL · FASE 6 · PASO 2: DIAGNÓSTICO DE VIDAS Y PROFUNDIDADES
-- ---------------------------------------------------------------------
-- Solo lectura: no cambia nada. Ejecutar UNA CONSULTA A LA VEZ y
-- exportar a CSV las que se van a pasar al equipo (S1, C1 y C2).
--
-- S. Saltos de profundidad dentro de una misma vida, en TODAS las
--    llantas (no solo FVU). Un salto de 8 mm o más no es desgaste ni
--    regrabación: es un reencauche. Se clasifica así:
--    · "vida mal registrada": el registro gastado es el PRIMERO de la
--      vida nueva (el desmontaje para reencauche quedó con la vida
--      nueva). Se corrige cambiando la vida de ese registro.
--    · "posible reencauche no registrado": la llanta vuelve con labrado
--      nuevo sin cambiar de vida. Hay que buscar la planilla y, si se
--      confirma, registrar la vida nueva.
--
-- C. Listas para que el equipo llene el catálogo de profundidad
--    original (llanta nueva y banda de reencauche).
-- =====================================================================


-- ---------------------------------------------------------------------
-- S1. Saltos de 8 mm o más (exportar a CSV para el equipo)
-- ---------------------------------------------------------------------
with med as (
    select p.*,
           lag(p.id_servicio)          over w as id_servicio_ant,
           lag(p.numero_medicion)      over w as numero_medicion_ant,
           lag(p.profundidad_promedio) over w as prof_ant
      from vw_profundidades p
    window w as (partition by p.id_llanta, p.vida order by p.numero_medicion)
)
select case when m.numero_medicion_ant = 1 and m.vida >= 2 then 'vida mal registrada'
            else 'posible reencauche no registrado' end as caso,
       m.id_llanta, c.nombre_cliente, l.disponibilidad as disponibilidad_actual,
       l.vida_actual, m.vida as vida_registrada,
       -- Registro anterior (llanta gastada)
       a.fecha as fecha_antes, a.planilla as planilla_antes, a.orden_trabajo as ot_antes,
       a.tipo_servicio as tipo_antes, a.placa_vehiculo as placa_antes, a.posicion as pos_antes,
       a.operario as operario_antes, m.prof_ant as prof_antes,
       -- Registro con la profundidad alta
       s.fecha as fecha_despues, s.planilla as planilla_despues, s.orden_trabajo as ot_despues,
       s.tipo_servicio as tipo_despues, s.placa_vehiculo as placa_despues, s.posicion as pos_despues,
       s.operario as operario_despues, m.profundidad_promedio as prof_despues,
       m.profundidad_promedio - m.prof_ant as salto_mm
  from med m
  join servicios s on s.id_servicio = m.id_servicio
  join servicios a on a.id_servicio = m.id_servicio_ant
  join llantas l on l.id_llanta = m.id_llanta
  left join clientes c on c.nit = l.nit_cliente
 where m.profundidad_promedio - m.prof_ant >= 8
 order by caso, c.nombre_cliente, m.id_llanta, m.vida, m.numero_medicion;

-- ---------------------------------------------------------------------
-- S2. Resumen de S1 por caso y cliente
-- ---------------------------------------------------------------------
with med as (
    select p.id_llanta, p.vida, p.numero_medicion, p.profundidad_promedio,
           lag(p.numero_medicion)      over w as numero_medicion_ant,
           lag(p.profundidad_promedio) over w as prof_ant
      from vw_profundidades p
    window w as (partition by p.id_llanta, p.vida order by p.numero_medicion)
)
select case when m.numero_medicion_ant = 1 and m.vida >= 2 then 'vida mal registrada'
            else 'posible reencauche no registrado' end as caso,
       c.nombre_cliente,
       count(*) as saltos,
       count(distinct m.id_llanta) as llantas
  from med m
  join llantas l on l.id_llanta = m.id_llanta
  left join clientes c on c.nit = l.nit_cliente
 where m.profundidad_promedio - m.prof_ant >= 8
 group by 1, 2
 order by 1, 2;


-- ---------------------------------------------------------------------
-- C1. Llantas en uso por marca, referencia y dimensión, para llenar la
--     profundidad ORIGINAL de la llanta nueva (exportar a CSV).
--     sin_medicion_al_montar = llantas cuya vida 1 no empieza con una
--     medición de montaje (las que se beneficiarían del catálogo).
-- ---------------------------------------------------------------------
with primera as (
    select distinct on (id_llanta) id_llanta, tipo_servicio
      from vw_profundidades
     where vida = 1
     order by id_llanta, numero_medicion
)
-- Mayúsculas y sin espacios sobrantes: "Michelin" y "MICHELIN " son una sola fila
select upper(btrim(l.marca_llanta)) as marca, upper(btrim(l.referencia)) as referencia,
       upper(btrim(l.dimension)) as dimension,
       count(*) as llantas,
       count(*) filter (where pr.tipo_servicio is distinct from 'montaje') as sin_medicion_al_montar,
       null::numeric as profundidad_original_mm
  from llantas l
  left join primera pr on pr.id_llanta = l.id_llanta
 group by 1, 2, 3
 order by llantas desc, 1, 2, 3;

-- ---------------------------------------------------------------------
-- C2. Reencauches del catálogo usados en las llantas, para llenar la
--     profundidad ORIGINAL de la banda (exportar a CSV)
-- ---------------------------------------------------------------------
select c.id as id_reencauche, c.marca, c.referencia, c.dimension, c.rin,
       count(distinct u.id_llanta) as llantas,
       null::numeric as profundidad_original_mm
  from catalogo_reencauche c
  left join (select id_llanta, id_reencauche1 as id_cat from llantas
             union all select id_llanta, id_reencauche2 from llantas
             union all select id_llanta, id_reencauche3 from llantas) u on u.id_cat = c.id
 group by c.id, c.marca, c.referencia, c.dimension, c.rin
 order by llantas desc, c.marca, c.referencia;
