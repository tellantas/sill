# 04 · Kilometrajes: corrección, regla del vehículo y km por llanta

**PR:** #15 · **SQL:** `fase3_0_diagnostico_km.sql`, `fase3_1_diagnostico_picos.sql`, `fase3_3_correccion_km.sql`, `fase3_4_regla_km.sql`, `fase3_5_correccion_km2.sql` (y sus reversiones)

## Problema
- Había kilometrajes mal digitados (un dígito de más o de menos), que daban saltos y bajas imposibles.
- El km de una llanta no se acumulaba al pasar de un vehículo a otro, así que el costo/km era incorrecto.

## Cambio
1. **Diagnóstico** (fases 3.0 y 3.1): picos y huecos de km por vehículo.
2. **Corrección** (fases 3.3 y 3.5): se propuso el km correcto por dígitos (quitar, agregar, cambiar o intercambiar uno). Se revisaron las propuestas en `km_correccion` y se aplicaron con respaldo.
3. **Regla del vehículo** (fase 3.4): un servicio o alineación **nuevo** no puede tener un km menor que el último km del vehículo hasta esa fecha (sí puede ser igual). Las ediciones no se validan porque son correcciones.
4. **Km por llanta:** nueva columna `servicios.km_llanta` con los km acumulados de la llanta en todos los vehículos. Desde ahí salen `llantas.kilometros_totales` y el costo/km por vida.
5. **Recálculo automático:** triggers en `servicios` y `alineaciones` recalculan km de llanta, km del vehículo (`vehiculos.kilometraje_actual`, `fecha_km_actual`) y costos/km en cada alta, edición o borrado.

## SQL principal
```sql
alter table servicios add column if not exists km_llanta numeric;
alter table vehiculos add column if not exists fecha_km_actual date;

create trigger trg_servicios_validar_km before insert on servicios
  for each row execute function sill_validar_km_vehiculo();
create trigger trg_servicios_km_update after update on servicios
  referencing old table as viejas new table as nuevas
  for each statement execute function sill_trg_servicios_update();
```
Las tablas de respaldo de esta fase se borraron en la limpieza 1 (ver documento 08).
