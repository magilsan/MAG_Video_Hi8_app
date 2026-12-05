"""Estabilización de imagen en dos pasadas con OpenCV.

Pasada 1 (analyze): se mira el vídeo en pequeño y en gris, y para cada frame se mide
cuánto se ha movido la cámara respecto al anterior (desplazamiento x, y y giro).
Sumando esos movimientos se obtiene la "trayectoria" de la cámara.

Pasada 2 (warp): se suaviza esa trayectoria con una media móvil y cada frame se
mueve lo justo para seguir la trayectoria suave en vez de la temblorosa.
Se hace un pequeño zoom fijo para que no se vean bordes negros al mover la imagen.
"""
import cv2
import numpy as np

ANALYSIS_W, ANALYSIS_H = 480, 360   # tamaño reducido para analizar rápido
ZOOM = 1.06                         # 6 % de zoom: margen para mover la imagen sin bordes
MAX_ANGLE = np.radians(2)           # giro máximo de corrección
CUT_THRESHOLD = 0.25                # movimiento > 25 % del ancho = cambio de plano


def frame_motion(prev: np.ndarray, cur: np.ndarray) -> tuple[float, float, float]:
    """Movimiento (dx, dy, ángulo) entre dos frames en gris. (0,0,0) si no se puede medir."""
    pts = cv2.goodFeaturesToTrack(prev, maxCorners=200, qualityLevel=0.01,
                                  minDistance=20, blockSize=3)
    if pts is None or len(pts) < 10:
        return 0.0, 0.0, 0.0
    nxt, status, _ = cv2.calcOpticalFlowPyrLK(prev, cur, pts, None)
    good = status.ravel() == 1
    if good.sum() < 10:
        return 0.0, 0.0, 0.0
    m, _ = cv2.estimateAffinePartial2D(pts[good], nxt[good])
    if m is None:
        return 0.0, 0.0, 0.0
    dx, dy, da = m[0, 2], m[1, 2], np.arctan2(m[1, 0], m[0, 0])
    if abs(dx) > CUT_THRESHOLD * ANALYSIS_W or abs(dy) > CUT_THRESHOLD * ANALYSIS_H:
        return 0.0, 0.0, 0.0  # cambio de plano: no es temblor, no se corrige
    return dx, dy, da


def smooth(trajectory: np.ndarray, radius: int) -> np.ndarray:
    """Media móvil de 2*radius+1 frames sobre cada columna de la trayectoria."""
    kernel = np.ones(2 * radius + 1) / (2 * radius + 1)
    padded = np.pad(trajectory, ((radius, radius), (0, 0)), mode="edge")
    return np.stack([np.convolve(padded[:, i], kernel, mode="valid")
                     for i in range(trajectory.shape[1])], axis=1)


def corrections(motions: list, radius: int) -> np.ndarray:
    """De los movimientos frame a frame, calcula la corrección (dx, dy, da) de cada frame."""
    trajectory = np.cumsum(np.array(motions, dtype=np.float64), axis=0)
    corr = smooth(trajectory, radius) - trajectory
    margin_x = (ZOOM - 1) / 2 * ANALYSIS_W
    margin_y = (ZOOM - 1) / 2 * ANALYSIS_H
    corr[:, 0] = np.clip(corr[:, 0], -margin_x, margin_x)
    corr[:, 1] = np.clip(corr[:, 1], -margin_y, margin_y)
    corr[:, 2] = np.clip(corr[:, 2], -MAX_ANGLE, MAX_ANGLE)
    return corr


def warp_matrices(corr: np.ndarray, width: int, height: int) -> np.ndarray:
    """Convierte las correcciones (medidas en pequeño) en matrices para el tamaño final."""
    sx, sy = width / ANALYSIS_W, height / ANALYSIS_H
    center = (width / 2, height / 2)
    mats = np.empty((len(corr), 2, 3), dtype=np.float64)
    for i, (dx, dy, da) in enumerate(corr):
        m = cv2.getRotationMatrix2D(center, -np.degrees(da), ZOOM)
        m[0, 2] += dx * sx
        m[1, 2] += dy * sy
        mats[i] = m
    return mats


def warp(frame: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    return cv2.warpAffine(frame, matrix, (w, h), flags=cv2.INTER_LINEAR,
                          borderMode=cv2.BORDER_REPLICATE)
