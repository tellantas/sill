-- =====================================================================
-- FASE 5 · PASO 1: CORRECCIÓN DE ACENTOS DAÑADOS EN TODA LA BASE
-- =====================================================================
-- Hay textos guardados con el carácter de reemplazo "�" en lugar de la
-- letra acentuada ("Inspecci�n", "Rotaci�n", "S�"). Ese carácter ya no
-- dice qué letra había, así que la letra se deduce de las palabras bien
-- escritas que ya existen en la base ("Inspección" aparece miles de
-- veces) y de un diccionario base de palabras del negocio.
-- También se corrigen textos con doble codificación ("InspecciÃ³n",
-- "Inspecciï¿½n").
--
-- Revisa TODAS las columnas de texto de TODAS las tablas de "public".
--
-- Además, en servicios.tipo_servicio se dejan los nombres oficiales:
--   movimientos (código, sin tilde): montaje, desmontaje, rotacion,
--     aprobacion_reencauche   →  "Rotación" / "ROTACION" → "rotacion"
--   servicios (con tilde): Inspección, Regrabación, Reparación,
--     Balanceo, Despinche, Torqueo  →  "inspeccion" → "Inspección"
-- porque la app busca exactamente esos valores.
--
-- Ejecutar en orden, UNO POR UNO:
--   PARTE 1  Preparación (crea tablas de trabajo y funciones; NO cambia datos)
--   PARTE 2  Revisión (solo lectura): diccionario y vista previa
--   PARTE 3  Aplicar (con respaldo)
--   PARTE 4  Verificación
--   PARTE 5  Reversión (solo si algo salió mal)
--   PARTE 6  Limpieza (cuando todo esté bien; borra el respaldo)
-- =====================================================================


-- =====================================================================
-- PARTE 1 · PREPARACIÓN (no modifica datos de la app)
-- =====================================================================

-- 1A. Funciones de apoyo -----------------------------------------------

-- ¿El texto tiene "�" o doble codificación (Ã³, Ã±, Â°, ï¿½...)?
create or replace function sill_texto_danado(t text)
returns boolean language sql immutable as $$
  select t ~ ('[' || chr(65533) || ']|ï¿½'
           || '|Ã[' || chr(128) || '-' || chr(191) || '‰“š‘œ]'
           || '|Â[' || chr(160) || '-' || chr(191) || ']');
$$;

-- Pone a "cand" las mayúsculas de "orig" (INSPECCI�N → INSPECCIÓN, S� → Sí)
create or replace function sill_acentos_mayusculas(orig text, cand text)
returns text language sql immutable as $$
  select case
    when length(regexp_replace(orig, '[^A-Za-zÁÉÍÓÚÑÜáéíóúñü]', '', 'g')) > 1
     and regexp_replace(orig, '[^A-Za-zÁÉÍÓÚÑÜáéíóúñü]', '', 'g')
       = upper(regexp_replace(orig, '[^A-Za-zÁÉÍÓÚÑÜáéíóúñü]', '', 'g'))
      then upper(cand)
    when left(orig, 1) <> lower(left(orig, 1))
      then upper(left(cand, 1)) || substr(cand, 2)
    else cand end;
$$;

-- Diccionario de palabras dañadas → palabra correcta (en minúscula).
-- Se llena en 1B; se puede corregir a mano antes de aplicar (ver 2A).
create table if not exists acentos_diccionario (
  danada       text primary key,   -- palabra con "�", en minúscula
  correcta     text,               -- null = no se encontró
  origen       text,               -- datos / base / manual
  veces_base   int,                -- cuántas veces aparece la correcta en la base
  alternativas text,               -- otras palabras posibles
  apariciones  int                 -- cuántos valores dañados la contienen
);

-- Corrige un texto: primero la doble codificación, luego las palabras con "�"
create or replace function sill_reparar_texto(t text)
returns text language plpgsql stable as $$
declare
  r record;
  c int;
  nuevo text;
begin
  if t is null or not sill_texto_danado(t) then
    return t;
  end if;
  -- "�" leído dos veces se ve como "ï¿½": se deja como un solo "�"
  t := replace(t, 'ï¿½', chr(65533));
  -- Doble codificación: "Ã" + carácter → letra (Ã³ → ó, Ã‰ → É, Â° → °)
  for r in select distinct m[1] as par
             from regexp_matches(t, 'Ã[' || chr(128) || '-' || chr(191) || '‰“š‘œ]'
                                 || '|Â[' || chr(160) || '-' || chr(191) || ']', 'g') as m
  loop
    c := case right(r.par, 1)
           when '‰' then 137 when '“' then 147 when 'š' then 154
           when '‘' then 145 when 'œ' then 156
           else ascii(right(r.par, 1)) end;
    nuevo := case when left(r.par, 1) = 'Â' then chr(c) else chr(c + 64) end;
    t := replace(t, r.par, nuevo);
  end loop;
  -- Palabras con "�" (las más largas primero)
  for r in select x.palabra, d.correcta
             from (select distinct m[1] as palabra
                     from regexp_matches(t, '[A-Za-zÁÉÍÓÚÑÜáéíóúñü' || chr(65533) || ']*'
                                         || chr(65533) || '[A-Za-zÁÉÍÓÚÑÜáéíóúñü' || chr(65533) || ']*', 'g') as m) x
             join acentos_diccionario d on d.danada = lower(x.palabra)
            where d.correcta is not null
            order by length(x.palabra) desc
  loop
    t := replace(t, r.palabra, sill_acentos_mayusculas(r.palabra, r.correcta));
  end loop;
  return t;
end;
$$;

-- Nombre oficial de tipo_servicio (solo servicios.tipo_servicio)
create or replace function sill_normalizar_tipo_servicio(t text)
returns text language plpgsql immutable as $$
declare
  clave text;
  partes text[];
  p text;
  salida text[] := '{}';
begin
  if t is null or btrim(t) = '' then
    return t;
  end if;
  clave := translate(lower(btrim(t)), 'áéíóúü', 'aeiouu');
  clave := regexp_replace(clave, '[\s-]+', '_', 'g');
  if clave in ('montaje', 'desmontaje', 'rotacion', 'aprobacion_reencauche') then
    return clave;
  end if;
  partes := regexp_split_to_array(t, '\s*,\s*');
  foreach p in array partes loop
    clave := translate(lower(btrim(p)), 'áéíóúü', 'aeiouu');
    salida := salida || case clave
      when 'inspeccion'  then 'Inspección'
      when 'regrabacion' then 'Regrabación'
      when 'reparacion'  then 'Reparación'
      when 'balanceo'    then 'Balanceo'
      when 'despinche'   then 'Despinche'
      when 'torqueo'     then 'Torqueo'
      else btrim(p) end;
  end loop;
  return array_to_string(salida, ', ');
end;
$$;

-- Valores dañados encontrados (tabla, columna, valor, n.º de filas)
create table if not exists acentos_valores (
  tabla   text,
  columna text,
  valor   text,
  filas   int
);

-- 1B. Busca los valores dañados y arma el diccionario -------------------
do $$
declare
  col record;
  -- Palabras base del negocio (se usan si no aparecen bien escritas en la base)
  base text[] := array[
    'inspección','rotación','reparación','regrabación','aprobación','alineación',
    'posición','observación','observaciones','revisión','medición','condición',
    'dirección','tracción','presión','información','descripción','ubicación',
    'envía','envió','salió','llegó','quedó','cambió','revisó','realizó',
    'encontró','presentó','retiró','montó','desmontó','rotó','midió',
    'operación','instalación','reubicación','asignación','clasificación',
    'válvula','válvulas','vehículo','vehículos','neumático','neumáticos',
    'camión','camiones','tráiler','tractocamión','volqueta','línea','fábrica',
    'garantía','técnico','técnica','mecánico','mecánica','eléctrico','código',
    'número','último','última','mínimo','mínima','máximo','máxima','kilómetros',
    'kilómetro','km/día','días','día','año','años','daño','daños','dañada','dañado',
    'pestaña','señal','montaña','compañía','sí','más','también','según','después',
    'está','están','además','razón','través','pérdida','rápido','rápida',
    'desgaste irregular','fisura','sección','sobrepresión','bajo presión',
    'baja','pinchazo','perforación','separación','deformación','abrasión',
    'impacto','corte','grieta','banda','hombro','costado','talón','carcasa',
    'reencauche','bogotá','medellín','cúcuta','ibagué','facatativá','fusagasugá',
    'chía','zipaquirá','popayán','montería','sincelejo','tuluá','yumbo','soacha',
    'muñoz','peña','núñez','ordóñez','ibáñez','gonzález','rodríguez','martínez',
    'gómez','pérez','sánchez','ramírez','hernández','jiménez','díaz','álvarez',
    'gutiérrez','fernández','lópez','garcía','vásquez','vélez','suárez','ruíz',
    'ruiz','méndez','castañeda','cortázar','benítez','ortíz','andrés','josé',
    'maría','jesús','julián','sebastián','martín','agustín','ramón','germán',
    'tomás','nicolás','iván','rubén','raúl','óscar','héctor','víctor','lucía',
    'sofía','ángela','mónica','verónica','yésica','nataly','s.a.s.','ltda',
    'logística','energía','ingeniería','minería','construcción','compañía',
    'distribución','producción','administración','dirección','gestión',
    'izquierda','izquierdo','derecha','derecho','tracción','dirección',
    'delantera','trasera','repuesto','eje','posición'
  ];
  w text;
begin
  truncate acentos_valores;

  -- Valores dañados en todas las columnas de texto de las tablas de public
  for col in
    select c.table_name, c.column_name
      from information_schema.columns c
      join information_schema.tables t
        on t.table_schema = c.table_schema and t.table_name = c.table_name
     where c.table_schema = 'public'
       and t.table_type = 'BASE TABLE'
       and c.data_type in ('text', 'character varying', 'character')
       and c.is_generated = 'NEVER'
       and c.table_name not like 'acentos\_%'
       and c.table_name not like 'respaldo\_%'
     order by 1, 2
  loop
    execute format(
      'insert into acentos_valores
       select %L, %L, %I, count(*) from public.%I
        where sill_texto_danado(%I) group by %I',
      col.table_name, col.column_name, col.column_name,
      col.table_name, col.column_name, col.column_name);
  end loop;

  -- Vocabulario: palabras con tilde/ñ bien escritas que ya existen en la base
  -- (solo en las tablas que tienen algún valor dañado)
  create temp table if not exists acentos_vocab (palabra text, veces bigint) on commit drop;
  truncate acentos_vocab;
  for col in
    select c.table_name, c.column_name
      from information_schema.columns c
      join information_schema.tables t
        on t.table_schema = c.table_schema and t.table_name = c.table_name
     where c.table_schema = 'public'
       and t.table_type = 'BASE TABLE'
       and c.data_type in ('text', 'character varying', 'character')
       and c.is_generated = 'NEVER'
       and c.table_name in (select distinct tabla from acentos_valores)
  loop
    execute format(
      'insert into acentos_vocab
       select lower(m[1]), sum(n)
         from (select %I as v, count(*) as n from public.%I
                where %I ~ ''[áéíóúñüÁÉÍÓÚÑÜ]'' group by %I) s,
              regexp_matches(s.v, ''[A-Za-zÁÉÍÓÚÑÜáéíóúñü]*[áéíóúñüÁÉÍÓÚÑÜ][A-Za-zÁÉÍÓÚÑÜáéíóúñü]*'', ''g'') m
        group by 1',
      col.column_name, col.table_name, col.column_name, col.column_name);
  end loop;
  -- Palabras base (cuentan como 0 veces si no están en la base)
  foreach w in array base loop
    if w ~ '[áéíóúñü]' and w !~ '[^a-záéíóúñü]' then
      insert into acentos_vocab values (w, 0);
    end if;
  end loop;

  -- Diccionario: cada palabra dañada contra las palabras del vocabulario
  -- ("�" o "��" = una letra con tilde, ñ o ü)
  delete from acentos_diccionario where origen is distinct from 'manual';
  insert into acentos_diccionario (danada, correcta, origen, veces_base, alternativas, apariciones)
  select p.danada,
         c.palabras[1],
         case when c.palabras[1] is null then null
              when c.veces > 0 then 'datos' else 'base' end,
         c.veces,
         nullif(array_to_string(c.palabras[2:], ', '), ''),
         p.apariciones
    from (select lower(m[1]) as danada, count(*)::int as apariciones
            from acentos_valores v,
                 regexp_matches(replace(v.valor, 'ï¿½', chr(65533)),
                                '[A-Za-zÁÉÍÓÚÑÜáéíóúñü' || chr(65533) || ']*'
                                || chr(65533) || '[A-Za-zÁÉÍÓÚÑÜáéíóúñü' || chr(65533) || ']*', 'g') m
           group by 1) p
    left join lateral (
      select array_agg(palabra order by veces desc, palabra) as palabras,
             max(veces) as veces
        from (select palabra, sum(veces) as veces from acentos_vocab
               where palabra ~ ('^' || regexp_replace(p.danada, chr(65533) || '+', '[áéíóúñü]', 'g') || '$')
               group by palabra) x
    ) c on true
  on conflict (danada) do nothing;   -- no pisa correcciones manuales
end $$;

-- 1C. Resumen: columnas con valores dañados
select tabla, columna,
       count(*)   as valores_distintos,
       sum(filas) as filas_afectadas
  from acentos_valores
 group by 1, 2
 order by 4 desc;


-- =====================================================================
-- PARTE 2 · REVISIÓN (solo lectura)
-- =====================================================================

-- 2A. Diccionario propuesto. Primero las palabras SIN corrección
--     (correcta vacía) y las que tienen alternativas: revísalas.
select danada, correcta, origen, veces_base, alternativas, apariciones
  from acentos_diccionario
 order by (correcta is null) desc, (alternativas is not null) desc, apariciones desc;

-- Para corregir o completar una palabra a mano (ejemplo, en minúscula):
--   insert into acentos_diccionario (danada, correcta, origen)
--   values ('ejempl' || chr(65533), 'ejemplo', 'manual')
--   on conflict (danada) do update set correcta = excluded.correcta, origen = 'manual';

-- 2B. Vista previa: cada valor dañado y cómo quedará
select tabla, columna, valor as antes,
       case when tabla = 'servicios' and columna = 'tipo_servicio'
            then sill_normalizar_tipo_servicio(sill_reparar_texto(valor))
            else sill_reparar_texto(valor) end as despues,
       filas,
       sill_texto_danado(sill_reparar_texto(valor)) as sigue_danado
  from acentos_valores
 order by sigue_danado desc, filas desc;

-- 2C. tipo_servicio que se renombran al nombre oficial (aunque no tengan "�")
select tipo_servicio as antes,
       sill_normalizar_tipo_servicio(sill_reparar_texto(tipo_servicio)) as despues,
       count(*) as filas
  from servicios
 where sill_normalizar_tipo_servicio(sill_reparar_texto(tipo_servicio)) is distinct from tipo_servicio
 group by 1, 2
 order by 3 desc;


-- =====================================================================
-- PARTE 3 · APLICAR (con respaldo en respaldo_acentos)
-- =====================================================================
-- Solo cambia textos. Los triggers de kilometraje se apagan mientras
-- tanto porque cambiar un texto no cambia ningún kilometraje.
do $$
declare
  col record;
  pk text;
  expr text;
  filtro text;
  n bigint;
begin
  create table if not exists respaldo_acentos (
    id             bigserial primary key,
    tabla          text,
    columna        text,
    usa_pk         boolean, -- true: llave = {"columna_llave": valor}
    llave          jsonb,   -- false (tabla sin llave): la fila entera sin la columna corregida
    valor_anterior text,
    valor_nuevo    text,
    fecha          timestamptz default now()
  );

  for col in
    select tabla, columna from acentos_valores
    union
    select 'servicios', 'tipo_servicio'
     order by 1, 2
  loop
    -- Llave primaria de una sola columna (si existe)
    pk := null;
    select a.attname into pk
      from pg_index i
      join pg_attribute a on a.attrelid = i.indrelid and a.attnum = any(i.indkey)
     where i.indrelid = format('public.%I', col.tabla)::regclass
       and i.indisprimary and i.indnatts = 1;

    if col.tabla = 'servicios' and col.columna = 'tipo_servicio' then
      expr := format('sill_normalizar_tipo_servicio(sill_reparar_texto(%I))', col.columna);
      filtro := 'true';
    else
      expr := format('sill_reparar_texto(%I)', col.columna);
      filtro := format('sill_texto_danado(%I)', col.columna);
    end if;

    execute format('alter table public.%I disable trigger user', col.tabla);

    execute format(
      'insert into respaldo_acentos (tabla, columna, usa_pk, llave, valor_anterior, valor_nuevo)
       select %L, %L, %L, %s, %I, %s from public.%I t
        where %s and %s is distinct from %I',
      col.tabla, col.columna, pk is not null,
      case when pk is not null then format('jsonb_build_object(%L, t.%I)', pk, pk)
           else format('to_jsonb(t) - %L', col.columna) end,
      col.columna, expr, col.tabla, filtro, expr, col.columna);

    execute format('update public.%I set %I = %s where %s and %s is distinct from %I',
                   col.tabla, col.columna, expr, filtro, expr, col.columna);
    get diagnostics n = row_count;

    execute format('alter table public.%I enable trigger user', col.tabla);
    raise notice '%.%: % filas corregidas', col.tabla, col.columna, n;
  end loop;
end $$;

-- Resumen de lo aplicado
select tabla, columna, count(*) as filas_corregidas
  from respaldo_acentos
 group by 1, 2
 order by 3 desc;


-- =====================================================================
-- PARTE 4 · VERIFICACIÓN (solo lectura)
-- =====================================================================

-- 4A. Valores que siguen dañados (debería quedar vacío, salvo los que no
--     tenían corrección en el diccionario)
select x.tabla, x.columna, x.valor, x.filas
  from information_schema.columns c
  join information_schema.tables t
    on t.table_schema = c.table_schema and t.table_name = c.table_name
  cross join lateral xmltable('/table/row'
    passing query_to_xml(format(
      'select %L as tabla, %L as columna, %I as valor, count(*) as filas
         from public.%I where sill_texto_danado(%I) group by 3',
      c.table_name, c.column_name, c.column_name, c.table_name, c.column_name),
      true, false, '')
    columns tabla text, columna text, valor text, filas int) x
 where c.table_schema = 'public'
   and t.table_type = 'BASE TABLE'
   and c.data_type in ('text', 'character varying', 'character')
   and c.table_name not like 'acentos\_%'
   and c.table_name not like 'respaldo\_%'
 order by x.filas desc;

-- 4B. tipo_servicio después de la corrección
select tipo_servicio, count(*) from servicios group by 1 order by 2 desc;


-- =====================================================================
-- PARTE 5 · REVERSIÓN (solo si algo salió mal; deja los textos como antes)
-- =====================================================================
/*
do $$
declare
  grupo record;
  pk text;
  sql text;
  n bigint;
begin
  -- Se repite hasta que no cambie nada: si la Parte 3 se aplicó dos veces,
  -- cada vuelta deshace una de ellas.
  for grupo in select distinct tabla, columna, usa_pk from respaldo_acentos loop
    execute format('alter table public.%I disable trigger user', grupo.tabla);
    if grupo.usa_pk then
      select (select k from jsonb_object_keys(llave) k limit 1) into pk
        from respaldo_acentos
       where tabla = grupo.tabla and columna = grupo.columna limit 1;
      sql := format(
        'update public.%1$I t set %2$I = r.valor_anterior
           from respaldo_acentos r
          where r.tabla = %1$L and r.columna = %2$L and r.usa_pk
            and t.%3$I::text = r.llave ->> %3$L
            and t.%2$I is not distinct from r.valor_nuevo',
        grupo.tabla, grupo.columna, pk);
    else
      sql := format(
        'update public.%1$I t set %2$I = r.valor_anterior
           from respaldo_acentos r
          where r.tabla = %1$L and r.columna = %2$L and not r.usa_pk
            and (to_jsonb(t) - %2$L) = r.llave
            and t.%2$I is not distinct from r.valor_nuevo',
        grupo.tabla, grupo.columna);
    end if;
    loop
      execute sql;
      get diagnostics n = row_count;
      exit when n = 0;
    end loop;
    execute format('alter table public.%I enable trigger user', grupo.tabla);
  end loop;
end $$;
*/


-- =====================================================================
-- PARTE 6 · LIMPIEZA (cuando todo esté bien; borra el respaldo)
-- =====================================================================
/*
drop table if exists respaldo_acentos;
drop table if exists acentos_valores;
drop table if exists acentos_diccionario;
drop function if exists sill_reparar_texto(text);
drop function if exists sill_normalizar_tipo_servicio(text);
drop function if exists sill_acentos_mayusculas(text, text);
drop function if exists sill_texto_danado(text);
*/
