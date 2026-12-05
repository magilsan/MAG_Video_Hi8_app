# 📼 MAG-Restauración Hi8 · FFmpeg + IA (Apple Silicon)

Restaura vídeos digitalizados de cintas Hi8 en un Mac con chip M: limpia el ruido,
mejora el color, corrige la forma de la imagen a 4:3, quita el temblor de la cámara,
reduce el soplido del audio y mejora la nitidez con IA (Real-ESRGAN) usando la GPU.

## Requisitos (solo la primera vez)
- Mac con Apple Silicon (M1, M2, M3…)
- [Homebrew](https://brew.sh) con FFmpeg: `brew install ffmpeg`
- [uv](https://docs.astral.sh/uv/): `curl -LsSf https://astral.sh/uv/install.sh | sh`
- Instalar las librerías del proyecto:
  ```bash
  cd ~/Documents/MAG_Video_Hi8_app && uv sync
  ```

## Abrir la aplicación
- **Doble clic** en `MAG-Restauracion Hi8.command` (en el Escritorio) o en
  `Abrir MAG-Restauracion Hi8.command` (en la carpeta del proyecto).
- O desde la terminal:
  ```bash
  cd ~/Documents/MAG_Video_Hi8_app && uv run hi8_app.py
  ```

Se abre en el navegador (`http://127.0.0.1:7860`). Deja abierta la ventana de Terminal
mientras uses la app; para cerrarla, pulsa **Ctrl+C** en ella.

## Flujo de trabajo recomendado
1. Escribe la ruta del vídeo en **«rutas locales»** (mejor que arrastrarlo: no copia 4 GB).
2. Pulsa **🪄 Sugerir ajustes**: en unos segundos analiza la cinta, rellena los controles
   y explica por qué ha elegido cada valor.
3. Elige un minuto con movimiento y pulsa **▶ Generar Preview (15s)**.
4. Retoca los controles y repite el preview hasta que te guste.
5. Guarda los ajustes con **💾 Guardar perfil** (ej. «Boda 1994»).
6. Pulsa **⚙ Procesar Vídeo(s) Completo(s)**. Al terminar llega un aviso de macOS.

## Controles
| Control | Qué hace | Valor inicial |
|---|---|---|
| denoise | Reducción de ruido de imagen (hqdn3d). Mucho = aspecto de cera | 4 |
| contrast / brightness / saturation | Contraste, brillo y color (eq) | 1.05 / 0.01 / 1.15 |
| sharpen | Enfoque (unsharp). 0 = desactivado | 0.6 |
| ai_blend | Cuánto se mezcla la IA con la imagen clásica. 0 = sin IA (mucho más rápido) | 0.6 |
| force_deint | Desentrelazar aunque el vídeo diga que es progresivo | no |
| bitrate | Calidad/tamaño del vídeo final | 12M |
| crop_bottom | Recorta la franja de ruido inferior típica de Hi8 (px) | 0 |
| chroma_shift | Mueve el color a izquierda/derecha para alinearlo con la imagen | 0 |
| Resolución de la IA | 540 = calidad · 360 = el doble de rápido | 540 |
| Formato del vídeo final | H.264 (compatible) o HEVC (mitad de tamaño) | H.264 |
| stabilize | Quita el temblor de cámara. 15 suave · 30 normal · 60 fuerte | 0 |
| audio_denoise | Quita el soplido del audio (dB). 0 = audio original intacto | 0 |
| auto_wb | Balance de blancos automático: quita dominantes amarillas/azules. 0.5 recomendado | 0 |
| normalize_audio | Iguala el volumen de todas las cintas a −16 LUFS (se mide la cinta entera) | no |

Opciones de procesado:
- **Copiar al Mac antes de procesar**: los vídeos de discos externos se copian primero
  al Mac (más fiable) y la copia se borra al terminar.
- **⏹ Cancelar**: detiene el proceso y borra el archivo a medio hacer.

## Tiempos orientativos (M3, cinta de 57 min)
| Modo | Tiempo aprox. |
|---|---|
| IA a 540 | ~7,5 h |
| IA a 360 | ~3,5 h |
| Sin IA | mucho menos |

Los resultados se guardan por defecto en `~/Desktop/Videos HI8/restaurados/`.

## Guardar un fotograma
En la sección **📸 Guardar un fotograma**: escribe la posición (`hh:mm:ss`), elige
**Original (4:3)** o **Restaurado (ajustes actuales)** y pulsa el botón. Se guarda como JPG
con el nombre de la cinta y la posición, por ejemplo `21-261123_115131_00h10m00s.jpg`,
en `~/Desktop/Videos HI8/fotogramas/` (o la carpeta que indiques).

## Archivos del proyecto
| Archivo | Qué contiene |
|---|---|
| `hi8_app.py` | La interfaz web (Gradio) |
| `hi8_engine.py` | El motor: análisis, filtros FFmpeg, IA y codificación |
| `hi8_stabilizer.py` | La estabilización de imagen (OpenCV) |
| `hi8_color.py` | El balance de blancos automático |
| `hi8_suggest.py` | El botón «Sugerir ajustes» |
| `hi8_restore.py` | Versión de línea de comandos, solo FFmpeg (sin IA) |
| `perfiles/` | Perfiles de ajustes guardados (archivos JSON) |
| `tests/` | Tests automáticos (`uv run pytest`) |

## Instalar en otro Mac (como aplicación)
1. En este Mac, crea la app: `zsh mac_app/empaquetar.sh`. Se genera
   `dist/MAG Restauracion Hi8.zip` (unos 150 KB).
2. Pásalo al otro Mac (AirDrop, USB, correo…), haz doble clic en el .zip y arrastra
   **MAG Restauracion Hi8** a la carpeta **Aplicaciones**.
3. **La primera vez**, macOS la bloquea porque no está firmada por un desarrollador de Apple:
   - Doble clic en la app → aparece un aviso → pulsa **Aceptar** (o «Hecho»).
   - Abre **Ajustes del Sistema → Privacidad y seguridad**, baja hasta el final y pulsa
     **Abrir igualmente** junto a «MAG Restauracion Hi8». Pide la contraseña del Mac.
   - Si pregunta «MAG Restauracion Hi8 quiere controlar Terminal», pulsa **Permitir**.
4. Se abre una ventana de Terminal que instala lo necesario (solo la primera vez):
   uv, FFmpeg si falta (con Homebrew, pide confirmación y contraseña) y Python con sus
   librerías (~1 GB). Después se abre la app en el navegador.
5. Las siguientes veces arranca en unos segundos y funciona sin internet
   (salvo la primera vez que se use la IA, que descarga el modelo de 5 MB).

Los perfiles y el entorno de Python del otro Mac se guardan en
`~/Library/Application Support/MAG-Restauracion-Hi8/`, así que se conservan al actualizar la
app. Para actualizarla, repite los pasos 1 y 2 y reemplaza la app en Aplicaciones.

## Versión de línea de comandos (sin IA)
```bash
uv run hi8_restore.py "ruta/al/video.mp4" --preview --start 10
```
