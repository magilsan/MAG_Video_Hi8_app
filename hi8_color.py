"""Balance de blancos automático ('gray world' suavizado en el tiempo).

Idea: en una escena normal, la media de todos los colores debería ser gris.
Si la media sale amarillenta (más rojo y verde que azul), la cinta tiene una
dominante de color y se corrige multiplicando cada canal por una 'ganancia'.

- Se mide en una versión pequeña del frame (rápido) y sin píxeles casi negros o
  casi blancos (no aportan información de color fiable).
- Las ganancias se suavizan en el tiempo para que el color no parpadee.
- 'strength' (0 a 1) decide cuánto se corrige: 1 = del todo, 0.5 = la mitad.
- Se conserva el brillo que percibe el ojo (que ve el verde mucho más que el azul).
- Los blancos no se tocan: la corrección es completa hasta los tonos altos y desde ahí
  se va desvaneciendo hasta el blanco. Si no, un blanco puro (255, 255, 255) multiplicado
  por, p. ej., (0,9, 0,95, 1,2) quedaría en (229, 242, 255): gris azulado y más oscuro.
"""
import cv2
import numpy as np

SAMPLE_W, SAMPLE_H = 160, 120
MIN_GAIN, MAX_GAIN = 0.7, 1.4      # nunca corregir más de esto (evita colores raros)
SMOOTHING = 1 / 25                 # peso de cada frame nuevo: ~1 s para adaptarse a 25 fps
KNEE = 210                         # por encima de este valor se protege el blanco
LUMA = np.array([0.299, 0.587, 0.114])   # cuánto aporta cada canal (R, G, B) al brillo


def measure_gains(frame: np.ndarray) -> np.ndarray:
    """Ganancias (una por canal) que harían gris la media del frame."""
    small = cv2.resize(frame, (SAMPLE_W, SAMPLE_H), interpolation=cv2.INTER_AREA)
    pixels = small.reshape(-1, 3).astype(np.float32)
    luma = pixels.mean(axis=1)
    useful = (luma > 30) & (luma < 230)
    if useful.sum() < 100:          # frame casi negro o quemado: no tocar
        return np.ones(3)
    means = pixels[useful].mean(axis=0)
    gray = means @ LUMA                              # el gris final tiene el mismo brillo
    gains = gray / np.maximum(means, 1.0)
    return np.clip(gains, MIN_GAIN, MAX_GAIN)


def correction_lut(gains: np.ndarray) -> np.ndarray:
    """Tabla (LUT) con el resultado para cada valor 0-255 de cada canal: muy rápido.
    Hasta el 'codo' (tonos altos) se aplica la ganancia entera; desde ahí, una recta lleva
    hasta 255. Así el negro sigue en 0 y el blanco puro sigue en 255 en los tres canales."""
    x = np.arange(256, dtype=np.float32)[:, None]
    knee = np.minimum(KNEE, 240 / gains)[None, :]   # con ganancias altas, el codo baja
    top = knee * gains[None, :]                     # adónde llega el codo tras la ganancia
    lut = np.where(x <= knee, x * gains[None, :], top + (x - knee) * (255 - top) / (255 - knee))
    return np.clip(np.round(lut), 0, 255).astype(np.uint8)


class AutoWhiteBalance:
    """Se crea uno por vídeo: recuerda la corrección de los frames anteriores."""

    def __init__(self, strength: float):
        self.strength = strength
        self.log_gains = None       # se trabaja en logaritmos: x1.2 y x0.83 son simétricos

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        target = np.log(measure_gains(frame))
        if self.log_gains is None:
            self.log_gains = target
        else:                       # media móvil exponencial: se acerca poco a poco al objetivo
            self.log_gains = self.log_gains + SMOOTHING * (target - self.log_gains)
        gains = np.exp(self.strength * self.log_gains)
        lut = correction_lut(gains)
        return cv2.LUT(frame, lut.reshape(1, 256, 3))


# ---------- Saturación que respeta los blancos ----------
# 'Croma' = cuánto se aleja un píxel del gris (0 = blanco, gris o negro puros).
# Los tonos casi neutros (blancos, grises) no se saturan: en una cinta suelen tener un leve
# tinte (azulado, verdoso) que, al saturar, haría que un traje blanco pareciera sucio.
NEUTRAL_CHROMA = 6     # hasta aquí no se toca (blancos y grises con su pequeño tinte)
FULL_CHROMA = 20       # desde aquí se aplica la saturación entera (pieles, ropa de color…)


class Saturation:
    def __init__(self, amount: float):
        # Ganancia para cada croma 0..510: 1 en los neutros, 'amount' en los colores,
        # y una transición suave entre ambos (smoothstep) para que no se note el paso
        c = np.arange(511, dtype=np.float32)
        t = np.clip((c - NEUTRAL_CHROMA) / (FULL_CHROMA - NEUTRAL_CHROMA), 0, 1)
        self.gain = 1 + (amount - 1) * t * t * (3 - 2 * t)

    def __call__(self, frame: np.ndarray) -> np.ndarray:
        # YCrCb separa el brillo (Y) del color (Cr, Cb): se cambia el color sin tocar el brillo.
        # Se usan operaciones de OpenCV, 4 veces más rápidas que las equivalentes de numpy.
        y, cr, cb = cv2.split(cv2.cvtColor(frame, cv2.COLOR_RGB2YCrCb))
        chroma = cv2.add(cv2.absdiff(cr, 128), cv2.absdiff(cb, 128), dtype=cv2.CV_16U)
        g = self.gain[chroma]                                 # ganancia de cada píxel
        cr, cb = (np.clip(cv2.subtract(ch, 128, dtype=cv2.CV_32F) * g + 128.5, 0, 255)
                  .astype(np.uint8) for ch in (cr, cb))
        return cv2.cvtColor(cv2.merge([y, cr, cb]), cv2.COLOR_YCrCb2RGB)
