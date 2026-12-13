# 📼 MAG-Restauración Hi8 · Manual de uso

Programa para **restaurar vídeos de cintas Hi8 digitalizadas** en un Mac con chip Apple
(M1, M2, M3…). También sirve para **Video8** y **MiniDV** (ver
[Video8 y MiniDV](#video8-y-minidv)). Limpia el ruido, mejora el color y el contraste, corrige la forma de la
imagen a 4:3, quita el temblor de la cámara, reduce el soplido del audio, iguala el volumen
entre cintas y mejora la nitidez con inteligencia artificial.

Todo funciona **en tu Mac, sin internet** (salvo la instalación) y **sin tocar nunca los
vídeos originales**: siempre se crea un archivo nuevo.

---

## Índice
1. [Instalación](#1-instalación)
2. [Abrir y cerrar el programa](#2-abrir-y-cerrar-el-programa)
3. [Primeros pasos: tu primera cinta en 6 pasos](#3-primeros-pasos-tu-primera-cinta-en-6-pasos)
4. [La pantalla, parte por parte](#4-la-pantalla-parte-por-parte)
5. [Todos los ajustes explicados](#5-todos-los-ajustes-explicados)
6. [Recetas según el tipo de cinta](#6-recetas-según-el-tipo-de-cinta)
7. [Tiempos y espacio en disco](#7-tiempos-y-espacio-en-disco)
8. [Consejos de uso](#8-consejos-de-uso)
9. [Cuidar tus recuerdos: copias de seguridad](#9-cuidar-tus-recuerdos-copias-de-seguridad)
10. [Problemas frecuentes y soluciones](#10-problemas-frecuentes-y-soluciones)
11. [Dónde se guarda cada cosa](#11-dónde-se-guarda-cada-cosa)
12. [Glosario](#12-glosario)
13. [Para programadores](#13-para-programadores)

---

## 1. Instalación

### Opción A — En este Mac (el del proyecto)
Solo la primera vez:
1. Instala [Homebrew](https://brew.sh) y FFmpeg: `brew install ffmpeg`
2. Instala [uv](https://docs.astral.sh/uv/): `curl -LsSf https://astral.sh/uv/install.sh | sh`
3. Instala las librerías del programa:
   ```bash
   cd ~/Proyectos/MAG_Video_Hi8_app && uv sync
   ```
4. Crea la app y se instalará sola en **Aplicaciones**:
   ```bash
   cd ~/Proyectos/MAG_Video_Hi8_app && zsh mac_app/empaquetar.sh
   ```
   Repite este paso cada vez que el programa cambie, para tener la última versión. Si la
   app está abierta, el script **no la toca** (se sobrescribiría mientras procesa) y
   avisa: ciérrala y vuelve a ejecutarlo.

   La carpeta `dist/` del proyecto es solo la «fábrica»: allí queda el `.zip` para otros
   Macs. **Usa siempre la app de Aplicaciones.**

### Opción B — En otro Mac, como aplicación
1. En el Mac del proyecto, crea la app:
   ```bash
   cd ~/Proyectos/MAG_Video_Hi8_app && zsh mac_app/empaquetar.sh
   ```
   Se genera `dist/MAG Restauracion Hi8.zip` (unos 190 KB).
2. Pásalo al otro Mac (AirDrop, USB, correo…) y haz doble clic en el `.zip`. Aparece una
   carpeta con dos cosas:
   - **MAG Restauracion Hi8**: la app. Arrástrala a la carpeta **Aplicaciones**.
   - **Manual de uso.html**: este manual. Se abre con doble clic en el navegador.
3. **La primera vez macOS la bloquea**, porque no está firmada por un desarrollador de Apple:
   - Doble clic en la app → aparece un aviso → pulsa **Aceptar**.
   - Abre **Ajustes del Sistema → Privacidad y seguridad**, baja hasta el final y pulsa
     **Abrir igualmente** junto a «MAG Restauracion Hi8». Pide la contraseña del Mac.
   - Si pregunta «MAG Restauracion Hi8 quiere controlar Terminal», pulsa **Permitir**.
4. Se abre una ventana de Terminal que instala lo necesario (solo la primera vez):
   - **uv** (automático).
   - **FFmpeg**, si falta: avisa, espera a que pulses Enter e instala Homebrew y FFmpeg
     (pide la contraseña; puede tardar 10–20 minutos).
   - **Python y librerías** (~940 MB; de unos segundos a unos minutos según la conexión).
5. Se abre el programa en el navegador. Las siguientes veces arranca en ~2 segundos.

**Para actualizar la app** en el otro Mac: repite los pasos 1 y 2 y reemplaza la app en
Aplicaciones. Los perfiles guardados se conservan.

---

## 2. Abrir y cerrar el programa

**Abrir** (cualquiera de estas formas):
- **MAG Restauracion Hi8** en **Aplicaciones**: desde el Launchpad, el Dock o Spotlight
  (⌘ + espacio y escribe «MAG»). Es la forma recomendada.
- Doble clic en **MAG-Restauracion Hi8.command** en el Escritorio (solo en este Mac):
  ejecuta directamente el código del proyecto, también los cambios aún sin empaquetar.
- Desde la Terminal: `cd ~/Proyectos/MAG_Video_Hi8_app && uv run hi8_app.py`

Tus perfiles, la última carpeta elegida y el registro se guardan **fuera de la app**, así
que se conservan al actualizarla. Ojo: la app de Aplicaciones y el acceso directo del
Escritorio comparten la última carpeta y el registro, pero **cada uno tiene sus propios
perfiles** (ver [Dónde se guarda cada cosa](#11-dónde-se-guarda-cada-cosa)). Usa siempre
la misma forma de abrirla.

Se abre una **ventana de Terminal** y, unos segundos después, el programa en el
**navegador**. Si el navegador no se abre solo, entra en **http://127.0.0.1:7860**.

> ⚠️ **No cierres la ventana de Terminal mientras uses el programa**: es el «motor».
> La página del navegador es solo el «volante».

**Ayuda**: la pestaña **📖 Ayuda**, arriba del todo, tiene este manual completo, con cada
sección en un apartado plegable.

**Cerrar**: pulsa **Ctrl + C** en la ventana de Terminal (o ciérrala). Si hay un vídeo
procesándose, se interrumpe.

---

## 3. Primeros pasos: tu primera cinta en 6 pasos

1. **Elige el vídeo.** Pulsa **📂 Elegir vídeos…** y selecciónalo en la ventana del Mac
   (con **⌘ Cmd** pulsado puedes elegir varios). Sus rutas aparecen en el cuadro de abajo.
   - El programa lee los vídeos **desde donde están**, sin copiarlos.
   - Si la ventana de elegir no se ve, búscala detrás del navegador.
   - También puedes pegar las rutas a mano, una por línea.
   - Debajo aparece la **ficha técnica**: resolución, si está entrelazado, duración…
2. **Pulsa 🪄 Sugerir ajustes.** En 3–8 segundos analiza la cinta, rellena los controles y
   explica por qué ha elegido cada valor.
3. **Haz un preview.** En la pestaña **▶ Preview**, escribe un momento con movimiento o caras
   (ej. `00:10:00`) y pulsa **Generar Preview**. Verás 15 segundos con el **original a la
   izquierda** y el **restaurado a la derecha**.
4. **Retoca** los ajustes que no te convenzan y repite el preview. Prueba también otro
   momento de la cinta (la luz cambia mucho entre escenas).
5. **Guarda los ajustes** con un nombre (ej. «Vacaciones 1995») y **💾 Guardar**.
6. **Procesa la cinta completa** en la pestaña **⚙ Procesar vídeos completos**. Al terminar
   aparece un aviso de macOS. El resultado se guarda en `~/Desktop/Videos HI8/restaurados/`.

---

## 4. La pantalla, parte por parte

### 1. Vídeos (columna izquierda)
| Elemento | Para qué sirve |
|---|---|
| 📂 Elegir vídeos… | Abre la ventana del Mac para elegir uno o varios vídeos (sin copiarlos): MP4 de la capturadora, y también DV, MOV o AVI |
| «Vídeos elegidos» | La ruta de cada vídeo, una por línea. Se pueden pegar o borrar a mano |
| Ficha técnica | Resolución, entrelazado, relación de aspecto, fps y duración |
| 🪄 Sugerir ajustes | Analiza el **primer** vídeo de la lista y propone ajustes |

### 2. Ajustes (columna derecha)
- **Cargar perfil / Guardar ajustes como…**: guardar y recuperar todos los ajustes con un
  nombre. Hay un perfil «Por defecto» para volver a los valores iniciales, y otro
  «MiniDV (archivos DV)» para los archivos digitales de MiniDV.
- **Secciones plegables**: 🎞️ Imagen, 🎨 Color, 🔊 Audio, 🤖 Inteligencia artificial y
  💾 Formato de salida (ver [sección 5](#5-todos-los-ajustes-explicados)).

### 3. Acciones (pestañas de abajo)
| Pestaña | Qué hace |
|---|---|
| **▶ Preview (15 s)** | Procesa 15 segundos del **primer** vídeo y los muestra lado a lado |
| **⚙ Procesar vídeos completos** | Procesa **todos** los vídeos de la lista, uno tras otro, con un panel de progreso (vídeo, fase, barra, frames por segundo, tiempo que queda y **hora a la que terminará**; se actualiza solo cada 2 s, aunque recargues la página). **⏸ Pausar** lo para **guardando lo hecho**: vuelve a pulsar «Procesar» y sigue donde se quedó (ver [Pausar y seguir otro día](#pausar-y-seguir-otro-día)). **⏹ Cancelar** lo para y **borra** lo que llevaba el vídeo en curso. **📂 Abrir carpeta de salida** la muestra en el Finder. **📄 Ver registro** abre la lista de lo que se ha procesado, cuándo, y los errores (ver [El registro](#el-registro-qué-se-ha-hecho-y-errores)) |
| **📸 Guardar fotograma** | Guarda una imagen JPG del momento indicado, original o restaurada |

---

## 5. Todos los ajustes explicados

### 🎞️ Imagen
| Ajuste | Qué hace | Inicial | Recomendado |
|---|---|---|---|
| **Reducción de ruido** (denoise) | Quita el «grano» y las motas | 4 | 2–4. Más de 6 da aspecto de cera |
| **Enfoque** (sharpen) | Realza los bordes | 0,6 | 0,4–1. Con IA, mejor 0,4. Más de 1,5 crea halos |
| **Quitar temblor** (stabilize) | Suaviza el movimiento de la cámara en mano | 0 | 15 suave, 30 normal. Hace un zoom del 6 % |
| **Recortar abajo** (crop_bottom) | Quita la franja de ruido o línea negra del borde inferior | 0 | 4 en tus cintas (lo detecta «Sugerir ajustes») |
| **Forzar desentrelazado** (force_deint) | Quita los «peines» en bordes que se mueven | no | Solo si los ves; normalmente se detecta solo |

### 🎨 Color
| Ajuste | Qué hace | Inicial | Recomendado |
|---|---|---|---|
| **Contraste** (contrast) | Diferencia entre claros y oscuros. En cintas oscuras, subirlo oscurece algo la imagen | 1,05 | 1,0–1,2 |
| **Brillo** (brightness) | Aclara u oscurece todo | 0,01 | −0,05 a 0,05 |
| **Saturación** (saturation) | Intensidad del color. Respeta blancos y grises: un traje blanco no se tiñe | 1,15 | 1,0–1,25. Las cintas viejas suelen estar apagadas |
| **Exposición automática** (auto_exposure) | Aclara solo las escenas oscuras (una iglesia, un interior), escena por escena. Nunca oscurece ni quema los blancos | 0 | 0,5–0,7 (lo propone «Sugerir ajustes» según cuántas escenas oscuras haya). 1 = luces de cada escena a 225 (máx. +40 %) |
| **Balance de blancos automático** (auto_wb) | Quita dominantes amarillas, naranjas o azules. No cambia el brillo ni apaga los blancos | 0 | 0,5. Hasta 0,7 con luz de bombillas |
| **Alinear el color** (chroma_shift) | Corrige el color «desplazado» respecto a la imagen | 0 | Solo si ves halos de color a un lado de los bordes |

### 🔊 Audio
| Ajuste | Qué hace | Inicial | Recomendado |
|---|---|---|---|
| **Igualar volumen** (normalize_audio) | Deja todas las cintas a −16 LUFS, igual de altas | no | **Activado** siempre |
| **Quitar soplido** (audio_denoise) | Reduce el «shhh» de fondo de la cinta | 0 | 10–12. Más de 20: voces metálicas |

Con ambos en «no/0» el audio original se copia sin tocar. Si se activa alguno, el audio se
recomprime en AAC a 192 kbps (calidad de sobra para una cinta).

### 🤖 Inteligencia artificial
| Ajuste | Qué hace | Inicial | Recomendado |
|---|---|---|---|
| **Mezcla de IA** (ai_blend) | Cuánto se mezcla la imagen mejorada por IA (Real-ESRGAN) con la clásica | 0,6 | 0,5–0,7. 0 = sin IA, mucho más rápido. Más de 0,8 puede verse artificial |
| **Resolución de trabajo** (ai_res) | Tamaño al que trabaja la IA | 540 | 540 para calidad; 360 es el doble de rápido |

### 💾 Formato de salida
| Ajuste | Qué hace | Inicial | Recomendado |
|---|---|---|---|
| **Formato** (codec) | H.264: lo abre cualquier aparato. HEVC: la mitad de tamaño | H.264 | HEVC para guardar; H.264 para compartir |
| **Calidad** (bitrate) | Más = mejor calidad y archivo más grande | 12M | H.264: 12M · HEVC: 8M |
| **Formato de imagen** (aspect) | Forma del vídeo restaurado: 4:3 (1440×1080) o 16:9 panorámico (1920×1080). **Automático** usa 4:3, salvo en archivos DV de MiniDV grabados en 16:9, que detecta solo | Automático | Automático. Elige **16:9** si una cinta panorámica pasada por la capturadora sale estrechada |

### Opciones al procesar
- **Copiar al Mac antes de procesar** (activada): si el vídeo está en un disco externo, se
  copia primero al Mac (más fiable) y la copia se borra al terminar. Necesita espacio libre
  (el tamaño del vídeo + 10 GB).
- **Carpeta de salida**: dónde se guardan los vídeos restaurados. Pulsa **📁 Elegir
  carpeta…** para escogerla en la ventana del Mac (también se puede escribir). Puede estar en un disco
  externo (ver [Guardar los restaurados en un disco externo](#guardar-los-restaurados-en-un-disco-externo)).
- **La app recuerda lo último que elegiste**: carpeta de salida, carpeta de fotogramas, la
  casilla «Copiar al Mac» y los ajustes. Al abrirla otra vez aparecen tal cual los dejaste.

### El registro: qué se ha hecho y errores
La app apunta en un archivo de texto cada cosa importante, con fecha y hora: qué lote
empezó, qué cinta empieza o sigue, cuánto tardó, pausas, cortes del disco y errores
(con todos los detalles técnicos). Sirve para saber qué pasó de noche aunque se haya
cerrado la página o el Terminal. Ábrelo con **📄 Ver registro**. Si un día hay un error,
copia de ahí el texto para pedir ayuda.

### Pausar y seguir otro día
Una cinta de una hora con IA tarda horas. No hace falta hacerla de una vez:

1. Pulsa **⏸ Pausar (guarda lo hecho)**. En unos segundos se para y te dice hasta dónde
   llegó (ej. «restaurado hasta 00h23m10s»).
2. Cuando quieras (otro día, después de reiniciar…), elige **los mismos vídeos** y pulsa
   **⚙ Procesar**. Sigue justo donde se quedó.

Lo que debes saber:
- Mientras está a medias, junto a la carpeta de salida verás una carpeta
  **«…_restaurado (sin terminar)»** con los trozos hechos. Al terminar se unen en el vídeo
  final (sin perder calidad) y esa carpeta se borra sola. **No la borres** si quieres seguir;
  bórrala si prefieres **empezar ese vídeo de cero**.
- Al seguir, se usan **los ajustes con que empezó** ese vídeo, aunque hayas cambiado los de
  la pantalla: así la cinta no cambia de aspecto a mitad. El mensaje final te lo recuerda.
- **También aguanta cortes**: si se apaga el Mac, se cierra la app o se desconecta el disco,
  al volver a procesar sigue desde el último trozo guardado (como mucho se repiten unos
  segundos).
- En un lote, los vídeos **ya restaurados se saltan** (el mensaje final los lista). Para
  repetir uno, borra antes su archivo `…_restaurado.mp4`. Ojo: solo se miran los que están
  **en la carpeta de salida**; si lo has movido a otro sitio, se vuelve a restaurar.
- En la unión, el ajuste automático de color y exposición vuelve a empezar: puede notarse
  un cambio muy leve de tono durante un segundo.

---

## 6. Recetas según el tipo de cinta

Empieza siempre con **🪄 Sugerir ajustes** y luego ajusta según el caso:

| Tipo de cinta | Qué tocar |
|---|---|
| **Interior con luz de bombillas** (todo naranja o amarillo) | auto_wb 0,7 · saturation 1,0–1,1 |
| **Exterior con sol** (colores ya buenos) | auto_wb 0–0,3 · contrast 1,0–1,05 |
| **Cámara en mano, mucho movimiento** | stabilize 30 (bájalo si la imagen parece «flotar») |
| **Escenas oscuras** (noche, teatros, iglesias) | auto_exposure 0,5–1 · denoise 4–6 (la oscuridad tiene más ruido). Si toda la cinta es oscura, también brightness 0,02–0,04 |
| **Cinta muy ruidosa o gastada** | denoise 5–6 · ai_blend 0,5 · sharpen 0,3 |
| **Mucho soplido en el audio** | audio_denoise 12–15 |
| **Voces que se oyen bajas** | normalize_audio activado |
| **Prisa / revisión rápida** | ai_blend 0 (sin IA): una cinta de una hora en ~13 min |
| **Las cintas más valiosas** | IA a 540 · ai_blend 0,6 · HEVC 12M · procesar de noche |

### Video8 y MiniDV

**Video8 (8 mm)**: el mismo casete que Hi8 y el mismo color y sonido, pero con **menos
nitidez** (unas 240 líneas frente a 400) y **más ruido**. Se digitaliza igual, con la
capturadora, y el programa la procesa igual. Conviene:

| Ajuste | Hi8 | Video8 |
|---|---|---|
| denoise (ruido) | 3 | **4–5** |
| sharpen (nitidez) | 0,6 | **0,3–0,4**: enfocar una imagen con ruido también realza el grano |
| ai_blend (IA) | 0,6 | **0,6–0,8**: recupera parte del detalle perdido |
| Color, brillo, estabilización, audio | — | igual que en Hi8 |

Empieza con **🪄 Sugerir ajustes** en una cinta Video8, comprueba con un preview y
**guárdalo como perfil** («Video8») para todas las de ese tipo.

**MiniDV**: aquí la cinta **ya es digital** (formato DV: 720×576, unas 500 líneas, muy poco
ruido) y puede estar grabada en **4:3 o en 16:9** (panorámico). Hay dos formas de pasarla al Mac:

| | Con la capturadora (salida analógica de la cámara) | Por FireWire (copia digital) |
|---|---|---|
| Calidad | se pierde algo: digital → analógico → digital | **perfecta**: se copian los datos de la cinta tal cual |
| Archivos | MP4, como las Hi8 | DV, MOV o AVI |
| 16:9 | sale estrechado o con bandas: elige **Formato de imagen 16:9** | lo detecta solo |
| Dificultad | ninguna | necesita FireWire (ver abajo) |

- **FireWire en un Mac moderno**: hace falta una cadena de adaptadores (USB-C →
  Thunderbolt 2 → FireWire 800 y un cable FireWire hasta la cámara), y **macOS 26 ya no
  admite FireWire**, así que probablemente no funcione aunque tengas los adaptadores.
  Alternativas: un **Mac o PC antiguo con FireWire**, o un **servicio de digitalización**
  que entregue los archivos DV.
- **Con archivos DV**, el programa:
  - los deja elegir en **📂 Elegir vídeos…**;
  - los **desentrelaza siempre** (el DV es entrelazado aunque el archivo no lo indique);
  - saca los grabados en 16:9 en **panorámico 1920×1080**, sin estrecharlos;
  - convierte su audio (PCM, sin comprimir) a AAC.
  - Al elegir uno, la ficha técnica avisa de que es de definición estándar.
- **Ajustes**: el DV es mucho más limpio que Hi8; si se limpia o enfoca demasiado, la
  imagen queda artificial. Carga el perfil **«MiniDV (archivos DV)»**: denoise 1,
  sharpen 0,2, ai_blend 0,3, sin recorte abajo, audio sin tocar, estabilización 15.
- Si lo pasas con la capturadora, usa ese mismo perfil como punto de partida y súbele un
  poco el denoise (2–3), porque el paso por analógico añade algo de ruido.

---

## 7. Tiempos y espacio en disco

Medido en un MacBook con M3 y una cinta de **57 minutos**:

| Modo | Tiempo aproximado |
|---|---|
| Sin IA (ai_blend = 0) | ~13 min |
| IA a 360 (rápido) | ~3,5 h |
| IA a 540 (calidad) | ~7,5 h |
| 🪄 Sugerir ajustes | 3–8 s |
| Medir el volumen (primera vez por cinta) | ~13 s |
| Preview de 15 s con IA a 540 | ~2 min |

| Formato | Espacio por hora de vídeo |
|---|---|
| H.264 12M | ~5 GB |
| HEVC 8M | ~3,5 GB |

Durante el procesado, la app copia al Mac los vídeos de discos externos (otros ~3–4 GB
por cinta, temporales). Mientras un vídeo está a medias, sus trozos ocupan lo mismo que el
vídeo final; al terminar, durante un momento están los dos (trozos + final) y luego los
trozos se borran.

### Guardar los restaurados en un disco externo
Si el Mac se queda sin espacio, **no muevas a mano los vídeos restaurados**: pon como
**Carpeta de salida** una carpeta de un disco externo, por ejemplo
`/Volumes/MiDisco/Hi8 restaurados`. Lo más fácil: pulsa **📁 Elegir carpeta…** junto a la
casilla y, en la ventana del Mac, busca el disco en la barra lateral (apartado
«Ubicaciones») y elige la carpeta. Con **Nueva carpeta** puedes crearla ahí mismo.

- Los vídeos se guardan directamente allí y **no ocupan el Mac**.
- El programa ve cuáles están ya hechos y **no los repite**. Si en cambio mueves un
  restaurado fuera de la carpeta de salida y vuelves a poner esa cinta en la lista, la
  restaurará **otra vez desde cero** (horas de trabajo repetido).
- Los trozos de un vídeo pausado también se guardan en el disco externo: **no lo
  desconectes** mientras procesa. Si se desconecta, vuelve a conectarlo y pulsa «Procesar»:
  sigue desde el último trozo guardado.
- Usa un disco con formato **APFS o Mac OS Plus**. Los formateados en **FAT32** no admiten
  archivos de más de 4 GB y una cinta restaurada suele pasar de ese tamaño.

---

## 8. Consejos de uso

**Al capturar las cintas (capturadora Portta CHR101)**

La regla de oro: **captura con la máxima calidad posible y haz los cambios después con el
programa**. Lo que se pierde al capturar no se recupera nunca, y la cinta se desgasta cada
vez que se reproduce.

| Ajuste de la capturadora | Usa | Por qué |
|---|---|---|
| **Resolución** | **1920×1080** (no 640×480) | Las cintas españolas (PAL) tienen **576 líneas**. En 1080 caben todas; en 480 se pierde ~17 % del detalle |
| **Tasa de vídeo** | **10 Mbps** (o la máxima) | El grano de la cinta se comprime mal: con pocos datos se convierte en manchas y cuadraditos |

- **¿Y la imagen estirada?** En 1920×1080 la capturadora estira la imagen a 16:9, pero no
  pierde nada: el programa la devuelve a su forma original **4:3** (1440×1080).
  640×480 ya tiene la forma correcta, pero a costa de tirar líneas, y eso no tiene arreglo:
  corregir la forma es fácil; recuperar detalle perdido, imposible.
- **No uses 3:2 ni otras proporciones**: el Hi8 es 4:3, y cualquier otra forma deforma la
  imagen (3:2 ensancha las caras un 12 %; 16:9, un 33 %).
- **¿Por qué importa tanto la tasa?** Después el programa aumenta la nitidez y aplica la IA,
  y ambos **refuerzan los cuadraditos** de compresión como si fueran detalle real. Cuanto
  más limpia llegue la captura, mejor queda la restauración.
- **Espacio que ocupa:** a 8 Mbps, unos 3,6 GB por hora de cinta; a 10 Mbps, unos 4,5 GB.
- Las cintas ya capturadas a 8 Mbps están bien; no hace falta repetirlas. Como mucho, las
  muy importantes con muchas escenas oscuras o cielos lisos.

**Antes de procesar**
- Haz **siempre un preview** en **dos o tres momentos distintos** de la cinta: con luz,
  oscuro, con caras y con movimiento.
- Fíjate en **las caras**: es donde más se notan el exceso de IA, de ruido o de enfoque.
- Mira el preview **a pantalla completa** y a su tamaño real, no en miniatura.
- Menos es más: una restauración sutil envejece mejor que una exagerada.

**Al procesar varias cintas**
- Todas las cintas de una tanda usan **los mismos ajustes**. Agrupa en una tanda las cintas
  parecidas (misma época, misma cámara) o procesa una por una con su perfil.
- Procesa **de noche**: deja el Mac **enchufado** y **con la tapa abierta**. Mientras procesa,
  la app impide que el Mac se duerma por no usarlo (puedes bajar el brillo del todo o
  bloquear la pantalla con **⌃ Control + ⌘ + Q**). Pero **si cierras la tapa del portátil,
  el Mac se duerme y el proceso se para** hasta que la abras: ningún programa puede
  evitarlo (salvo con una pantalla externa conectada).
- Haz tandas de **2–3 cintas** con IA y revisa los resultados antes de seguir.
- Activa las notificaciones para enterarte de cuándo acaba: **Ajustes del Sistema →
  Notificaciones → Editor de Scripts**.

**Perfiles**
- Guarda un perfil por cinta o por grupo de cintas («Navidad 1993», «Cámara de papá»…).
- Puedes cargar un perfil, retocar un ajuste y guardarlo con otro nombre.

**Fotogramas**
- Usa **📸 Guardar fotograma** para sacar fotos de momentos especiales. La versión
  **Restaurado** aplica tus ajustes (menos la estabilización).
- Se guardan en `~/Desktop/Videos HI8/fotogramas/` con el nombre de la cinta y la posición,
  por ejemplo `21-261123_115131_00h10m00s.jpg`.
  Para guardarlos en otra carpeta, pulsa **📁 Elegir carpeta…** a su lado.

---

## 9. Cuidar tus recuerdos: copias de seguridad

- **Nunca borres las capturas originales.** La restauración siempre pierde algo de
  información y, en el futuro, habrá mejores programas para restaurarlas de nuevo.
- Sigue la regla **3-2-1**: **3** copias, en **2** soportes distintos (ej. disco externo
  y nube), **1** de ellas fuera de casa.
- Guarda también **tus perfiles** (están en la carpeta `perfiles/` o en
  `~/Library/Application Support/MAG-Restauracion-Hi8/perfiles/` en la app).
- Para guardar a largo plazo, **HEVC** ahorra mucho espacio; para compartir con familia
  (televisores, móviles antiguos), **H.264** es lo más compatible.
- Si tienes que reproducir las cintas de nuevo, hazlo pocas veces: cada pasada las desgasta.

---

## 10. Problemas frecuentes y soluciones

### Al abrir
| Problema | Solución |
|---|---|
| `zsh: permission denied` o `no such file or directory` al pegar el comando | Pega el comando **en una sola línea** |
| `command not found: uv` o `ffmpeg` | Instálalos (ver [Instalación](#1-instalación)) o usa el icono del Escritorio, que los busca solo |
| macOS no deja abrir la app («desarrollador no identificado») | Ajustes del Sistema → Privacidad y seguridad → **Abrir igualmente** |
| El navegador no se abre | Entra a mano en **http://127.0.0.1:7860** |
| La página dice que no se puede conectar | Has cerrado la ventana de Terminal: vuelve a abrir el programa |
| Se abre en 7861 en vez de 7860 | Ya había otra copia abierta; cierra una de las dos |

### Al procesar
| Problema | Solución |
|---|---|
| «No existe: …» | La ruta está mal escrita o el disco externo no está conectado |
| «FFmpeg falló» | Mira el texto del error. Causas habituales: disco lleno, disco externo desconectado o archivo dañado. Con «Copiar al Mac» activado es menos probable |
| «No hay espacio en el Mac para copiar…» | Libera espacio o desmarca «Copiar al Mac» |
| Va muy lento | IA a 360, o ai_blend 0 para no usar IA |
| La primera vez con IA tarda más | Descarga el modelo de IA (5 MB), solo una vez |
| No llega el aviso al terminar | Activa las notificaciones de **Editor de Scripts** |
| De noche avanzó muy poco | Casi seguro se **cerró la tapa** y el Mac se durmió (el proceso se para, no se pierde nada). Déjala abierta (ver [Consejos](#8-consejos-de-uso)) |
| No veo el progreso en la página | El panel se actualiza solo cada 2 s y dice «Actualizado a las…». Si no cambia, recarga la página (⌘R) y vuelve a la pestaña **⚙ Procesar**: el proceso sigue aunque se corte la conexión |
| El Mac se durmió y se paró | Abre la tapa o despiértalo: sigue solo. Si se cerró la app, vuelve a pulsar «Procesar»: sigue donde se quedó |
| Pulsé «Procesar» y dice que el vídeo «ya estaba restaurado» | Para no repetir trabajo se salta. Si quieres rehacerlo con otros ajustes, borra antes su `…_restaurado.mp4` |
| Quiero empezar de cero un vídeo pausado | Borra su carpeta «…_restaurado (sin terminar)» en la carpeta de salida |
| De un lote solo se procesó el primer vídeo | Fallo de versiones anteriores a diciembre de 2026: instala la app actualizada |
| El Mac se queda sin espacio con los restaurados | Pon la carpeta de salida en un disco externo (ver [Guardar los restaurados en un disco externo](#guardar-los-restaurados-en-un-disco-externo)) |
| 🔌 «Esperando a que vuelva el disco…» | El disco externo dejó de responder (cable, hub, falta de corriente o reposo). Lo hecho está guardado. Comprueba el cable o vuelve a conectarlo: **la app sigue sola** en cuanto el disco aparece (espera hasta 15 minutos, y aguanta hasta 3 cortes por cinta) |
| 🔌 «Se perdió la conexión con el disco» | El disco no volvió en 15 minutos. Lo hecho queda guardado: conéctalo directamente al Mac, desactiva en Ajustes → Batería/Energía «Poner los discos duros en reposo cuando sea posible» y pulsa «⚙ Procesar» con los mismos vídeos para seguir |
| La app no arranca: el Terminal se queda en «Abriendo…» y no se abre el navegador | iCloud ha dejado en la nube los archivos del programa para liberar espacio («Optimizar almacenamiento»). Por eso el programa vive en `~/Proyectos`, que iCloud no sincroniza: **no lo pongas en Documentos ni en el Escritorio**. Si aun así pasa, borra la carpeta `.venv` y ejecuta `uv sync`. La app empaquetada (.app) no tiene este problema |
| «No se pudieron unir los trozos» con la ruta de salida entre comillas (`'/Volumes/…'`) | Corregido: la app ya quita las comillas y avisa si la carpeta no empieza por `/` o `~`. Antes los trozos acababan en una carpeta llamada `'` dentro del programa |
| El disco se llena sin motivo aparente | Las versiones antiguas copiaban cada vídeo arrastrado a una carpeta temporal. Actualiza la app; al cerrarla se borra lo temporal |

### En el resultado
| Lo que ves | Qué ajustar |
|---|---|
| Aspecto de cera, plástico o «pintado» | Baja **denoise** y/o **ai_blend** |
| Halos claros alrededor de los bordes | Baja **sharpen** |
| Sigue borroso | Baja **denoise** y sube **sharpen** (hasta ~1) o **ai_blend** (hasta ~0,7) |
| Colores raros o apagados | Baja **auto_wb**; ajusta **saturation** |
| La imagen parece «flotar» o deformarse | Baja **stabilize** |
| «Peines» en los bordes al moverse | Activa **force_deint** |
| Halo de color a un lado de los objetos | Ajusta **chroma_shift** de uno en uno |
| Franja temblorosa abajo | Sube **crop_bottom** |
| Voces metálicas o «bajo el agua» | Baja **audio_denoise** |
| Unas cintas suenan más altas que otras | Activa **normalize_audio** |

---

## 11. Dónde se guarda cada cosa

| Qué | Dónde |
|---|---|
| Vídeos restaurados | `~/Desktop/Videos HI8/restaurados/` (o la carpeta que elijas) |
| Vídeos a medias (pausados) | carpeta «…_restaurado (sin terminar)» junto a los restaurados (se borra sola al terminar) |
| Fotogramas | `~/Desktop/Videos HI8/fotogramas/` (o la carpeta que elijas) |
| Perfiles (app de Aplicaciones) | `~/Library/Application Support/MAG-Restauracion-Hi8/perfiles/` |
| Perfiles (acceso directo del Escritorio) | `~/Proyectos/MAG_Video_Hi8_app/perfiles/` |
| Modelo de IA y medidas de volumen | `~/.cache/hi8/` |
| Copias temporales de discos externos | `~/.cache/hi8/copias/` (se borran solas) |
| Previews | carpeta temporal del sistema (se borran al reiniciar el Mac) |
| Registro (qué se ha hecho y errores) | `~/Library/Logs/MAG-Restauracion-Hi8/registro.txt` (al pasar de 5 MB, el viejo queda como `registro.anterior.txt`) |
| Última carpeta y ajustes elegidos | `~/Library/Application Support/MAG-Restauracion-Hi8/ultima_sesion.json` |

---

## 12. Glosario

| Término | Qué significa |
|---|---|
| **Entrelazado** | Las cintas guardan cada imagen en dos mitades (líneas pares e impares). Si no se juntan bien, aparecen «peines» en los bordes |
| **4:3** | Forma de la imagen de las cintas (casi cuadrada). Tu capturadora la estiraba a 16:9 y el programa lo corrige |
| **16:9** | Forma panorámica, la de las televisiones actuales. Algunas cámaras MiniDV podían grabar así |
| **DV** | Formato digital de las cintas MiniDV: 720×576 en Europa, entrelazado, con el sonido sin comprimir |
| **FireWire** (IEEE 1394, i.LINK en Sony) | Conexión antigua para copiar el vídeo digital de las cámaras MiniDV al ordenador sin perder calidad |
| **Bitrate** (tasa) | Cantidad de datos por segundo de vídeo, en Mbps (megabits por segundo). Más = mejor calidad y archivos más grandes |
| **MKV** (Matroska) | Formato de vídeo que se puede leer aunque se corte a medias. El programa lo usa para los trozos de un vídeo pausado; el resultado final es MP4 |
| **PAL** | El sistema de vídeo europeo: 576 líneas y 25 imágenes por segundo. El americano (NTSC) tiene 480 líneas |
| **Códec** | Método de compresión del vídeo (H.264, HEVC) |
| **LUFS** | Unidad de volumen percibido, la que usan la televisión y Spotify |
| **dB (decibelio)** | Unidad de volumen. +6 dB = el doble de amplitud |
| **Dominante de color** | Cuando toda la imagen tira a un color (naranja, azul…) |
| **Perfil** | Conjunto de ajustes guardado con un nombre |
| **Preview** | Prueba corta para ver el resultado antes de procesar todo |
| **Real-ESRGAN** | El modelo de IA que mejora la nitidez, ejecutado en la GPU del chip M |

---

## 13. Para programadores

### Archivos del proyecto
| Archivo | Qué contiene |
|---|---|
| `hi8_app.py` | La interfaz web (Gradio) |
| `hi8_engine.py` | El motor: análisis, filtros FFmpeg, IA, volumen, fotogramas y codificación |
| `hi8_stabilizer.py` | La estabilización de imagen (OpenCV) |
| `hi8_color.py` | El balance de blancos automático |
| `hi8_suggest.py` | El botón «Sugerir ajustes» |
| `hi8_manual.py` | Este manual: pestaña 📖 Ayuda y página HTML del .zip |
| `hi8_restore.py` | Versión antigua de línea de comandos, solo FFmpeg |
| `perfiles/` | Perfiles de ajustes (archivos JSON) |
| `tests/` | Tests automáticos |
| `mac_app/` | Empaquetado como app de macOS |
| `PENDIENTE.md` | Ideas para el futuro |
| `CLAUDE.md` | Normas de trabajo del proyecto |

### Comandos útiles
```bash
uv sync                      # instalar/actualizar librerías
uv run hi8_app.py            # abrir la app
uv run pytest                # pasar los tests (deben pasar todos antes de cada commit)
zsh mac_app/empaquetar.sh    # crear la app para otro Mac en dist/
git log --oneline            # ver el historial de cambios
```

### Cómo funciona por dentro
```
vídeo.mp4 ─▶ FFmpeg (lectura + filtros: desentrelazado, recorte, ruido, color, enfoque, 4:3)
          ─▶ Python: balance de blancos ─▶ estabilización ─▶ IA (Real-ESRGAN en la GPU)
          ─▶ FFmpeg (codificación por hardware H.264/HEVC + audio) ─▶ vídeo_restaurado.mp4
```
Los fotogramas pasan de un paso a otro **en memoria** (tuberías o «pipes»), sin llenar el
disco de imágenes temporales.

### Versión de línea de comandos (sin IA)
```bash
uv run hi8_restore.py "ruta/al/video.mp4" --preview --start 10
```

Código fuente e historial: https://github.com/magilsan/MAG_Video_Hi8_app (privado).
