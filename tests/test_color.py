"""Tests del balance de blancos automático (hi8_color.py)."""
import numpy as np
import pytest

import hi8_color as color


def escena_gris(seed=0) -> np.ndarray:
    """Escena neutra: cada píxel es un gris distinto (R = G = B)."""
    rng = np.random.default_rng(seed)
    gris = rng.integers(60, 200, (240, 320, 1))
    return np.repeat(gris, 3, axis=2).astype(np.uint8)


def con_dominante(img, rgb=(1.2, 1.0, 0.7)) -> np.ndarray:
    """Simula una cinta amarillenta: más rojo, menos azul."""
    return np.clip(img * np.array(rgb), 0, 255).astype(np.uint8)


def desequilibrio(img) -> float:
    """Diferencia entre el canal más fuerte y el más débil (0 = perfectamente neutro)."""
    medias = img.reshape(-1, 3).mean(axis=0)
    return float(medias.max() - medias.min())


def test_corrige_dominante_amarilla():
    amarilla = con_dominante(escena_gris())
    corregida = color.AutoWhiteBalance(strength=1)(amarilla)
    assert desequilibrio(amarilla) > 50
    assert desequilibrio(corregida) < 3


def test_intensidad_media_corrige_a_medias():
    amarilla = con_dominante(escena_gris())
    media = color.AutoWhiteBalance(strength=0.5)(amarilla)
    total = color.AutoWhiteBalance(strength=1)(amarilla)
    assert desequilibrio(total) < desequilibrio(media) < desequilibrio(amarilla)


def test_escena_neutra_no_cambia():
    gris = escena_gris()
    np.testing.assert_allclose(color.AutoWhiteBalance(1)(gris), gris, atol=1)


def test_ganancias_limitadas():
    roja = np.zeros((120, 160, 3), np.uint8)
    roja[..., 0] = 200
    roja[..., 1:] = 40  # dominante exagerada
    gains = color.measure_gains(roja)
    assert gains.min() >= color.MIN_GAIN and gains.max() <= color.MAX_GAIN


def test_frame_negro_no_se_toca():
    assert color.measure_gains(np.zeros((120, 160, 3), np.uint8)) == pytest.approx([1, 1, 1])


def test_cambio_de_luz_se_adapta_poco_a_poco():
    """Un cambio brusco de color no debe corregirse de golpe (evita parpadeos)."""
    wb = color.AutoWhiteBalance(1)
    wb(escena_gris())                          # empieza con escena neutra
    amarilla = con_dominante(escena_gris())
    primero = wb(amarilla)                     # 1 frame después: casi sin corregir
    for _ in range(100):                       # 4 s después: corregido
        ultimo = wb(amarilla)
    assert desequilibrio(primero) > 40
    assert desequilibrio(ultimo) < 3
