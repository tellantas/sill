# 06 · Registro de servicio por búsqueda y permisos del supervisor

**PR:** #17 · **Archivos:** `sill.py`

## Cambio
- **Registro de servicio:** la llanta se busca escribiendo su ID (o parte) o la placa. Solo se consultan las coincidencias (máximo 200; la placa exacta tiene prioridad).
- **Llantas desmontadas:** se les puede registrar un servicio (por ejemplo, una regrabación a una llanta en recambio), sin placa, sin posición y sin km. Las FVU no aparecen.
- **Supervisor (nivel 2):**
  - Sube CSV de Vehículos, Llantas, Servicios y Movimientos **solo de sus clientes**. Las demás filas se omiten con aviso. Clientes sigue siendo solo del administrador.
  - Aprueba reencauches de sus clientes.

## SQL
No aplica.
