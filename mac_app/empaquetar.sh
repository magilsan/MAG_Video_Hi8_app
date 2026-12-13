#!/bin/zsh
# Crea la app, la instala en /Applications (si no está abierta) y deja en dist/ un .zip
# listo para pasar a otro Mac (AirDrop, USB…).
# Uso (desde la carpeta del proyecto):  zsh mac_app/empaquetar.sh
set -e
cd "${0:A:h:h}"                                   # carpeta del proyecto

NOMBRE="MAG Restauracion Hi8"
VERSION=$(grep -m1 '^version' pyproject.toml | cut -d'"' -f2)
# Se construye en una carpeta temporal FUERA de Documentos: si Documentos se sincroniza con
# iCloud Drive, iCloud añade sus marcas (FinderInfo…) a la app y la firma falla.
OBRA=$(mktemp -d)
trap 'rm -rf "$OBRA"' EXIT                        # borrarla al acabar, pase lo que pase
APP="$OBRA/$NOMBRE.app"
C="$APP/Contents"

echo "▶ Creando $NOMBRE.app (versión $VERSION)"
mkdir -p dist "$C/MacOS" "$C/Resources/app/perfiles"

# 1. Código del programa (solo lo necesario: nada de tests, .venv ni git)
cp hi8_*.py pyproject.toml uv.lock README.md "$C/Resources/app/"   # README = manual de la pestaña Ayuda
cp perfiles/*.json "$C/Resources/app/perfiles/"                  # perfiles de serie

# 2. Arranque
cp mac_app/arrancar.sh "$C/Resources/"
cp mac_app/lanzador "$C/MacOS/MAG-Restauracion-Hi8"
chmod +x "$C/MacOS/MAG-Restauracion-Hi8" "$C/Resources/arrancar.sh"

# 3. Icono: PNG de 1024 px -> todos los tamaños que pide macOS -> .icns
ICONSET="$OBRA/AppIcon.iconset"
rm -rf "$ICONSET" && mkdir -p "$ICONSET"
uv run --quiet python mac_app/crear_icono.py "$ICONSET/icon_512x512@2x.png"
for t in 16 32 128 256 512; do
    sips -z $t $t "$ICONSET/icon_512x512@2x.png" --out "$ICONSET/icon_${t}x${t}.png" >/dev/null
    sips -z $((t*2)) $((t*2)) "$ICONSET/icon_512x512@2x.png" --out "$ICONSET/icon_${t}x${t}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$C/Resources/AppIcon.icns"
rm -rf "$ICONSET"

# 4. Info.plist: la 'ficha' que macOS lee para saber qué es la app
cat > "$C/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>CFBundleName</key>               <string>$NOMBRE</string>
    <key>CFBundleDisplayName</key>        <string>MAG-Restauración Hi8</string>
    <key>CFBundleIdentifier</key>         <string>es.magil.restauracion-hi8</string>
    <key>CFBundleVersion</key>            <string>$VERSION</string>
    <key>CFBundleShortVersionString</key> <string>$VERSION</string>
    <key>CFBundlePackageType</key>        <string>APPL</string>
    <key>CFBundleExecutable</key>         <string>MAG-Restauracion-Hi8</string>
    <key>CFBundleIconFile</key>           <string>AppIcon</string>
    <key>LSMinimumSystemVersion</key>     <string>13.0</string>
    <key>LSArchitecturePriority</key>     <array><string>arm64</string></array>
    <key>NSAppleEventsUsageDescription</key>
    <string>La app abre una ventana de Terminal para mostrar su progreso.</string>
</dict>
</plist>
PLIST

# 5. Firma 'ad hoc' (sin cuenta de desarrollador de Apple) y .zip con ditto,
#    que conserva permisos y atributos de macOS (el zip normal puede estropearlos)
# xattr -cr: quita atributos extendidos (etiquetas del Finder, procedencia…) que impiden firmar
xattr -cr "$APP"
codesign --force --deep --sign - "$APP"

# 6. El .zip lleva una carpeta con la app y el manual como página web
PAQUETE="$OBRA/paquete/$NOMBRE"
mkdir -p "$PAQUETE"
ditto --norsrc --noextattr "$APP" "$PAQUETE/$NOMBRE.app"
uv run --quiet python hi8_manual.py "$PAQUETE/Manual de uso.html"
rm -rf "dist/$NOMBRE.app" "dist/$NOMBRE.zip"
ditto -c -k --norsrc --noextattr --keepParent "$PAQUETE" "dist/$NOMBRE.zip"   # sin atributos ocultos (archivos ._)

# 7. Instalar en Aplicaciones, que es desde donde se usa. dist/ es solo la «fábrica».
#    Si la app está abierta NO se toca: se sobrescribiría mientras procesa.
DESTINO="/Applications/$NOMBRE.app"
abierta() {   # ¿algún hi8_app.py se está ejecutando desde dentro de la app instalada?
    for pid in $(pgrep -f hi8_app.py); do
        lsof -a -p "$pid" -d cwd -Fn 2>/dev/null | grep -q "^n$DESTINO" && return 0
    done
    return 1
}
echo "✅ Listo:"
ls -lh "dist/$NOMBRE.zip" | awk '{print "   " $5 "  " $9 " " $10 " " $11 " " $12}'
if abierta; then
    echo "⚠️  La app de Aplicaciones está abierta: NO se ha actualizado."
    echo "   Ciérrala (cierra su ventana de Terminal) y vuelve a ejecutar este script."
else
    rm -rf "$DESTINO"
    ditto "$APP" "$DESTINO"
    echo "   Instalada en $DESTINO"
fi
