"""Tests del motor (hi8_engine.py): análisis, filtros y procesado completo."""
import threading
from pathlib import Path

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


def test_lote_procesa_todos_los_videos(video, tmp_path):
    """El lote usa el MISMO botón de parar para todos los vídeos. Antes, el motor lo
    'pulsaba' por dentro al acabar cada vídeo y el segundo salía como cancelado."""
    stop = threading.Event()
    for i in range(3):
        out = eng.process(video, tmp_path / f"v{i}.mp4", eng.Params(ai_blend=0), stop=stop)
        assert out.exists()
    assert not stop.is_set()


# ---------- Fotogramas sueltos ----------
@pytest.mark.parametrize("segundos, texto", [
    (600, "00h10m00s"), (3725, "01h02m05s"), (90.5, "00h01m30.5s"),
])
def test_nombre_de_posicion(segundos, texto):
    assert eng.position_label(segundos) == texto


def test_guardar_fotograma_original_y_restaurado(video, tmp_path):
    import cv2
    original = eng.save_frame(video, 1, tmp_path)
    restaurado = eng.save_frame(video, 1, tmp_path, eng.Params(ai_blend=0, auto_wb=0.5))
    assert original.name == "prueba_00h00m01s.jpg"
    assert restaurado.name == "prueba_00h00m01s_restaurado.jpg"
    for f in (original, restaurado):
        assert cv2.imread(str(f)).shape == (1080, 1440, 3)   # 4:3


def test_fotograma_fuera_del_video_da_error(video, tmp_path):
    with pytest.raises(ValueError):
        eng.save_frame(video, 60, tmp_path)   # el vídeo de prueba dura 3 s


# ---------- Igualar el volumen ----------
def test_ganancia_hasta_el_objetivo():
    assert eng.loudness_gain(-21.6) == pytest.approx(5.6)   # cinta baja: subir
    assert eng.loudness_gain(-10) == pytest.approx(-6)      # cinta alta: bajar
    assert eng.loudness_gain(-60) == eng.MAX_GAIN_DB        # límite
    assert eng.loudness_gain(None) == 0                     # sin audio: no tocar


def test_orden_de_filtros_de_audio():
    f = eng.audio_filters(eng.Params(audio_denoise=10), gain_db=5)
    assert f[0].startswith("afftdn")         # primero quitar soplido
    assert f[1] == "volume=5.00dB"           # luego ajustar volumen
    assert f[2].startswith("alimiter")       # y al final proteger los picos
    assert eng.audio_filters(eng.Params(), None) == []   # nada que hacer: audio copiado


def _video_con_volumen(path, db):
    import subprocess
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=320x240:rate=25:duration=4",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=4",
                    "-af", f"volume={db}dB", "-c:v", "mpeg4", "-c:a", "aac", "-shortest",
                    str(path)], check=True)
    return path


def test_igualar_volumen_de_dos_cintas(tmp_path, monkeypatch):
    monkeypatch.setattr(eng, "LOUDNESS_CACHE", tmp_path / "volumen.json")
    alta = _video_con_volumen(tmp_path / "alta.mp4", 0)
    # -8 dB: dentro del límite de MAX_GAIN_DB (con -12 haría falta subir 17,8 dB y el
    # límite de seguridad de 15 dB lo impediría, como comprueba test_ganancia_hasta_el_objetivo)
    baja = _video_con_volumen(tmp_path / "baja.mp4", -8)
    antes = eng.measure_loudness(alta) - eng.measure_loudness(baja)
    assert antes == pytest.approx(8, abs=0.5)

    p = eng.Params(ai_blend=0, normalize_audio=True)
    salidas = [eng.process(v, tmp_path / f"{v.stem}_out.mp4", p) for v in (alta, baja)]
    niveles = [eng.measure_loudness(s) for s in salidas]
    assert niveles[0] == pytest.approx(eng.TARGET_LUFS, abs=1)
    assert niveles[1] == pytest.approx(niveles[0], abs=0.5)   # ¡ya suenan igual!
    assert (tmp_path / "volumen.json").exists()               # medidas guardadas en caché


# ---------- Pausar y seguir otro día ----------
def _pausar_a_los(frames, pause):
    """Función de progreso que pulsa «Pausar» cuando se llevan 'frames' frames."""
    return lambda f, n, tot, eta, phase: pause.set() if n >= frames else None


def test_pausar_y_reanudar(video, tmp_path):
    out = tmp_path / "cinta_restaurado.mp4"
    p = eng.Params(ai_blend=0, auto_wb=0.5, audio_denoise=10)
    pause = threading.Event()
    with pytest.raises(eng.Paused) as e:
        eng.process_full(video, out, p, progress=_pausar_a_los(20, pause), pause=pause)
    assert 0.5 < e.value.seconds < 2.5            # se paró a mitad
    assert not out.exists()                        # aún no está terminado…
    assert list(eng.parts_dir(out).glob("parte_*.mkv"))   # …pero lo hecho se guarda

    pause.clear()                                  # otro día: «Procesar» otra vez
    eng.process_full(video, out, eng.Params(ai_blend=0, contrast=2), pause=pause)
    assert eng.count_frames(out) == 75             # 3 s × 25 fps: ni falta ni sobra ninguno
    s = probe_streams(out)
    assert float(s["audio"]["duration"]) == pytest.approx(3, abs=0.1)
    assert not eng.parts_dir(out).exists()         # los trozos se borran al unirlos


def test_reanudar_usa_los_ajustes_del_principio(video, tmp_path):
    """Si no, la cinta cambiaría de aspecto a mitad."""
    out = tmp_path / "cinta_restaurado.mp4"
    pause = threading.Event()
    with pytest.raises(eng.Paused):
        eng.process_full(video, out, eng.Params(ai_blend=0, contrast=1.3),
                         progress=_pausar_a_los(20, pause), pause=pause)
    assert eng.saved_params(out).contrast == 1.3


def test_cancelar_borra_los_trozos(video, tmp_path):
    out = tmp_path / "cinta_restaurado.mp4"
    pause, stop = threading.Event(), threading.Event()
    with pytest.raises(eng.Paused):
        eng.process_full(video, out, eng.Params(ai_blend=0),
                         progress=_pausar_a_los(20, pause), pause=pause)
    pause.clear()
    with pytest.raises(eng.Cancelled):
        eng.process_full(video, out, eng.Params(ai_blend=0),
                         progress=_pausar_a_los(10, stop), stop=stop)
    assert not eng.parts_dir(out).exists() and not out.exists()


def test_trozo_cortado_de_golpe_se_aprovecha(video, tmp_path):
    """Simula un apagón: el trozo a medias se lee hasta donde llegó y se sigue desde ahí."""
    out = tmp_path / "cinta_restaurado.mp4"
    eng.process_full(video, out, eng.Params(ai_blend=0))
    folder = eng.parts_dir(out)
    folder.mkdir()
    (folder / "ajustes.json").write_text('{"ai_blend": 0}')
    cortado = folder / "parte_001.mkv"
    datos = (tmp_path / "entero.mp4")
    eng.process(video, datos, eng.Params(ai_blend=0), part=True)
    cortado.write_bytes(datos.read_bytes()[: datos.stat().st_size * 2 // 3])  # «se fue la luz»
    out.unlink()
    eng.process_full(video, out, eng.Params(ai_blend=0))
    assert eng.count_frames(out) == 75


def test_unir_trozos_con_ruta_relativa_y_comillas(video, tmp_path, monkeypatch):
    """Caso real: la salida quedó en «'/Volumes/…'» (relativa, con comillas) y al unir
    ffmpeg no encontraba los trozos. Ahora la lista lleva rutas absolutas."""
    monkeypatch.chdir(tmp_path)
    out = Path("'carpeta'") / "cinta_restaurado.mp4"
    out.parent.mkdir()
    pause = threading.Event()
    with pytest.raises(eng.Paused):
        eng.process_full(video, out, eng.Params(ai_blend=0), progress=_pausar_a_los(20, pause), pause=pause)
    pause.clear()
    eng.process_full(video, out, eng.Params(ai_blend=0), pause=pause)
    assert eng.count_frames(out) == 75


# ---------- Archivos DV (MiniDV) ----------
@pytest.fixture(scope="module")
def dv(tmp_path_factory):
    """Como un archivo DV de MiniDV: 720x576, entrelazado, 16:9 y audio PCM (sin comprimir)."""
    import subprocess
    path = tmp_path_factory.mktemp("dv") / "minidv.dv"
    subprocess.run(["ffmpeg", "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc2=size=720x576:rate=25:duration=3",
                    "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
                    "-target", "pal-dv", "-aspect", "16:9", "-shortest", str(path)], check=True)
    return path


def test_dv_es_entrelazado_y_panoramico(dv, video):
    i = eng.probe(dv)
    assert i["interlaced"] and eng.is_wide(i)
    assert eng.out_size(i, eng.Params()) == (1920, 1080)
    assert eng.out_size(i, eng.Params(aspect="4:3")) == (1440, 1080)    # se puede forzar
    # La Portta marca todo como 16:9 aunque la cinta sea 4:3: sus vídeos siguen en 4:3
    hd = eng.probe(video)
    assert not eng.is_wide(hd) and eng.out_size(hd, eng.Params()) == (1440, 1080)
    assert eng.out_size(hd, eng.Params(aspect="16:9")) == (1920, 1080)


def test_dv_completo_sale_en_16_9(dv, tmp_path):
    out = tmp_path / "minidv_restaurado.mp4"
    eng.process_full(dv, out, eng.Params(ai_blend=0, stabilize=15, auto_wb=0.3))
    s = probe_streams(out)
    assert (s["video"]["width"], s["video"]["height"]) == (1920, 1080)
    assert s["audio"]["codec_name"] == "aac"                  # el PCM del DV pasa a AAC
    assert eng.count_frames(out) == 75


def test_preview_de_dv_con_audio_pcm(dv, tmp_path):
    """Antes el audio se copiaba tal cual al MP4, y el PCM del DV no cabe en un MP4."""
    out = tmp_path / "preview.mp4"
    eng.process(dv, out, eng.Params(ai_blend=0), start=0, dur=2, side_by_side=True)
    s = probe_streams(out)
    assert s["video"]["width"] == 3840 and s["audio"]["codec_name"] == "aac"


def test_fotograma_de_dv_en_16_9(dv, tmp_path):
    import cv2
    f = eng.save_frame(dv, 1, tmp_path)
    assert cv2.imread(str(f)).shape[:2] == (1080, 1920)
