"""Sugerencia automática de ajustes: analiza la cinta y propone valores de partida.

Se toman muestras repartidas por todo el vídeo (para no depender de una sola escena)
y de cada una se miden ruido, color, contraste, temblor, el borde inferior y el
soplido del audio. Cada medida se convierte en un ajuste con reglas sencillas,
calibradas con cintas reales del usuario, y se explica el porqué.

Las funciones 'medir_*' y 'sugerir_*' son puras (reciben datos, devuelven números):
así se pueden probar con tests sin vídeos reales.
"""
import subprocess

import cv2
import numpy as np

import hi8_color as color
import hi8_engine as eng
import hi8_stabilizer as stab

N_FRAMES = 8          # muestras de imagen repartidas por la cinta
N_EXPOSURE = 24       # muestras pequeñas para contar las escenas oscuras (~2 s)
N_SHAKE = 5           # tramos de 2 s para medir el temblor
N_AUDIO = 20          # tramos de 3 s para medir el soplido
AUDIO_RATE = 32000
LAPLACE = np.array([[1, -2, 1], [-2, 4, -2], [1, -2, 1]], np.float32)


# ---------- Medidas (funciones puras) ----------
def medir_ruido(gray: np.ndarray) -> float:
    """Desviación del ruido (método de Immerkær): filtro que anula los bordes suaves
    de la imagen y deja sobre todo el grano."""
    h, w = gray.shape
    resp = cv2.filter2D(gray.astype(np.float32), -1, LAPLACE)[1:-1, 1:-1]
    return float(np.sqrt(np.pi / 2) / (6 * (w - 2) * (h - 2)) * np.abs(resp).sum())


def medir_dominante(rgb: np.ndarray) -> float:
    """0 = color neutro; cuanto mayor, más dominante (0.1 leve, 0.5 muy fuerte)."""
    return float(np.abs(np.log(color.measure_gains(rgb))).max())


def medir_niveles(gray: np.ndarray) -> tuple[float, float]:
    """Percentiles 2 y 98 del brillo: dónde están los negros y los blancos reales."""
    return float(np.percentile(gray, 2)), float(np.percentile(gray, 98))


def medir_exposicion(rgb: np.ndarray) -> float:
    """Cuánto aclararía esta imagen la exposición automática (1 = nada, 1,4 = el máximo)."""
    return float(np.exp(color.AutoExposure(1).measure(rgb)[0]))


def medir_saturacion(rgb: np.ndarray) -> float:
    return float(cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)[..., 1].mean())


def filas_ruidosas_abajo(gray_full: np.ndarray, factor: float = 3.0) -> int:
    """Cuenta las filas de abajo que cambian bruscamente respecto a la de encima
    (ruido de cambio de cabezas o línea negra)."""
    diffs = np.abs(np.diff(gray_full[-80:].astype(np.float32), axis=0)).mean(axis=1)
    base = np.median(diffs[:40])
    n = 0
    for d in diffs[::-1]:           # desde la última fila hacia arriba
        if d <= factor * max(base, 0.5):
            break
        n += 1
    return n


def medir_soplido(audio: np.ndarray, rate: int = AUDIO_RATE) -> tuple[float, float]:
    """(volumen total, volumen de agudos > 4 kHz) en dBFS de un trozo de audio mono."""
    def db(x):
        return float(20 * np.log10(max(np.sqrt(np.mean(x ** 2)), 1e-9)))
    spec = np.fft.rfft(audio)
    freqs = np.fft.rfftfreq(len(audio), 1 / rate)
    agudos = np.fft.irfft(np.where(freqs > 4000, spec, 0), n=len(audio))
    return db(audio), db(agudos)


# ---------- Reglas: medida -> ajuste ----------
def sugerir_denoise(sigma: float) -> float:
    # Referencia: cinta 21 (sigma 0,45) quedó bien con 2,5. +1 por cada 0,1 de ruido extra.
    return float(np.clip(round((2.5 + (sigma - 0.45) * 10) * 2) / 2, 1.5, 8))


def sugerir_auto_wb(dominante: float) -> float:
    if dominante < 0.08:
        return 0.0
    if dominante < 0.2:
        return 0.3
    if dominante < 0.4:
        return 0.5
    return 0.7


def sugerir_contraste_brillo(p2: float, p98: float) -> tuple[float, float]:
    rango = max(p98 - p2, 1)
    contraste = float(np.clip(round(219 / rango, 2), 1.0, 1.2))   # 219 = rango de vídeo 16-235
    centro = (p2 + p98) / 2
    brillo = float(np.clip(round((125 - centro) / 255 * 0.5, 2), -0.05, 0.05)) + 0.0  # evita '-0.0'
    return contraste, brillo


def sugerir_auto_exposure(ganancias: list[float]) -> tuple[float, float]:
    """(valor, fracción de escenas oscuras). 'Oscura' = habría que aclararla más de un 10 %.
    Medido: las cintas 3, 4 y 5 tienen entre un 33 % y un 54 % de escenas oscuras."""
    if not ganancias:
        return 0.0, 0.0
    oscuras = float(np.mean(np.array(ganancias) > 1.1))
    return (0.0 if oscuras < 0.10 else 0.5 if oscuras < 0.25 else 0.7), oscuras


def sugerir_saturacion(sat: float) -> float:
    return float(np.clip(round(90 / max(sat, 1) * 20) / 20, 1.0, 1.25))  # objetivo ~90


def sugerir_crop(filas: int) -> int:
    return 0 if filas == 0 else int(min(40, filas + 2 + filas % 2))  # par y 2 px de margen


def sugerir_estabilizar(temblores: list[float]) -> int:
    t = float(np.percentile(temblores, 75)) if temblores else 0
    return 30 if t > 1.5 else 15 if t > 0.7 else 0


def sugerir_audio(tramos: list[tuple[float, float]]) -> tuple[float, float | None]:
    """Mira el tercio más tranquilo de los tramos (sin contar el silencio total):
    ahí apenas hay sonido 'real' y lo que queda en los agudos es sobre todo soplido."""
    con_sonido = sorted((total, h) for total, h in tramos if total > -60)
    tranquilos = [h for _, h in con_sonido[: max(1, len(con_sonido) // 3)]]
    if not tranquilos:
        return 0.0, None
    agudos = float(np.median(tranquilos))
    return (12.0 if agudos > -62 else 8.0 if agudos > -72 else 0.0), agudos


# ---------- Lectura de muestras con FFmpeg ----------
def _frames(src, t, vf, w, h, pix, n=1):
    ch = 1 if pix == "gray" else 3
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(src),
                          "-frames:v", str(n), "-vf", vf, "-f", "rawvideo", "-pix_fmt", pix, "-"],
                         capture_output=True).stdout
    shape = (-1, h, w) if ch == 1 else (-1, h, w, ch)
    return np.frombuffer(raw, np.uint8)[: len(raw) // (w * h * ch) * w * h * ch].reshape(shape)


def _audio(src, t, dur=3.0):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-t", str(dur), "-i", str(src),
                          "-vn", "-ac", "1", "-ar", str(AUDIO_RATE), "-f", "f32le", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


# ---------- Análisis completo ----------
def suggest(src, progress=None) -> tuple[dict, list[str]]:
    """Devuelve ({control: valor}, [explicaciones]) para la cinta 'src'."""
    def avance(f, texto):
        if progress:
            progress(f, texto)

    info = eng.probe(src)
    dur, w, h = info["duration"], info["width"], info["height"]
    ruido, dominante, p2s, p98s, sats, filas = [], [], [], [], [], []
    for i, t in enumerate(np.linspace(0.1, 0.9, N_FRAMES) * dur):
        avance(0.4 * i / N_FRAMES, "Analizando la imagen…")
        full = _frames(src, t, "format=rgb24", w, h, "rgb24")
        if not len(full):
            continue
        rgb = cv2.resize(full[0], (960, 540), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
        ruido.append(medir_ruido(gray))
        dominante.append(medir_dominante(rgb))
        p2, p98 = medir_niveles(gray)
        p2s.append(p2), p98s.append(p98)
        sats.append(medir_saturacion(rgb))
        filas.append(filas_ruidosas_abajo(cv2.cvtColor(full[0], cv2.COLOR_RGB2GRAY)))

    ganancias = []
    for i, t in enumerate(np.linspace(0.05, 0.95, N_EXPOSURE) * dur):
        avance(0.4 + 0.1 * i / N_EXPOSURE, "Buscando escenas oscuras…")
        fr = _frames(src, t, "scale=160:120", 160, 120, "rgb24")
        if len(fr):
            ganancias.append(medir_exposicion(fr[0]))

    temblores = []
    for i, t in enumerate(np.linspace(0.15, 0.85, N_SHAKE) * dur):
        avance(0.5 + 0.3 * i / N_SHAKE, "Midiendo el temblor de la cámara…")
        fr = _frames(src, t, f"scale={stab.ANALYSIS_W}:{stab.ANALYSIS_H},format=gray",
                     stab.ANALYSIS_W, stab.ANALYSIS_H, "gray", n=50)
        if len(fr) > 2:
            m = np.array([stab.frame_motion(fr[j - 1], fr[j]) for j in range(1, len(fr))])
            temblores.append(float(np.abs(np.diff(m[:, :2], axis=0)).mean()))

    tramos = []
    for i, t in enumerate(np.linspace(0.05, 0.95, N_AUDIO) * dur):
        avance(0.8 + 0.2 * i / N_AUDIO, "Escuchando el soplido del audio…")
        a = _audio(src, t)
        if len(a) > AUDIO_RATE:
            tramos.append(medir_soplido(a))

    if not ruido:
        raise RuntimeError("No se pudo leer ninguna imagen del vídeo")

    sigma, dom = float(np.median(ruido)), float(np.median(dominante))
    p2, p98, sat = float(np.median(p2s)), float(np.median(p98s)), float(np.mean(sats))
    n_filas = int(np.median(filas))
    contraste, brillo = sugerir_contraste_brillo(p2, p98)
    audio_nr, agudos = sugerir_audio(tramos)
    temblor = float(np.percentile(temblores, 75)) if temblores else 0.0
    exposicion, oscuras = sugerir_auto_exposure(ganancias)

    valores = {
        "denoise": sugerir_denoise(sigma),
        "contrast": contraste,
        "brightness": brillo,
        "saturation": sugerir_saturacion(sat),
        "auto_wb": sugerir_auto_wb(dom),
        "auto_exposure": exposicion,
        "crop_bottom": sugerir_crop(n_filas),
        "stabilize": sugerir_estabilizar(temblores),
        "audio_denoise": audio_nr,
    }
    v = valores
    explicacion = [
        f"**Ruido de imagen**: σ = {sigma:.2f} → denoise **{v['denoise']}**",
        f"**Niveles**: negros en {p2:.0f}, blancos en {p98:.0f} (ideal 16–235) → "
        f"contrast **{v['contrast']}**, brightness **{v['brightness']}**",
        f"**Saturación media**: {sat:.0f} (objetivo ~90) → saturation **{v['saturation']}**",
        f"**Escenas oscuras**: {oscuras:.0%} de las muestras (aclararlas más de un 10 %) → "
        f"auto_exposure **{v['auto_exposure']}**",
        f"**Dominante de color**: {dom:.2f} (0 = neutro, 0,5 = muy fuerte) → auto_wb **{v['auto_wb']}**",
        f"**Borde inferior**: {n_filas} fila(s) con ruido o línea negra → crop_bottom **{v['crop_bottom']}**",
        f"**Temblor de cámara**: {temblor:.2f} px (más de 0,7 se nota) → stabilize **{v['stabilize']}**",
        ("**Soplido del audio**: " + (f"agudos en tramos tranquilos a {agudos:.0f} dB"
                                      if agudos is not None else "no hay tramos tranquilos para medirlo")
         + f" → audio_denoise **{v['audio_denoise']}**"),
    ]
    avance(1.0, "Listo")
    return valores, explicacion
