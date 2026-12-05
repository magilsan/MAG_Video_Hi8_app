"""Tests de la estabilización (hi8_stabilizer.py) con imágenes sintéticas."""
import cv2
import numpy as np
import pytest

import hi8_stabilizer as stab

W, H = stab.ANALYSIS_W, stab.ANALYSIS_H


def textura(seed=0, w=W + 100, h=H + 100) -> np.ndarray:
    """Imagen gris aleatoria y suavizada: tiene 'esquinas' que el flujo óptico puede seguir."""
    rng = np.random.default_rng(seed)
    img = rng.integers(0, 256, (h, w), dtype=np.uint8)
    return cv2.GaussianBlur(img, (0, 0), 3)


def mover(img, dx, dy) -> np.ndarray:
    m = np.float32([[1, 0, dx], [0, 1, dy]])
    return cv2.warpAffine(img, m, (img.shape[1], img.shape[0]), borderMode=cv2.BORDER_REFLECT)


def test_detecta_desplazamiento():
    a = textura()[:H, :W]
    b = mover(textura(), 5, -3)[:H, :W]
    dx, dy, da = stab.frame_motion(a, b)
    assert dx == pytest.approx(5, abs=0.5)
    assert dy == pytest.approx(-3, abs=0.5)
    assert da == pytest.approx(0, abs=0.01)


def test_suavizado_de_linea_recta_no_cambia():
    recta = np.stack([np.arange(50.0)] * 3, axis=1)
    np.testing.assert_allclose(stab.smooth(recta, 5)[5:-5], recta[5:-5])


def test_correcciones_limitadas_al_margen_del_zoom():
    sacudidas = [(50.0 * (-1) ** i, 0.0, 0.1) for i in range(30)]  # temblor enorme
    corr = stab.corrections(sacudidas, radius=5)
    assert np.abs(corr[:, 0]).max() <= (stab.ZOOM - 1) / 2 * W + 1e-9
    assert np.abs(corr[:, 2]).max() <= stab.MAX_ANGLE + 1e-9


def test_estabilizar_reduce_el_temblor():
    """Simula una cámara en mano: la imagen tiembla unos píxeles en cada frame."""
    base = textura(seed=1)
    rng = np.random.default_rng(2)
    temblor = rng.normal(0, 3, (40, 2))
    frames = [mover(base, dx, dy)[50:50 + H, 50:50 + W] for dx, dy in temblor]

    def temblor_medio(fs):
        m = np.array([stab.frame_motion(fs[i - 1], fs[i]) for i in range(1, len(fs))])
        return np.abs(m[:, :2]).mean()

    motions = [(0.0, 0.0, 0.0)] + [stab.frame_motion(frames[i - 1], frames[i])
                                   for i in range(1, len(frames))]
    mats = stab.warp_matrices(stab.corrections(motions, radius=15), W, H)
    estabilizados = [stab.warp(f, m) for f, m in zip(frames, mats)]

    antes, despues = temblor_medio(frames), temblor_medio(estabilizados)
    assert despues < antes * 0.5, f"temblor antes {antes:.2f} px, después {despues:.2f} px"
