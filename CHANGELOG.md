# Cambios

## Semana 1: seguridad y entorno (diciembre de 2026)

Primera base estable del proyecto. Todavía no hay negocios usando la plataforma.

### Para los negocios

- Los espacios disponibles y las reservas respetan la zona horaria de cada negocio.
- Un bloqueo que empieza el día anterior (por ejemplo, una incapacidad) ahora sí oculta los espacios de la mañana siguiente.

- Crear una cuenta pide solo nombre, correo y contraseña, muestra qué debe cumplir la contraseña y entra directo a la agenda.
- El correo funciona igual con mayúsculas o minúsculas.
- Los correos de citas muestran la hora correcta del negocio.
- La agenda abre siempre en el día de hoy, también en la noche.

### Seguridad

- Se retiró del repositorio un archivo con claves y se cambió la clave afectada.
- Cada cambio se revisa automáticamente para evitar que se publiquen claves.
- Lo que escribe un cliente ya no puede insertar enlaces falsos en el correo del dueño.
- El registro rechaza contraseñas fáciles de adivinar.
- Django 6.0 y Django REST Framework 3.18, sin vulnerabilidades conocidas al publicar esta versión.

### Para desarrollo

- Entorno con uv, ruff y pre-commit; instalación desde cero en menos de 10 minutos.
- Pruebas, lint y build automáticos en cada PR.
