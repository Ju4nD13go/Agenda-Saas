# Agenda SaaS — Sistema de diseño y pantallas

> **Para Claude Code.** Este documento es la fuente de verdad visual del frontend. Léelo completo antes
> de tocar cualquier pantalla. Las maquetas aprobadas están en `docs/design/mockups/*.dc.html`. Son
> **referencia de diseño**, no código para copiar: tómales medidas, colores, textos y jerarquía, pero
> constrúyelas con React + Tailwind 4 + shadcn/ui según `CLAUDE.md`.
>
> Lienzo original (para Juan): https://claude.ai/artifact/AcjzZgkMPdqqXUNPfFYHcp
> Aprobado por Juan el 21 de diciembre de 2026.

---

## 1. Dirección de diseño

**"Cálida y confiable".** Un negocio de barrio tiene que sentir que la app es cercana, no un software corporativo.

| Principio | Qué significa en la práctica |
| --- | --- |
| **Rápida** | El cliente reserva en 3 toques; el dueño configura todo en 5 minutos. Menos pantallas, menos campos, valores por defecto inteligentes. |
| **Cálida** | Habla como el negocio del barrio: "Tu cita quedó lista", nunca "Operación exitosa". Fondo crema, esquinas redondeadas, nada de grises fríos. |
| **De cada negocio** | La página pública de reserva usa el **logo y el color del negocio**. Nuestra marca ("agenda", nombre de trabajo) queda discreta. |

**Reglas de estilo que no se rompen:**
- Fondo de la app crema `#FAF8F4`, superficies blancas, bordes cálidos `#E7E2D9`. Nunca el gris neutro de shadcn.
- Verde azulado = acción y confianza. **Coral = solo alegría** (reserva confirmada, aviso de reserva nueva, línea de "ahora"). Nunca coral para errores ni para botones normales.
- Sin degradados decorativos, sin emoji en la interfaz, sin sombras pesadas (solo en toasts y botón flotante).
- Iconos: `lucide-react`, trazo 2, tamaño 18–20 px.

---

## 2. Tokens

### 2.1 Color de la plataforma

| Token | Hex | Uso |
| --- | --- | --- |
| `primary` (Confianza) | `#0E6B63` | Botones principales, ítem activo del menú, interruptores encendidos, enlaces |
| `primary-hover` | `#0A4F49` | Hover de enlaces y botones; texto sobre `primary-soft` |
| `primary-soft` | `#E3F1EE` | Fondo de selección, ítem activo del menú, badge "Confirmada" |
| `joy` (Alegría) | `#E8603C` | Check de reserva confirmada, aviso de reserva nueva, línea de "ahora" |
| `ink` (Tinta) | `#1B1A17` | Texto principal |
| `ink-2` | `#3F3C36` | Texto de cuerpo secundario |
| `muted` | `#6B675F` | Texto de apoyo, etiquetas, horas (contraste 5,3:1 sobre crema) |
| `cream` | `#FAF8F4` | Fondo de la app |
| `surface` | `#FFFFFF` | Tarjetas, inputs, paneles |
| `sand` | `#F3EFE8` | Fondos suaves: chips de duración, avisos informativos, tarjeta del link |
| `border` | `#E7E2D9` | Bordes de tarjetas y separadores |
| `border-strong` | `#D9D2C6` | Bordes de botones secundarios y chips |
| `input` | `#968F83` | Bordes de campos y listas, e interruptor apagado (3,2:1 sobre blanco, para ver dónde está el campo) |
| `grid-line` | `#F1ECE4` | Líneas de la grilla de la agenda |

> **Cambio del 28 dic 2026 (Juan):** los campos usaban `#D9D2C6`, que da 1,5:1 sobre blanco; WCAG pide 3:1 para
> el borde que muestra dónde está un campo. Por eso existe `input`. Tarjetas y separadores siguen suaves.

### 2.2 Estados de una cita

Siempre se muestra **texto + color** (nunca solo color).

| Estado (API) | Etiqueta en pantalla | Fondo | Texto | Borde izquierdo en la agenda |
| --- | --- | --- | --- | --- |
| `confirmed` | Confirmada | `#E3F1EE` | `#0A4F49` | `#0E6B63` |
| `pending` | Pendiente | `#FDF0D5` | `#8A4B06` | `#B86E0A` |
| `completed` | Atendida | `#E8F3E1` | `#2F5F1C` | `#4E8A33` |
| `no_show` | No llegó | `#F1EEEA` | `#57534C` | `#8A857C` (nombre tachado) |
| `cancelled` | Cancelada / Canceló | `#FBE7E1` | `#9A3416` | `#C2452A` |
| bloqueo (`TimeBlock`) | Bloqueado · motivo | rayado `#F6F3EE`/`#EFEAE2` a 135° | `#57534C` | `#B5AFA4` |

### 2.3 Colores por profesional (vista semana)

Se asignan en orden de creación y se repiten de forma cíclica: `#1F3A5F` / fondo `#DCE4EF` · `#6B5E48` / `#EFEAE2` · `#8A2D4F` / `#F3E4EA`. Después: `#0E6B63` / `#E3F1EE` · `#B4531F` / `#FBEADF`.

### 2.4 Color de cada negocio (página pública)

- El negocio elige su color en Ajustes. Opciones iniciales: `#1F3A5F` (azul noche, por defecto), `#0E6B63`, `#8A2D4F`, `#B4531F`, `#1B1A17`.
- En la página pública se expone como variable CSS `--brand` en el contenedor raíz.
- Tintes derivados en CSS, sin calcularlos a mano:
  - fondo de selección: `color-mix(in srgb, var(--brand) 12%, white)`
  - fondo de tarjeta seleccionada: `color-mix(in srgb, var(--brand) 8%, white)`
- **Regla de contraste:** el texto blanco sobre `--brand` debe dar ≥ 4,5:1. Valídalo en el backend al guardar el color (y en el selector del frontend). Si no pasa, rechaza el color con un mensaje claro.

### 2.5 Tipografía

| Rol | Fuente | Peso | Tamaño / interlineado |
| --- | --- | --- | --- |
| Título de pantalla (h1) | Plus Jakarta Sans | 800 | 28 px (panel) · 22–24 px (celular) · 34–44 px (marketing, onboarding), `letter-spacing: -0.02em` |
| Título de tarjeta (h2) | Plus Jakarta Sans | 700 | 18 px |
| Cifra grande (KPI) | Plus Jakarta Sans | 800 | 26–28 px |
| Cuerpo | Inter | 400 | 15 px / 1.5 |
| Etiqueta de campo, botón | Inter | 600 | 13 px (etiqueta) · 15 px (botón) |
| Apoyo | Inter | 400–500 | 13 px |
| Mínimo absoluto | Inter | — | 11,5 px, solo en bloques de la vista semana |

Instalar: `npm i @fontsource-variable/inter @fontsource-variable/plus-jakarta-sans` y quitar `@fontsource-variable/geist` (verifica los nombres exactos de los paquetes en npm antes de instalar).

### 2.6 Forma, espacio y movimiento

- **Radio:** 10 px (botones de hora, chips cuadrados) · 12 px (botones, inputs) · 14 px (CTA grande, filas de servicio) · 16 px (tarjetas) · 999 px (pills y badges).
- **Espaciado:** múltiplos de 4. Entre tarjetas 12–20 px; padding de tarjeta 16–22 px; padding de página 24–32 px (escritorio) y 20 px (celular).
- **Alturas táctiles:** botón principal 44–48 px (52–54 px el CTA fijo del celular); botones de hora 44 px; nada interactivo por debajo de 40 px (por eso los chips miden 40 px y no los 38 px de `Servicio.dc.html`, y el `Switch` de 24 px tiene un área invisible de 40 px para tocarlo).
- **Texto de los campos:** 16 px en el celular y 15 px desde 768 px. Con menos de 16 px, el iPhone acerca la pantalla al tocar el campo.
- **Sombras:** solo en el toast de reserva nueva (`0 6px 20px rgba(27,26,23,.08)`) y el botón flotante.
- **Movimiento:** check de confirmación con "pop" de 420 ms; transiciones de 150–200 ms. Todo se desactiva con `prefers-reduced-motion`.

### 2.7 `index.css` listo para pegar

> **Ya aplicado (PR `design-tokens`, 28 dic 2026).** Desde ahí manda `frontend/src/index.css`, y
> `src/styles/contrast.test.ts` comprueba que sus colores cumplan WCAG AA en claro y en oscuro. Además de este
> bloque, ese archivo tiene `--input` (ver 2.1), `--border-strong`, `--primary-hover`, `--error` (texto de error) y,
> por estado, `--status-*-bg` y `--status-*-fg` (los fondos y textos de la tabla 2.2, también en oscuro).
> Se ve todo en `http://localhost:5173/dev/ui` con `npm run dev`.
>
> **Modo oscuro:** queda listo y probado, pero la app no lo enciende hasta que todas las pantallas tengan el
> diseño nuevo (decisión de Juan del 28 dic). Entonces seguirá el modo del celular.

Reemplaza los bloques `:root` y `.dark` actuales de `frontend/src/index.css`. Conserva `@theme inline` y agrega `--font-heading` como se muestra.

```css
@import "tailwindcss";
@import "tw-animate-css";
@import "shadcn/tailwind.css";
@import "@fontsource-variable/inter";
@import "@fontsource-variable/plus-jakarta-sans";

@custom-variant dark (&:is(.dark *));

@theme inline {
  --font-sans: 'Inter Variable', system-ui, sans-serif;
  --font-heading: 'Plus Jakarta Sans Variable', 'Inter Variable', sans-serif;
  /* …deja aquí el resto del bloque @theme inline actual (mapeo de --color-*) … */
  --color-joy: var(--joy);
  --color-sand: var(--sand);
  --color-primary-soft: var(--primary-soft);
  --color-status-confirmed: var(--status-confirmed);
  --color-status-pending: var(--status-pending);
  --color-status-completed: var(--status-completed);
  --color-status-noshow: var(--status-noshow);
  --color-status-cancelled: var(--status-cancelled);
}

:root {
  --radius: 0.75rem;
  --background: #FAF8F4;
  --foreground: #1B1A17;
  --card: #FFFFFF;
  --card-foreground: #1B1A17;
  --popover: #FFFFFF;
  --popover-foreground: #1B1A17;
  --primary: #0E6B63;
  --primary-foreground: #FFFFFF;
  --primary-soft: #E3F1EE;
  --secondary: #FFFFFF;
  --secondary-foreground: #1B1A17;
  --muted: #F3EFE8;
  --muted-foreground: #6B675F;
  --accent: #E3F1EE;
  --accent-foreground: #0A4F49;
  --destructive: #C2452A;
  --border: #E7E2D9;
  --input: #968F83; /* era #D9D2C6: ver 2.1 */
  --ring: #0E6B63;
  --joy: #E8603C;
  --sand: #F3EFE8;
  --status-confirmed: #0E6B63;
  --status-pending: #B86E0A;
  --status-completed: #4E8A33;
  --status-noshow: #8A857C;
  --status-cancelled: #C2452A;
  --chart-1: #0E6B63;
  --chart-2: #9CCBC3;
  --chart-3: #E8603C;
  --chart-4: #1F3A5F;
  --chart-5: #B86E0A;
  --sidebar: #FFFFFF;
  --sidebar-foreground: #3F3C36;
  --sidebar-primary: #0E6B63;
  --sidebar-primary-foreground: #FFFFFF;
  --sidebar-accent: #E3F1EE;
  --sidebar-accent-foreground: #0A4F49;
  --sidebar-border: #E7E2D9;
  --sidebar-ring: #0E6B63;
}

/* Modo oscuro: propuesta inicial, validar contraste al implementarlo */
.dark {
  --background: #141311;
  --foreground: #F4F1EC;
  --card: #1E1C19;
  --card-foreground: #F4F1EC;
  --popover: #1E1C19;
  --popover-foreground: #F4F1EC;
  --primary: #3FB3A5;
  --primary-foreground: #0B1F1D;
  --primary-soft: #16332F;
  --secondary: #1E1C19;
  --secondary-foreground: #F4F1EC;
  --muted: #26231F;
  --muted-foreground: #A8A298;
  --accent: #16332F;
  --accent-foreground: #BFE6DF;
  --destructive: #E46A4F;
  --border: #34302A;
  --input: #746D62; /* era #403B34: ver 2.1 */
  --ring: #3FB3A5;
  --joy: #F07A57;
  --sand: #26231F;
  --sidebar: #1A1816;
  --sidebar-foreground: #D9D4CB;
  --sidebar-primary: #3FB3A5;
  --sidebar-primary-foreground: #0B1F1D;
  --sidebar-accent: #16332F;
  --sidebar-accent-foreground: #BFE6DF;
  --sidebar-border: #34302A;
  --sidebar-ring: #3FB3A5;
}

@layer base {
  body { @apply bg-background text-foreground antialiased; }
  h1, h2, h3 { font-family: var(--font-heading); }
}
```

---

## 3. Componentes

Crea o ajusta estos componentes en `frontend/src/components/` (en TypeScript si ya migraste ese archivo, ver `CLAUDE.md`). Cada uno con sus estados y accesible por teclado.

| Componente | Dónde aparece | Especificación |
| --- | --- | --- |
| `Button` (shadcn) | Todo | Variantes: `default` (primary, texto blanco), `outline` (blanco, borde `border-strong`), `ghost` (texto primary), `destructive`, `dark` (fondo ink, solo "Ir a mi agenda"). Tamaños: `sm` 40 px, `default` 44 px, `lg` 48 px, `xl` 52–54 px (CTA fijo del celular). Radio 12 px; 14 px en `xl`. |
| `StatusBadge` | Agenda, listas | Pill 999 px, 12–13 px semibold, colores de la sección 2.2. Prop `status` con los valores de la API. |
| `AppointmentBlock` | Agenda día y semana | Posición absoluta por hora; borde izquierdo de 4 px (día) o borde superior de 3 px (semana); nombre en semibold y "hora · estado" debajo. La cita nueva por el link lleva un anillo coral de 2 px. |
| `NowLine` | Agenda día, semana, celular | Línea coral de 2 px con punto de 10 px; se mueve cada minuto. Solo en el día de hoy. |
| `TimeSlotButton` | Reserva paso 2 | 44 px de alto, en grilla de 4 columnas. Seleccionado: borde de 2 px `--brand` y fondo tintado (`aria-pressed`). |
| `DayPicker` | Reserva paso 2, celular | Tarjetas de 64 px (día abreviado + número). Hoy y seleccionado: fondo sólido. Día cerrado: borde punteado, número tachado y `disabled`. |
| `ChoiceChip` | Profesional, duración, categoría | Pill o chip de 40 px con avatar opcional; seleccionado con borde de 2 px. |
| `Switch` (shadcn) | Servicios, horario, avisos | 44×24 px, encendido en primary, `role="switch"` con `aria-label` descriptivo (TypeScript lo exige). Al lado, el estado también en palabras: "Visible" / "Oculto: no aparece en tu página". |
| `Field` | Formularios | Etiqueta arriba (13 px semibold), input de 44–48 px, ayuda debajo (13 px muted), error de 14 px en `#9A3416` con icono, que el lector de pantalla anuncia al aparecer. El error dice qué pasó y cómo arreglarlo, con un ejemplo: "Te faltan 4 números. El celular tiene 10, como 300 123 4567." react-hook-form + zod. *(28 dic: ayuda y error suben de 12 y 13 px para leerse mejor en el celular.)* |
| `KpiCard` | Agenda, reportes | Etiqueta de 13 px, cifra de 26–28 px en Plus Jakarta 800 y una nota de contexto opcional (verde si es buena noticia). |
| `ServiceRow` | Servicios | Nombre + descripción, chip de duración, precio alineado a la derecha, avatares de quién lo hace, `Switch` de visibilidad y botón de editar. Inactivo: textos en muted. |
| `ProfessionalCard` | Equipo | Avatar de 48 px, nombre, rol, badge "Activo", resumen de horario y número de servicios, botones "Horario" y "Servicios". |
| `InvitationCard` | Equipo | Borde punteado, "Invitación pendiente" en ámbar, canal y antigüedad, botones "Reenviar" y "Copiar enlace". |
| `ScheduleEditor` | Equipo, onboarding paso 2 | Una fila por día: Switch + nombre del día + dos selects ("desde"/"hasta"). Día apagado = "Descansa". |
| `BlockCard` | Equipo | Fondo rayado, fecha en semibold y motivo debajo. |
| `BusinessHeader` | Reserva pública | Banda en `--brand`: logo de 52 px (o iniciales) en blanco, nombre en Plus Jakarta 800 y "barrio, ciudad · Abierto hasta …". |
| `StepProgress` | Reserva pública | "Paso N de 3 · …" + 3 barras de 22×4 px. |
| `Stepper` | Onboarding | 3 pasos numerados con check en los completados y `aria-current="step"`. |
| `StickyCTA` | Reserva pública | Pie fijo blanco con borde superior; botón `xl` en `--brand` que resume la selección ("Continuar · mar 22 dic, 10:30 a. m.") y una nota de 12 px debajo. |
| `NewBookingToast` | Panel (escritorio y celular) | Tarjeta blanca con sombra suave, icono coral de check y "Nueva reserva por tu link · Andrés · Corte + barba · 10:30 a. m.". `role="status"`. |
| `AppSidebar` | Panel escritorio | 232 px: logo, tarjeta del negocio, 5 ítems (Agenda, Servicios, Equipo, Reportes, Ajustes) y abajo la tarjeta "Tu link de reservas" con Copiar y Ver QR. *(Ya aplicado. La tarjeta del negocio abre el menú de la cuenta: tu nombre, tu correo y «Cerrar sesión». El profesional ve solo «Mi agenda» y también la tarjeta del link, porque el link es público.)* |
| `MobileTabBar` | Panel celular (< 768 px) | 5 pestañas con icono y texto de 11,5 px y un botón flotante "+" de 60 px para nueva cita. *(Ya aplicado, menos el "+", que llega con la Agenda en la PR 6. Cada pestaña mide 44 px o más y la activa lleva además una pastilla detrás del icono, para no depender solo del color. El profesional no tiene barra: con una sola pestaña no sirve.)* |
| `MobileTopBar` | Panel celular (< 768 px) | Nombre del negocio (el logo de la app solo si todavía no hay negocio, para que el nombre quepa), «Compartir» de 44 px (abre el menú de compartir del celular con el link y, si no existe, lo copia) y un círculo con tus iniciales que abre el menú de la cuenta: «Tu cuenta», tu nombre, tu correo, «Ver el QR de tu página» y, aparte, «Cerrar sesión». *(28 dic: decisión de Juan; la maqueta no tenía dónde cerrar sesión.)* |
| `QrDialog` | Panel, Ajustes | El QR del link (siempre oscuro sobre blanco, para que la cámara lo lea), una frase de para qué sirve, el link para copiar y «Descargar imagen» (PNG de 1216 px). |
| `EmptyState` | Listas vacías | Icono, una frase que explica y un botón con la acción ("Agrega tu primer servicio"). |
| `PageHeader` | Todas las secciones | Título en Plus Jakarta 800 (22 px en celular, 28 px en escritorio), una frase de para qué sirve la sección y sus botones principales a la derecha. |

---

## 4. Pantallas

Para cada pantalla: maqueta de referencia, ruta, qué muestra, datos y criterios de aceptación. **Verifica cada endpoint contra el OpenAPI del backend (`drf-spectacular`) antes de usarlo.** Los marcados con ⚠️ probablemente no existen todavía y requieren trabajo de backend.

### 4.1 Acceso

**Entrar** — `mockups/Login.dc.html` — ruta `/login`
- Dos columnas que se apilan en celular: panel de marca en primary (logo, pill "Beta gratuita", titular, 3 beneficios con check y una tarjeta de ejemplo "Nueva reserva") y formulario (correo, contraseña con "Mostrar", "¿Olvidaste tu contraseña?", botón "Entrar", enlace "Créala gratis").
- API: `POST /api/auth/token/` (sesión con cookie httpOnly, como ya está implementado).
- Criterios: un error de credenciales muestra un mensaje genérico (sin revelar si el correo existe); el botón muestra carga; con Enter se envía.
- Implementado (PR 3, `components/auth/AuthLayout.tsx`):
  - En el celular el formulario va primero y el panel de marca debajo, sin la tarjeta de ejemplo: quien vuelve a entrar no tiene que bajar.
  - Los errores quedan escritos encima del botón (`FormProblem`), no en un aviso que desaparece, y dicen qué hacer.
  - El tercer beneficio dice «Te avisamos por correo de cada reserva nueva.»: los recordatorios al cliente todavía no existen (decisión de Juan, 28 dic 2026).
  - Desde una invitación no aparece «Créala gratis»: quien viene a unirse a un equipo no debe abrir otro negocio.

**Crear cuenta** — `mockups/Registro.dc.html` — ruta `/register`
- Mismo panel. Campos: nombre, correo y contraseña (con `PasswordRules` existente: "Mínimo 8 caracteres"), casilla obligatoria "Acepto los términos de uso y la política de tratamiento de datos", botón "Crear mi cuenta" y nota "Gratis durante la beta, sin tarjeta".
- API: `POST /api/users/register/`. Al terminar va a `/onboarding`.
- Criterios: no deja enviar sin aceptar los términos; se guarda la versión aceptada de la política ⚠️.
- Implementado (PR 3), con cambios que decidió Juan (28 dic 2026):
  - Un solo campo «Tu nombre». La app toma la primera palabra como nombre y el resto como apellido (`lib/names.ts`).
  - La casilla de términos llega en la semana 6, junto con el aviso de privacidad y la versión guardada.
  - Al terminar va a `/dashboard`; la PR 4 (onboarding) lo cambia a `/onboarding`.
  - El subtítulo dice «Solo necesitas tu nombre, tu correo y una contraseña.». La PR 4 vuelve a poner el de la maqueta («En 5 minutos tienes tu página de reservas lista.») cuando sea cierto.

### 4.2 Configuración guiada (onboarding)

**Paso 1 · Tu negocio** — `mockups/Onboarding.dc.html` — ruta `/onboarding`
- Barra superior: logo, `Stepper` (Tu negocio · Tu horario · Tu link) y "Terminar después".
- "Hola, {nombre}. ¿Qué tipo de negocio tienes?" + 6 plantillas en grilla de 3 (Barbería, Peluquería, Uñas, Spa y estética, Consultorio, Otro).
- Tarjeta "Tu negocio" (nombre, ciudad, WhatsApp) y tarjeta "Servicios para empezar" con los servicios de la plantilla y su precio editable en línea.
- API: `POST /api/businesses/` con `services` y `owner_attends`: el negocio, sus servicios y el dueño como profesional se crean en una sola petición (PR 4a), para que una señal débil nunca deje el negocio a medias. Si el nombre ya existe, el link queda numerado (`barberia-la-esquina-2`). Las plantillas viven en el frontend como JSON.
- Criterios: elegir otra plantilla reemplaza la lista de servicios sugeridos; "Otro" deja la lista vacía con "Agregar otro servicio".

**Paso 2 · Tu horario** — reutiliza `ScheduleEditor` (ver Equipo). Por defecto: lunes a sábado, 9:00 a. m. – 7:00 p. m.
- API: `PUT /api/appointments/professionals/{id}/schedules/` guarda la semana completa (los días que no van quedan cerrados), así guardar dos veces no duplica nada. Lo reusa el editor de horarios de Equipo.

**Paso 3 · Listo** — `mockups/OnboardingListo.dc.html` — ruta `/onboarding/listo`
- Check coral, "¡Tu página de reservas está lista!", tarjeta con el link y los botones "Copiar link" y "Compartir por WhatsApp" (`https://wa.me/?text=` con el link), "Lo que ya quedó listo" (3 checks con datos reales), "Siguiente paso: Invitar a mi equipo" y botón oscuro "Ir a mi agenda".
- Criterio de la semana 4: una persona nueva llega a su link público funcionando en menos de 5 minutos, cronometrado.

### 4.3 Panel del dueño

Todas usan `AppSidebar` en escritorio y `MobileTabBar` por debajo de 768 px.

**Agenda · día** — `mockups/Agenda.dc.html` — ruta `/dashboard`
- Cabecera "Hoy" + fecha larga ("Martes 22 de diciembre"), control Día/Semana, flechas y botón "Nueva cita".
- 4 `KpiCard`: Citas de hoy · Reservadas por el link (N de M) · Ingresos esperados · Espacios libres.
- Grilla: columna de horas + una columna por profesional (avatar, nombre, "N citas"); 64 px por hora; `AppointmentBlock` por cita, bloqueos rayados y `NowLine`.
- Al hacer clic en una cita se abre un panel lateral con acciones: Atendida, No llegó, Reprogramar, Cancelar y Notas.
- API: `GET /api/appointments/panel/?date=YYYY-MM-DD`, `PUT /api/appointments/panel/{id}/`, `POST /api/appointments/panel/manual/`. KPIs ⚠️ (calcular en el cliente o con un endpoint de resumen diario).
- Criterios: la fecha de "hoy" se calcula en la zona del negocio (nunca con `toISOString`); un profesional (staff) solo ve su columna.

**Agenda · semana** — `mockups/Semana.dc.html` — ruta `/dashboard?vista=semana`
- Rango ("21 – 27 de diciembre") y un resumen corto; filtro de profesionales con su color (`aria-pressed`).
- 7 columnas (hoy resaltado) divididas en un carril por profesional; 48 px por hora; bloques de 11,5 px con solo el nombre del cliente; días cerrados y bloqueos rayados con su motivo.
- API: ⚠️ rango de fechas en el panel (`?date_from=&date_to=`) y horarios de todos los profesionales.

**Servicios** — `mockups/Servicios.dc.html` — ruta `/dashboard/servicios`
- "Servicios" + "N servicios · tus clientes ven los activos en tu página de reservas" + "Nuevo servicio".
- Lista agrupada por categoría con `ServiceRow`. Panel lateral "Editar servicio": nombre, categoría, duración en chips (15/30/45/60/90), precio, "¿Quién lo hace?" (checkboxes con avatar), descripción para clientes, "Guardar cambios" y "Cancelar".
- API: `GET/POST /api/businesses/me/services/`, `PUT/DELETE /api/businesses/me/services/{id}/`; ⚠️ asignación de profesionales a un servicio (hoy se hace desde el profesional).
- Criterios: el interruptor oculta o muestra el servicio sin recargar (actualización optimista); el precio se formatea en COP sin decimales (`$35.000`).

**Equipo** — `mockups/Equipo.dc.html` — ruta `/dashboard/equipo`
- Grilla de `ProfessionalCard` + `InvitationCard` para las invitaciones pendientes, y el botón "Invitar profesional".
- Debajo: `ScheduleEditor` del profesional seleccionado ("Tus clientes solo ven horas dentro de este horario") y "Bloqueos próximos" con "Agregar bloqueo".
- API: `GET/POST /api/businesses/me/professionals/`, `GET/POST /api/businesses/me/invitations/`, `POST …/invitations/{id}/resend/`, horarios y bloqueos en `/api/appointments/professionals/{id}/…`.

**Reportes** — `mockups/Reportes.dc.html` — ruta `/dashboard/reportes`
- Selector Esta semana / Este mes / Elegir fechas y botón "Descargar".
- 4 KPIs (Ingresos de citas atendidas con su variación, Citas atendidas "de N agendadas", No llegaron con %, Reservadas por el link %).
- Gráfica de barras "Citas por día": el título dice el hallazgo ("El sábado es tu día más movido"), la barra mayor en primary y las demás en `#9CCBC3`.
- "Servicios más pedidos" (barras horizontales) y tabla "Por profesional" (Atendidas, Ingresos, No llegaron).
- API: `GET /api/appointments/reports/?date_from=&date_to=`; ⚠️ desglose por día, por profesional con ingresos, variación contra el periodo anterior y origen de la reserva (link o manual; requiere un campo `source` en la cita).

**Ajustes** — `mockups/Ajustes.dc.html` — ruta `/dashboard/ajustes`
- 4 tarjetas en grilla de 2 columnas:
  - **Tu negocio:** logo, nombre, dirección, ciudad y WhatsApp.
  - **Página de reservas:** link `agenda.co/{slug}` editable, color de la página en 5 muestras y QR descargable.
  - **Reglas de reserva:** anticipación mínima, reservar hasta N días, cancelar gratis hasta, tiempo entre citas.
  - **Avisos:** reserva nueva en el celular, agenda de mañana por correo, recordatorio al cliente y aviso cuando un cliente cancela.
- Botones "Ver mi página" y "Guardar cambios".
- API: `GET/PUT /api/businesses/me/`; ⚠️ campos nuevos: `brand_color`, `whatsapp`, `city`, reglas de reserva y preferencias de aviso. El backend debe aplicar las reglas al calcular espacios y al crear citas.

**Panel en celular** — `mockups/Movil.dc.html` — mismo `/dashboard` por debajo de 768 px
- Saludo + fecha, `NewBookingToast`, tira de días, chips de resumen ("4 citas tuyas hoy", "$140.000 esperados") y una lista cronológica con el marcador "AHORA".
- La cita en curso muestra "Atendida" y "No llegó" en línea. Botón flotante "+" y `MobileTabBar`.
- Criterio: crear, mover y completar una cita funciona a 375 px sin zoom.

### 4.4 Reserva pública (cliente, sin cuenta)

Ruta base `/book/:slug`. Todo el flujo usa `--brand` del negocio, `BusinessHeader`, `StepProgress` y `StickyCTA`. Pensado primero para 375–390 px.

| Paso | Maqueta | Ruta | Contenido | API |
| --- | --- | --- | --- | --- |
| 1 · Servicio | `mockups/Servicio.dc.html` | `/book/:slug` | "¿Qué te vas a hacer?", chips de categoría (se pasan a otra línea si no caben), tarjetas de servicio con radio visual; el más pedido lleva "El más pedido". CTA "Continuar · {servicio}". | `GET /api/appointments/public/{slug}/` |
| 2 · Hora | `mockups/Booking.dc.html` | `/book/:slug/hora` | Servicio elegido con "Cambiar", "¿Con quién?" (Cualquiera + profesionales), `DayPicker`, horas agrupadas en Mañana/Tarde. CTA "Continuar · mar 22 dic, 10:30 a. m." y nota "Sin crear cuenta · Puedes cancelar gratis". | endpoint de espacios libres ⚠️ (verificar la ruta actual) |
| 3 · Tus datos | `mockups/Datos.dc.html` | `/book/:slug/datos` | Resumen con "Cambiar", nombre, celular (`type=tel`), correo ("Aquí te llega la confirmación y el recordatorio"), nota opcional y casilla obligatoria de autorización de datos. CTA "Confirmar reserva". Cloudflare Turnstile antes de enviar. | `POST /api/appointments/public/{slug}/book/` (⚠️ correo del cliente y registro de la autorización) |
| Confirmación | `mockups/Confirm.dc.html` | `/book/:slug/cita/:token` | Check coral con "pop", "¡Listo, {nombre}! Tu cita quedó agendada", tarjeta de resumen, "Agregar a mi calendario" (.ics + Google Calendar), "Escribirle al negocio" (wa.me con mensaje prellenado), aviso de recordatorio y enlaces "Reprogramar" y "Cancelar cita". | ⚠️ enlace firmado para ver, cancelar y reprogramar |

Criterios de la semana 6: reservar toma 3 pasos o menos; Lighthouse móvil ≥ 90 en rendimiento y accesibilidad; la selección sobrevive a recargar la página (guárdala en la URL con query params).

---

## 5. Textos y formato

- Tono: tú, cercano, colombiano neutro. Verbos de acción en los botones ("Reservar cita", "Guardar cambios", "Invitar profesional").
- **Glosario obligatorio:** "hora" (nunca "slot"), "cita" (nunca "appointment"), "No llegó" (nunca "no show"), "link" o "enlace", "profesional", "equipo", "negocio".
- Fechas: `Intl.DateTimeFormat('es-CO', { timeZone: business.timezone })`. Corta: "mar 22 dic, 10:30 a. m."; larga: "Martes 22 de diciembre".
- Dinero: `Intl.NumberFormat('es-CO', { style: 'currency', currency: 'COP', maximumFractionDigits: 0 })` → `$35.000`.
- Duraciones: "30 min", "1 h 30 min".
- Errores: qué pasó y cómo seguir ("Esa hora se acaba de ocupar. Elige otra, por favor.").

## 6. Accesibilidad y responsive

- WCAG AA: contraste ≥ 4,5:1 en texto (los grises de la sección 2.1 ya cumplen sobre crema y blanco), foco visible con anillo primary de 2 px, todo usable con teclado.
- Elementos reales: `<button>`, `<a href>`, `<label>` + `<input>`; nada de `onClick` en un `div`. Botones de solo icono con `aria-label`.
- Selecciones con `aria-pressed`, pasos con `aria-current="step"`, toasts con `role="status"`.
- Botón de enviar mientras espera («Entrando…»): `aria-disabled`, no `disabled`, y el formulario ignora el segundo envío. Un botón `disabled` pierde el foco y quien usa el teclado vuelve al inicio de la página.
- Errores de un formulario: los de un campo, debajo del campo; los demás, escritos encima del botón con `FormProblem` (`role="alert"`). No en un toast que desaparece.
- Puntos de quiebre: < 768 px usa `MobileTabBar` y paneles a pantalla completa; ≥ 768 px usa sidebar; ≥ 1280 px usa los paneles laterales (editar servicio, detalle de cita).
- Grillas anchas (agenda, tablas) dentro de un contenedor con `overflow-x: auto`.

---

## 7. Plan de integración

Un PR por fila, desde `develop`, usando `/nueva-feature`. Cada PR incluye capturas a 375 px y 1440 px, y pasa `code-reviewer` y `ux-reviewer` (y `security-reviewer` si toca auth o datos personales).

| # | PR | Alcance | Criterio de aceptación |
| --- | --- | --- | --- |
| 1 | `feature/design-tokens` | `index.css` de la sección 2.7, fuentes, `Button` con variantes, `StatusBadge`, `Field`, `Switch`, `ChoiceChip`, `KpiCard` | Una página interna `/dev/ui` (solo en desarrollo) muestra todos los componentes en modo claro y oscuro, idénticos a `mockups/Main.dc.html` |
| 2 | `feature/app-shell` | `AppSidebar`, `MobileTabBar`, rutas del panel, `EmptyState` | Navegar entre las 5 secciones funciona en escritorio y celular |
| 3 | `feature/auth-screens` | Entrar y Crear cuenta | Flujo completo registro → onboarding con la sesión actual |
| 4 | `feature/onboarding` | Pasos 1–3 | Link público funcionando en < 5 min, cronometrado |
| 5 | `feature/services-team-ui` | Servicios y Equipo (incluye `ScheduleEditor`) | CRUD completo y aislamiento por negocio sin regresiones |
| 6 | `feature/agenda-ui` | Agenda día, semana y celular, panel de detalle, `NowLine`, toast | Crear, mover y completar una cita a 375 px sin zoom |
| 7 | `feature/public-booking-ui` | Reserva pública pasos 1–3 + confirmación | 3 pasos o menos, Lighthouse móvil ≥ 90 |
| 8 | `feature/settings-reports-ui` | Ajustes y Reportes | Las reglas de reserva cambian los espacios que ve el cliente |

Los ⚠️ de backend se resuelven en el PR que los necesita o en uno previo, con pruebas.

## 8. Prompt sugerido para empezar

> Lee `CLAUDE.md` y `docs/design/DESIGN.md`. Vamos con el PR 1 del plan de integración (`feature/design-tokens`).
> Usa el subagente `architect` para proponer el plan, muéstramelo antes de tocar código y luego implementa
> con `frontend-dev`. Compara el resultado con `docs/design/mockups/Main.dc.html`.
