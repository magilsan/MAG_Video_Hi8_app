"""Tests del motor (hi8_engine.py): análisis, filtros y procesado completo."""
import threading

import pytest

import hi8_engine as eng
from conftest import probe_streams

PROGRESIVO = {"interlaced": False}
ENTRELAZADO = {"interlaced": True}


# ---------- Funciones pequeñas ----------
@pytest.mark.parametrize("texto, segundos", [
    ("00:01:00", 60),
    ("1:30", 90),
    ("10", 600),          # un número solo = minutos
    ("01:02:03", 3723),
])
def test_parse_time(texto, segundos):
    assert eng.parse_time(texto) == segundos


def test_cadena_progresivo_no_desentrelaza():
    chain = eng.phase1_chain(PROGRESIVO, eng.Params())
    assert "bwdif" not in chain
    assert "hqdn3d" in chain
    assert chain.endswith("scale=1440:1080:flags=lanczos,setsar=1")  # 4:3 al final


def test_cadena_entrelazado_o_forzado_desentrelaza():
    assert eng.phase1_chain(ENTRELAZADO, eng.Params()).startswith("bwdif")
    assert eng.phase1_chain(PROGRESIVO, eng.Params(force_deint=True)).startswith("bwdif")


def test_cadena_opciones():
    p = eng.Params(crop_bottom=16, chroma_shift=2, denoise=0, sharpen=0)
    chain = eng.phase1_chain(PROGRESIVO, p)
    assert "crop=iw:ih-16:0:0" in chain
    assert "chromashift=cbh=2:crh=2" in chain
    assert "hqdn3d" not in chain    # denoise 0 = sin reducción de ruido
    assert "unsharp" not in chain   # sharpen 0 = sin enfoque


# ---------- Con un vídeo real (generado en conftest.py) ----------
def test_probe(video):
    info = eng.probe(video)
    assert (info["width"], info["height"]) == (1920, 1080)
    assert info["fps"] == 25
    assert not info["interlaced"]
    assert info["duration"] == pytest.approx(3, abs=0.1)


def test_procesado_completo(video, tmp_path):
    out = tmp_path / "salida.mp4"
    p = eng.Params(ai_blend=0, stabilize=15, audio_denoise=10, auto_wb=0.5,
                   codec="hevc", bitrate="4M")
    eng.process(video, out, p)
    s = probe_streams(out)
    assert s["video"]["codec_name"] == "hevc"
    assert (s["video"]["width"], s["video"]["height"]) == (1440, 1080)  # 4:3
    assert float(s["video"]["duration"]) == pytest.approx(3, abs=0.1)   # no se corta
    assert s["audio"]["codec_name"] == "aac"


def test_preview_lado_a_lado_siempre_h264(video, tmp_path):
    out = tmp_path / "preview.mp4"
    eng.process(video, out, eng.Params(ai_blend=0, codec="hevc"),
                start=1, dur=1, side_by_side=True)
    s = probe_streams(out)
    assert s["video"]["width"] == 2 * 1440          # antes + después
    assert s["video"]["codec_name"] == "h264"       # para que el navegador lo reproduzca


def test_cancelar_borra_el_archivo(video, tmp_path):
    out = tmp_path / "cancelado.mp4"
    stop = threading.Event()
    stop.set()  # cancelado desde el principio
    with pytest.raises(eng.Cancelled):
        eng.process(video, out, eng.Params(ai_blend=0), stop=stop)
    assert not out.exists()
