"""Preparativos compartidos por todos los tests (pytest carga este archivo solo).

Un 'fixture' es algo que un test necesita para funcionar. Aquí creamos un vídeo de
prueba de 3 segundos con FFmpeg, parecido a los de la capturadora (1920x1080, 25 fps,
con audio), para no depender de los vídeos reales del usuario.
"""
import subprocess

import pytest


@pytest.fixture(scope="session")  # "session" = se crea una sola vez para todos los tests
def video(tmp_path_factory):
    path = tmp_path_factory.mktemp("videos") / "prueba.mp4"
    subprocess.run([
        "ffmpeg", "-v", "error", "-y",
        "-f", "lavfi", "-i", "testsrc2=size=1920x1080:rate=25:duration=3",
        "-f", "lavfi", "-i", "sine=frequency=440:duration=3",
        "-c:v", "mpeg4", "-q:v", "3", "-c:a", "aac", "-shortest", str(path),
    ], check=True)
    return path


def probe_streams(path) -> dict:
    """Devuelve {'video': {...}, 'audio': {...}} con los datos de cada pista."""
    import json
    out = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries",
         "stream=codec_type,codec_name,width,height,duration", "-of", "json", str(path)],
        capture_output=True, text=True, check=True).stdout
    return {s["codec_type"]: s for s in json.loads(out)["streams"]}
