#!/bin/zsh
# Doble clic en este archivo (o en su acceso directo del Escritorio) para abrir la app.
# Se abre una ventana de Terminal: déjala abierta mientras uses la app.
# Para cerrar la app, pulsa Ctrl+C en esa ventana (o ciérrala).

# ${0:A:h} = carpeta real de este archivo, aunque se abra desde un acceso directo
cd "${0:A:h}" || exit 1

# Asegurar que se encuentran uv (~/.local/bin) y ffmpeg (Homebrew)
export PATH="$HOME/.local/bin:/opt/homebrew/bin:$PATH"

echo "📼 Abriendo MAG-Restauración Hi8… (el navegador se abrirá solo)"
uv run hi8_app.py
