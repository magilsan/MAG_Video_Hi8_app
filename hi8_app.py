"""Interfaz web local (Gradio) para restaurar vídeos Hi8.  Ejecutar: python hi8_app.py"""
import errno
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import traceback
from pathlib import Path

import gradio as gr

import hi8_engine as eng
import hi8_manual
import hi8_suggest

DEFAULT_OUT = Path.home() / "Desktop" / "Videos HI8" / "restaurados"
FRAMES_DIR = Path.home() / "Desktop" / "Videos HI8" / "fotogramas"
PREVIEW_DIR = Path(tempfile.gettempdir()) / "hi8_previews"
PREVIEW_SECONDS = 15
COPY_DIR = Path.home() / ".cache" / "hi8" / "copias"
FREE_MARGIN = 10 * 1024**3   # dejar siempre 10 GB libres en el Mac
# Como app empaquetada, los perfiles se guardan fuera del .app (ver mac_app/arrancar.sh)
PROFILES_DIR = Path(os.environ.get("HI8_PROFILES_DIR", Path(__file__).parent / "perfiles"))
# Nombres de los controles, en el mismo orden que la lista 'controls' de la interfaz
CONTROL_NAMES = ["denoise", "contrast", "brightness", "saturation", "sharpen", "ai_blend",
                 "force_deint", "bitrate", "crop_bottom", "chroma_shift", "ai_res", "codec",
                 "stabilize", "audio_denoise", "auto_wb", "normalize_audio", "auto_exposure", "aspect"]
_enhancer = None
STOP = threading.Event()    # botón «Cancelar»: tira lo que lleva el vídeo en curso
PAUSE = threading.Event()   # botón «Pausar»: guarda lo hecho para seguir otro día
# Texto del panel de progreso. Lo escribe el proceso y la página lo pide cada 2 s
# (gr.Timer): así se ve aunque la conexión se corte o se recargue la página.
LIVE = {"text": ""}
# Datos que sobreviven a cerrar la app (los mismos que usa la app empaquetada)
DATA_DIR = Path(os.environ.get("HI8_DATA_DIR",
                               Path.home() / "Library" / "Application Support" / "MAG-Restauracion-Hi8"))
SESSION_FILE = DATA_DIR / "ultima_sesion.json"   # carpetas y ajustes de la última vez
# Registro de lo que se procesa y de los errores. ~/Library/Logs es el sitio estándar de
# macOS: también se puede leer con la app «Consola».
LOG_FILE = Path.home() / "Library" / "Logs" / "MAG-Restauracion-Hi8" / "registro.txt"
LOG_MAX = 5 * 1024**2      # al pasar de 5 MB, el registro se guarda como «anterior» y empieza otro
DISK_WAIT = 15 * 60        # segundos que se espera a que vuelva un disco desconectado
DISK_POLL = 5              # cada cuántos segundos se mira si ha vuelto
DISK_RETRIES = 3           # cortes por vídeo que se aguantan antes de rendirse


def log(message: str) -> None:
    """Apunta una línea en el registro, con fecha y hora. Nunca hace fallar a la app."""
    try:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        if LOG_FILE.exists() and LOG_FILE.stat().st_size > LOG_MAX:
            LOG_FILE.replace(LOG_FILE.with_name("registro.anterior.txt"))
        with LOG_FILE.open("a") as f:
            f.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {message}\n")
    except OSError:
        pass


def open_log() -> None:
    """Botón «Ver registro»: lo abre en TextEdit."""
    log("Registro abierto desde la app")   # así el archivo existe seguro
    subprocess.run(["open", "-e", str(LOG_FILE)], check=False)


def recall() -> dict:
    """Lo guardado la última vez ({} si no hay nada o el archivo está estropeado)."""
    try:
        return json.loads(SESSION_FILE.read_text())
    except (OSError, ValueError):
        return {}


def remember(**values) -> None:
    """Guarda lo último que se ha elegido, para ponerlo al abrir la app otra vez."""
    try:
        SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
        SESSION_FILE.write_text(json.dumps({**recall(), **values}, indent=2, ensure_ascii=False))
    except OSError:
        pass


def notify(message: str) -> None:
    """Muestra una notificación de macOS con sonido (no falla si no se puede)."""
    script = ['-e', 'on run argv',
              '-e', 'display notification (item 1 of argv) with title "MAG-Restauración Hi8" '
                    'sound name "Glass"',
              '-e', 'end run']
    subprocess.run(["osascript", *script, message], check=False)


def is_external(path: Path) -> bool:
    """En macOS los discos externos (USB, tarjetas) se montan dentro de /Volumes."""
    return path.resolve().parts[1:2] == ("Volumes",)


def copy_local(src: Path, progress, label: str) -> Path:
    """Copia el vídeo al disco interno por trozos, mostrando el avance."""
    COPY_DIR.mkdir(parents=True, exist_ok=True)
    size = src.stat().st_size
    if shutil.disk_usage(COPY_DIR).free < size + FREE_MARGIN:
        raise gr.Error(f"No hay espacio en el Mac para copiar {src.name}. "
                       "Desmarca 'Copiar al Mac' o libera espacio.")
    dst = COPY_DIR / src.name
    done = 0
    try:
        with open(src, "rb") as fin, open(dst, "wb") as fout:
            while chunk := fin.read(16 * 1024 * 1024):  # trozos de 16 MB
                if STOP.is_set():
                    raise eng.Cancelled()
                if PAUSE.is_set():
                    raise eng.Paused()
                fout.write(chunk)
                done += len(chunk)
                progress(0, desc=f"{label} Copiando {src.name} al Mac… {done * 100 // size}%")
    except BaseException:
        dst.unlink(missing_ok=True)   # no dejar una copia a medias ocupando sitio
        raise
    return dst


def list_profiles() -> list[str]:
    return sorted(f.stem for f in PROFILES_DIR.glob("*.json"))


def save_profile(name, *values):
    name = re.sub(r"[^\w \-]", "", str(name))  # solo letras, números, espacio, - y _
    name = re.sub(r"\s+", " ", name).strip()     # sin espacios repetidos
    if not name:
        raise gr.Error("Escribe un nombre para el perfil")
    PROFILES_DIR.mkdir(exist_ok=True)
    data = dict(zip(CONTROL_NAMES, values))
    (PROFILES_DIR / f"{name}.json").write_text(json.dumps(data, indent=2, ensure_ascii=False))
    gr.Info(f"Perfil «{name}» guardado")
    return gr.update(choices=list_profiles(), value=name)


def load_profile(name):
    path = PROFILES_DIR / f"{name}.json"
    if not name or not path.exists():
        return [gr.update() for _ in CONTROL_NAMES]
    data = json.loads(path.read_text())
    # gr.update() sin valor = "deja este control como está" (por si falta en el perfil)
    return [data[n] if n in data else gr.update() for n in CONTROL_NAMES]


def get_enhancer():
    global _enhancer
    if _enhancer is None:
        _enhancer = eng.AIEnhancer()
    return _enhancer


PICKER_SCRIPT = """
activate
set elegidos to choose file with prompt "Elige los vídeos (MP4, DV, MOV, AVI…)" of type {"public.movie"} ¬
    default location (path to desktop folder) with multiple selections allowed
set texto to ""
repeat with f in elegidos
    set texto to texto & POSIX path of f & linefeed
end repeat
return texto
"""


def choose_videos(paths):
    """Abre el selector de archivos de macOS y añade las rutas elegidas al cuadro de texto.
    No se copia nada: el programa lee los vídeos directamente desde donde están.
    (Arrastrarlos al navegador, en cambio, crea una copia entera de cada uno.)"""
    r = subprocess.run(["osascript", "-e", PICKER_SCRIPT], capture_output=True, text=True)
    if r.returncode != 0:  # el usuario pulsó Cancelar
        return gr.update()
    lines = [l for l in (paths or "").splitlines() if l.strip()]
    lines += [l for l in r.stdout.splitlines() if l.strip() and l not in lines]
    return "\n".join(lines)


FOLDER_SCRIPT = """
on run argv
    activate
    try
        set inicio to POSIX file (item 1 of argv) as alias
    on error
        set inicio to path to desktop folder
    end try
    return POSIX path of (choose folder with prompt "Elige la carpeta" default location inicio)
end run
"""


def choose_folder(current):
    """Abre la ventana de macOS para elegir una carpeta, empezando en la que ya estaba.
    Así no hay que escribir ni pegar la ruta (ni pelearse con comillas)."""
    start = clean_path(current) or DEFAULT_OUT
    r = subprocess.run(["osascript", "-e", FOLDER_SCRIPT, str(start)], capture_output=True, text=True)
    if r.returncode != 0:  # el usuario pulsó Cancelar
        return gr.update()
    return r.stdout.strip().rstrip("/") or "/"


def clean_path(text) -> Path | None:
    """Ruta escrita o pegada por el usuario → Path. Quita espacios y comillas de los
    extremos: al arrastrar una carpeta al Terminal, macOS la pone entre comillas."""
    text = (text or "").strip().strip("'\"")
    return Path(text).expanduser() if text else None


def collect(paths) -> list[Path]:
    out = [p for p in map(clean_path, (paths or "").splitlines()) if p]
    missing = [str(p) for p in out if not p.exists()]
    if missing:
        raise gr.Error("No existe: " + ", ".join(missing))
    return out


def show_info(paths):
    try:
        srcs = collect(paths)
    except gr.Error as e:
        return str(e)
    return "\n\n".join(eng.info_markdown(s) for s in srcs) or "_Sin vídeos seleccionados_"


def make_params(denoise, contrast, brightness, saturation, sharpen, ai_blend, force_deint,
                bitrate, crop_bottom, chroma_shift, ai_res, codec, stabilize, audio_denoise,
                auto_wb, normalize_audio, auto_exposure, aspect="Automático"):
    return eng.Params(denoise, contrast, brightness, saturation, sharpen, ai_blend,
                      force_deint, str(bitrate).strip() or "12M", int(crop_bottom),
                      int(chroma_shift), 360 if "360" in str(ai_res) else 540,
                      "hevc" if "HEVC" in str(codec) else "h264", int(stabilize),
                      float(audio_denoise), float(auto_wb), bool(normalize_audio),
                      float(auto_exposure), aspect_value(aspect))


def aspect_value(text) -> str:
    """Texto del control «Formato de imagen» → valor del motor ("auto", "4:3" o "16:9")."""
    for value in ("16:9", "4:3"):
        if value in str(text):
            return value
    return "auto"


def fmt_eta(sec: float) -> str:
    h, m = divmod(int(sec) // 60, 60)
    return f"{h}h {m:02d}min" if h else f"{m} min {int(sec) % 60:02d}s"


def run_suggest(paths, progress=gr.Progress()):
    """Analiza el primer vídeo y rellena los controles con los valores sugeridos."""
    srcs = collect(paths)
    if not srcs:
        raise gr.Error("Selecciona al menos un vídeo")
    valores, explicacion = hi8_suggest.suggest(srcs[0], lambda f, t: progress(f, desc=t))
    # Los controles sin sugerencia (IA, formato, bitrate...) se quedan como estén
    updates = [valores[n] if n in valores else gr.update() for n in CONTROL_NAMES]
    texto = (f"### 🪄 Ajustes sugeridos para {srcs[0].name}\n"
             + "\n".join(f"- {linea}" for linea in explicacion)
             + "\n\n_Son un punto de partida: compruébalos con un preview y retoca a tu gusto._")
    return [*updates, texto]


def run_save_frame(paths, position, version, frames_dir, *controls):
    srcs = collect(paths)
    if not srcs:
        raise gr.Error("Selecciona al menos un vídeo")
    restored = "Restaurado" in str(version)
    p = make_params(*controls) if restored else None
    enh = get_enhancer() if restored and p.ai_blend > 0 else None
    try:
        out = eng.save_frame(srcs[0], eng.parse_time(position),
                             Path(frames_dir or FRAMES_DIR).expanduser(), p, enh)
    except ValueError as e:
        raise gr.Error(str(e))
    return str(out), f"✔ Guardado: `{out}`"


def run_preview(paths, start, *controls, progress=gr.Progress()):
    srcs = collect(paths)
    if not srcs:
        raise gr.Error("Selecciona al menos un vídeo")
    p = make_params(*controls)
    t = eng.parse_time(start)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    out = PREVIEW_DIR / f"{srcs[0].stem}_preview_{int(t)}s.mp4"
    STOP.clear()
    progress(0, desc="Cargando modelo IA…" if p.ai_blend > 0 else "Procesando…")
    enh = get_enhancer() if p.ai_blend > 0 else None
    try:
        eng.process(srcs[0], out, p, enh, start=t, dur=PREVIEW_SECONDS, side_by_side=True,
                    stop=STOP, progress=lambda f, n, tot, eta, phase: progress(
                        f, desc=f"Preview · {phase} {n}/{tot} frames · quedan {fmt_eta(eta)}"))
    except eng.Cancelled:
        raise gr.Error("Preview cancelado")
    return str(out)


STATUS_HINT = "*Aquí verás el progreso: vídeo, fase, frames y tiempo que queda.*"


def live_text(label: str, phase: str, frac: float, n: int, tot: int, fps: float,
              eta: float, started: float, batch: float, now: float | None = None) -> str:
    """Panel de progreso: vídeo, fase, barra, frames, velocidad y hora a la que acabará."""
    now = now or time.time()
    bar = "█" * round(frac * 24) + "░" * (24 - round(frac * 24))
    lines = [f"### ⚙ Procesando {label}",
             f"**{phase}** `{bar}` **{frac * 100:.0f} %**"]
    if tot:
        lines.append(f"- Frames: {n:,} de {tot:,}".replace(",", ".")
                     + (f" · {fps:.1f} por segundo".replace(".", ",") if fps else ""))
        fin = time.strftime("%H:%M", time.localtime(now + eta))
        lines.append(f"- Lleva {fmt_eta(now - started)} · queda ~{fmt_eta(eta)} · "
                     f"**este vídeo terminará hacia las {fin}**")
    lines.append(f"- Lote: {batch * 100:.0f} % del total")
    lines.append("\n💡 No cierres la tapa del portátil: el Mac se dormiría y el proceso se pararía.")
    lines.append(f"\n_Actualizado a las {time.strftime('%H:%M:%S', time.localtime(now))}_")
    return "\n".join(lines)


def restore_session():
    """Al abrir la página: carpetas, casilla «Copiar al Mac» y ajustes de la última vez.
    (Sin esto, la carpeta de salida volvía a la del Escritorio en cada reinicio.)"""
    d = recall()
    ajustes = d.get("ajustes", {})
    return [d.get("out_dir", str(DEFAULT_OUT)), d.get("frames_dir", str(FRAMES_DIR)),
            d.get("copy_external", True), *[ajustes.get(n, gr.update()) for n in CONTROL_NAMES]]


def writable(folder: Path) -> bool:
    """¿Se puede escribir en la carpeta? (Prueba real: crea y borra un archivo diminuto.)"""
    try:
        test = folder / ".hi8_prueba"
        test.write_bytes(b"ok")
        test.unlink()
        return True
    except OSError:
        return False


def wait_for_disk(dest: Path, work: Path, label: str) -> bool:
    """Tras un corte del disco, espera a que vuelva (salida escribible y vídeo legible).
    False si no vuelve a tiempo o si se pulsa Pausar o Cancelar mientras tanto."""
    end = time.time() + DISK_WAIT
    hasta = time.strftime("%H:%M", time.localtime(end))
    while time.time() < end and not (STOP.is_set() or PAUSE.is_set()):
        if writable(dest) and work.exists():
            return True
        LIVE["text"] = (f"### 🔌 Esperando a que vuelva el disco…\n{label}: se cortó la conexión "
                        f"con el disco. Comprueba el cable: **la app seguirá sola** en cuanto el disco "
                        f"vuelva a aparecer (espera hasta las {hasta}). Lo hecho está guardado.")
        time.sleep(DISK_POLL)
    return False


def run_full(paths, out_dir, copy_external, *controls, progress=gr.Progress()):
    """Lo que hace el botón «Procesar»: el lote, con el Mac despierto y el panel al día."""
    # caffeinate -i: macOS no se duerme por inactividad mientras procesa
    # (-w: se acaba solo si la app se cierra). Cerrar la tapa del portátil sí lo duerme.
    awake = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
    try:
        LIVE["text"] = run_batch(paths, out_dir, copy_external, *controls, progress=progress)
    except Exception as e:
        LIVE["text"] = f"❌ **Error:** {e}"
        log(f"ERROR: {e}\n{traceback.format_exc()}")
        raise
    finally:
        awake.terminate()
    return LIVE["text"]


def run_batch(paths, out_dir, copy_external, *controls, progress=gr.Progress()):
    """Procesa los vídeos uno tras otro. Se puede pausar y seguir otro día:
    - vídeo con una carpeta «(sin terminar)» → sigue donde se quedó, con sus ajustes;
    - vídeo ya restaurado → se salta (para repetirlo, borra el restaurado);
    - vídeo nuevo → empieza."""
    srcs = collect(paths)
    if not srcs:
        raise gr.Error("Selecciona al menos un vídeo")
    p = make_params(*controls)
    dest = clean_path(out_dir) or DEFAULT_OUT
    if not dest.is_absolute():   # sin esto, «'/Volumes/…» acababa en una carpeta «'» del proyecto
        raise gr.Error(f"La carpeta de salida debe empezar por / o ~ (está escrito: {out_dir})")
    dest.mkdir(parents=True, exist_ok=True)
    STOP.clear()
    PAUSE.clear()
    LIVE["text"] = "### ⚙ Empezando…"
    log(f"── Lote de {len(srcs)} vídeo(s) → {dest}")
    done, skipped, notes = [], [], []
    for i, src in enumerate(srcs):
        out = dest / f"{src.stem}_restaurado.mp4"
        label = f"[{i + 1}/{len(srcs)}] {src.name}"
        saved = eng.saved_params(out)
        if saved is None and out.exists():
            skipped.append(out)
            log(f"{label}: ya estaba restaurado, no se repite")
            continue
        if saved is not None and saved != p:
            notes.append(f"{src.name} sigue con los ajustes con que se empezó (para que no "
                         "cambie de aspecto a mitad).")
        p_video = saved or p
        enh = get_enhancer() if p_video.ai_blend > 0 else None

        started = time.time()
        speed = {}   # por fase: (hora, frames) de la primera medida, para la velocidad

        def cb(f, n, tot, eta, phase, i=i, label=label, started=started, speed=speed):
            frames = f": {n}/{tot} frames · quedan {fmt_eta(eta)}" if tot else "…"
            batch = (i + f) / len(srcs)
            progress(batch, desc=f"{label} · {phase}{frames}")
            t0, n0 = speed.setdefault(phase, (time.time(), n))
            fps = (n - n0) / (time.time() - t0) if time.time() > t0 + 5 else 0
            LIVE["text"] = live_text(label, phase, f, n, tot, fps, eta, started, batch)

        def copying(f, desc, label=label):
            progress(f, desc=desc)
            LIVE["text"] = f"### ⚙ Procesando {label}\n{desc}"

        log(f"{label}: {'sigue donde se quedó' if saved else 'empieza'}")
        work = src
        try:
            if copy_external and is_external(src):
                work = copy_local(src, copying, label)
            for attempt in range(DISK_RETRIES + 1):
                try:
                    eng.process_full(work, out, p_video, enh, progress=cb, stop=STOP, pause=PAUSE)
                    break
                except (eng.Paused, eng.Cancelled):
                    raise
                except Exception as e:
                    # Si se cortó el disco, se espera a que vuelva y se sigue desde el último
                    # trozo guardado (process_full retoma solo). Otros errores, se muestran.
                    if not disk_lost(e, dest) or attempt == DISK_RETRIES:
                        raise
                    log(f"{label}: se cortó la conexión con el disco ({e}). Esperando a que vuelva…"
                        .replace("\n", " "))
                    notify(f"Se cortó el disco. Esperando a que vuelva: {src.name}")
                    if not wait_for_disk(dest, work, label):
                        raise
                    log(f"{label}: el disco ha vuelto, sigue donde se quedó")
            log(f"{label}: terminado en {fmt_eta(time.time() - started)}")
        except eng.Paused as e:
            log(f"{label}: en pausa en {eng.position_label(e.seconds)}")
            notify(f"En pausa: {src.name}")
            return (f"⏸ **En pausa.** {src.name} está restaurado hasta "
                    f"**{eng.position_label(e.seconds)}**. Para seguir, pulsa «⚙ Procesar» "
                    "con los mismos vídeos.") + summary(dest, done, skipped, notes)
        except eng.Cancelled:
            log(f"{label}: cancelado")
            notify(f"Cancelado. {len(done)} vídeo(s) terminados.")
            return (f"⏹ Cancelado: lo que llevaba {src.name} se ha borrado."
                    + summary(dest, done, skipped, notes))
        except Exception as e:
            if disk_lost(e, dest):
                log(f"{label}: el disco no volvió; se deja para la próxima vez")
                notify(f"Se perdió la conexión con el disco: {src.name}")
                return disk_lost_text(src, out, work) + summary(dest, done, skipped, notes)
            log(f"{label}: error")
            notify(f"Error en {src.name}: {e}"[:200])
            raise
        finally:
            if work != src:  # borrar la copia temporal, pase lo que pase
                work.unlink(missing_ok=True)
        done.append(out)
    if not done:
        return "✔ **No había nada pendiente.**" + summary(dest, done, skipped, notes)
    log(f"── Lote terminado: {len(done)} restaurado(s), {len(skipped)} ya estaban")
    notify(f"Terminado: {len(done)} vídeo(s) restaurados.")
    return "✔ **Terminado.**" + summary(dest, done, skipped, notes)


def disk_lost(err, dest: Path) -> bool:
    """¿Falló porque el disco de salida dejó de responder (cable, hub, reposo…)?
    ffmpeg lo cuenta como «Input/output error»; Python, como OSError EIO/ENXIO."""
    if isinstance(err, OSError) and err.errno in (errno.EIO, errno.ENXIO):
        return True
    return ("Input/output error" in str(err) or "Device not configured" in str(err)
            or not dest.exists())


def saved_until(out: Path, fps: float) -> float | None:
    """Segundos ya guardados en los trozos; None si no se pueden leer (disco desconectado)."""
    try:
        folder = eng.parts_dir(out)
        frames = sum(eng.count_frames(f) for f in folder.glob("parte_*.mkv")) if folder.exists() else 0
    except Exception:
        return None
    return frames / fps if frames else None


def disk_lost_text(src: Path, out: Path, work: Path) -> str:
    """Mensaje claro cuando se corta el disco, en vez del error técnico de ffmpeg."""
    try:
        seconds = saved_until(out, eng.probe(work)["fps"])
    except Exception:
        seconds = None
    hasta = (f"hasta **{eng.position_label(seconds)}**" if seconds
             else "hasta el último trozo que llegó a guardarse")
    return (f"🔌 **Se perdió la conexión con el disco** de la carpeta de salida mientras se "
            f"guardaba {src.name}. Lo hecho está guardado {hasta}.\n\n"
            "1. Comprueba el cable: mejor conectado directamente al Mac, sin hub.\n"
            "2. Si el disco no aparece en el Finder, desconéctalo y vuelve a conectarlo.\n"
            "3. Pulsa «⚙ Procesar» con los mismos vídeos: **seguirá desde ahí**.")


def summary(dest: Path, done: list[Path], skipped: list[Path], notes: list[str]) -> str:
    """Resumen del lote en Markdown."""
    text = f"\n\nCarpeta: `{dest}`"
    if done:
        text += f"\n\n**Restaurados ahora ({len(done)}):**" + file_list(done)
    if skipped:
        text += (f"\n\n**Ya estaban restaurados, no se repiten ({len(skipped)}):**"
                 + file_list(skipped) + "\n\n*Para repetir uno, borra antes su archivo restaurado.*")
    for note in notes:
        text += f"\n\nℹ️ {note}"
    return text


def file_list(paths: list[Path]) -> str:
    """Lista de resultados como texto. (Un componente de archivos de Gradio haría una
    copia de cada vídeo terminado en su carpeta temporal: ~3,5 GB por cinta.)"""
    return "".join(f"\n- {p.name}" for p in paths)


def open_folder(folder):
    """Abre la carpeta en el Finder."""
    path = clean_path(folder) or DEFAULT_OUT
    path.mkdir(parents=True, exist_ok=True)
    subprocess.run(["open", str(path)], check=False)


# delete_cache: cada hora, Gradio borra de su carpeta temporal lo que tenga más de un día
# (previews, fotogramas mostrados…), y al cerrar la app borra todo lo de esa sesión
with gr.Blocks(title="MAG-Restauración Hi8", delete_cache=(3600, 86400)) as app:
    gr.Markdown("# 📼 MAG-Restauración Hi8 · FFmpeg + IA (Apple Silicon)")
    with gr.Tabs():
        with gr.Tab("🎬 Restaurar"):
            c = {}  # controles por nombre: el orden en pantalla ya no importa (ver CONTROL_NAMES)

            with gr.Row():
                # ---------- Columna izquierda: vídeos ----------
                with gr.Column(scale=1):
                    gr.Markdown("### 1. Vídeos")
                    btn_choose = gr.Button("📂 Elegir vídeos…", variant="primary")
                    paths = gr.Textbox(label="Vídeos elegidos (una ruta por línea; también puedes pegarlas)",
                                       lines=3, placeholder="/Users/magil/Desktop/Videos HI8/video.mp4")
                    info = gr.Markdown("_Sin vídeos seleccionados_")
                    btn_suggest = gr.Button("🪄 Sugerir ajustes (analiza la cinta en unos segundos)")
                    suggestion = gr.Markdown()

                # ---------- Columna derecha: ajustes ----------
                with gr.Column(scale=1):
                    gr.Markdown("### 2. Ajustes")
                    with gr.Row():
                        # value=None: empieza vacío; si no, el primero aparece elegido sin haberse cargado
                        profile = gr.Dropdown(list_profiles(), value=None, label="Cargar perfil", scale=2)
                        profile_name = gr.Textbox(label="Guardar ajustes como…",
                                                  placeholder="ej. Boda 1994", scale=2)
                        btn_save = gr.Button("💾 Guardar", scale=1, min_width=80)

                    with gr.Accordion("🎞️ Imagen", open=True):
                        c["denoise"] = gr.Slider(0, 12, 4.0, step=0.5, label="Reducción de ruido (denoise)",
                                                 info="Mucho deja la imagen 'de cera'. 2–4 suele ir bien")
                        c["sharpen"] = gr.Slider(0.0, 2.0, 0.6, step=0.1, label="Enfoque (sharpen)",
                                                 info="0 = sin enfoque. Más de 1,5 crea halos")
                        c["stabilize"] = gr.Slider(0, 60, 0, step=5, label="Quitar temblor (stabilize)",
                                                   info="0 = no · 15 suave · 30 normal · 60 fuerte")
                        c["crop_bottom"] = gr.Slider(0, 40, 0, step=2, label="Recortar abajo (crop_bottom)",
                                                     info="Píxeles de ruido o línea negra en el borde inferior")
                        c["force_deint"] = gr.Checkbox(False, label="Forzar desentrelazado (force_deint)",
                                                       info="Solo si ves 'peines' en los bordes al moverse")

                    with gr.Accordion("🎨 Color", open=True):
                        c["contrast"] = gr.Slider(0.8, 1.5, 1.05, step=0.01, label="Contraste (contrast)")
                        c["brightness"] = gr.Slider(-0.2, 0.2, 0.01, step=0.01, label="Brillo (brightness)")
                        c["saturation"] = gr.Slider(0.5, 1.8, 1.15, step=0.01, label="Saturación (saturation)",
                                                    info="Intensidad del color. 1 = sin cambios")
                        c["auto_exposure"] = gr.Slider(0, 1, 0, step=0.1,
                                                       label="Exposición automática (auto_exposure)",
                                                       info="Aclara solo las escenas oscuras. 0,5 recomendado")
                        c["auto_wb"] = gr.Slider(0, 1, 0, step=0.1, label="Balance de blancos automático (auto_wb)",
                                                 info="Quita dominantes amarillas o azules. 0,5 recomendado")
                        c["chroma_shift"] = gr.Slider(-10, 10, 0, step=1, label="Alinear el color (chroma_shift)",
                                                      info="Si el color 'se sale' de los bordes hacia un lado")

                    with gr.Accordion("🔊 Audio", open=False):
                        c["normalize_audio"] = gr.Checkbox(
                            False, label=f"Igualar volumen entre cintas (normalize_audio, {eng.TARGET_LUFS:g} LUFS)")
                        c["audio_denoise"] = gr.Slider(0, 30, 0, step=1, label="Quitar soplido (audio_denoise, dB)",
                                                       info="0 = audio original intacto. 10–12 recomendado")

                    with gr.Accordion("🤖 Inteligencia artificial", open=False):
                        c["ai_blend"] = gr.Slider(0.0, 1.0, 0.6, step=0.05, label="Mezcla de IA (ai_blend)",
                                                  info="0 = sin IA (mucho más rápido). Más de 0,8 puede verse artificial")
                        c["ai_res"] = gr.Radio(["540 (calidad)", "360 (rápido)"], value="540 (calidad)",
                                               label="Resolución de trabajo de la IA (ai_res)",
                                               info="360 es el doble de rápido")

                    with gr.Accordion("💾 Formato de salida", open=False):
                        c["codec"] = gr.Radio(["H.264 (compatible)", "HEVC / H.265 (mitad de tamaño)"],
                                              value="H.264 (compatible)", label="Formato del vídeo (codec)")
                        c["bitrate"] = gr.Dropdown(["8M", "12M", "18M", "25M"], value="12M",
                                                   allow_custom_value=True, label="Calidad (bitrate)",
                                                   info="Más = mejor y más grande. Con HEVC, 8M ≈ 12M de H.264")
                        c["aspect"] = gr.Radio(["Automático", "4:3", "16:9 (panorámico)"], value="Automático",
                                               label="Formato de imagen (aspect)",
                                               info="Automático: 4:3, salvo archivos DV de MiniDV grabados en 16:9. "
                                                    "Elige 16:9 si una cinta panorámica sale estrechada")

            # La lista sigue el orden de CONTROL_NAMES, que es el que esperan make_params y los perfiles
            controls = [c[name] for name in CONTROL_NAMES]

            # ---------- Acciones ----------
            gr.Markdown("### 3. Acciones")
            with gr.Tabs():
                with gr.Tab("▶ Preview (15 s)"):
                    with gr.Row():
                        start = gr.Textbox("00:01:00", label="Inicio del preview (hh:mm:ss)", scale=1)
                        btn_prev = gr.Button("▶ Generar Preview (15s)", variant="secondary", scale=1)
                    preview = gr.Video(label="Antes (izquierda) vs después (derecha)")

                with gr.Tab("⚙ Procesar vídeos completos"):
                    with gr.Row():
                        out_dir = gr.Textbox(str(DEFAULT_OUT), label="Carpeta de salida", scale=2)
                        btn_out_dir = gr.Button("📁 Elegir carpeta…", scale=0, min_width=150)
                        btn_full = gr.Button("⚙ Procesar Vídeo(s) Completo(s)", variant="primary", scale=1)
                        btn_pause = gr.Button("⏸ Pausar (guarda lo hecho)", scale=1)
                        btn_stop = gr.Button("⏹ Cancelar (borra lo de este vídeo)", variant="stop", scale=1)
                    copy_external = gr.Checkbox(True, label="Copiar al Mac antes de procesar los vídeos de "
                                                "discos externos (más fiable; la copia se borra al terminar)")
                    # Panel de progreso (ver LIVE). Altura mínima para que no «salte» al cambiar.
                    status = gr.Markdown(STATUS_HINT, min_height=110, container=True, padding=True)
                    timer = gr.Timer(2)   # cada 2 s la página pide el estado del proceso
                    with gr.Row():
                        btn_open = gr.Button("📂 Abrir carpeta de salida", size="sm")
                        btn_log = gr.Button("📄 Ver registro (qué se ha hecho y errores)", size="sm")

                with gr.Tab("📸 Guardar fotograma"):
                    with gr.Row():
                        frame_pos = gr.Textbox("00:01:00", label="Posición en la cinta (hh:mm:ss)", scale=1)
                        frame_version = gr.Radio(["Original (4:3)", "Restaurado (ajustes actuales)"],
                                                 value="Original (4:3)", label="Versión", scale=1)
                        frames_dir = gr.Textbox(str(FRAMES_DIR), label="Carpeta de fotogramas", scale=2)
                        btn_frames_dir = gr.Button("📁 Elegir carpeta…", scale=0, min_width=150)
                        btn_frame = gr.Button("📸 Guardar fotograma", scale=1)
                    frame_status = gr.Markdown()
                    frame_img = gr.Image(label="Fotograma guardado", type="filepath", interactive=False)

        with gr.Tab("📖 Ayuda"):
            # El manual es el README.md: un solo texto para GitHub, la app y la página web.
            # Aquí cada sección se muestra como un apartado plegable.
            intro, secciones = hi8_manual.sections()
            gr.Markdown(intro)
            for titulo, contenido in secciones:
                with gr.Accordion(titulo, open=False):
                    gr.Markdown(contenido)

    # ---------- Qué hace cada botón ----------
    btn_choose.click(choose_videos, paths, paths)
    paths.change(show_info, paths, info)
    profile.change(load_profile, profile, controls)
    btn_save.click(save_profile, [profile_name, *controls], profile)
    btn_suggest.click(run_suggest, [paths], [*controls, suggestion])
    btn_prev.click(run_preview, [paths, start, *controls], preview)
    # La barra de Gradio se oculta: tapaba el panel, que ya muestra el progreso y se
    # actualiza solo cada 2 s (sigue funcionando aunque se corte la conexión).
    btn_full.click(run_full, [paths, out_dir, copy_external, *controls], status, show_progress="hidden")
    timer.tick(lambda: LIVE["text"] or gr.update(), None, status, show_progress="hidden", queue=False)
    btn_open.click(open_folder, out_dir, None)
    btn_log.click(open_log, None, None, queue=False)
    # Recordar lo elegido (se guarda en cuanto cambia) y ponerlo al abrir la página
    app.load(restore_session, None, [out_dir, frames_dir, copy_external, *controls])
    out_dir.change(lambda v: remember(out_dir=v), out_dir, None, queue=False)
    frames_dir.change(lambda v: remember(frames_dir=v), frames_dir, None, queue=False)
    copy_external.change(lambda v: remember(copy_external=v), copy_external, None, queue=False)
    gr.on([c.change for c in controls], lambda *v: remember(ajustes=dict(zip(CONTROL_NAMES, v))),
          controls, None, queue=False)
    btn_out_dir.click(choose_folder, out_dir, out_dir)
    btn_frames_dir.click(choose_folder, frames_dir, frames_dir)
    btn_pause.click(lambda: PAUSE.set(), None, None, queue=False)
    btn_stop.click(lambda: STOP.set(), None, None, queue=False)
    btn_frame.click(run_save_frame, [paths, frame_pos, frame_version, frames_dir, *controls],
                    [frame_img, frame_status])

if __name__ == "__main__":
    DEFAULT_OUT.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    app.queue().launch(inbrowser=True,
                       allowed_paths=[str(DEFAULT_OUT), str(PREVIEW_DIR), str(FRAMES_DIR)])
