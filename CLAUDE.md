# Agenda SaaS

Plataforma de reservas online para pequeños negocios de servicios en Colombia
(barberías, peluquerías, spas, uñas, consultorios). Fase actual: **beta gratuita y
cerrada**. Todavía no se cobra; la meta es que 5–10 negocios reales la usen y la amen.

El plan maestro con el roadmap semanal y los criterios de aceptación vive en el doc
"Agenda SaaS — Plan maestro". Si una tarea no encaja en la semana actual, pregúntale
a Juan antes de hacerla.

## Usuarios

- **Dueño** (owner): configura negocio, servicios, profesionales y horarios; gestiona la agenda; ve reportes.
- **Profesional** (staff): ve y gestiona solo su propia agenda.
- **Cliente final**: reserva, cancela o reprograma desde la página pública, sin cuenta.

## Facilidad de uso (regla principal del producto)

Debe ser muy fácil de usar y de aprender para alguien que conoce poco de tecnología. En cada pantalla:

- Pide solo lo indispensable y deja clara la acción principal.
- Usa palabras de todos los días, sin términos técnicos.
- Muestra qué se espera antes de que la persona se equivoque; si hay un error, di cómo corregirlo.
- Entre dos soluciones, elige la que un principiante entienda sin ayuda.

## Stack

- Backend: Python 3.13, Django 6.0, Django REST Framework, PostgreSQL, drf-spectacular (OpenAPI).
- Tareas en segundo plano: framework de tareas de Django 6 (backend en base de datos) + cron. Sin Redis en la beta.
- Email: Resend. **Nada de WhatsApp API** (cobra por mensaje); solo enlaces `wa.me`.
- Frontend: React 19 + Vite, migrando a TypeScript; TanStack Query, React Router 7, shadcn/ui + Tailwind 4, react-hook-form + zod, Zustand. PWA.
- Pruebas: pytest + factory_boy (backend), Vitest + Testing Library (frontend), Playwright (E2E).
- Calidad: uv, ruff, pre-commit, ESLint, Prettier. CI en GitHub Actions.

## Comandos

```bash
docker compose up -d                       # PostgreSQL local
cd backend && uv sync                      # dependencias
uv run python manage.py migrate
uv run python manage.py runserver          # http://localhost:8000
uv run python manage.py db_worker          # tareas en segundo plano (correos)
uv run pytest                              # pruebas backend
uv run ruff check . && uv run ruff format .
uv run python manage.py spectacular --file openapi.yaml --validate --fail-on-warn  # describe la API
cd frontend && npm install && npm run dev  # http://localhost:5173
npm run lint && npm run typecheck && npm run test && npm run build
npm run api                               # cliente TypeScript desde backend/openapi.yaml
```

Con `DEBUG=True`, la API se puede ver y probar en http://localhost:8000/api/docs/. En producción no se publica.

## Reglas de arquitectura (no negociables)

1. **Aislamiento entre negocios.** Toda consulta del panel se filtra por el negocio del usuario
   autenticado a través de una sola capa (mixin/queryset). Nunca aceptes `business_id` del cliente.
   Todo endpoint nuevo lleva una prueba que intenta acceder a datos de otro negocio y debe fallar.
2. **Disponibilidad en un solo lugar.** La lógica de espacios libres y validación de reservas vive en
   `appointments/services/availability.py`. Reserva pública, cita manual y cálculo de slots la usan igual.
   Debe validar: horario del profesional, bloqueos, que el profesional ofrezca el servicio, fecha futura.
3. **Sin cruces.** La base de datos impide citas activas solapadas del mismo profesional
   (restricción de exclusión de PostgreSQL). La creación de citas corre dentro de una transacción.
4. **Fechas.** Siempre con zona horaria: `zoneinfo`, nunca `pytz`. Se guardan en UTC y se muestran en
   la zona del negocio. En el frontend no uses `toISOString()` para obtener "la fecha de hoy".
5. **Snapshots.** Precio y duración del servicio se copian a la cita al reservar.
6. **Auditoría.** Cada cambio de estado de una cita queda registrado (quién, cuándo, de qué a qué).
7. **Datos públicos mínimos.** Los endpoints públicos nunca exponen emails ni teléfonos del equipo.
8. **Habeas Data (Ley 1581 de 2012).** La reserva guarda la autorización del cliente con fecha y versión
   de la política. No agregues datos personales nuevos sin justificarlo.

## Seguridad

- Nunca leas, imprimas ni subas archivos `.env` ni secretos. Usa `.env.example` para documentar variables.
- Endpoints públicos con throttling; registro y reserva con Cloudflare Turnstile.
- Auth: token de acceso en memoria, refresh en cookie httpOnly `Secure` `SameSite`.
- Ante la duda de seguridad, delega en el subagente `security-reviewer`.

## Convenciones

- Código, nombres y commits en inglés; **textos de la interfaz en español de Colombia**, claros y cálidos.
- Commits convencionales: `feat:`, `fix:`, `test:`, `refactor:`, `chore:`, `docs:`.
- GitFlow: `feature/<nombre>` desde `develop` → PR a `develop` → `main` al cierre de cada semana.
- Pruebas primero en la lógica de dominio (TDD). Un bug arreglado lleva su prueba de regresión.
- Componentes de UI: shadcn/ui, mobile-first, accesibles (WCAG AA), modo claro y oscuro.
- La API se describe en `backend/openapi.yaml`, y de ahí sale el cliente TypeScript del frontend (`npm run api`). Cada vista lleva `@extend_schema` (qué recibe y qué devuelve); los errores los agrega `core/openapi.py`. Si cambias una vista o un serializador, regenera el archivo: `core/tests/test_openapi.py` falla si quedó viejo.
- Código nuevo del frontend en TypeScript (`.ts`/`.tsx`); las pantallas `.jsx` pasan a `.tsx` en su PR de diseño. Para llamar a la API usa las funciones de `src/api/generated/`, que pasan por la misma sesión de `services/api.ts` (entrar, renovar y salir no están ahí: siguen en `services/session.js`). Nunca edites esa carpeta a mano: CI falla si no coincide con `openapi.yaml`.

## Definición de "terminado"

- [ ] Cumple los criterios de aceptación del issue.
- [ ] Pruebas nuevas en verde; lint y build en verde.
- [ ] Probado en ancho de celular (375 px).
- [ ] Revisado por `code-reviewer`; si toca auth, permisos, datos personales o endpoints públicos, también por `security-reviewer`.
- [ ] Documentación y `.env.example` actualizados si aplica.

## Cómo trabajar con Juan

- Juan tiene menos de 10 horas por semana: prioriza lo que desbloquea el checkpoint semanal.
- Si algo es ambiguo, **pregunta en lugar de asumir**.
- Antes de cambios grandes, entra en modo plan y muestra el plan.
- Explica las decisiones técnicas en pocas líneas: Juan está aprendiendo y quiere entender el porqué.

## Deuda conocida (diciembre 2026)

- `backend/.env` ya no está en ninguna rama y la clave se rotó; sigue visible en los PR #1 y #2 hasta que GitHub Support los limpie.
- Los cambios de estado de una cita todavía no quedan en un registro de auditoría (regla 6); ahora también los hacen los profesionales en sus citas.
- El cliente final no recibe ninguna notificación.
- Un correo de nueva cita que falla (Resend caído) queda como `failed` y no se reintenta solo.
- Las sesiones cerradas se acumulan en `token_blacklist` y los contadores vencidos de los límites en `django_cache`; faltan las tareas diarias `flushexpiredtokens` y borrar esos contadores (issue #30, semana 8).
- En producción, `NUM_PROXIES` debe ser el número real de proxies delante del backend y el backend solo debe aceptar tráfico que pase por ellos. Si no, los límites por IP cuentan a todos como una sola persona o se pueden esquivar (issue #30).
- Hasta Turnstile (semana 6), la reserva pública solo tiene el límite de 10 por hora por IP: no hay tope por negocio ni por teléfono.
- **Bloquea abrir la app a negocios o clientes reales:** la reserva no guarda la autorización de Habeas Data (regla 8), no hay aviso de privacidad, ni forma de borrar los datos de un cliente, ni plazo para conservarlos (semana 6).
- Quien olvida la contraseña sin haber confirmado su correo solo puede recuperarla escribiendo al WhatsApp de soporte (`SUPPORT_WHATSAPP`), y quien controle un correo mal escrito también recibe ese botón. Juan sigue `docs/soporte.md` (comprobar por teléfono, nunca por el chat). El aviso de privacidad (semana 6) debe mencionar ese canal.
- Mientras el correo no esté confirmado, quien sepa la contraseña puede cambiarlo desde el panel y dejar al dueño sin recuperar la cuenta por correo. Al correo anterior le llega un aviso (sin el correo nuevo) y Juan sigue `docs/soporte.md`; Agenda no guarda el correo anterior.
- Bajo una inundación desde miles de IP, la tabla de contadores (`django_cache`) crece en vez de borrar contadores vigentes, y como Django cuenta sus filas en cada escritura, la base se pone lenta hasta que vencen (máximo un día). El log avisa; el freno real es el proxy o WAF por IP (#30). El contador tampoco es atómico: muchas contraseñas equivocadas al mismo tiempo cuentan menos (#30).
- Producción (#30): faltan HTTPS forzado, HSTS, cookies `Secure` del admin y límite de intentos en su login, y que el backend no arranque sin `RESEND_API_KEY` (si no, los enlaces de contraseña saldrían en los logs). Al construir el frontend hay que darle `VITE_PUBLIC_URL` (la dirección real, con https): si falta, el link de reservas y el QR usan la dirección donde se abrió el panel.
- El logo del negocio (`logo_url`) puede apuntar a cualquier sitio, que vería la IP de quien abre el panel. Cuando Ajustes (PR 8 de diseño) permita subirlo, guardarlo en nuestro almacenamiento y aceptar solo https.
- El frontend tiene 5 páginas vacías, y las pantallas siguen en `.jsx` (sin revisión de tipos) hasta su PR de diseño. Ya tienen los colores y las letras nuevos, pero conservan grises, rojos y azules fijos (`text-gray-600`…) hasta ese PR.
- El modo oscuro está listo en `index.css` y se ve en `/dev/ui`, pero la app no lo enciende: se enciende, siguiendo el celular, cuando todas las pantallas tengan el diseño nuevo.
- No hay pantalla para crear el negocio: una cuenta nueva ve "Tu cuenta todavía no está en un negocio" hasta que exista el onboarding.
- El acceso sale de `Membership`, pero los correos aún van a `Business.owner` (en el admin ya no se puede cambiar el dueño).
- Un profesional desactivado en un negocio no puede ser profesional en otro (`Professional.user` es único); sí puede abrir su propio negocio, pero sin quedar como profesional: su página no tiene quién atienda hasta que invite a alguien.
- Confirmar el correo no bloquea el panel (decisión de la beta). Sin confirmarlo, no salen los correos de citas (llevan datos de clientes), no se puede invitar por correo y la contraseña olvidada no se recupera por correo. Un dueño creado desde el admin debe pulsar "Enviarme el correo otra vez".

## Diseño

- La fuente de verdad visual es `docs/design/DESIGN.md` (tokens, componentes, pantallas y plan de integración).
- Las maquetas aprobadas están en `docs/design/mockups/*.dc.html`: son referencia de diseño, no código para copiar.
- Antes de crear o cambiar una pantalla, léelo y compárala con su maqueta.
