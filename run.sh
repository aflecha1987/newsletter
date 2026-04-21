#!/usr/bin/env bash
set -e

# Instala dependencias si no existen
if ! python3 -c "import flask" 2>/dev/null; then
  echo "Instalando dependencias…"
  pip install -r requirements.txt
fi

# Copia .env si no existe
if [ ! -f .env ]; then
  cp .env.example .env
  echo "Archivo .env creado. Edítalo con tus credenciales antes de continuar."
fi

python3 app.py
