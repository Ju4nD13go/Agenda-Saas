---
name: auditoria-seguridad
description: Ejecuta una auditoría de seguridad y privacidad completa del repo o de un diff. Úsalo antes de cada release, después de cambios de auth/permisos o cuando Juan pida revisar la seguridad.
---

# Auditoría de seguridad

Argumento opcional: rama o rango de commits. Sin argumento, se audita todo el repo.

1. Recolecta contexto: `git log --oneline -20`, estructura del backend y del frontend, dependencias.
2. Corre auditorías de dependencias si están disponibles: `uv run pip-audit` y `npm audit --omit=dev`.
3. Busca secretos en el árbol y en el historial (`git log -p` filtrando por `SECRET`, `KEY`, `PASSWORD`, `TOKEN`).
   Nunca imprimas el valor completo de un secreto encontrado: muestra solo el archivo y los primeros 4 caracteres.
4. Delega la revisión en el subagente `security-reviewer`, pasándole el alcance.
5. Entrega a Juan la tabla de hallazgos ordenada por gravedad y una lista de tareas para corregirlos,
   indicando cuáles bloquean el próximo release.
