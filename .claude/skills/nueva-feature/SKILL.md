---
name: nueva-feature
description: Lleva una funcionalidad de la idea a un PR listo con diseño, pruebas primero, implementación y revisiones de código y seguridad. Úsalo cuando Juan pida construir algo nuevo en Agenda SaaS.
---

# Nueva funcionalidad

Argumento: descripción de la funcionalidad o número de issue de GitHub.

1. **Entender.** Si hay issue, léelo (`gh issue view <n>`). Confirma con Juan los criterios de aceptación
   si no están escritos. Pregunta en lugar de asumir.
2. **Rama.** Desde `develop` actualizado: `git switch develop && git pull && git switch -c feature/<nombre-corto>`.
3. **Diseñar.** Delega en el subagente `architect`. Muestra el plan a Juan y espera su visto bueno
   antes de escribir código.
4. **Pruebas primero.** Con `qa-engineer` o `backend-dev`, escribe las pruebas de los criterios y casos
   límite. Confirma que fallan.
5. **Implementar.** `backend-dev` y/o `frontend-dev`, en pasos pequeños, corriendo pruebas en cada paso.
6. **Revisar.** En paralelo: `code-reviewer` sobre el diff, y `security-reviewer` si toca auth, permisos,
   endpoints públicos o datos personales. Si hay pantallas, también `ux-reviewer`.
   Corrige todos los hallazgos bloqueantes e importantes.
7. **Verificar.** Corre todo: pruebas backend, lint, pruebas y build del frontend. Prueba manual a 375 px
   si hay UI. No digas que está listo sin haber visto los comandos en verde.
8. **PR.** Commits convencionales. Abre el PR a `develop` con `gh pr create`: resumen, criterios cumplidos,
   cómo probarlo, capturas si hay UI. Pide permiso a Juan antes de hacer push.
