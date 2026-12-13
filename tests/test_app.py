"""Tests de la interfaz (hi8_app.py): parámetros, perfiles y utilidades."""
import json
from pathlib import Path

import pytest

import hi8_app as app
import hi8_engine as eng

@pytest.fixture(autouse=True)
def datos_aparte(tmp_path, monkeypatch):
    """'autouse': se aplica a todos los tests de este archivo. Así los tests no tocan el
    registro ni la última sesión de verdad, y no esperan minutos a ningún disco."""
    monkeypatch.setattr(app, "SESSION_FILE", tmp_path / "sesion" / "ultima_sesion.json")
    monkeypatch.setattr(app, "LOG_FILE", tmp_path / "logs" / "registro.txt")
    monkeypatch.setattr(app, "DISK_POLL", 0.01)
    monkeypatch.setattr(app, "DISK_WAIT", 0.1)


VALORES = [2.5, 1.1, 0.0, 1.2, 0.4, 0.6, False, "8M", 16, 2,
           "360 (rápido)", "HEVC / H.265 (mitad de tamaño)", 30, 12, 0.5, True, 0.7,
           "16:9 (panorámico)"]


def test_make_params_traduce_la_interfaz():
    p = app.make_params(*VALORES)
    assert p.ai_res == 360
    assert p.codec == "hevc"
    assert (p.crop_bottom, p.stabilize, p.audio_denoise, p.auto_wb) == (16, 30, 12, 0.5)
    assert p.normalize_audio is True
    assert p.auto_exposure == 0.7
    assert p.aspect == "16:9"


def test_formato_de_imagen():
    assert [app.aspect_value(t) for t in ("Automático", "4:3", "16:9 (panorámico)")] == ["auto", "4:3", "16:9"]


def test_perfil_minidv_es_valido():
    """El perfil de serie para DV carga sin errores y es más suave que el de Hi8."""
    p = app.make_params(*app.load_profile("MiniDV (archivos DV)"))
    assert p.denoise < eng.Params().denoise and p.sharpen < eng.Params().sharpen
    assert p.aspect == "auto" and p.crop_bottom == 0


def test_hay_un_nombre_por_cada_control():
    assert len(app.CONTROL_NAMES) == len(VALORES)


def test_perfil_por_defecto_coincide_con_los_valores_del_motor():
    """Si alguien cambia un valor por defecto en un sitio y no en el otro, este test avisa."""
    datos = json.loads((app.PROFILES_DIR / "Por defecto.json").read_text())
    assert set(datos) == set(app.CONTROL_NAMES)
    assert app.make_params(*app.load_profile("Por defecto")) == eng.Params()


def test_guardar_y_cargar_perfil(tmp_path, monkeypatch):
    # monkeypatch cambia cosas solo durante este test: así no tocamos los perfiles reales
    monkeypatch.setattr(app, "PROFILES_DIR", tmp_path)
    monkeypatch.setattr(app.gr, "Info", lambda msg: None)
    app.save_profile("Boda / 1994!", *VALORES)
    assert app.list_profiles() == ["Boda 1994"]  # símbolos raros eliminados
    assert app.load_profile("Boda 1994") == VALORES


def test_perfil_sin_nombre_da_error():
    with pytest.raises(app.gr.Error):
        app.save_profile("  !! ", *VALORES)


def test_disco_externo():
    assert app.is_external(Path("/Volumes/NO NAME/video.mp4"))
    assert not app.is_external(Path.home() / "Desktop" / "video.mp4")


@pytest.mark.parametrize("segundos, texto", [(75, "1 min 15s"), (3 * 3600 + 5 * 60, "3h 05min")])
def test_formato_tiempo_restante(segundos, texto):
    assert app.fmt_eta(segundos) == texto


def test_cada_control_de_la_interfaz_tiene_su_nombre():
    """La lista de controles de la página debe seguir el orden de CONTROL_NAMES:
    si no, un perfil cargaría cada valor en el control equivocado."""
    assert [c.label.split("(")[-1].split(")")[0].split(",")[0] for c in app.controls] == app.CONTROL_NAMES


def test_carpeta_de_perfiles_configurable(tmp_path):
    """La app empaquetada guarda los perfiles fuera del .app con la variable HI8_PROFILES_DIR."""
    import os
    import subprocess
    import sys
    env = {**os.environ, "HI8_PROFILES_DIR": str(tmp_path)}
    out = subprocess.run([sys.executable, "-c", "import hi8_app; print(hi8_app.PROFILES_DIR)"],
                         capture_output=True, text=True, env=env, cwd=Path(app.__file__).parent).stdout
    assert out.strip().splitlines()[-1] == str(tmp_path)


class Resultado:  # imita lo que devuelve subprocess.run
    def __init__(self, returncode, stdout=""):
        self.returncode, self.stdout = returncode, stdout


def test_elegir_videos_anade_sin_repetir(monkeypatch):
    """El selector de macOS devuelve rutas; se añaden a las que ya había, sin duplicados."""
    monkeypatch.setattr(app.subprocess, "run", lambda *a, **k: Resultado(0, "/v/a.mp4\n/v/b.mp4\n"))
    assert app.choose_videos("/v/a.mp4") == "/v/a.mp4\n/v/b.mp4"
    assert app.choose_videos("") == "/v/a.mp4\n/v/b.mp4"


def test_elegir_videos_cancelado_no_cambia_nada(monkeypatch):
    monkeypatch.setattr(app.subprocess, "run", lambda *a, **k: Resultado(1))
    assert app.choose_videos("/v/a.mp4") == app.gr.update()


def test_recoger_rutas(video, tmp_path):
    assert app.collect(f"  '{video}'  \n\n") == [Path(video)]
    with pytest.raises(app.gr.Error):
        app.collect(str(tmp_path / "no_existe.mp4"))


def test_elegir_carpeta(monkeypatch):
    """La ventana del Mac empieza en la carpeta actual y devuelve la elegida sin «/» final."""
    llamadas = []
    def falso(cmd, **k):
        llamadas.append(cmd)
        return Resultado(0, "/Volumes/Disco 2T /Hi8/\n")
    monkeypatch.setattr(app.subprocess, "run", falso)
    assert app.choose_folder("'/Volumes/Disco 2T '") == "/Volumes/Disco 2T /Hi8"
    assert llamadas[0][-1] == "/Volumes/Disco 2T "


def test_elegir_carpeta_cancelado_no_cambia_nada(monkeypatch):
    monkeypatch.setattr(app.subprocess, "run", lambda *a, **k: Resultado(1))
    assert app.choose_folder("/x") == app.gr.update()


def test_limpiar_ruta_quita_comillas():
    """Al arrastrar una carpeta al Terminal, macOS la pone entre comillas."""
    assert app.clean_path(" '/Volumes/Disco 2T /Hi8' \n") == Path("/Volumes/Disco 2T /Hi8")
    assert app.clean_path('"~/Vídeos"') == Path.home() / "Vídeos"
    assert app.clean_path("  ") is None


def test_carpeta_de_salida_relativa_da_error(video, tmp_path, monkeypatch):
    """Una ruta que no empieza por / o ~ acabaría dentro de la carpeta del programa."""
    monkeypatch.chdir(tmp_path)
    with pytest.raises(app.gr.Error):
        app.run_batch(str(video), "Volumes/Disco", False, *SIN_IA, progress=lambda f, desc="": None)
    assert not (tmp_path / "Volumes").exists()


def test_lista_de_resultados_es_texto():
    assert app.file_list([Path("/x/a_restaurado.mp4")]) == "\n- a_restaurado.mp4"


def test_la_caja_de_progreso_se_ve_aunque_este_vacia():
    """La barra de progreso se dibuja encima de la caja de estado: con 0 px de alto no se veía."""
    assert app.status.min_height and app.status.value


# ---------- Lote con pausa ----------
SIN_IA = [*VALORES[:5], 0.0, *VALORES[6:]]   # ai_blend = 0: sin cargar el modelo


def _pausa_al(fraccion):
    """Barra de progreso falsa que pulsa «Pausar» al llegar a esa fracción del lote."""
    def progress(f, desc=""):
        if f >= fraccion:
            app.PAUSE.set()
    return progress


def test_lote_pausar_y_seguir(video, tmp_path, monkeypatch):
    monkeypatch.setattr(app, "notify", lambda msg: None)
    import shutil
    a, b = shutil.copy(video, tmp_path / "a.mp4"), shutil.copy(video, tmp_path / "b.mp4")
    rutas, salida = f"{a}\n{b}", tmp_path / "salida"

    estado = app.run_full(rutas, str(salida), False, *SIN_IA, progress=_pausa_al(0.25))
    assert "En pausa" in estado and "a.mp4" in estado             # se paró en el primero
    assert eng.parts_dir(salida / "a_restaurado.mp4").exists()    # con lo hecho guardado

    estado = app.run_full(rutas, str(salida), False, *SIN_IA, progress=lambda f, desc="": None)
    assert "Terminado" in estado
    for v in ("a", "b"):
        assert eng.count_frames(salida / f"{v}_restaurado.mp4") == 75

    # Una tercera vez no repite nada: los dos ya están hechos
    estado = app.run_full(rutas, str(salida), False, *SIN_IA, progress=lambda f, desc="": None)
    assert "nada pendiente" in estado and "no se repiten (2)" in estado


# ---------- Panel de progreso ----------
def test_panel_de_progreso():
    ahora = 1_800_000_000
    texto = app.live_text("[2/3] cinta5.mp4", "Restaurando", 0.62, 54000, 87500, 6.3,
                          eta=5700, started=ahora - 7800, batch=0.54, now=ahora)
    assert "cinta5.mp4" in texto and "62 %" in texto
    assert "54.000 de 87.500" in texto and "6,3 por segundo" in texto
    hora_fin = app.time.strftime("%H:%M", app.time.localtime(ahora + 5700))
    assert f"terminará hacia las {hora_fin}" in texto
    assert "Actualizado a las" in texto     # se ve que sigue vivo


def test_el_panel_guarda_el_resultado_final(video, tmp_path, monkeypatch):
    """Si la página perdió la conexión, al recargarla el panel muestra cómo acabó."""
    monkeypatch.setattr(app, "notify", lambda msg: None)
    estado = app.run_full(str(video), str(tmp_path), False, *SIN_IA, progress=lambda f, desc="": None)
    assert "Terminado" in estado and app.LIVE["text"] == estado


# ---------- Disco externo que se desconecta ----------
def test_detectar_disco_perdido(tmp_path):
    import errno
    assert app.disk_lost(RuntimeError("Error muxing a packet: Input/output error"), tmp_path)
    assert app.disk_lost(OSError(errno.EIO, "x"), tmp_path)
    assert app.disk_lost(RuntimeError("lo que sea"), tmp_path / "disco_desconectado")
    assert not app.disk_lost(RuntimeError("otro fallo"), tmp_path)


def test_segundos_guardados(video, tmp_path):
    out = tmp_path / "cinta_restaurado.mp4"
    assert app.saved_until(out, 25) is None          # nada a medias
    pause = app.threading.Event()
    with pytest.raises(eng.Paused) as e:
        eng.process_full(video, out, eng.Params(ai_blend=0), pause=pause,
                         progress=lambda f, n, tot, eta, phase: pause.set() if n >= 20 else None)
    assert app.saved_until(out, 25) == pytest.approx(e.value.seconds)


def test_lote_disco_desconectado_da_mensaje_claro(video, tmp_path, monkeypatch):
    """Caso real: se cortó el USB a mitad de cinta y salía un error técnico de ffmpeg."""
    monkeypatch.setattr(app, "notify", lambda msg: None)
    def corte(*a, **k):
        raise RuntimeError("FFmpeg falló: Error writing trailer: Input/output error")
    monkeypatch.setattr(app.eng, "process_full", corte)
    monkeypatch.setattr(app, "writable", lambda folder: False)   # el disco no vuelve
    estado = app.run_full(str(video), str(tmp_path), False, *SIN_IA, progress=lambda f, desc="": None)
    assert "Se perdió la conexión con el disco" in estado and "seguirá desde ahí" in estado
    assert "Input/output" not in estado


def test_si_el_disco_vuelve_sigue_solo(video, tmp_path, monkeypatch):
    """Se corta el disco una vez, vuelve, y la cinta termina sin pulsar nada."""
    monkeypatch.setattr(app, "notify", lambda msg: None)
    llamadas = []
    def corta_la_primera_vez(src, out, *a, **k):
        llamadas.append(out)
        if len(llamadas) == 1:
            raise RuntimeError("Error muxing a packet: Input/output error")
        out.write_bytes(b"restaurado")
    monkeypatch.setattr(app.eng, "process_full", corta_la_primera_vez)
    estado = app.run_full(str(video), str(tmp_path / "salida"), False, *SIN_IA,
                          progress=lambda f, desc="": None)
    assert "Terminado" in estado and len(llamadas) == 2
    registro = app.LOG_FILE.read_text()
    assert "se cortó la conexión con el disco" in registro and "el disco ha vuelto" in registro


def test_esperar_disco_se_puede_cancelar(tmp_path, monkeypatch):
    monkeypatch.setattr(app, "DISK_WAIT", 60)
    app.STOP.set()
    try:
        assert app.wait_for_disk(tmp_path / "no_esta", tmp_path, "x") is False   # sin esperar 60 s
    finally:
        app.STOP.clear()


def test_carpeta_escribible(tmp_path):
    assert app.writable(tmp_path)
    assert not app.writable(tmp_path / "disco_desconectado")


# ---------- Recordar la última sesión ----------
def test_sin_sesion_guardada_usa_lo_de_siempre():
    valores = app.restore_session()
    assert valores[:3] == [str(app.DEFAULT_OUT), str(app.FRAMES_DIR), True]


def test_recordar_carpetas_y_ajustes():
    app.remember(out_dir="/Volumes/Disco/Hi8")
    app.remember(ajustes=dict(zip(app.CONTROL_NAMES, VALORES)))
    app.remember(copy_external=False)                  # cada cosa se añade sin borrar las demás
    valores = app.restore_session()
    assert valores[0] == "/Volumes/Disco/Hi8" and valores[2] is False
    assert valores[3:] == VALORES


def test_sesion_estropeada_no_rompe_nada():
    app.SESSION_FILE.parent.mkdir(parents=True)
    app.SESSION_FILE.write_text("{esto no es json")
    assert app.recall() == {}


# ---------- Registro ----------
def test_registro_con_fecha_y_hora():
    app.log("hola")
    linea = app.LOG_FILE.read_text().splitlines()[-1]
    assert linea.endswith("  hola") and linea[:4].isdigit()


def test_registro_grande_se_guarda_como_anterior(monkeypatch):
    monkeypatch.setattr(app, "LOG_MAX", 10)
    app.log("primera línea, más de 10 bytes")
    app.log("segunda")
    assert "primera" in (app.LOG_FILE.parent / "registro.anterior.txt").read_text()
    assert "primera" not in app.LOG_FILE.read_text()


def test_el_lote_queda_registrado(video, tmp_path, monkeypatch):
    monkeypatch.setattr(app, "notify", lambda msg: None)
    app.run_full(str(video), str(tmp_path / "salida"), False, *SIN_IA, progress=lambda f, desc="": None)
    registro = app.LOG_FILE.read_text()
    assert "Lote de 1 vídeo(s)" in registro and "empieza" in registro and "terminado en" in registro
