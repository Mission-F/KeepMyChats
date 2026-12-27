#!/bin/zsh
# Crea l'app. Uso: ./build.sh [cartella di uscita] [opzioni per swiftc]
# Variabili, usate da release.sh: ARCHS="arm64 x86_64", PYTHON=<cartella di Python da includere>
set -e
name=KeepMyChats   # unico punto in cui cambiare il nome dell'app
id=local.${${name:l}// /-}
here=${0:A:h}; out=${${1:-$here}:A}; [[ $# -gt 0 ]] && shift
work=$(mktemp -d); trap 'rm -rf $work' EXIT
app="$work/$name.app"; mkdir -p "$app"/Contents/{MacOS,Resources/engine/wa_transfer}
cat > "$app"/Contents/Info.plist <<P
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>$name</string><key>CFBundleDisplayName</key><string>$name</string>
<key>CFBundleIdentifier</key><string>$id</string><key>CFBundleExecutable</key><string>App</string>
<key>CFBundleIconFile</key><string>icon</string><key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleShortVersionString</key><string>1.0.1</string><key>CFBundleVersion</key><string>2</string>
<key>CFBundleDevelopmentRegion</key><string>en</string><key>LSMinimumSystemVersion</key><string>13.0</string>
<key>CFBundleLocalizations</key><array><string>en</string><string>it</string></array>
<!-- sempre tema chiaro, anche pannelli e avvisi --><key>NSRequiresAquaSystemAppearance</key><true/>
<key>NSHighResolutionCapable</key><true/><key>LSApplicationCategoryType</key><string>public.app-category.utilities</string>
</dict></plist>
P
cp -R $here/app/*.lproj "$app"/Contents/Resources/
cp $here/wa_transfer/*.py "$app"/Contents/Resources/engine/wa_transfer/
if [[ ! -f $here/app/icon.icns ]]; then
  mkdir $work/icon.iconset
  for s in 16 32 128 256 512; do
    sips -z $s $s $here/app/icon.png --out $work/icon.iconset/icon_${s}x$s.png >/dev/null
    sips -z $((s*2)) $((s*2)) $here/app/icon.png --out $work/icon.iconset/icon_${s}x$s@2x.png >/dev/null
  done
  iconutil -c icns $work/icon.iconset -o $here/app/icon.icns
fi
cp $here/app/icon.icns "$app"/Contents/Resources/icon.icns
[[ -n $PYTHON ]] && cp -R $PYTHON "$app"/Contents/Resources/python
cd $here/app   # percorsi relativi, così nell'app non finisce quello di chi la crea
for a in ${=ARCHS:-$(uname -m)}; do
  swiftc -O -parse-as-library -target $a-apple-macos13.0 "$@" -o $work/App-$a \
    {Main,Model,Engine,Theme,Pages,Viewer,MenuBar,Snapshot}.swift &
done
for j in ${(k)jobstates}; do wait %$j; done
lipo -create $work/App-* -output "$app"/Contents/MacOS/App
codesign --force --sign - "$app"
mkdir -p $out; rm -rf "$out/$name.app"; mv "$app" "$out/"
echo "Creata: $out/$name.app"
