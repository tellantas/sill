# 09 · Acentos dañados

**PR:** #18 · **SQL:** `sql/fase5_1_acentos.sql` (Partes 1 a 4 ejecutadas)

## Problema
Había textos guardados con "�" en lugar de la letra con tilde ("Inspecci�n", "S�", "PE�A"). Venían de cargas antiguas de archivos leídos con la codificación equivocada. El "�" ya no dice qué letra era.

## Corrección de la base
- Se revisaron todas las columnas de texto de todas las tablas.
- La letra perdida se dedujo de las palabras bien escritas que ya existían en la base, más un diccionario base y algunas palabras agregadas a mano.
- `tipo_servicio` quedó con los nombres que usa la app: **servicios con tilde** (Inspección, Regrabación, Reparación) y **movimientos sin tilde** (`rotacion`, `montaje`, `desmontaje`, `aprobacion_reencauche`).
- Resultado: 93.581 filas en `tipo_servicio`, 2.048 en `operario` y 607 en `comentario_fvu`. Quedaron 5 comentarios sin corregir, porque no se pudo deducir la palabra.
- Respaldo en `respaldo_acentos`. Cuando todo esté revisado, se borra con la Parte 6.

## Cambio en la app (carga de CSV)
- Lee archivos guardados desde Excel (Windows-1252, separador `;`).
- Corrige textos dañados conocidos ("S�" → "Sí"; antes se guardaba como **No**).
- Normaliza `tipo_servicio` ("Rotación" → `rotacion`, "inspeccion" → "Inspección").
- Omite con aviso las filas con "�" que no se pueden deducir.

## SQL principal
```sql
-- Agregar una corrección manual al diccionario
insert into acentos_diccionario (danada, correcta, origen)
values ('infiltraci' || chr(65533) || 'n', 'infiltración', 'manual')
on conflict (danada) do update set correcta = excluded.correcta, origen = 'manual';

-- Verificar que no quedan valores dañados en servicios
select tipo_servicio, count(*) from servicios group by 1 order by 2 desc;

-- Limpieza final (Parte 6)
drop table if exists respaldo_acentos, acentos_valores, acentos_diccionario;
```

## Pendiente
Algunos comentarios FVU tienen "false" en lugar de "NO" (una importación antigua lo cambió). No se corrigió.
