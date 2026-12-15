# 13 · Documentos de capacitación

**PR:** no aplica (solo documentación) · **SQL:** ninguno

## Entregables
| Documento | Fuente | Dirigido a |
|---|---|---|
| `docs/capacitacion/SILL_Manual_Administradores.pdf` | `MANUAL_USUARIO.md` v1.4 | Administradores (nivel 1). Incluye todas las funciones |
| `docs/capacitacion/SILL_Guia_Supervisores.pdf` | `docs/capacitacion/guia_supervisor.md` | Supervisores (nivel 2) |
| `docs/capacitacion/SILL_Guia_Operarios.pdf` | `docs/capacitacion/guia_operario.md` | Operarios (nivel 3) |

## Cambios en el manual (v1.4)
- Operario: se precisan sus opciones (registro de llantas, consulta y costos, los cinco servicios, reportes, exportación y Mi Perfil).
- Registro de una llanta que llega ya reencauchada (vida 2, banda del catálogo, marca del casco y precio opcional).
- Nueva sección **Configuración y catálogos (administrador)**: catálogos en Supabase, Power BI con `POWERBI_EMBED` en Railway y cambios masivos por SQL con respaldo.

## Cómo se hicieron
- Las capturas se tomaron con Playwright de la app real, corriendo sobre una base local de **demostración con datos ficticios** (Transportes Demo S.A.S., Logística Ejemplo Ltda., placas ABC123, DEF456 y GHI789, usuarios de ejemplo). No contienen datos de clientes ni de empleados.
- Los PDF se generan desde el Markdown (HTML + CSS → PDF con Chromium), con portada, índice, pie de página y capturas con pie de foto.
- Revisión de contenido contra el código: menús por nivel, permisos (`verificar_permiso`), etiquetas de botones y campos, disponibilidades válidas para montaje.

## Mantenimiento
Cuando cambie una pantalla, actualizar primero el Markdown correspondiente y volver a generar el PDF. Las guías de supervisor y operario remiten entre sí para no repetir el registro diario.
