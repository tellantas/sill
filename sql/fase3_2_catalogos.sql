-- =====================================================================
-- SILL · FASE 3 · PASO 2: CATÁLOGOS DE REENCAUCHE Y DE FVU
-- ---------------------------------------------------------------------
-- Ejecutar en el SQL Editor de Supabase ANTES de publicar la versión de
-- la app que usa los catálogos. No borra ni modifica datos existentes.
--
--   1. llantas: columnas id_reencauche1, id_reencauche2, id_reencauche3
--      ligadas a catalogo_reencauche(id). Las columnas de texto
--      reencauche1..3 se conservan (desde ahora se llenan con
--      "marca, referencia, dimensión, rin").
--   2. Permiso de lectura para la app en catalogo_reencauche y
--      clasificacion_fvu (solo si esas tablas tienen RLS activo y aún
--      no tienen una política de lectura).
--   3. vw_movimientos: se agrega al final la columna comentario_fvu
--      (código FVU), sin cambiar las demás.
--   4. sill_desmontar_llanta: el FVU se elige del catálogo (se guarda el
--      código en comentario_fvu) y el comentario libre va en observaciones.
--
-- Se deshace con fase3_2_reversion.sql.
-- =====================================================================


-- ---------------------------------------------------------------------
-- 1. COLUMNAS id_reencauche1..3 (mismo tipo que catalogo_reencauche.id)
-- ---------------------------------------------------------------------
do $$
declare
  v_tipo   text;
  v_unico  boolean;
  i        int;
begin
  select format_type(a.atttypid, a.atttypmod) into v_tipo
    from pg_attribute a
   where a.attrelid = 'public.catalogo_reencauche'::regclass and a.attname = 'id' and not a.attisdropped;
  if v_tipo is null then
    raise exception 'La tabla catalogo_reencauche no tiene la columna id';
  end if;

  -- ¿id es llave primaria o única? (necesario para ligar con llave foránea)
  select exists (
    select 1 from pg_constraint c
     where c.conrelid = 'public.catalogo_reencauche'::regclass and c.contype in ('p', 'u')
       and c.conkey = array[(select attnum from pg_attribute
                              where attrelid = 'public.catalogo_reencauche'::regclass and attname = 'id')]::smallint[]
  ) into v_unico;

  for i in 1..3 loop
    execute format('alter table llantas add column if not exists %I %s', 'id_reencauche' || i, v_tipo);
    if v_unico and not exists (select 1 from pg_constraint where conname = 'fk_llantas_id_reencauche' || i) then
      execute format('alter table llantas add constraint %I foreign key (%I) references catalogo_reencauche (id) '
                     'on update cascade on delete restrict',
                     'fk_llantas_id_reencauche' || i, 'id_reencauche' || i);
    end if;
  end loop;

  if not v_unico then
    raise notice 'catalogo_reencauche.id no es llave primaria: se crearon las columnas sin llave foránea';
  end if;
end $$;


-- ---------------------------------------------------------------------
-- 2. LECTURA DE LOS CATÁLOGOS PARA LA APP (solo si hace falta)
-- ---------------------------------------------------------------------
do $$
declare
  t text;
begin
  foreach t in array array['catalogo_reencauche', 'clasificacion_fvu'] loop
    if (select relrowsecurity from pg_class where oid = ('public.' || t)::regclass)
       and not exists (select 1 from pg_policies
                        where schemaname = 'public' and tablename = t and cmd in ('SELECT', 'ALL')) then
      execute format('create policy %I on %I for select to anon, authenticated using (true)',
                     'lectura_catalogo_' || t, t);
      raise notice 'Se creó la política de lectura en %', t;
    end if;
  end loop;
end $$;


-- ---------------------------------------------------------------------
-- 3. vw_movimientos CON EL CÓDIGO FVU (columna nueva al final)
-- ---------------------------------------------------------------------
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
        s.usuario_registro as usuario,
        s.comentario_fvu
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
-- 4. DESMONTAJE CON CÓDIGO FVU DEL CATÁLOGO
-- ---------------------------------------------------------------------
-- Cambia la firma (se agrega p_observaciones): se borra la versión
-- anterior para que la app no encuentre dos funciones con el mismo nombre.
drop function if exists sill_desmontar_llanta(text, text, numeric, text, text, text, text, text, date);

create or replace function sill_desmontar_llanta(
  p_id_llanta            text,
  p_nueva_disponibilidad text,      -- 'recambio' | 'reencauche' | 'FVU'
  p_kilometraje          numeric,
  p_codigo_fvu           text default '',   -- código de clasificacion_fvu (obligatorio si es FVU)
  p_observaciones        text default '',   -- comentario libre (opcional)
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
  v_codigo        text := '';
  v_obs           text := coalesce(trim(p_observaciones), '');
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
  if p_nueva_disponibilidad = 'FVU' then
    v_codigo := coalesce(trim(p_codigo_fvu), '');
    if v_codigo = '' then
      raise exception 'Debes elegir la clasificación del FVU';
    end if;
    if not exists (select 1 from clasificacion_fvu where codigo::text = v_codigo) then
      raise exception 'El código FVU % no existe en la clasificación', v_codigo;
    end if;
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
    v_disp := 'FVU'; v_estado_reenc := '';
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
                         ref_reencauche, precio_reencauche, observaciones, comentario_fvu,
                         operario, usuario_registro, "timestamp")
  values (v_id_m, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'YYYY-MM-DD'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          'desmontaje', p_kilometraje, p_nueva_disponibilidad, '', '', 0, v_obs, v_codigo,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  -- Servicio (_S)
  v_id_s := sill_siguiente_id('servicios', 'id_servicio', v_prefijo || '_S', 4);
  insert into servicios (id_servicio, orden_trabajo, planilla, fecha, id_llanta, placa_vehiculo, posicion,
                         vida, tipologia, tipo_servicio, disponibilidad, kilometraje, rotacion, posicion_nueva,
                         profundidad_1, profundidad_2, profundidad_3, balanceo, reparacion, despinche,
                         regrabacion, torqueo, inspeccion, insumos, comentario_fvu, observaciones, operario,
                         usuario_registro, "timestamp")
  values (v_id_s, coalesce(p_orden_trabajo, ''), coalesce(p_planilla, ''), to_char(p_fecha, 'DD/MM/YYYY'),
          p_id_llanta, coalesce(v_ll.placa_actual, ''), coalesce(v_ll.posicion_actual, ''), v_vida,
          coalesce(v_tipologia, ''), 'desmontaje', p_nueva_disponibilidad, p_kilometraje, false, '',
          0, 0, 0, false, false, false, false, false, false, '', v_codigo, v_obs,
          coalesce(p_operario, ''), coalesce(p_usuario, 'sistema'), v_ahora);

  return jsonb_build_object('id_movimiento', v_id_m, 'id_servicio', v_id_s,
                            'km_recorridos', v_km_recorridos, 'kilometros_totales', v_total_km);
end;
$$;


-- Que la API de Supabase vea de inmediato los cambios
notify pgrst, 'reload schema';
