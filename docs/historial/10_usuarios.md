# 10 · Usuarios iniciales, operarios del supervisor y usuarios inactivos

**PR:** #19 · **SQL:** inserción de usuarios iniciales (ejecutada; no está en el repositorio porque tiene las contraseñas)

## Usuarios iniciales
Se crearon 14 usuarios (4 supervisores y 10 operarios) para SI18 Norte, Transportes Montejeo, SI18 Suba y SI18 Calle80.
- **ID:** 3 primeras letras del nombre del cliente (sin números ni espacios) + consecutivo: SIN001, TRA001, SIS001, SIC001…
- **Usuario:** primer nombre + primer apellido, sin tildes (EdwardAbril).
- **Contraseña:** 6 caracteres aleatorios con letras, números y símbolos.
- `clientes_asignados` guarda los **NIT**, buscados a partir del `id_cliente`.
- Uriel Aceros tiene dos clientes (SI18 Suba y SI18 Calle80).

```sql
insert into usuarios (id_usuario, usuario, password_hash, nivel, nombre, clientes_asignados, activo, fecha_creacion)
select v.id_usuario, v.usuario, v.password_hash, v.nivel, v.nombre,
       (select string_agg(c.nit::text, ',') from clientes c where c.id_cliente = any(v.clientes)),
       true, now()
  from (values ('SIN001', 'EdwardAbril', '******', 2, 'Edward Alaxander Abril', array['SI07'])
               -- …
       ) as v(id_usuario, usuario, password_hash, nivel, nombre, clientes);
```

## Cambios en la app (PR #19)
- **Mi Perfil:** sin cambios. Cada usuario ya podía cambiar su usuario, su nombre completo y su contraseña.
- **Mis Operarios (supervisor):** menú nuevo. El supervisor ve los operarios cuyos clientes son **todos** suyos y puede cambiarles el usuario, el nombre y la contraseña. El nivel y los clientes los cambia solo el administrador.
- **Usuarios inactivos:**
  - Con `activo = false` el usuario no puede iniciar sesión, ni con su usuario ni con su ID.
  - El administrador lo desactiva o reactiva con la casilla "Usuario activo", sin borrarlo. Sirve, por ejemplo, para un empleado que sale temporalmente.
  - Si la sesión ya estaba abierta, el bloqueo aplica la próxima vez que intente entrar.

```sql
-- Desactivar / reactivar a mano
update usuarios set activo = false where id_usuario = 'SIN002';
update usuarios set activo = true  where id_usuario = 'SIN002';
```

## Riesgos conocidos (sin corregir)
- Las contraseñas se guardan sin cifrar, aunque la columna se llame `password_hash`.
