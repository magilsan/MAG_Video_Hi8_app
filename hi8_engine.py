"""Motor de restauración Hi8: FFmpeg (fase 1) + Real-ESRGAN en MPS (fase 2).

Flujo en memoria:  ffmpeg (decodifica + filtros) --rgb24 pipe--> PyTorch/MPS
                   --rgb24 pipe--> ffmpeg (h264_videotoolbox + audio copiado)
"""
import json
import queue
import shutil
import signal
import subprocess
import tempfile
import threading
import time
from dataclasses import asdict, dataclass
from fractions import Fraction
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from torch import nn

import hi8_color as color
import hi8_stabilizer as stab

INTERLACED = {"tt", "bb", "tb", "bt"}
MODEL_URL = ("https://github.com/xinntao/Real-ESRGAN/releases/download/"
             "v0.2.5.0/realesr-general-x4v3.pth")
MODEL_PATH = Path.home() / ".cache" / "hi8" / "realesr-general-x4v3.pth"
LOUDNESS_CACHE = Path.home() / ".cache" / "hi8" / "volumen.json"
TARGET_LUFS = -16.0             # volumen objetivo: habitual en vídeo doméstico y streaming
MAX_GAIN_DB = 15.0              # nunca subir/bajar más de esto

OUT_H = 1080
OUT_W = OUT_H * 4 // 3          # 1440x1080, 4:3 con píxeles cuadrados
FRAME_BYTES = OUT_W * OUT_H * 3
WIDE_W = OUT_H * 16 // 9        # 1920x1080, 16:9 (panorámico: MiniDV grabado en 16:9)


@dataclass
class Params:
    denoise: float = 4.0
    contrast: float = 1.05
    brightness: float = 0.01
    saturation: float = 1.15
    sharpen: float = 0.6
    ai_blend: float = 0.6
    force_deint: bool = False
    bitrate: str = "12M"
    crop_bottom: int = 0      # px (en el vídeo fuente) de ruido de cabezas a recortar abajo
    chroma_shift: int = 0     # desplazamiento horizontal del color (px de croma)
    ai_res: int = 540         # altura a la que trabaja la IA (540 calidad, 360 rápido)
    codec: str = "h264"       # "h264" (compatible) o "hevc" (H.265, mitad de tamaño)
    stabilize: int = 0        # radio de suavizado en frames (0 = sin estabilizar)
    audio_denoise: float = 0  # dB de reducción del soplido (0 = audio original copiado)
    auto_wb: float = 0        # balance de blancos automático (0 = no, 1 = corrección completa)
    normalize_audio: bool = False  # igualar el volumen de todas las cintas a TARGET_LUFS
    auto_exposure: float = 0.0   # 0 = no; 1 = lleva las luces de cada escena al objetivo
    aspect: str = "auto"      # formato de salida: "auto", "4:3" o "16:9" (panorámico)


# ---------- Análisis ----------
def probe(path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=codec_name,width,height,field_order,sample_aspect_ratio,"
           "display_aspect_ratio,r_frame_rate:format=duration",
           "-of", "json", str(path)]
    data = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    s = data["streams"][0]
    fps = Fraction(s.get("r_frame_rate", "25/1"))
    return {
        "width": s["width"], "height": s["height"],
        "field_order": s.get("field_order", "unknown"),
        # El DV (MiniDV) es SIEMPRE entrelazado, aunque el archivo no lo indique
        "interlaced": s.get("field_order") in INTERLACED or s.get("codec_name") == "dvvideo",
        "sar": s.get("sample_aspect_ratio", "N/A"),
        "dar": s.get("display_aspect_ratio", "N/A"),
        "fps": float(fps), "fps_str": f"{fps.numerator}/{fps.denominator}",
        "duration": float(data["format"].get("duration", 0)),
    }


def is_wide(info: dict) -> bool:
    """¿Vídeo panorámico de definición estándar (archivo DV de MiniDV grabado en 16:9)?
    Solo se mira en vídeos de 720 px de ancho o menos: la Portta entrega TODO en 1920x1080
    marcado como 16:9 aunque la cinta sea 4:3 (por eso sus vídeos se pasan siempre a 4:3)."""
    if info.get("width", 0) == 0 or info["width"] > 720:   # sin datos: 4:3, lo de siempre
        return False
    try:
        dar = Fraction(str(info.get("dar")).replace(":", "/"))
    except (ValueError, ZeroDivisionError):
        return False
    return dar > Fraction(3, 2)   # 16:9 = 1,78 · 4:3 = 1,33


def out_size(info: dict, p: "Params") -> tuple[int, int]:
    """(ancho, alto) del vídeo restaurado: 1440x1080 (4:3) o 1920x1080 (16:9)."""
    wide = p.aspect == "16:9" or (p.aspect == "auto" and is_wide(info))
    return (WIDE_W if wide else OUT_W), OUT_H


def audio_codec(path) -> str | None:
    """Códec del primer audio ('aac', 'pcm_s16le'…), o None si no tiene."""
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries",
                        "stream=codec_name", "-of", "csv=p=0", str(path)],
                       capture_output=True, text=True)
    return r.stdout.strip() or None


def info_markdown(path) -> str:
    i = probe(path)
    return (f"**{Path(path).name}**  \n"
            f"Resolución: {i['width']}x{i['height']} · "
            f"Entrelazado: {'SÍ' if i['interlaced'] else 'no'} ({i['field_order']}) · "
            f"SAR/DAR: {i['sar']} / {i['dar']} · "
            f"{i['fps']:.3f} fps · {i['duration'] / 60:.1f} min"
            + (f"  \nVídeo de definición estándar ({i['width']}x{i['height']}), como los "
               "archivos DV de MiniDV: prueba el perfil «MiniDV (archivos DV)»."
               + (" Está grabado en **16:9**: saldrá en panorámico." if is_wide(i) else "")
               if i["width"] <= 720 else ""))


# ---------- Volumen ----------
def measure_loudness(src) -> float | None:
    """Volumen percibido de toda la cinta en LUFS (None si no hay audio o es silencio).
    Se guarda en una caché (ruta + tamaño + fecha del archivo) para no medir dos veces."""
    st = Path(src).stat()
    key = f"{Path(src).resolve()}|{st.st_size}|{int(st.st_mtime)}"
    cache = json.loads(LOUDNESS_CACHE.read_text()) if LOUDNESS_CACHE.exists() else {}
    if key in cache:
        return cache[key]
    log = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(src), "-vn",
                          "-af", "ebur128=framelog=quiet", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    summary = log[log.rfind("Summary:"):]          # el resumen final de ebur128
    lufs = None
    for line in summary.splitlines():
        if line.strip().startswith("I:"):
            value = line.split()[1]
            lufs = None if "inf" in value else float(value)
            break
    cache[key] = lufs
    LOUDNESS_CACHE.parent.mkdir(parents=True, exist_ok=True)
    LOUDNESS_CACHE.write_text(json.dumps(cache, indent=1))
    return lufs


def loudness_gain(lufs: float | None) -> float:
    """Decibelios a subir (+) o bajar (-) para llegar a TARGET_LUFS."""
    if lufs is None:
        return 0.0
    return float(max(-MAX_GAIN_DB, min(MAX_GAIN_DB, TARGET_LUFS - lufs)))


def audio_filters(p: Params, gain_db: float | None) -> list[str]:
    """Filtros de audio en orden: quitar soplido -> ajustar volumen -> limitar picos."""
    f = []
    if p.audio_denoise > 0:
        f.append(f"afftdn=nr={p.audio_denoise}:nf=-40:tn=1")
    if gain_db:
        f.append(f"volume={gain_db:.2f}dB")
        # limitador: los picos no pasan de -1 dBFS (0.89). level=false: no reajustar el volumen;
        # latency=true: compensar su pequeño retraso para que el audio siga sincronizado
        f.append("alimiter=limit=0.89:level=false:latency=true")
    return f


# ---------- Fase 1: FFmpeg ----------
def geometry_filters(info: dict, p: Params) -> list[str]:
    """Filtros que cambian la forma de la imagen (los comparten la fase 1 y el análisis)."""
    f = []
    if info["interlaced"] or p.force_deint:
        f.append("bwdif=mode=send_frame:parity=auto:deint=all")
    if p.crop_bottom > 0:
        f.append(f"crop=iw:ih-{p.crop_bottom}:0:0")
    return f


def phase1_chain(info: dict, p: Params) -> str:
    f = geometry_filters(info, p)
    if p.chroma_shift:
        c = p.chroma_shift
        f.append(f"chromashift=cbh={c}:crh={c}:edge=smear")
    if p.denoise > 0:
        d = p.denoise
        f.append(f"hqdn3d={d}:{d * 0.75:.2f}:{d * 1.5:.2f}:{d * 1.125:.2f}")
    # La saturación no va aquí: la hace color.Saturation, que respeta los blancos
    f.append(f"eq=contrast={p.contrast}:brightness={p.brightness}")
    if p.sharpen > 0:
        f.append(f"unsharp=5:5:{p.sharpen}:5:5:0")
    w, h = out_size(info, p)
    f.append(f"scale={w}:{h}:flags=lanczos,setsar=1")
    return ",".join(f)


# ---------- Fase 2: IA (Real-ESRGAN realesr-general-x4v3 = SRVGGNetCompact) ----------
class SRVGGNetCompact(nn.Module):
    def __init__(self, num_feat=64, num_conv=32, upscale=4):
        super().__init__()
        self.upscale = upscale
        body = [nn.Conv2d(3, num_feat, 3, 1, 1), nn.PReLU(num_feat)]
        for _ in range(num_conv):
            body += [nn.Conv2d(num_feat, num_feat, 3, 1, 1), nn.PReLU(num_feat)]
        body.append(nn.Conv2d(num_feat, 3 * upscale * upscale, 3, 1, 1))
        self.body = nn.ModuleList(body)
        self.upsampler = nn.PixelShuffle(upscale)

    def forward(self, x):
        out = x
        for layer in self.body:
            out = layer(out)
        return self.upsampler(out) + F.interpolate(x, scale_factor=self.upscale, mode="nearest")


class AIEnhancer:
    def __init__(self):
        self.device = torch.device("mps" if torch.backends.mps.is_available() else "cpu")
        self.dtype = torch.float16 if self.device.type == "mps" else torch.float32
        if not MODEL_PATH.exists():
            MODEL_PATH.parent.mkdir(parents=True, exist_ok=True)
            # curl del sistema: el Python de python.org no trae certificados SSL
            subprocess.run(["curl", "-fL", "-o", str(MODEL_PATH), MODEL_URL], check=True)
        sd = torch.load(MODEL_PATH, map_location="cpu", weights_only=True)
        sd = sd.get("params_ema", sd.get("params", sd))
        net = SRVGGNetCompact()
        net.load_state_dict(sd)
        self.net = net.eval().to(self.device, self.dtype)

    @torch.inference_mode()
    def __call__(self, frame: np.ndarray, blend: float, in_h: int = 540) -> np.ndarray:
        h, w = frame.shape[:2]                     # 4:3 o 16:9: la IA respeta la forma
        in_w = round(in_h * w / h / 2) * 2
        small = cv2.resize(frame, (in_w, in_h), interpolation=cv2.INTER_AREA)
        x = torch.from_numpy(small).to(self.device).permute(2, 0, 1)[None].to(self.dtype) / 255
        y = self.net(x).clamp_(0, 1)
        if y.shape[-2] % h == 0:
            y = F.interpolate(y, size=(h, w), mode="area")
        else:
            y = F.interpolate(y, size=(h, w), mode="bilinear", antialias=True)
        ai = (y[0].permute(1, 2, 0) * 255).round().to(torch.uint8).cpu().numpy()
        return cv2.addWeighted(ai, blend, frame, 1 - blend, 0)


# ---------- Pipes ----------
def _reader(src, chain, start, dur, log):
    cmd = ["ffmpeg", "-v", "warning"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(src)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-vf", chain, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    return subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=log, bufsize=FRAME_BYTES)


def _writer(src, out, fps_str, p, start, dur, side_by_side, log, gain_db=None, part=False,
            size=(OUT_W, OUT_H)):
    w, h = size
    cmd = ["ffmpeg", "-v", "warning", "-y",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}",
           "-r", fps_str, "-i", "-"]
    if start is not None:
        cmd += ["-ss", str(start)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-i", str(src)]
    if side_by_side:  # izquierda: original solo corregido de forma · derecha: restaurado
        cmd += ["-filter_complex",
                f"[1:v]{f'crop=iw:ih-{p.crop_bottom}:0:0,' if p.crop_bottom > 0 else ''}scale={w}:{h}:flags=lanczos,setsar=1,format=yuv420p[l];"
                "[0:v]format=yuv420p[r];[l][r]hstack=inputs=2[v]", "-map", "[v]"]
    else:
        cmd += ["-map", "0:v", "-pix_fmt", "yuv420p"]
    # El preview va siempre en H.264 para que cualquier navegador lo reproduzca
    if p.codec == "hevc" and not side_by_side:
        video = ["-c:v", "hevc_videotoolbox", "-profile:v", "main", "-tag:v", "hvc1"]
    else:
        video = ["-c:v", "h264_videotoolbox", "-profile:v", "high", "-tag:v", "avc1"]
    af = audio_filters(p, gain_db)
    # Cualquier filtro de audio obliga a recomprimirlo. En los trozos también: el audio
    # copiado tal cual solo se puede cortar en sus «paquetes» y empezaría hasta 0,25 s antes
    # que el vídeo, con un salto al unir los trozos.
    # El audio PCM de los archivos DV no cabe en un MP4: se copia tal cual solo si es AAC.
    if af or part or audio_codec(src) not in ("aac", None):
        audio = [*(["-af", ",".join(af)] if af else []), "-c:a", "aac", "-b:a", "192k"]
    else:
        audio = ["-c:a", "copy"]
    if part:  # trozo de un vídeo reanudable (ver process_full)
        # Formato MKV (Matroska): se puede leer aunque se corte de golpe (Mac apagado, app
        # cerrada); un MP4 normal sin terminar no se abre. Al final se unen en un MP4.
        # (Sin -shortest: con la IA el vídeo llega despacio, el audio se acumula esperándolo
        # y FFmpeg falla con «No space left on device». Al pausar se le para con SIGINT.)
        mp4 = ["-g", str(PART_GOP), "-f", "matroska"]
    else:
        mp4 = ["-movflags", "+faststart"]
    cmd += ["-map", "1:a?", *video, "-b:v", p.bitrate, "-maxrate", p.bitrate,
            "-bufsize", p.bitrate, *audio, *mp4, str(out)]
    return subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=log)


class Cancelled(Exception):
    pass


class Paused(Exception):
    """Se pulsó «Pausar»: lo hecho se guarda y process_full sigue desde ahí la próxima vez."""
    def __init__(self, seconds: float = 0.0):
        super().__init__(seconds)
        self.seconds = seconds   # hasta dónde está restaurado el vídeo


def analyze_stabilization(src, info, p: Params, start, dur, total, progress, stop, pause=None):
    """Pasada 1 de la estabilización: mide el temblor y devuelve una matriz por frame."""
    chain = ",".join([*geometry_filters(info, p),
                      f"scale={stab.ANALYSIS_W}:{stab.ANALYSIS_H}", "format=gray"])
    cmd = ["ffmpeg", "-v", "error"]
    if start is not None:
        cmd += ["-ss", str(start)]
    cmd += ["-i", str(src)]
    if dur is not None:
        cmd += ["-t", str(dur)]
    cmd += ["-vf", chain, "-f", "rawvideo", "-pix_fmt", "gray", "-"]
    size = stab.ANALYSIS_W * stab.ANALYSIS_H
    reader = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    motions, prev, t0 = [(0.0, 0.0, 0.0)], None, time.time()
    try:
        while len(buf := reader.stdout.read(size)) == size:
            if stop.is_set():
                raise Cancelled()
            if pause is not None and pause.is_set():
                raise Paused()   # aún no se ha restaurado nada de este tramo
            cur = np.frombuffer(buf, np.uint8).reshape(stab.ANALYSIS_H, stab.ANALYSIS_W)
            if prev is not None:
                motions.append(stab.frame_motion(prev, cur))
            prev = cur
            n = len(motions)
            if progress and n % 25 == 0:
                rate = n / (time.time() - t0)
                progress(min(n / total, 1.0), n, total, max(0, total - n) / rate,
                         "Analizando el movimiento")
    finally:
        reader.kill()
        reader.wait()
    return stab.warp_matrices(stab.corrections(motions, p.stabilize), *out_size(info, p))


def process(src, out, p: Params, enhancer=None, start=None, dur=None,
            side_by_side=False, progress=None, stop: threading.Event | None = None,
            pause: threading.Event | None = None, part=False) -> Path:
    """Lectura, IA y escritura en hilos paralelos.
    progress(fracción, frames_hechos, frames_totales, segundos_restantes, fase).
    stop = cancelar (borra la salida) · pause = parar guardando lo hecho (lanza Paused)."""
    info = probe(src)
    w, h = out_size(info, p)
    frame_bytes = w * h * 3
    total = max(1, int((dur or info["duration"] - (start or 0)) * info["fps"]))
    use_ai = enhancer is not None and p.ai_blend > 0
    cancel = stop or threading.Event()   # botón «Cancelar»: es de quien llama, aquí solo se lee
    pause = pause or threading.Event()   # botón «Pausar»: ídem
    stop = threading.Event()             # parada interna de los hilos de ESTE vídeo
    mats = (analyze_stabilization(src, info, p, start, dur, total, progress, cancel, pause)
            if p.stabilize > 0 else None)
    wb = color.AutoWhiteBalance(p.auto_wb) if p.auto_wb > 0 else None
    sat = color.Saturation(p.saturation) if p.saturation != 1 else None
    expo = color.AutoExposure(p.auto_exposure) if p.auto_exposure > 0 else None
    gain_db = None
    if p.normalize_audio:  # se mide la cinta ENTERA, también en el preview
        if progress:
            progress(0.0, 0, total, 0, "Midiendo el volumen de la cinta")
        gain_db = loudness_gain(measure_loudness(src))
    q_in, q_out = queue.Queue(maxsize=8), queue.Queue(maxsize=8)
    write_failed = threading.Event()

    with tempfile.TemporaryFile("w+") as rlog, tempfile.TemporaryFile("w+") as wlog:
        reader = _reader(src, phase1_chain(info, p), start, dur, rlog)
        writer = _writer(src, out, info["fps_str"], p, start, dur, side_by_side, wlog, gain_db, part,
                         size=(w, h))

        def read_loop():
            while not stop.is_set():
                buf = reader.stdout.read(frame_bytes)
                if len(buf) < frame_bytes:
                    break
                q_in.put(buf)
            q_in.put(None)

        def write_loop():
            while (buf := q_out.get()) is not None:
                if write_failed.is_set():
                    continue
                try:
                    writer.stdin.write(buf)
                except BrokenPipeError:
                    write_failed.set()
                    stop.set()

        threads = [threading.Thread(target=read_loop, daemon=True),
                   threading.Thread(target=write_loop, daemon=True)]
        for t in threads:
            t.start()
        n, t0, cancelled, paused = 0, time.time(), False, False
        try:
            while (buf := q_in.get()) is not None:
                if cancel.is_set() or pause.is_set():
                    stop.set()
                if stop.is_set():
                    continue  # vaciar la cola para que el lector termine
                if use_ai or mats is not None or wb is not None or sat is not None or expo is not None:
                    frame = np.frombuffer(buf, np.uint8).reshape(h, w, 3)
                    if wb is not None:    # color primero, para que la IA trabaje ya corregido
                        frame = wb(frame)
                    if expo is not None:  # aclarar las escenas oscuras
                        frame = expo(frame)
                    if sat is not None:   # tras el balance: los blancos ya son neutros y se respetan
                        frame = sat(frame)
                    if mats is not None:  # estabilizar antes de la IA
                        frame = stab.warp(frame, mats[min(n, len(mats) - 1)])
                    if use_ai:
                        frame = enhancer(frame, p.ai_blend, p.ai_res)
                    buf = frame.tobytes()
                q_out.put(buf)
                n += 1
                if progress and n % 10 == 0:
                    rate = n / (time.time() - t0)
                    progress(min(n / total, 1.0), n, total, max(0, total - n) / rate,
                             "Restaurando")
            cancelled = cancel.is_set() and not write_failed.is_set()
            paused = pause.is_set() and not cancelled and not write_failed.is_set()
        finally:
            stop.set()
            q_out.put(None)
            threads[1].join()
            if reader.poll() is None:
                reader.kill()
            reader.wait()
            threads[0].join(timeout=5)
            try:
                writer.stdin.close()
            except BrokenPipeError:
                pass
            if paused:
                # Si no, FFmpeg seguiría procesando el audio hasta el final de la cinta.
                # SIGINT es como pulsar Ctrl+C: para enseguida y cierra bien el archivo.
                # (Los últimos frames pueden quedar fuera: se repiten al seguir.)
                writer.send_signal(signal.SIGINT)
            rc = writer.wait()
        if cancelled:
            Path(out).unlink(missing_ok=True)
            raise Cancelled()
        if paused:
            raise Paused(n / info["fps"])   # process_full mira en el archivo lo que se guardó
        if write_failed.is_set() or rc != 0 or n == 0:
            rlog.seek(0), wlog.seek(0)
            raise RuntimeError(f"FFmpeg falló ({n} frames, código {rc}, escritor cortado: {write_failed.is_set()}):\n{rlog.read()[-800:]}\n{wlog.read()[-800:]}")
    return Path(out)


# ---------- Procesar un vídeo entero, con pausa y reanudación ----------
PART_GOP = 125   # un fotograma clave cada 5 s: si se corta de golpe, se pierden como mucho 5 s


def parts_dir(out) -> Path:
    """Carpeta con los trozos ya restaurados de un vídeo sin terminar."""
    out = Path(out)
    return out.with_name(f"{out.stem} (sin terminar)")


def saved_params(out) -> Params | None:
    """Ajustes con los que se empezó un vídeo sin terminar (None si no hay nada a medias)."""
    f = parts_dir(out) / "ajustes.json"
    return Params(**json.loads(f.read_text())) if f.exists() else None


def _packets(path) -> tuple[int, int]:
    """(frames de vídeo ENTEROS, frames que anuncia el índice) de un archivo.
    Si se cortó al escribirlo (apagón, app cerrada), el índice anuncia frames cuyos datos
    no llegaron a guardarse: no cuentan los marcados como dañados (C) ni los que acabarían
    después del final del archivo."""
    r = subprocess.run(["ffprobe", "-v", "quiet", "-select_streams", "v:0",
                        "-show_entries", "packet=pos,size,flags", "-of", "compact=p=0", str(path)],
                       capture_output=True, text=True)
    end = Path(path).stat().st_size
    good = listed = 0
    for line in r.stdout.splitlines():
        pkt = dict(kv.split("=") for kv in line.split("|") if "=" in kv)
        listed += 1
        if ("C" not in pkt.get("flags", "C")
                and pkt.get("pos", "N/A").isdigit() and int(pkt["pos"]) + int(pkt["size"]) <= end):
            good += 1
    return good, listed


def count_frames(path) -> int:
    """Frames de vídeo que se pueden leer enteros del archivo."""
    return _packets(path)[0]


def _done_parts(folder: Path, fps: float) -> list[tuple[Path, float]]:
    """[(trozo, segundos que contiene)]. Los trozos cortados de golpe se «reparan» copiando
    solo sus frames enteros a un archivo limpio; los vacíos se borran."""
    parts = []
    for f in sorted(folder.glob("parte_*.mkv")):
        good, listed = _packets(f)
        if good and good < listed:
            fixed = f.with_suffix(".reparado.mkv")
            r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(f), "-map", "0",
                                "-c", "copy", "-frames:v", str(good), "-t", f"{good / fps:.6f}",
                                str(fixed)], capture_output=True)
            good = count_frames(fixed) if r.returncode == 0 else 0
            fixed.replace(f) if good else fixed.unlink(missing_ok=True)
        if good == 0:
            f.unlink()
        else:
            parts.append((f, good / fps))
    return parts


def _join(parts: list[tuple[Path, float]], out: Path, codec: str) -> None:
    """Une los trozos sin recomprimir (copia directa). 'outpoint' corta cada trozo justo
    donde acaba su vídeo, para que el audio no se adelante ni se retrase."""
    lista = parts[0][0].parent / "lista.txt"
    lineas = []
    for f, secs in parts:
        # ruta absoluta: ffmpeg busca las relativas junto a lista.txt, no donde estamos
        ruta = str(f.resolve()).replace("'", "'\\''")
        lineas += [f"file '{ruta}'", f"outpoint {secs:.6f}"]
    lista.write_text("\n".join(lineas) + "\n")
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista),
                        "-map", "0", "-c", "copy", "-tag:v", "hvc1" if codec == "hevc" else "avc1",
                        "-movflags", "+faststart", str(out)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        Path(out).unlink(missing_ok=True)
        raise RuntimeError(f"No se pudieron unir los trozos:\n{r.stderr[-800:]}")


def process_full(src, out, p: Params, enhancer=None, progress=None,
                 stop: threading.Event | None = None,
                 pause: threading.Event | None = None) -> Path:
    """Restaura el vídeo entero por trozos, para poder pausar y seguir otro día.

    - Cada tramo se guarda en «<salida> (sin terminar)/parte_NNN.mkv».
    - Pausa (o corte de luz, o app cerrada): los trozos se quedan; la próxima vez se sigue
      desde el final del último, CON LOS AJUSTES GUARDADOS al empezar (si no, la cinta
      cambiaría de aspecto a mitad).
    - Al terminar se unen en «out» y se borra la carpeta. Cancelar la borra también.
    """
    out = Path(out)
    folder = parts_dir(out)
    if folder.exists() and saved_params(out) is not None:
        p = saved_params(out)
    else:
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "ajustes.json").write_text(json.dumps(asdict(p), indent=2))
    info = probe(src)
    parts = _done_parts(folder, info["fps"])
    done = sum(secs for _, secs in parts)
    remaining = info["duration"] - done
    if remaining * info["fps"] >= 1:   # queda al menos un frame
        part = folder / f"parte_{len(parts) + 1:03d}.mkv"
        cb = None
        if progress:
            total_all = info["duration"] * info["fps"]
            before = done * info["fps"]
            cb = lambda f, n, tot, eta, phase: progress(
                min((before + n) / total_all, 1.0), int(before + n), int(total_all), eta,
                phase if not parts else f"{phase} (reanudado en {position_label(done)})")
        try:
            process(src, part, p, enhancer, start=done if parts else None, progress=cb,
                    stop=stop, pause=pause, part=True)
        except Cancelled:
            shutil.rmtree(folder, ignore_errors=True)
            raise
        except Paused:
            # Lo que cuenta es lo que quedó guardado de verdad en los trozos
            raise Paused(sum(secs for _, secs in _done_parts(folder, info["fps"]))) from None
        parts = _done_parts(folder, info["fps"])
    if progress:
        progress(1.0, 0, 0, 0, "Uniendo los trozos")
    _join(parts, out, p.codec)
    shutil.rmtree(folder, ignore_errors=True)
    return out


# ---------- Fotogramas sueltos ----------
def position_label(seconds: float) -> str:
    """600 -> '00h10m00s' (sin ':' porque macOS no los admite en nombres de archivo)."""
    h, rest = divmod(seconds, 3600)
    m, sec = divmod(rest, 60)
    sec_txt = f"{int(sec):02d}" if sec == int(sec) else f"{sec:04.1f}"
    return f"{int(h):02d}h{int(m):02d}m{sec_txt}s"


def save_frame(src, seconds: float, out_dir, p: Params | None = None, enhancer=None) -> Path:
    """Guarda el fotograma de la posición 'seconds' como JPG en 'out_dir'.
    Sin 'p' se guarda el original (solo corregida su forma); con 'p', restaurado con esos ajustes
    (sin estabilización: necesita los frames vecinos)."""
    info = probe(src)
    w, h = out_size(info, p or Params())
    if p is None:
        chain = ",".join([*geometry_filters(info, Params()),
                          f"scale={w}:{h}:flags=lanczos,setsar=1"])
    else:
        chain = phase1_chain(info, p)
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(seconds), "-i", str(src),
                          "-frames:v", "1", "-vf", chain, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    if len(raw) < w * h * 3:
        raise ValueError(f"No hay imagen en {position_label(seconds)} (¿pasa del final del vídeo?)")
    frame = np.frombuffer(raw[:w * h * 3], np.uint8).reshape(h, w, 3)
    if p is not None and p.auto_wb > 0:
        frame = color.AutoWhiteBalance(p.auto_wb)(frame)
    if p is not None and p.auto_exposure > 0:
        frame = color.AutoExposure(p.auto_exposure)(frame)
    if p is not None and p.saturation != 1:
        frame = color.Saturation(p.saturation)(frame)
    if p is not None and enhancer is not None and p.ai_blend > 0:
        frame = enhancer(frame, p.ai_blend, p.ai_res)
    suffix = "" if p is None else "_restaurado"
    out = Path(out_dir) / f"{Path(src).stem}_{position_label(seconds)}{suffix}.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    # OpenCV guarda en orden BGR (azul, verde, rojo); nuestros frames son RGB
    cv2.imwrite(str(out), cv2.cvtColor(frame, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 95])
    return out


def parse_time(s: str) -> float:
    """'00:01:00' / '1:30' (min:seg) / '10' (minutos) -> segundos."""
    parts = [float(x) for x in str(s).strip().split(":")]
    if len(parts) == 1:
        return parts[0] * 60
    secs = 0.0
    for x in parts:
        secs = secs * 60 + x
    return secs
