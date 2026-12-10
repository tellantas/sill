# 01 · Rendimiento: escrituras y lecturas puntuales

**PR:** #10 (Fase 0) y #11 (Fase 1) · **Archivos:** `db.py`, `sill.py`

## Problema
La app venía de Google Sheets y cada operación leía y reescribía tablas completas (≈7.700 llantas y 183.000 servicios). Era lenta y podía pisar cambios de otros usuarios.

## Cambio
- **Escrituras puntuales (Fase 0):** nuevas funciones en `db.py` (`leer_filtrado`, `leer_registro`, `insertar_filas`, `actualizar_fila`, `guardar_filas`, `eliminar_fila`, `max_consecutivo`). Montaje, desmontaje, servicios, rotación, precios y ediciones solo tocan las filas afectadas.
- **IDs consecutivos** calculados en el servidor (máximo actual + 1).
- **Lecturas filtradas (Fase 1):** cada pantalla pide al servidor solo las filas y columnas que usa.
- **Pestañas bajo demanda:** `st.tabs` se cambió por `pestanas()`, que ejecuta solo la sección abierta.
- **Caché de 120 s** para tablas pequeñas (clientes, usuarios, vehículos), que se borra en cada escritura.

## Resultado
Las pantallas pasaron de leer tablas completas a consultas de pocas filas (0,2–0,5 s por pantalla en pruebas de volumen).

## SQL
No aplica (solo cambios de la app).
