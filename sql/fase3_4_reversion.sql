-- =====================================================================
-- SILL · FASE 3 · PASO 4: REVERSIÓN
-- ---------------------------------------------------------------------
-- Quita la regla de km del vehículo y el contador km_llanta, y devuelve
-- kilometros_totales, costos/km y kilometraje_actual a sus valores de
-- antes de fase3_4. Restaura el desmontaje y el cálculo de costos/km
-- anteriores. Ejecutar COMPLETO (y volver a desplegar la app anterior).
-- =====================================================================
begin;

drop trigger if exists trg_servicios_validar_km    on servicios;
drop trigger if exists trg_alineaciones_validar_km on alineaciones;
drop trigger if exists trg_servicios_km_insert     on servicios;
drop trigger if exists trg_servicios_km_update     on servicios;
drop trigger if exists trg_servicios_km_delete     on servicios;
drop trigger if exists trg_alineaciones_km_update  on alineaciones;
drop trigger if exists trg_alineaciones_km_delete  on alineaciones;

drop function if exists sill_trg_servicios_insert();
drop function if exists sill_trg_servicios_update();
drop function if exists sill_trg_servicios_delete();
drop function if exists sill_trg_alineaciones_update();
drop function if exists sill_trg_alineaciones_delete();
drop function if exists sill_validar_km_vehiculo();
drop function if exists sill_recalcular_km_vehiculo(text[]);
drop function if exists sill_recalcular_km_llanta(text[]);
drop function if exists sill_formato_km(numeric);

-- Valores anteriores
update llantas l
   set kilometros_totales = r.kilometros_totales,
       costo_km_vida1 = r.costo_km_vida1, costo_km_vida2 = r.costo_km_vida2,
       costo_km_vida3 = r.costo_km_vida3, costo_km_vida4 = r.costo_km_vida4
  from respaldo_fase3_4_llantas r
 where r.id_llanta = l.id_llanta;
update vehiculos v
   set kilometraje_actual = r.kilometraje_actual
  from respaldo_fase3_4_vehiculos r
 where r.placa_vehiculo = v.placa_vehiculo;

-- Costos/km con el kilometraje (versión de fase2_1)
drop function if exists sill_recalcular_costos_km(text[]);
create function sill_recalcular_costos_km(p_ids text[])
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

-- Desmontaje (versión de fase3_2: km desde km_ultimo_montaje)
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

drop index if exists idx_servicios_placa_fecha_dt;
drop index if exists idx_alineaciones_placa_fecha_dt;
drop index if exists idx_servicios_llanta_fecha_dt;
alter table servicios drop column if exists km_llanta;
alter table vehiculos drop column if exists fecha_km_actual;
drop table if exists respaldo_fase3_4_llantas;
drop table if exists respaldo_fase3_4_vehiculos;

commit;

notify pgrst, 'reload schema';
