# 📋 Pendiente

Ideas para el futuro, ordenadas de más útil o fácil a menos. Al terminar una, se borra
de aquí y queda explicada en su commit.

## 🌍 Reconocer el lugar de un fotograma con IA
A partir de un fotograma guardado (sección «📸 Guardar un fotograma»), la IA dice dónde
se grabó y explica sus pistas (arquitectura, carteles…).

**Decisión pendiente:** qué IA usar.
| Opción | Precisión | Coste | Privacidad |
|---|---|---|---|
| Claude en la nube (Opus 5.5) | la mejor: reconoce plazas y monumentos concretos | ~0,03 $ por fotograma | la imagen se envía a Anthropic |
| Modelo local (GeoCLIP) | suele acertar el país o la región | gratis | no sale del Mac |
| Las dos | local por defecto + botón para Claude | — | — |

- Para Claude hace falta una cuenta en https://platform.claude.com con crédito y una clave
  de API (es independiente de la suscripción de Claude). Se puede fijar un límite de gasto.
- Idea: mostrar en la app el gasto acumulado.

## 🏷️ Metadatos en fotogramas y vídeos
Guardar información dentro de los JPG y MP4 para que Fotos de Apple los ordene por fecha,
los ponga en el mapa y se puedan buscar.
- Automático: cinta y posición, programa, original o restaurado.
- **Fecha de grabación**: la escribe el usuario una vez por cinta (en su perfil). Ojo: el
  nombre de los archivos (ej. `261123_115131`) es la fecha de digitalización, no de grabación.
- **Lugar y GPS**: los rellenaría el reconocimiento de lugar con IA.
- Título, descripción y palabras clave.

## 🔊 Igualar el volumen entre cintas
Normalizar el audio (filtro `loudnorm` de FFmpeg) para que todas las cintas suenen
parecido. Dificultad baja.

## 🗂️ Un perfil distinto por vídeo al procesar en lote
Poder dejar de noche varias cintas, cada una con sus propios ajustes. Dificultad media.

## 🖼️ Comparador con deslizador
Una línea que se arrastra sobre la imagen para ver el antes y el después en el mismo
sitio, en lugar de lado a lado. Dificultad media.

## 🎬 Capítulos por escenas
Detectar los cambios de plano y añadir capítulos al MP4 (para saltar de escena en
QuickTime o VLC), o dividir la cinta en archivos. Dificultad media.

## ⏯️ Reanudar tras un corte
Si se apaga el Mac o se cierra la app, continuar donde iba en vez de empezar de cero.
Dificultad media.

## 🧑‍🦱 Restaurar caras (GFPGAN)
Caras mucho más nítidas, pero más lento y a veces con aspecto artificial. Dificultad alta.

## 🚀 Usar el Neural Engine del M3 (CoreML)
Podría acelerar la IA de 3 a 5 veces (no garantizado). Dificultad alta.

## 📼 Fuera del programa: volver a capturar en entrelazado
La Portta CHR101 desentrelaza y escala a 1080p por su cuenta. Con una capturadora USB
compatible con macOS que entregue 720×576 entrelazado, la app produciría 50 fps con el
movimiento original. Solo merece la pena para las cintas más valiosas.
