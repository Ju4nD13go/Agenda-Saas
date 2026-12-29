# Cambios

## Semana 4: configuración guiada (en curso)

### Para los negocios

- Para confirmar tu correo, el enlace te pide entrar a tu cuenta y tocar «Sí, confirmar mi correo». Si no habías entrado, después de entrar vuelves solo a esa pantalla.
- Si abres el enlace de confirmación con otra cuenta abierta, la pantalla te lo dice y te deja entrar con la cuenta correcta.
- Si olvidas tu contraseña y tu correo todavía no está confirmado, no llega un enlace para crear otra: llega un correo con un botón para escribirnos por WhatsApp, y te ayudamos a entrar.
- Invitar a alguien por correo requiere que tengas tu propio correo confirmado. Mientras tanto, la página "Tu equipo" no pide correo e invitas por WhatsApp como siempre.
- ¿Escribiste mal tu correo al crear la cuenta? El aviso amarillo del panel lo nota ("¿quisiste decir…?") y te deja corregirlo con tu contraseña mientras no esté confirmado. El enlace nuevo llega al correo corregido.
- Al escribir un correo que parece mal escrito (como `gmial.com` o `hotmail.co`), la app pregunta «¿Quisiste decir…?» y lo arregla con un toque. Nunca bloquea: si tu correo es así, sigues igual. Está al crear la cuenta, al invitar a alguien, al unirse con un enlace de WhatsApp y al corregir el correo.
- La pantalla de confirmar el correo resalta el dominio, avisa si parece mal escrito y deja corregirlo ahí mismo. Si el enlace ya venció, pides uno nuevo con un toque.
- La app estrena colores y letras: fondo crema, botones verde azulado y las letras Inter y Plus Jakarta Sans. Los botones y campos son más grandes (44 px), más fáciles de tocar con el dedo, y los bordes de los campos se ven mejor. Cada pantalla recibe el resto del diseño nuevo en las próximas semanas.
- Menú nuevo en el panel. En el computador queda a la izquierda; en el celular, abajo, con las 5 secciones siempre a la mano. Ya no hay que abrir un menú escondido.
- Dos secciones cambian de nombre: «Profesionales» ahora es **Equipo** y «Configuración» ahora es **Ajustes**. Las direcciones también quedan en español (`/dashboard/equipo`…); si guardaste una de las viejas, te lleva a la nueva.
- Tu link de reservas siempre a la mano. En el computador, abajo del menú, con «Copiar» y «Ver QR». En el celular, el botón «Compartir» de arriba abre WhatsApp, Instagram y las demás apps para mandarlo.
- El código QR de tu página se puede descargar como imagen, para imprimirlo o ponerlo en tu local.
- «Cerrar sesión» ahora está en el menú de tu cuenta. En el computador lo abres tocando la tarjeta de tu negocio; en el celular, el círculo con tus iniciales.
- Pantallas nuevas para entrar y crear la cuenta. Al lado (o debajo, en el celular) cuentan qué hace la app. Crear la cuenta pide solo tu nombre, tu correo y una contraseña.
- Si algo sale mal al entrar o al crear la cuenta, el mensaje queda escrito en el formulario y dice qué hacer, en vez de desaparecer a los pocos segundos. Si hubo muchos intentos, dice cuánto esperar (una hora).
- «Mostrar» la contraseña ya no cierra el teclado del celular, y mientras se ve, el celular no le pone mayúscula ni la corrige. Al enviar, se vuelve a ocultar.
- La pantalla «Cargando…» del arranque y la de «No pudimos conectarnos» tienen el diseño nuevo.

### Seguridad

- Un correo sin confirmar ya no sirve para quedarse con una cuenta. Antes, si alguien se registraba con un correo mal escrito (como `gmial.com`), quien controlara ese correo podía crear una contraseña nueva y entrar al panel con los datos de los clientes. Ahora, mientras el correo no esté confirmado, solo la contraseña abre la cuenta, y confirmar el correo exige estar dentro de la cuenta. Lo encontró la auditoría del release de la semana 3.
- Abrir el enlace de confirmación ya no confirma el correo por sí solo, así que los programas que revisan los enlaces de los correos no lo confirman por error.
- Cambiar el correo de una cuenta (por ejemplo, desde el admin) deja el correo nuevo sin confirmar. Antes heredaba la confirmación del anterior.
- Nueva variable `SUPPORT_WHATSAPP`: el número de soporte, con el indicativo del país. En producción es obligatoria (`manage.py check --deploy` la revisa).
- Corregir el correo pide la contraseña, solo sirve mientras no esté confirmado y tiene límite: 5 intentos por hora por cuenta, además del límite diario de reenvíos y del límite del registro por visitante. Así nadie lo usa para llenar buzones ajenos.
- Al corregir el correo, al correo anterior le llega un aviso de que cambió, sin mostrar el nuevo. Si no fue el dueño, sabe que debe escribirnos. Los pasos para ese caso están en `docs/soporte.md`.
- Nuevo comando `manage.py unlock_login <correo>`: desbloquea un correo que tuvo muchos intentos fallidos. Los pasos para ayudar a alguien que no puede entrar están en `docs/soporte.md`.
- Llenar la caché de los límites de intentos (por ejemplo, abriendo la página pública desde miles de direcciones) ya no borra los contadores de nadie: cuando la tabla se llena, solo se borran los que ya vencieron. Si alguien la inunda, el log del servidor lo avisa. Lo encontró la auditoría del release de la semana 3.
- Un profesional que se fue de un negocio (por ejemplo, para abrir el suyo) ya no se puede volver a activar en el anterior: su nombre aparecería en esa página de reservas, con citas que nunca vería.
- La página pública ya no muestra el número interno del negocio (que deja saber cuántos negocios hay) ni sus fechas de creación.

### Para desarrollo

- La API se describe sola en `backend/openapi.yaml` (OpenAPI, con drf-spectacular). Cada endpoint dice qué recibe, qué devuelve y qué errores puede dar. De ese archivo sale el cliente TypeScript del frontend. Una prueba falla si el archivo quedó viejo o si una vista no está descrita.
- Mientras se desarrolla, la API se puede ver y probar en `/api/docs/`. En producción no se publica.
- El frontend empieza a usar TypeScript. El código nuevo va en `.ts`/`.tsx`, y las pantallas pasan una por una en su PR de diseño. `npm run typecheck` revisa los tipos.
- Cliente de la API generado con Orval (`npm run api`) en `src/api/generated/`: una función con tipos por cada endpoint, menos entrar, renovar y salir, que siguen en `services/session.js`. Usa el mismo `axios` de la app, así que la sesión y los errores no cambian, y ninguna función puede mandar el token a otro sitio. CI falla si el cliente no coincide con `openapi.yaml`.
- Pruebas del frontend con Vitest y Testing Library (`npm run test`), también en CI: las sugerencias de correo, la página a la que se vuelve después de entrar (que nadie pueda mandar a otro sitio), las reglas de contraseña y la renovación de la sesión.
- Base del diseño nuevo (`docs/design/DESIGN.md`): los colores en `src/index.css`, con una prueba que revisa que se lean bien (WCAG AA) en claro y en oscuro; las fuentes van dentro de la app, sin Google; y los componentes `Button`, `Input`, `Switch`, `StatusBadge`, `Field`, `ChoiceChip` y `KpiCard`. Con `npm run dev` se ven todos en `/dev/ui`; esa página no llega a producción y CI lo revisa.
- El marco del panel (`AppShell`, PR 2 de diseño): `AppSidebar`, `MobileTopBar`, `MobileTabBar` y el menú de la cuenta, más `PageHeader` y `EmptyState` para todas las secciones. Las rutas del panel viven en `pages/dashboard/DashboardRoutes.tsx`. El link de reservas se arma solo en `lib/bookingLink.ts`, con la dirección pública `VITE_PUBLIC_URL` (nueva, en `frontend/.env.example`), y el QR usa `qrcode.react`.
- «Entrar» y «Crear cuenta» en TypeScript (PR 3 de diseño), con react-hook-form y zod, y el marco `components/auth/AuthLayout.tsx` para las demás pantallas de acceso. «Crear cuenta» usa `usersRegisterCreate` del cliente generado. También pasan a TypeScript `PasswordInput`, `PasswordRules`, `EmailSuggestion` y `SessionGate` (antes dentro de `App.jsx`).
- Crear un negocio (`POST /api/businesses/`) acepta sus primeros servicios (`services`, hasta 20) y si el dueño atiende (`owner_attends`): todo queda creado en una sola transacción, para el onboarding. Si el nombre ya existe, el link queda numerado (`barberia-la-esquina-2`) en vez de dar error 500.
- `PUT /api/appointments/professionals/{id}/schedules/` guarda la semana completa de un profesional (los días que no van quedan cerrados). La hora de cierre debe ser después de la de apertura, también al cambiar un solo día.
- El precio de un servicio no puede ser negativo, tampoco desde el admin (restricción en la base de datos).
- Agregar un día que ya tiene horario, o mover un día encima de otro, explica el problema (400) en vez de dar error 500.
- El WhatsApp del negocio se guarda con sus 10 dígitos, como el de los clientes (`core/phones.py`), para armar el enlace `wa.me`.

## Semana 3: cuentas y equipo (diciembre de 2026)

Cada persona del equipo entra con su propia cuenta y ve solo lo suyo. Quien olvida la contraseña la recupera sola, y entrar tiene límite de intentos.

### Para los negocios

- La sesión dura 30 días y se renueva sola con el uso: el dueño casi nunca tiene que volver a iniciar sesión.
- Si se cae el internet al abrir la app, se muestra "No pudimos conectarnos" con un botón para intentar de nuevo, en vez de sacar a la persona.
- Cerrar sesión la cierra en todas las pestañas y borra lo que se veía en pantalla. Sin internet, avisa en vez de fingir que la cerró.
- Al actualizar, todos deben iniciar sesión una vez.
- Cada profesional del equipo puede entrar con su propia cuenta y ve solo "Mi agenda": sus citas, su horario y sus bloqueos. Puede marcar sus citas como atendidas o agregar una cita para sí mismo.
- Servicios, Profesionales, Reportes y Configuración quedan solo para el dueño.
- El panel muestra el nombre del negocio debajo del título.
- Si ya tienes un negocio e intentas crear otro, ves un mensaje claro en vez de un error.
- Nueva página "Tu equipo": invitas a un profesional con su correo y le llega un enlace. También puedes mandárselo por WhatsApp o copiarlo. El enlace sirve 7 días y una sola vez.
- Quien recibe la invitación crea su cuenta desde el enlace (o inicia sesión si ya tiene una) y entra directo a "Mi agenda".
- Si una invitación vence sin respuesta, "Tu equipo" lo avisa y puedes enviarla de nuevo con un clic.
- "Yo también atiendo clientes": el dueño se suma como profesional con un clic.
- Invitar solo por WhatsApp: el dueño escribe el nombre de la persona y el correo queda opcional. Le mandas el enlace por WhatsApp, y quien lo abre crea su cuenta con su propio correo (o entra con la que ya tiene). "Invitaciones enviadas" muestra el nombre y si fue "Por WhatsApp".
- "¿Olvidaste tu contraseña?" en el inicio de sesión: llega un correo con un enlace para crear una clave nueva (sirve 1 hora y una sola vez) y la persona entra directo a su cuenta.
- Al crear una cuenta llega un correo para confirmar que el correo es real. Mientras tanto, el panel muestra un aviso con "Enviarme el correo otra vez"; el panel funciona igual, pero los avisos de citas por correo (que llevan datos de los clientes) salen solo cuando el dueño confirma su correo.
- Si alguien escribe mal la contraseña muchas veces seguidas, el inicio de sesión espera un rato. La pantalla le dice cómo entrar ya mismo: crear una contraseña nueva con "¿Olvidaste tu contraseña?". Entrar bien no gasta intentos, aunque uses varios dispositivos.
- Un servicio dura al menos 5 minutos.
- Al reservar, el celular se acepta con espacios, guiones o +57 y se guarda solo con los 10 dígitos. Si un dato de la reserva está mal escrito, la persona ve qué corregir en vez de un error.

### Seguridad

- La sesión ya no se guarda donde el código de la página la pueda leer: la llave corta (15 minutos) vive en memoria y la larga en una cookie protegida.
- Cerrar sesión la anula de verdad en el servidor, y cambiar la contraseña cierra todas las sesiones abiertas.
- La base de datos guarda solo el identificador de cada sesión, nunca la llave completa.
- Un profesional no puede ver ni cambiar las citas de sus compañeros ni los datos de otro negocio. Si el dueño lo desactiva, pierde el acceso al panel.
- Nadie entra a un equipo sin aceptar: el dueño ya no puede agregar directamente a otra persona. Del enlace solo se guarda una huella (hash), y la página pública de la invitación tiene un límite de intentos.
- Recuperar la contraseña no revela si un correo tiene cuenta, tiene límite de intentos por visitante y por correo, y al cambiarla se cierran las demás sesiones. Los enlaces no se guardan en la base de datos ni quedan en los registros del servidor (van después del `#`).
- El registro tiene un límite de intentos por visitante, porque ahora cada cuenta nueva recibe un correo.
- Un enlace de invitación sin correo funciona como una llave: sirve una sola vez, para una persona nueva. Si lo abre el dueño, alguien del equipo o un profesional que el dueño quitó, se le avisa y el enlace no se gasta: quien fue quitado vuelve solo si el dueño lo invita con su correo. Crear cuentas desde ese enlace tiene el mismo límite que el registro, y al aceptarse la invitación se borran el nombre y el correo que guardaba. La pantalla le recuerda al dueño mandarlo solo a esa persona.
- El inicio de sesión tiene límite de intentos: 30 por hora por visitante y 10 contraseñas equivocadas por hora por correo. De la IP y del correo se guarda solo una huella, nunca el dato.
- Un visitante que ya alcanzó su límite no deja más contadores guardados, así no puede llenar la caché con correos inventados hasta borrar los contadores de todos.
- La página pública del negocio y la reserva tienen límite de intentos: 300 consultas y 10 reservas por hora por visitante.
- Los límites se cuentan en la base de datos, así todos los procesos del servidor ven el mismo número y un despliegue no los reinicia. Con IPv6 se cuenta por conexión (/64), no por dirección, porque una casa tiene millones de direcciones.
- Datos raros en la reserva pública (nombres larguísimos, números donde no van, fechas a 8000 años, JSON anidado miles de veces, dígitos de otros alfabetos en el celular) responden con un mensaje claro y nunca con un error 500 (#28). Las horas libres se piden hasta un año adelante.
- La base de datos rechaza una cita que termina cuando empieza: una cita de 0 minutos se saltaba la regla que impide cruces.

### Para desarrollo

- Correos con el sistema de Django: en la consola durante el desarrollo y por Resend (SMTP) en producción. Sale SendGrid.
- Tareas en segundo plano con Django 6 guardadas en PostgreSQL (`manage.py db_worker`). Salen Celery y Redis.
- Recordatorios con `manage.py send_reminders`, para correr con cron.
- Modelo `Membership` (dueño o profesional) y una sola capa `core/tenancy.py` que decide el negocio de cada petición del panel. Nuevo `GET /api/users/me/`.
- Si una persona pertenece a dos negocios, la migración se detiene y dice qué cuentas revisar.
- Caché de Django en PostgreSQL (`DatabaseCache`, tabla `django_cache`), sin Redis. La tabla la crea `migrate`. En las pruebas se usa una caché en memoria que empieza vacía en cada prueba.
- Reserva pública y cita manual leen la entrada con el mismo serializer (`BookingRequestSerializer`). Los errores de un campo llegan como `{campo: [mensaje]}`; los de agenda siguen como `{error: mensaje}`.
- Si hay servicios de menos de 5 minutos o citas que terminan cuando empiezan, la migración se detiene y dice cuáles revisar.

## Semana 2: reservas confiables (diciembre de 2026)

Las reservas ya no pueden quedar mal hechas: las reglas viven en un solo lugar y la base de datos impide citas cruzadas.

### Para los negocios

- Nadie puede reservar fuera del horario de un profesional, en un bloqueo, en el pasado, a una hora ya ocupada o con un servicio que el profesional no hace. Vale igual para la reserva del cliente y para la cita que agrega el dueño.
- Si una hora no se puede, el mensaje dice por qué y qué hacer, por ejemplo: "Pedro atiende ese día de 9:00 a. m. a 6:00 p. m. Elige una hora en ese horario."
- Dos clientes que reservan la misma hora al mismo tiempo ya no quedan cruzados: uno la obtiene y el otro ve "Esa hora ya no está disponible".
- Las horas libres empiezan cada 30 minutos desde la apertura (9:00, 9:30, 10:00...), así no quedan huecos sueltos en la agenda. Se puede reservar hasta un año adelante.
- Cada cita guarda el precio y la duración del momento en que se reservó: si subes un precio, los ingresos de días pasados no cambian.
- Importante: un profesional sin servicios asignados ya no recibe reservas. Asígnale sus servicios.
- Agregar un profesional muestra un mensaje claro si no se puede (correo mal escrito, sin cuenta o en otro negocio). Solo se le pueden asignar servicios activos.
- Una fecha mal escrita en la agenda o en los reportes explica el formato correcto en vez de fallar.

### Privacidad

- La página pública del negocio ya no muestra el correo de los profesionales ni servicios inactivos.
- Para el cliente, un bloqueo del profesional (almuerzo, cita médica) se ve igual que una hora ocupada.
- Un negocio no puede asignar a sus profesionales servicios de otro negocio.

### Para desarrollo

- `appointments/services/availability.py`: `validate_booking`, `free_slots` y `book` (transacción con bloqueo del profesional).
- Restricción de exclusión `no_overlapping_active_appointments` en PostgreSQL (requiere `btree_gist`).
- Suite de aislamiento entre negocios para todos los endpoints; la CI falla si la cobertura de `appointments` baja del 80 % (hoy 88 %). 192 pruebas.
- La migración `businesses.0005` borra asignaciones de servicios entre negocios y no se puede deshacer.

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
