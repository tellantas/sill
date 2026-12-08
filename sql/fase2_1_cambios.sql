-- =====================================================================
-- SILL · FASE 2 · PASO 1: CAMBIOS EN LA BASE DE DATOS
-- ---------------------------------------------------------------------
-- Ejecutar en el SQL Editor de Supabase DESPUÉS de revisar los
-- resultados de fase2_0_diagnostico.sql. Conviene hacerlo en un horario
-- de poco uso: crear índices bloquea por unos segundos las escrituras.
--
-- No borra ni modifica datos existentes. Agrega:
--   1. Índices
--   2. Columna fecha_dt (fecha real calculada desde el texto "fecha")
--   3. vw_movimientos sin los _S que ya tienen su _M (quita duplicados)
--   4. Vista vw_ultimo_movimiento_llanta (estado actual por movimiento)
--   5. Funciones de consecutivos (IDs)
--   6. Funciones de montaje, desmontaje y rotación (todo o nada)
--   7. Función de costos/km
--   8. (Opcional, comentado) protección contra posiciones duplicadas
--
-- Todo se puede deshacer con fase2_2_reversion.sql.
-- Las funciones se ejecutan con los permisos de quien las llama
-- (SECURITY INVOKER): no dan más acceso del que ya tiene la app.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. ÍNDICES
-- ---------------------------------------------------------------------
-- Búsqueda de IDs por prefijo (TR01_S..., TR01_M...) para los consecutivos
create index if not exists idx_servicios_id_patron    on servicios    (id_servicio   text_pattern_ops);
create index if not exists idx_alineaciones_id_patron on alineaciones (id_alineacion text_pattern_ops);
create index if not exists idx_llantas_id_patron      on llantas      (id_llanta     text_pattern_ops);
create index if not exists idx_vehiculos_id_patron    on vehiculos    (id_vehiculo   text_pattern_ops);

-- Historial "más recientes primero"
create index if not exists idx_servicios_timestamp on servicios ("timestamp" desc);

-- Último movimiento de cada llanta
create index if not exists idx_servicios_mov_llanta_ts on servicios (id_llanta, "timestamp" desc)
  where tipo_servicio in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche');

-- Movimientos _M (pocas filas): búsqueda del "gemelo" de cada _S
create index if not exists idx_servicios_mov_m on servicios (id_llanta, tipo_servicio, "timestamp")
  where id_servicio ~ '(^|_)M[0-9]+';

-- Llantas por cliente y estado (selectores de montaje, desmontaje, servicios)
create index if not exists idx_llantas_nit_disp on llantas (nit_cliente, disponibilidad);


-- ---------------------------------------------------------------------
-- 2. FECHA REAL (fecha_dt) CALCULADA DESDE EL TEXTO
-- ---------------------------------------------------------------------
-- "fecha" es texto con dos formatos (dd/mm/aaaa y aaaa-mm-dd). fecha_dt
-- se calcula sola a partir de "fecha" (la app no la escribe) y permite
-- filtrar y ordenar por fecha en la base de datos. Formatos no
-- reconocidos o fechas imposibles quedan en NULL.
create or replace function sill_parse_fecha(p_fecha text)
returns date
language plpgsql immutable
as $$
declare
  v text := trim(coalesce(p_fecha, ''));
  m text[];
begin
  m := regexp_match(v, '^(\d{1,2})/(\d{1,2})/(\d{4})$');
  if m is not null then
    return make_date(m[3]::int, m[2]::int, m[1]::int);
  end if;
  m := regexp_match(v, '^(\d{4})-(\d{1,2})-(\d{1,2})');
  if m is not null then
    return make_date(m[1]::int, m[2]::int, m[3]::int);
  end if;
  return null;
exception when others then
  return null;  -- p. ej. 31/02/2024
end;
$$;

alter table servicios    add column if not exists fecha_dt date generated always as (sill_parse_fecha(fecha)) stored;
alter table alineaciones add column if not exists fecha_dt date generated always as (sill_parse_fecha(fecha)) stored;
create index if not exists idx_servicios_fecha_dt    on servicios    (fecha_dt);
create index if not exists idx_alineaciones_fecha_dt on alineaciones (fecha_dt);


-- ---------------------------------------------------------------------
-- 3. vw_movimientos SIN LOS _S DUPLICADOS
-- ---------------------------------------------------------------------
-- Según el diagnóstico (D1), casi todo el historial de montajes,
-- desmontajes y rotaciones existe SOLO como registro _S (unos 84.000);
-- solo los eventos recientes creados por la app tienen además su _M.
-- Por eso la vista muestra:
--   · todos los movimientos _M, y
--   · los _S de movimiento que NO tienen un _M "gemelo".
-- Gemelo = misma llanta, mismo tipo, mismo kilometraje y registrado con
-- menos de 1 día de diferencia. Así no se pierde historial y solo
-- desaparecen los registros que hoy salen dos veces.
-- Mismas columnas y en el mismo orden: la app y Power BI no cambian.
create or replace view vw_movimientos as
 select s.id_servicio as id_movimiento,
        s.orden_trabajo,
        s.planilla,
        s.id_llanta,
        s.fecha,
        s.tipo_servicio as tipo,
        s.vida,
        s.placa_vehiculo,
        s.posicion,
        s.kilometraje,
        s.nueva_disponibilidad,
        s.marca_reencauche,
        s.ref_reencauche,
        s.precio_reencauche,
        s.observaciones,
        s.operario,
        s.usuario_registro as usuario
   from servicios s
  where s.tipo_servicio = any (array['montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche'])
    and (s.id_servicio ~ '(^|_)M[0-9]+'
         or not exists (
              select 1
                from servicios m
               where m.id_llanta = s.id_llanta
                 and m.tipo_servicio = s.tipo_servicio
                 and m.kilometraje is not distinct from s.kilometraje
                 and m.id_servicio ~ '(^|_)M[0-9]+'
                 and m."timestamp" between s."timestamp" - interval '1 day'
                                       and s."timestamp" + interval '1 day'));


-- ---------------------------------------------------------------------
-- 4. ÚLTIMO MOVIMIENTO DE CADA LLANTA
-- ---------------------------------------------------------------------
-- Una fila por llanta: su movimiento más reciente (dónde está y qué le
-- pasó por última vez). Para "Estado de llantas". Usa la misma regla
-- que vw_movimientos (_M + _S sin gemelo). Orden: fecha real, luego hora
-- de registro y, en empate, se prefiere el _M.
-- estado_resultante: disponibilidad en que quedó la llanta.
drop view if exists vw_ultimo_movimiento_llanta;
create view vw_ultimo_movimiento_llanta as
select distinct on (s.id_llanta)
       s.id_llanta,
       s.id_servicio          as id_movimiento,
       s.tipo_servicio        as tipo,
       s.fecha,
       s.fecha_dt,
       s.placa_vehiculo,
       s.posicion,
       s.nueva_disponibilidad,
       case s.tipo_servicio
         when 'montaje'               then 'al_piso'
         when 'rotacion'              then 'al_piso'
         when 'desmontaje'            then coalesce(nullif(s.nueva_disponibilidad, ''),
                                                    nullif(s.disponibilidad, ''))
         when 'aprobacion_reencauche' then 'recambio'
       end                    as estado_resultante,
       s.kilometraje,
       s.operario,
       s.usuario_registro     as usuario,
       s."timestamp"
  from servicios s
 where s.tipo_servicio in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche')
   and s.id_llanta is not null
   and (s.id_servicio ~ '(^|_)M[0-9]+'
        or not exists (
             select 1
               from servicios m
              where m.id_llanta = s.id_llanta
                and m.tipo_servicio = s.tipo_servicio
                and m.kilometraje is not distinct from s.kilometraje
                and m.id_servicio ~ '(^|_)M[0-9]+'
                and m."timestamp" between s."timestamp" - interval '1 day'
                                      and s."timestamp" + interval '1 day'))
 order by s.id_llanta,
          s.fecha_dt desc nulls last,
          s."timestamp" desc nulls last,
          (s.id_servicio ~ '(^|_)M[0-9]+') desc,
          s.id_servicio desc;


-- ---------------------------------------------------------------------
-- 5. CONSECUTIVOS (IDs)
-- ---------------------------------------------------------------------
-- Prefijo de cliente: id_cliente a partir del NIT ('XX00' si no existe),
-- igual que obtener_id_cliente() en la app.
create or replace function sill_id_cliente(p_nit text)
returns text
language sql stable
as $$
  select coalesce((select nullif(trim(id_cliente), '') from clientes where nit = p_nit limit 1), 'XX00');
$$;

-- Mayor consecutivo numérico de los IDs que empiezan por p_prefijo
-- ('TR01_S0123' con prefijo 'TR01_S' → 123). Usa el índice *_id_patron.
create or replace function sill_max_consecutivo(p_tabla text, p_columna text, p_prefijo text)
returns bigint
language plpgsql stable
as $$
declare
  v_like text;
  v_max  bigint;
begin
  if (p_tabla, p_columna) not in (('servicios', 'id_servicio'), ('alineaciones', 'id_alineacion'),
                                  ('llantas', 'id_llanta'), ('vehiculos', 'id_vehiculo')) then
    raise exception 'Tabla/columna no permitida para consecutivos: %.%', p_tabla, p_columna;
  end if;
  -- En LIKE, "_" y "%" son comodines: se escapan para buscar el prefijo literal
  v_like := replace(replace(replace(p_prefijo, '\', '\\'), '%', '\%'), '_', '\_') || '%';
  execute format(
    'select max((regexp_match(substr(%1$I, %2$s), ''^([0-9]{1,18})(?![0-9])''))[1]::bigint)
       from %3$I where %1$I like %4$L',
    p_columna, length(p_prefijo) + 1, p_tabla, v_like)
  into v_max;
  return coalesce(v_max, 0);
end;
$$;

-- Cantidad de dígitos que ya usa un prefijo (el ID con más dígitos).
-- Ej.: si existe 'SI08_S053617', el ancho de 'SI08_S' es 6.
create or replace function sill_ancho_consecutivo(p_tabla text, p_columna text, p_prefijo text)
returns int
language plpgsql stable
as $$
declare
  v_like  text;
  v_ancho int;
begin
  if (p_tabla, p_columna) not in (('servicios', 'id_servicio'), ('alineaciones', 'id_alineacion'),
                                  ('llantas', 'id_llanta'), ('vehiculos', 'id_vehiculo')) then
    raise exception 'Tabla/columna no permitida para consecutivos: %.%', p_tabla, p_columna;
  end if;
  v_like := replace(replace(replace(p_prefijo, '\', '\\'), '%', '\%'), '_', '\_') || '%';
  execute format(
    'select max(length((regexp_match(substr(%1$I, %2$s), ''^([0-9]{1,18})(?![0-9])''))[1]))
       from %3$I where %1$I like %4$L',
    p_columna, length(p_prefijo) + 1, p_tabla, v_like)
  into v_ancho;
  return coalesce(v_ancho, 0);
end;
$$;

-- Siguiente ID con relleno de ceros. El ancho es el mayor entre p_ancho
-- (el de la app) y el que ya usa ese prefijo, y nunca se recorta un
-- número más largo. Bloquea el prefijo hasta el final de la transacción
-- para que dos montajes simultáneos no generen el mismo ID.
create or replace function sill_siguiente_id(p_tabla text, p_columna text, p_prefijo text, p_ancho int)
returns text
language plpgsql volatile
as $$
declare
  n       bigint;
  v_ancho int;
begin
  perform pg_advisory_xact_lock(hashtext('sill_id:' || p_tabla || ':' || p_prefijo));
  n := sill_max_consecutivo(p_tabla, p_columna, p_prefijo) + 1;
  v_ancho := greatest(p_ancho, sill_ancho_consecutivo(p_tabla, p_columna, p_prefijo));
  return p_prefijo || case when length(n::text) >= v_ancho then n::text
                           else lpad(n::text, v_ancho, '0') end;
end;
$$;

-- Posición normalizada como en la app: '2.0' → '2'; texto → MAYÚSCULAS sin espacios
create or replace function sill_normalizar_posicion(p_posicion text, p_mayusculas boolean default true)
returns text
language sql immutable
as $$
  select case
           when trim(coalesce(p_posicion, '')) ~ '^[+-]?[0-9]+(\.[0-9]+)?$'
             then trunc(trim(p_posicion)::numeric)::bigint::text
           when p_mayusculas then upper(trim(coalesce(p_posicion, '')))
           else trim(coalesce(p_posicion, ''))
         end;
$$;


-- ---------------------------------------------------------------------
-- 6. MONTAJE, DESMONTAJE Y ROTACIÓN (TODO O NADA)
-- ---------------------------------------------------------------------
-- Cada función actualiza la(s) llanta(s) y crea el movimiento _M y el
-- servicio _S en UNA transacción: si algo falla no queda nada a medias.
-- Los campos y formatos son los mismos que escribe hoy la app.

-- 6.1 MONTAJE ----------------------------------------------------------
create or replace function sill_montar_llanta(
  p_id_llanta     text,
  p_placa         text,
  p_posicion      text,
  p_kilometraje   numeric,
  p_orden_trabajo text default '',
  p_planilla      text default '',
  p_operario      text default '',
  p_usuario       text default 'sistema',
  p_fecha         date default current_date)
returns jsonb
language plpgsql
as $$
declare
  v_ll       llantas%rowtype;
  v_veh      vehiculos%rowtype;
  v_pos      text;
  v_ocupante text;
  v_prefijo  text;
  v_vida     smallint;
  v_id_m     text;
  v_id_s     text;
  v_ahora    timestamptz := now();
begin
  if coalesce(trim(p_posicion), '') = '' then
    raise exception 'Debes especificar la posición';
  end if;
  if coalesce(p_kilometraje, 0) <= 0 then
    raise exception 'Debes ingresar el kilometraje actual del vehículo';
  end if;

  select * into v_veh from vehiculos where placa_vehiculo = p_placa;
  if not found then
    raise exception 'No existe el vehículo %', p_placa;
  end if;

  -- Un montaje a la vez por vehículo (evita dos llantas en la misma posición)
  perform pg_advisory_xact_lock(hashtext('sill_placa:' || p_placa));

  select * into v_ll from llantas where id_llanta = p_id_llanta for update;
  if not found then
    raise exception 'No se encontró la llanta %', p_id_llanta;
  end if;
  if v_ll.nit_cliente is distinct from v_veh.nit_cliente then
    raise exception 'La llanta % no es del mismo cliente que el vehículo %', p_id_llanta, p_placa;
  end if;
  if not (v_ll.disponibilidad in ('llanta_nueva', 'recambio')
          or (v_ll.disponibilidad = 'reencauche' and v_ll.estado_reencauche = 'aprobado')) then
    raise exception 'La llanta % ya no está disponible (estado actual: %)', p_id_llanta, v_ll.disponibilidad;
  end if;

  v_pos := sill_normalizar_posicion(p_posicion);
  select id_llanta into v_ocupante
    from llantas
   where disponibilidad = 'al_piso' and placa_actual = p_placa
     and sill_normalizar_posicion(posicion_actual) = v_pos
   limit 1;
  if found then
    raise exception 'La posición % ya está ocupada por la llanta %', v_pos, v_ocupante;
  end if;

  v_vida := coalesce(v_ll.vida_actual, 1);

  update llantas
     set disponibilidad     = 'al_piso',
         placa_actual       = p_placa,
         posicion_actual    = p_posicion,
         estado_reencauche  = '',
         km_ultimo_montaje  = p_kilometraje,
         fecha_modificacion = v_ahora
   where id_llanta = p_id_llanta;

  v_prefijo := sill_id_cliente(v_veh.nit_cliente);

  -- Movimiento (_M): historial de movimientos
  v_id_m := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_M', 3);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                         ref_reencauche, precio_reencauche, observaciones, operario, usuario_registro, "timestamp")
  values (v_id_m, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
          p_id_llanta, p_placa, p_posicion, v_vida, 'montaje', p_kilometraje, '', '', '', 0, '',
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  -- Servicio (_S): historial de servicios
  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, p_placa, p_posicion, v_vida, coalesce(v_veh.tipologia, ''), 'montaje', 'al_piso',
          p_kilometraje, false, '', 0, 0, 0, false, false, false, false, false, false, '', '',
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s, 'posicion', v_pos);
end;
$$;


-- 6.2 DESMONTAJE -------------------------------------------------------
create or replace function sill_desmontar_llanta(
  p_id_llanta            text,
  p_nueva_disponibilidad text,      -- 'recambio' | 'reencauche' | 'FVU'
  p_kilometraje          numeric,
  p_razon_fvu            text default '',
  p_orden_trabajo        text default '',
  p_planilla             text default '',
  p_operario             text default '',
  p_usuario              text default 'sistema',
  p_fecha                date default current_date)
returns jsonb
language plpgsql
as $$
declare
  v_ll            llantas%rowtype;
  v_tipologia     text;
  v_prefijo       text;
  v_vida          smallint;
  v_km_recorridos numeric;
  v_total_km      numeric;
  v_disp          disponibilidad_llanta;
  v_estado_reenc  text;
  v_obs           text := '';
  v_id_m          text;
  v_id_s          text;
  v_ahora         timestamptz := now();
begin
  if coalesce(p_kilometraje, 0) <= 0 then
    raise exception 'Debes ingresar el kilometraje actual del vehículo';
  end if;
  if p_nueva_disponibilidad not in ('recambio', 'reencauche', 'FVU') then
    raise exception 'Nueva disponibilidad no válida: %', p_nueva_disponibilidad;
  end if;
  if p_nueva_disponibilidad = 'FVU' and coalesce(trim(p_razon_fvu), '') = '' then
    raise exception 'Debes especificar la razón del desecho';
  end if;

  select * into v_ll from llantas where id_llanta = p_id_llanta for update;
  if not found then
    raise exception 'No se encontró la llanta %', p_id_llanta;
  end if;
  if v_ll.disponibilidad <> 'al_piso' then
    raise exception 'La llanta % ya no está montada (estado actual: %)', p_id_llanta, v_ll.disponibilidad;
  end if;

  v_vida          := coalesce(v_ll.vida_actual, 1);
  v_km_recorridos := greatest(0, p_kilometraje - coalesce(v_ll.km_ultimo_montaje, 0));
  v_total_km      := coalesce(v_ll.kilometros_totales, 0) + v_km_recorridos;

  if p_nueva_disponibilidad = 'reencauche' then
    v_disp := 'reencauche'; v_estado_reenc := 'condicionada_planta';
  elsif p_nueva_disponibilidad = 'FVU' then
    v_disp := 'FVU'; v_estado_reenc := ''; v_obs := 'FVU: ' || p_razon_fvu;
  else
    v_disp := 'recambio'; v_estado_reenc := '';
  end if;

  update llantas
     set placa_actual       = '',
         posicion_actual    = '',
         kilometros_totales = v_total_km,
         disponibilidad     = v_disp,
         estado_reencauche  = v_estado_reenc,
         fecha_modificacion = v_ahora
   where id_llanta = p_id_llanta;

  select tipologia into v_tipologia from vehiculos where placa_vehiculo = v_ll.placa_actual;
  v_prefijo := sill_id_cliente(v_ll.nit_cliente);

  -- Movimiento (_M)
  v_id_m := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_M', 3);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                         ref_reencauche, precio_reencauche, observaciones, operario, usuario_registro, "timestamp")
  values (v_id_m, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          'desmontaje', p_kilometraje, p_nueva_disponibilidad, '', '', 0, v_obs,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  -- Servicio (_S)
  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          coalesce(v_tipologia, ''), 'desmontaje', p_nueva_disponibilidad, p_kilometraje, false, '',
          0, 0, 0, false, false, false, false, false, false, '', v_obs,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s,
                            'km_recorridos', v_km_recorridos, 'kilometros_totales', v_total_km);
end;
$$;


-- 6.3 ROTACIÓN ---------------------------------------------------------
-- p_cambios: [{"id_llanta": "TR01_NO_LL01", "posicion_nueva": "3"}, ...]
-- Solo se registran las llantas cuya posición cambia.
create or replace function sill_rotar_llantas(
  p_placa         text,
  p_kilometraje   numeric,
  p_cambios       jsonb,
  p_orden_trabajo text default '',
  p_planilla      text default '',
  p_operario      text default '',
  p_usuario       text default 'sistema',
  p_fecha         date default current_date)
returns jsonb
language plpgsql
as $$
declare
  v_veh      vehiculos%rowtype;
  v_ll       llantas%rowtype;
  v_cambio   jsonb;
  v_prefijo  text;
  v_anterior text;
  v_nueva    text;
  v_rotadas  jsonb := '[]'::jsonb;
  v_r        jsonb;
  v_id       text;
  v_dup      text;
  v_ahora    timestamptz := now();
begin
  if coalesce(p_kilometraje, 0) <= 0 then
    raise exception 'Debes ingresar el kilometraje actual del vehículo';
  end if;
  select * into v_veh from vehiculos where placa_vehiculo = p_placa;
  if not found then
    raise exception 'No existe el vehículo %', p_placa;
  end if;
  perform pg_advisory_xact_lock(hashtext('sill_placa:' || p_placa));

  -- Paso 1: validar y dejar sin posición las llantas que cambian
  for v_cambio in select * from jsonb_array_elements(coalesce(p_cambios, '[]'::jsonb)) loop
    select * into v_ll from llantas where id_llanta = v_cambio->>'id_llanta' for update;
    if not found or v_ll.disponibilidad <> 'al_piso' or v_ll.placa_actual is distinct from p_placa then
      raise exception 'La llanta % no está montada en el vehículo %', v_cambio->>'id_llanta', p_placa;
    end if;
    v_anterior := sill_normalizar_posicion(v_ll.posicion_actual, false);
    v_nueva    := trim(coalesce(v_cambio->>'posicion_nueva', ''));
    if v_nueva <> v_anterior then
      update llantas set posicion_actual = '' where id_llanta = v_ll.id_llanta;
      v_rotadas := v_rotadas || jsonb_build_object('id_llanta', v_ll.id_llanta, 'pos_anterior', v_anterior,
                                                   'pos_nueva', v_nueva, 'vida', coalesce(v_ll.vida_actual, 1));
    end if;
  end loop;

  if jsonb_array_length(v_rotadas) = 0 then
    raise exception 'No hay cambios de posición';
  end if;

  -- Paso 2: asignar las posiciones nuevas
  for v_r in select * from jsonb_array_elements(v_rotadas) loop
    update llantas set posicion_actual = v_r->>'pos_nueva', fecha_modificacion = v_ahora
     where id_llanta = v_r->>'id_llanta';
  end loop;

  -- Paso 3: no puede haber dos llantas montadas en la misma posición
  select sill_normalizar_posicion(posicion_actual) into v_dup
    from llantas
   where disponibilidad = 'al_piso' and placa_actual = p_placa and coalesce(trim(posicion_actual), '') <> ''
   group by 1 having count(*) > 1
   limit 1;
  if found then
    raise exception 'Hay posiciones duplicadas en la asignación (posición %)', v_dup;
  end if;

  v_prefijo := sill_id_cliente(v_veh.nit_cliente);

  -- Servicios (_S), uno por llanta rotada
  for v_r in select * from jsonb_array_elements(v_rotadas) loop
    v_id := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
    insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                           vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                           profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                           regrabacion, torqueo, inspeccion, insumos, comentario_fvu, operario,
                           usuario_registro, "timestamp")
    values (v_id, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
            v_r->>'id_llanta', p_placa, v_r->>'pos_anterior', (v_r->>'vida')::smallint,
            coalesce(v_veh.tipologia, ''), 'rotacion', 'al_piso', p_kilometraje, true, v_r->>'pos_nueva',
            0, 0, 0, false, false, false, false, false, false, '', '',
            coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);
  end loop;

  -- Movimientos (_M), uno por llanta rotada
  for v_r in select * from jsonb_array_elements(v_rotadas) loop
    v_id := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_M', 3);
    insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                           vida, tipo_servicio, kilometraje, nueva_disponibilidad, marca_reencauche,
                           ref_reencauche, precio_reencauche, observaciones, operario, usuario_registro, "timestamp")
    values (v_id, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
            v_r->>'id_llanta', p_placa, v_r->>'pos_nueva', (v_r->>'vida')::smallint, 'rotacion',
            p_kilometraje, '', '', '', 0,
            'Rotación: ' || (v_r->>'pos_anterior') || ' → ' || (v_r->>'pos_nueva'),
            coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);
  end loop;

  return jsonb_build_object('rotadas', v_rotadas);
end;
$$;


-- ---------------------------------------------------------------------
-- 7. COSTOS / KM
-- ---------------------------------------------------------------------
-- Misma regla que la app: para cada vida usada (1 .. vida_actual+1, máx. 4)
-- costo = precio_vida / (km máx − km mín) de los servicios de esa vida,
-- si hay al menos 2 servicios y más de 0 km; si no, 0.
create or replace function sill_recalcular_costos_km(p_ids text[])
returns integer
language plpgsql
as $$
declare
  v_filas integer;
begin
  with km as (
    select id_llanta, vida, count(*) as n, max(kilometraje) - min(kilometraje) as km
      from servicios
     where id_llanta = any(p_ids) and vida between 1 and 4
     group by id_llanta, vida
  ),
  calc as (
    select l.id_llanta,
           least(coalesce(l.vida_actual, 1) + 1, 4) as vmax,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida1 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 1), 0) as c1,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida2 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 2), 0) as c2,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida3 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 3), 0) as c3,
           coalesce((select case when k.n >= 2 and k.km > 0 then round(l.precio_vida4 / k.km, 2) end
                       from km k where k.id_llanta = l.id_llanta and k.vida = 4), 0) as c4
      from llantas l
     where l.id_llanta = any(p_ids)
  )
  update llantas l
     set costo_km_vida1 = case when c.vmax >= 1 then c.c1 else l.costo_km_vida1 end,
         costo_km_vida2 = case when c.vmax >= 2 then c.c2 else l.costo_km_vida2 end,
         costo_km_vida3 = case when c.vmax >= 3 then c.c3 else l.costo_km_vida3 end,
         costo_km_vida4 = case when c.vmax >= 4 then c.c4 else l.costo_km_vida4 end
    from calc c
   where c.id_llanta = l.id_llanta;
  get diagnostics v_filas = row_count;
  return v_filas;
end;
$$;


-- ---------------------------------------------------------------------
-- 8. (OPCIONAL) PROTECCIÓN CONTRA POSICIONES DUPLICADAS
-- ---------------------------------------------------------------------
-- Impide a nivel de base de datos que dos llantas montadas ocupen la
-- misma posición del mismo vehículo. NO ejecutar todavía:
--   * la consulta D4 del diagnóstico debe salir vacía, y
--   * la app debe usar ya sill_rotar_llantas (la rotación actual en
--     Python mueve las llantas una por una y chocaría con esta regla
--     al intercambiar dos posiciones).
-- create unique index ux_llantas_posicion_ocupada
--   on llantas (placa_actual, sill_normalizar_posicion(posicion_actual))
--   where disponibilidad = 'al_piso' and coalesce(trim(posicion_actual), '') <> '';


-- Que la API de Supabase (PostgREST) vea de inmediato las funciones nuevas
notify pgrst, 'reload schema';
