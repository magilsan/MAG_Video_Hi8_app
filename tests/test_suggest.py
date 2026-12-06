"""Tests de la sugerencia automática de ajustes (hi8_suggest.py)."""
import numpy as np
import pytest

import hi8_app as app
import hi8_suggest as sug

rng = np.random.default_rng(0)


# ---------- Medidas ----------
def test_mide_el_ruido_añadido():
    plana = np.full((540, 960), 128.0)
    ruidosa = np.clip(plana + rng.normal(0, 5, plana.shape), 0, 255).astype(np.uint8)
    assert sug.medir_ruido(plana.astype(np.uint8)) == pytest.approx(0, abs=0.01)
    assert sug.medir_ruido(ruidosa) == pytest.approx(5, rel=0.1)


def test_detecta_filas_ruidosas_abajo():
    img = np.tile(np.linspace(50, 200, 1080)[:, None], (1, 1920)).astype(np.uint8)  # degradado limpio
    assert sug.filas_ruidosas_abajo(img) == 0
    img[-3:] = rng.integers(0, 256, (3, 1920))     # 3 filas de basura al final
    assert sug.filas_ruidosas_abajo(img) == 3


def test_soplido_esta_en_los_agudos():
    t = np.arange(sug.AUDIO_RATE * 2) / sug.AUDIO_RATE
    tono = 0.1 * np.sin(2 * np.pi * 440 * t)              # sonido grave limpio
    soplido = rng.normal(0, 0.01, t.shape)                # ruido blanco = 'shhh'
    _, agudos_tono = sug.medir_soplido(tono)
    _, agudos_soplido = sug.medir_soplido(tono + soplido)
    assert agudos_tono < -80
    assert agudos_soplido > -50


# ---------- Reglas ----------
def test_reglas_de_referencia():
    assert sug.sugerir_denoise(0.45) == 2.5          # la referencia calibrada
    assert sug.sugerir_denoise(5) == 8               # límite máximo
    assert sug.sugerir_auto_wb(0.05) == 0            # color neutro: no tocar
    assert sug.sugerir_auto_wb(0.5) == 0.7           # dominante fuerte
    assert sug.sugerir_crop(0) == 0
    assert sug.sugerir_crop(2) == 4                  # par + margen
    assert sug.sugerir_estabilizar([0.2, 0.3]) == 0
    assert sug.sugerir_estabilizar([2.0, 2.5]) == 30
    assert sug.sugerir_auto_exposure([1.0] * 20) == (0.0, 0.0)          # todo bien iluminado
    assert sug.sugerir_auto_exposure([1.0] * 8 + [1.3] * 2)[0] == 0.5    # 20 % oscuras
    assert sug.sugerir_auto_exposure([1.0] * 5 + [1.4] * 5)[0] == 0.7    # 50 % oscuras
    assert sug.sugerir_auto_exposure([]) == (0.0, 0.0)


def test_contraste_y_brillo():
    assert sug.sugerir_contraste_brillo(16, 235) == (1.0, 0.0)   # ya perfecto
    contraste, _ = sug.sugerir_contraste_brillo(40, 218)         # imagen apagada
    assert contraste > 1.1
    _, brillo = sug.sugerir_contraste_brillo(10, 150)            # imagen oscura
    assert brillo > 0


def test_saturacion_alta_no_se_sube():
    assert sug.sugerir_saturacion(150) == 1.0
    assert sug.sugerir_saturacion(60) == 1.25


def test_audio_sin_tramos_tranquilos():
    assert sug.sugerir_audio([(-90, -120)]) == (0.0, None)   # todo silencio


# ---------- Con el vídeo de prueba ----------
def test_suggest_completo(video):
    valores, explicacion = sug.suggest(video)
    assert set(valores) <= set(app.CONTROL_NAMES)   # solo controles que existen
    assert len(explicacion) == 8
    assert valores["auto_exposure"] in (0.0, 0.5, 0.7)
    assert 1.5 <= valores["denoise"] <= 8
