---
name: checkpoint-semanal
description: Compara el trabajo de la semana con los criterios de aceptación del plan maestro y produce el reporte del checkpoint. Úsalo al cierre de cada semana o cuando Juan pregunte cómo va el plan.
---

# Checkpoint semanal

Argumento: número de semana del roadmap (1–10).

1. Pide a Juan los criterios de aceptación de esa semana si no están en el contexto
   (están en el doc "Agenda SaaS — Plan maestro").
2. Revisa lo hecho: `git log develop --since="8 days ago" --oneline`, PRs cerrados (`gh pr list --state merged`),
   issues abiertos.
3. Verifica cada criterio **ejecutando** lo necesario (pruebas, build, comandos del README en un clon limpio,
   mediciones). Un criterio sin evidencia cuenta como no cumplido.
4. Reporte en este formato:
   - Tabla: Criterio · Estado (Cumplido / Parcial / No cumplido) · Evidencia.
   - Qué se hizo además de lo planeado.
   - Bloqueos y riesgos nuevos.
   - Recomendación: avanzar a la semana siguiente o cerrar pendientes primero.
   - Propuesta de issues para la próxima semana.
5. Si todo está cumplido, sugiere el merge de `develop` a `main` con `/release`.
