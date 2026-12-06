"""Tests del balance de blancos automático (hi8_color.py)."""
import numpy as np
import pytest

import hi8_color as color


def escena_gris(seed=0) -> np.ndarray:
    """Escena neutra en tonos medios: cada píxel es un gris distinto (R = G = B).
    Hasta 170: con la dominante (x1,2) queda por debajo del codo (los tonos altos se
    corrigen menos a propósito, para no apagar los blancos)."""
    rng = np.random.default_rng(seed)
    gris = rng.integers(60, 170, (240, 320, 1))
    return np.repeat(gris, 3, axis=2).astype(np.uint8)


def con_dominante(img, rgb=(1.2, 1.0, 0.75)) -> np.ndarray:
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


def test_el_blanco_sigue_blanco():
    """Antes: un blanco puro x (0,84, 0,98, 1,18) se volvía gris verdoso y más oscuro."""
    lut = color.correction_lut(np.array([0.84, 0.98, 1.18]))
    assert list(lut[255]) == [255, 255, 255]
    assert list(lut[0]) == [0, 0, 0]
    assert (np.diff(lut.astype(int), axis=0) >= 0).all()   # nunca invierte tonos


def test_conserva_el_brillo():
    """El brillo que percibe el ojo (luma) no baja al quitar la dominante."""
    amarilla = con_dominante(escena_gris(), (1.1, 1.1, 0.8))
    corregida = color.AutoWhiteBalance(strength=1)(amarilla)
    luma = lambda img: float((img.reshape(-1, 3) @ color.LUMA).mean())
    assert luma(corregida) == pytest.approx(luma(amarilla), rel=0.02)


def croma(rgb) -> float:
    """Cuánto color tiene un píxel (diferencia entre su canal más fuerte y el más débil)."""
    return float(max(rgb)) - float(min(rgb))


def parche(rgb) -> np.ndarray:
    return np.full((16, 16, 3), rgb, np.uint8)


def test_saturacion_respeta_blancos_y_grises():
    """Un blanco o gris con un leve tinte (como un traje blanco en una cinta) no cambia."""
    sat = color.Saturation(1.25)
    for rgb in [(255, 255, 255), (138, 146, 145), (200, 203, 205), (60, 60, 62)]:
        np.testing.assert_allclose(sat(parche(rgb))[0, 0], rgb, atol=1)


def test_saturacion_aviva_los_colores():
    piel = (200, 150, 120)
    avivada = color.Saturation(1.25)(parche(piel))[0, 0]
    assert croma(avivada) > croma(piel) * 1.15
    luma = lambda c: float(np.dot(c, color.LUMA))
    assert luma(avivada) == pytest.approx(luma(piel), abs=2)   # el brillo no cambia


def test_saturacion_1_no_cambia_nada():
    img = np.random.default_rng(0).integers(0, 255, (32, 32, 3), dtype=np.uint8)
    np.testing.assert_allclose(color.Saturation(1.0)(img), img, atol=2)  # solo redondeos


def luces(img) -> float:
    """El brillo de las partes claras de la imagen (como lo mide la exposición automática)."""
    return float(np.percentile(img.reshape(-1, 3) @ color.LUMA, color.EXPOSURE_PERCENTILE))


def escena(maximo, invertida=False) -> np.ndarray:
    """Escena gris: un degradado de 20 a 'maximo' (como una imagen real, sin ruido de píxel
    a píxel, que al reducir la imagen para medirla se promediaría)."""
    fila = np.linspace(20, maximo, 320)[::-1 if invertida else 1]
    return np.repeat(np.tile(fila, (240, 1))[..., None], 3, axis=2).astype(np.uint8)


def test_exposicion_aclara_escena_oscura():
    oscura = escena(180)                                     # como la iglesia de la cinta 4
    aclarada = color.AutoExposure(1)(oscura)
    assert luces(oscura) < 180 and luces(aclarada) > 210
    assert aclarada.min() == oscura.min() or aclarada.min() > oscura.min()  # nada se oscurece


def test_exposicion_no_toca_escena_bien_iluminada():
    buena = escena(240)
    np.testing.assert_array_equal(color.AutoExposure(1)(buena), buena)


def test_exposicion_limitada_y_sin_quemar():
    lut = color.correction_lut(np.full(3, color.MAX_EXPOSURE))
    assert list(lut[0]) == [0, 0, 0] and list(lut[255]) == [255, 255, 255]
    noche = escena(60)                                       # muy oscura: como mucho x1,4
    assert luces(color.AutoExposure(1)(noche)) <= luces(noche) * color.MAX_EXPOSURE + 1


def test_exposicion_cambio_de_escena_inmediato_y_dentro_suave():
    expo = color.AutoExposure(1)
    expo(escena(240))                                        # escena luminosa...
    tras_corte = expo(escena(170, invertida=True))                   # ...corte a otra oscura: de golpe
    assert luces(tras_corte) > 210
    expo = color.AutoExposure(1)
    expo(escena(240))
    menos_luz = (escena(240) * 0.85).astype(np.uint8)        # se va un poco la luz
    poco_a_poco = expo(menos_luz)
    assert luces(poco_a_poco) < luces(menos_luz) + 3         # sin corte: se adapta despacio


def test_exposicion_ignora_un_frame_suelto():
    """Un flash de un solo frame no debe cambiar la exposición de la escena."""
    expo = color.AutoExposure(1)
    oscura = escena(170)
    antes = expo(oscura)
    expo(np.full_like(oscura, 250))                          # flash
    np.testing.assert_array_equal(expo(oscura), antes)       # vuelve exactamente igual
