# 07 · Historial de profundidades

**SQL:** `sql/fase4_1_profundidades.sql` (Parte 2 ejecutada)

## Objetivo
Tener una vista histórica de profundidades por llanta para Power BI, sin cambiar las tablas.

## Decisiones
- Se usa el **promedio** de las profundidades medidas (1, 2 y 3).
- **0, vacío, negativo o mayor de 30 mm = "no medida"**: no entra al promedio.
- La profundidad de retiro no se calcula (la define cada operación).
- Se quitan los registros duplicados (misma llanta, fecha, km y medidas).
- Se descartó una vista de "ciclos" (fase 4.2): el equipo primero revisará esta vista.

## Vista `vw_profundidades` (una fila por medición)
Datos de la llanta y del servicio, `profundidad_1..3`, `profundidad_promedio`, número de medición, última medición, desgaste frente a la medición anterior, **mm por cada 1.000 km** (solo con ≥ 1.000 km recorridos), y desgaste acumulado de la vida.

## SQL principal
```sql
-- Consulta típica
select id_llanta, fecha_dt, km_llanta, profundidad_promedio, mm_por_1000km
  from vw_profundidades
 where es_ultima;   -- estado actual de cada llanta
```
Permisos: sin acceso para `anon`/`authenticated`; lectura para `powerbi_lector` si existe.

## Pendientes conocidos
- Hay 15 profundidades mayores de 30 mm (se ignoran); se pueden corregir desde la app.
- Saltos grandes de profundidad sin cambio de vida (p. ej. una llanta de 1,33 a 18 mm) sugieren reencauches no registrados.
