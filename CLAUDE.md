# MAG-Restauración Hi8

Aplicación local para restaurar vídeos digitalizados de cintas Hi8 en un Mac con Apple Silicon (M3).

## Archivos
- `hi8_engine.py` — motor: análisis (ffprobe), fase 1 FFmpeg, fase 2 IA (Real-ESRGAN en MPS), pipes y codificación.
- `hi8_stabilizer.py` — estabilización de imagen en dos pasadas con OpenCV (el FFmpeg de Homebrew no trae vidstab).
- `hi8_app.py` — interfaz web Gradio.
- `hi8_restore.py` — versión de línea de comandos, solo FFmpeg (sin IA).
- Dependencias gestionadas con **uv** (`pyproject.toml` + `uv.lock`). Nunca usar pip.

## Comandos
- Instalar/actualizar entorno: `uv sync`
- Lanzar la app: `uv run hi8_app.py`
- Añadir una librería: `uv add <paquete>`

## Forma de trabajar (obligatorio)
1. **Idioma**: todas las explicaciones y mensajes de commit en español.
2. **El usuario está aprendiendo a programar**: explicar cada cambio — qué se cambia, por qué, y el concepto de programación que hay detrás — de forma clara y sin dar por sabido nada.
3. **No perder nunca código**:
   - Antes de empezar un cambio, comprobar `git status`; si hay cambios sin guardar, hacer commit primero.
   - Cada vez que algo funcione (probado de verdad), hacer **commit y push** inmediatamente.
   - Cambios pequeños y frecuentes; nunca acumular mucho trabajo sin commit.
   - Prohibido `git push --force`, `git reset --hard` o borrar ramas sin pedir permiso explícito.
4. **Commits didácticos** en español: título corto en imperativo (ej. «Añade recorte del ruido inferior»), y en el cuerpo explicar qué cambia, por qué, y qué concepto se aprende.
5. Probar antes de hacer commit: como mínimo `uv run python -c "import hi8_app"` y, si se toca el motor, un preview corto de un vídeo real.
6. Los vídeos (`*.mp4`) y el modelo (`*.pth`) nunca van al repositorio (ver `.gitignore`).
