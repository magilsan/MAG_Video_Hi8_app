"""Balance de blancos automático ('gray world' suavizado en el tiempo).

Idea: en una escena normal, la media de todos los colores debería ser gris.
Si la media sale amarillenta (más rojo y verde que azul), la cinta tiene una
dominante de color y se corrige multiplicando cada canal por una 'ganancia'.

- Se mide en una versión pequeña del frame (rápido) y sin píxeles casi negros o
  casi blancos (no aportan información de color fiable).
- Las ganancias se suavizan en el tiempo para que el color no parpadee.
- 'strength' (0 a 1) decide cuánto se corrige: 1 = del todo, 0.5 = la mitad.
"""
import cv2
import numpy as np

SAMPLE_W, SAMPLE_H = 160, 120
MIN_GAIN, MAX_GAIN = 0.7, 1.4      # nunca corregir más de esto (evita colores raros)
SMOOTHING = 1 / 25                 # peso de cada frame nuevo: ~1 s para adaptarse a 25 fps


def measure_gains(frame: np.ndarray) -> np.ndarray:
    """Ganancias (una por canal) que harían gris la media del frame."""
    small = cv2.resize(frame, (SAMPLE_W, SAMPLE_H), interpolation=cv2.INTER_AREA)
    pixels = small.reshape(-1, 3).astype(np.float32)
    luma = pixels.mean(axis=1)
    useful = (luma > 30) & (luma < 230)
    if useful.sum() < 100:          # frame casi negro o quemado: no tocar
        return np.ones(3)
    means = pixels[useful].mean(axis=0)
    gains = means.mean() / np.maximum(means, 1.0)   # mantiene el brillo general
    return np.clip(gains, MIN_GAIN, MAX_GAIN)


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
        # Tabla (LUT) con el resultado para cada valor 0-255 de cada canal: muy rápido
        lut = np.clip(np.arange(256)[:, None] * gains[None, :], 0, 255).astype(np.uint8)
        return cv2.LUT(frame, lut.reshape(1, 256, 3))
