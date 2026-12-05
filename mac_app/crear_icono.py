"""Dibuja el icono de la app (1024x1024 PNG) con OpenCV: una cinta Hi8 estilizada."""
import sys

import cv2
import numpy as np

S = 1024
img = np.zeros((S, S, 4), np.uint8)                       # fondo transparente (canal alfa)

# Fondo: cuadrado redondeado azul oscuro, como los iconos de macOS
mask = np.zeros((S, S), np.uint8)
r, m = 200, 80
cv2.rectangle(mask, (m + r, m), (S - m - r, S - m), 255, -1)
cv2.rectangle(mask, (m, m + r), (S - m, S - m - r), 255, -1)
for cx, cy in [(m + r, m + r), (S - m - r, m + r), (m + r, S - m - r), (S - m - r, S - m - r)]:
    cv2.circle(mask, (cx, cy), r, 255, -1)
img[mask > 0] = (70, 40, 25, 255)                         # BGRA

# Cinta: cuerpo, ventana y dos bobinas
cv2.rectangle(img, (190, 330), (834, 700), (40, 40, 40, 255), -1)
cv2.rectangle(img, (190, 330), (834, 700), (200, 200, 200, 255), 8)
cv2.rectangle(img, (300, 420), (724, 600), (230, 230, 230, 255), -1)
for cx in (395, 629):
    cv2.circle(img, (cx, 510), 70, (60, 60, 60, 255), -1)
    cv2.circle(img, (cx, 510), 25, (230, 230, 230, 255), -1)

# Texto 'Hi8' y una franja naranja (el color de los controles de la app)
cv2.rectangle(img, (190, 730), (834, 760), (0, 120, 240, 255), -1)
cv2.putText(img, "Hi8", (390, 290), cv2.FONT_HERSHEY_DUPLEX, 4, (255, 255, 255, 255), 10, cv2.LINE_AA)

cv2.imwrite(sys.argv[1], img)
