#!/usr/bin/env bash
# Formatea automáticamente el archivo que Claude acaba de editar.
# Recibe por stdin el JSON del evento PostToolUse. Nunca bloquea: si algo falla, sale con 0.
set -u
file=$(python3 -c 'import json,sys; print(json.load(sys.stdin).get("tool_input",{}).get("file_path",""))' 2>/dev/null)
[ -z "$file" ] || [ ! -f "$file" ] && exit 0
root="${CLAUDE_PROJECT_DIR:-.}"

case "$file" in
  *.py)
    # Format only. `ruff check --fix` here deleted imports that a later edit was about to use;
    # lint fixes run in pre-commit and CI instead.
    (cd "$root/backend" 2>/dev/null && uv run ruff format "$file" >/dev/null 2>&1) || true
    ;;
  *.ts|*.tsx|*.js|*.jsx|*.css|*.json|*.md)
    case "$file" in
      "$root"/frontend/*) (cd "$root/frontend" && npx --no-install prettier --write "$file" >/dev/null 2>&1) || true ;;
    esac
    ;;
esac
exit 0
