---
name: release
description: Lista de verificación para pasar develop a main y desplegar. Úsalo al cierre de un checkpoint semanal aprobado o antes de cualquier despliegue a producción.
---

# Release

1. Confirma que `develop` está al día y que CI está en verde (`gh run list --branch develop -L 3`).
2. Corre localmente la suite completa: pruebas backend, lint, pruebas y build del frontend, Playwright.
3. Revisa migraciones pendientes (`uv run python manage.py makemigrations --check --dry-run`) y si alguna
   es irreversible o pesada. Si lo es, avisa a Juan antes de seguir.
4. Ejecuta `/auditoria-seguridad` sobre `main..develop`. Cualquier hallazgo Crítico o Alto bloquea el release.
5. Redacta las notas del release (qué cambió para los negocios, en lenguaje simple) y la entrada del CHANGELOG.
6. Con permiso de Juan: abre el PR `develop` → `main`, y tras el merge verifica el despliegue
   (salud de la API, página pública de reserva, Sentry sin errores nuevos en 15 minutos).
7. Si algo falla en producción, propone revertir primero y diagnosticar después.
