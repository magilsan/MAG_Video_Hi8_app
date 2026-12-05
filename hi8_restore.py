#!/usr/bin/env python3
"""Restauración de vídeos Hi8 digitalizados (macOS / Apple Silicon).

Uso:
  python3 hi8_restore.py VIDEO.mp4 --info                 # solo análisis
  python3 hi8_restore.py VIDEO.mp4 --preview --start 10   # 15 s desde el min 10, lado a lado
  python3 hi8_restore.py VIDEO.mp4                        # restauración completa
"""
import argparse
import json
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

INTERLACED = {"tt", "bb", "tb", "bt"}


# ---------- 1. Análisis ----------
def probe(path: Path) -> dict:
    cmd = ["ffprobe", "-v", "error", "-select_streams", "v:0",
           "-show_entries", "stream=width,height,field_order,sample_aspect_ratio,"
           "display_aspect_ratio,r_frame_rate:format=duration",
           "-of", "json", str(path)]
    data = json.loads(subprocess.run(cmd, capture_output=True, text=True, check=True).stdout)
    s = data["streams"][0]
    fps = Fraction(s.get("r_frame_rate", "0/1"))
    return {
        "width": s["width"],
        "height": s["height"],
        "field_order": s.get("field_order", "unknown"),
        "interlaced": s.get("field_order") in INTERLACED,
        "sar": s.get("sample_aspect_ratio", "N/A"),
        "dar": s.get("display_aspect_ratio", "N/A"),
        "fps": float(fps) if fps else 0.0,
        "duration": float(data["format"].get("duration", 0)),
    }


def print_info(info: dict) -> None:
    print(f"Resolución : {info['width']}x{info['height']}")
    print(f"Entrelazado: {'SÍ' if info['interlaced'] else 'no'} (field_order={info['field_order']})")
    print(f"SAR / DAR  : {info['sar']} / {info['dar']}")
    print(f"Framerate  : {info['fps']:.3f} fps")
    print(f"Duración   : {info['duration'] / 60:.1f} min")


# ---------- 2. Cadena de filtros ----------
def restore_chain(info: dict, a) -> str:
    f = []
    if info["interlaced"] or a.force_deint:
        f.append("bwdif=mode=send_frame:parity=auto:deint=all")
    if a.crop_bottom:  # ruido de cambio de cabezas en la parte inferior
        f.append(f"crop=iw:ih-{a.crop_bottom}:0:0")
    d = a.denoise
    f.append(f"hqdn3d={d}:{d * 0.75:.2f}:{d * 1.5:.2f}:{d * 1.125:.2f}")
    f.append(f"eq=contrast={a.contrast}:brightness={a.brightness}:saturation={a.saturation}")
    f.append(f"scale={a.height * 4 // 3}:{a.height}:flags=lanczos,setsar=1")
    if a.sharpen > 0:
        f.append(f"unsharp=5:5:{a.sharpen}:5:5:0")
    f.append("format=yuv420p")
    return ",".join(f)


def plain_chain(a) -> str:
    """Original solo corregido a 4:3 (para comparar en igualdad de condiciones)."""
    crop = f"crop=iw:ih-{a.crop_bottom}:0:0," if a.crop_bottom else ""
    return f"{crop}scale={a.height * 4 // 3}:{a.height}:flags=lanczos,setsar=1,format=yuv420p"


# ---------- 3. Codificación ----------
def encoder_args(a) -> list:
    return ["-c:v", "h264_videotoolbox", "-b:v", a.bitrate,
            "-maxrate", a.bitrate, "-bufsize", a.bitrate,
            "-profile:v", "high", "-tag:v", "avc1",
            "-c:a", "copy", "-movflags", "+faststart"]


def run(cmd: list) -> None:
    print("\n$ " + " ".join(f'"{c}"' if " " in c else c for c in cmd) + "\n")
    subprocess.run(cmd, check=True)


def parse_start(s: str) -> float:
    """'10' -> 600 s ; '10:30' -> 630 s (minutos[:segundos])."""
    m, _, sec = s.partition(":")
    return float(m) * 60 + float(sec or 0)


# ---------- 4. Modo preview ----------
def preview(src: Path, info: dict, a) -> Path:
    out = a.output or src.with_name(f"{src.stem}_preview_{a.start.replace(':', 'm')}.mp4")
    fc = (f"[0:v]split=2[o][r];"
          f"[o]{plain_chain(a)}[left];"
          f"[r]{restore_chain(info, a)}[right];"
          f"[left][right]hstack=inputs=2[v]")
    run(["ffmpeg", "-hide_banner", "-y", "-ss", str(parse_start(a.start)), "-i", str(src),
         "-t", str(a.duration), "-filter_complex", fc, "-map", "[v]", "-map", "0:a?",
         *encoder_args(a), str(out)])
    return out


def restore(src: Path, info: dict, a) -> Path:
    out = a.output or src.with_name(f"{src.stem}_restaurado.mp4")
    run(["ffmpeg", "-hide_banner", "-y", "-i", str(src),
         "-vf", restore_chain(info, a), "-map", "0:v:0", "-map", "0:a?",
         *encoder_args(a), str(out)])
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Restauración de vídeo Hi8")
    p.add_argument("input", type=Path)
    p.add_argument("-o", "--output", type=Path)
    p.add_argument("--info", action="store_true", help="solo mostrar análisis")
    p.add_argument("--preview", action="store_true", help="comparativa lado a lado")
    p.add_argument("--start", default="10", help="minuto de inicio del preview (ej. 10 o 10:30)")
    p.add_argument("--duration", type=float, default=15)
    p.add_argument("--force-deint", action="store_true", help="forzar bwdif aunque diga progresivo")
    p.add_argument("--denoise", type=float, default=4.0, help="fuerza hqdn3d (0-10)")
    p.add_argument("--contrast", type=float, default=1.05)
    p.add_argument("--brightness", type=float, default=0.01)
    p.add_argument("--saturation", type=float, default=1.15)
    p.add_argument("--sharpen", type=float, default=0.6, help="cantidad unsharp (0 = desactivar)")
    p.add_argument("--crop-bottom", type=int, default=0, help="píxeles a recortar abajo")
    p.add_argument("--height", type=int, default=1080, help="altura de salida (ancho = 4:3)")
    p.add_argument("--bitrate", default="12M")
    a = p.parse_args()

    if not a.input.exists():
        sys.exit(f"No existe: {a.input}")
    info = probe(a.input)
    print_info(info)
    if a.info:
        return
    out = preview(a.input, info, a) if a.preview else restore(a.input, info, a)
    print(f"\n✔ Listo: {out}")


if __name__ == "__main__":
    main()
