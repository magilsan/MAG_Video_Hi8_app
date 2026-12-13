#!/bin/zsh
# Arranque de la app empaquetada. Se ejecuta en una ventana de Terminal.
# La primera vez instala lo que falte (uv, FFmpeg, Python y librerías); después arranca directo.

APP_DIR="${0:A:h}/app"                                    # código del programa, dentro del .app
DATA="$HOME/Library/Application Support/MAG-Restauracion-Hi8"   # datos del usuario, fuera del .app

export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"
export UV_PROJECT_ENVIRONMENT="$DATA/venv"     # el entorno de Python vive fuera del .app
export HI8_PROFILES_DIR="$DATA/perfiles"       # y los perfiles también: sobreviven a actualizaciones
export PYTHONPYCACHEPREFIX="$DATA/pycache"     # la caché .pyc fuera del .app: escribir dentro rompe su firma

clear
echo "📼 MAG-Restauración Hi8"
echo "────────────────────────────────────────────"

pausa_y_salir() {
    echo ""
    echo "❌ $1"
    echo "Pulsa Enter para cerrar."
    read
    exit 1
}

# Perfiles de serie ('Por defecto', 'MiniDV'…): se copian los que falten.
# cp -n = no sobrescribir: si el usuario cambió uno, se respeta su versión.
mkdir -p "$HI8_PROFILES_DIR"
cp -n "$APP_DIR"/perfiles/*.json "$HI8_PROFILES_DIR"/ 2>/dev/null

# 1. uv (gestor de Python). Se instala en ~/.local/bin, sin contraseña.
if ! command -v uv >/dev/null; then
    echo "▶ Instalando uv (gestor de Python)…"
    curl -LsSf https://astral.sh/uv/install.sh | sh || pausa_y_salir "No se pudo instalar uv. ¿Hay conexión a internet?"
fi

# 2. FFmpeg (procesa el vídeo). Se instala con Homebrew, con permiso del usuario.
if ! command -v ffmpeg >/dev/null; then
    echo ""
    echo "Falta FFmpeg, el programa que lee y escribe los vídeos."
    echo "Se instalará con Homebrew (el instalador de programas más usado en Mac)."
    if ! command -v brew >/dev/null; then
        echo "Homebrew tampoco está instalado: se instalará primero."
        echo "Te pedirá la contraseña de este Mac y puede tardar 10-20 minutos."
    fi
    echo ""
    echo "Pulsa Enter para continuar, o cierra esta ventana para cancelar."
    read
    if ! command -v brew >/dev/null; then
        /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)" \
            || pausa_y_salir "No se pudo instalar Homebrew."
        eval "$(/opt/homebrew/bin/brew shellenv)"
    fi
    brew install ffmpeg || pausa_y_salir "No se pudo instalar FFmpeg."
fi

# 3. Python y librerías (la primera vez descarga ~1 GB; luego no tarda nada)
if [[ ! -d "$UV_PROJECT_ENVIRONMENT" ]]; then
    echo ""
    echo "▶ Primera vez: descargando Python y librerías (~1 GB). Puede tardar unos minutos…"
fi
cd "$APP_DIR" || pausa_y_salir "No se encuentra el código de la app."
uv sync --frozen --no-dev --quiet || pausa_y_salir "No se pudieron instalar las librerías. ¿Hay conexión a internet?"

echo ""
echo "✅ Abriendo la app en el navegador…"
echo "   Deja esta ventana abierta mientras la uses. Para cerrar la app: Ctrl+C o cierra la ventana."
echo ""
uv run --frozen --no-dev hi8_app.py
