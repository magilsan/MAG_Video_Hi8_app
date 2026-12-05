# 📼 MAG-Restauración Hi8 · FFmpeg + IA (Apple Silicon)

Restaura vídeos digitalizados de cintas Hi8: desentrelazado, reducción de ruido, color,
corrección a 4:3 y mejora con IA (Real-ESRGAN) usando la GPU del chip M3.

## Requisitos
- Mac con Apple Silicon
- [Homebrew](https://brew.sh) con `ffmpeg`: `brew install ffmpeg`
- [uv](https://docs.astral.sh/uv/): `curl -LsSf https://astral.sh/uv/install.sh | sh`

## Uso
```bash
cd ~/Documents/MAG_Video_Hi8_app
uv sync              # instala las librerías (solo la primera vez o tras cambios)
uv run hi8_app.py    # abre la aplicación en el navegador
```

Versión de línea de comandos (sin IA):
```bash
uv run hi8_restore.py "ruta/al/video.mp4" --preview --start 10
```
