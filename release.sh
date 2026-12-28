#!/bin/zsh
# Crea la versione da pubblicare: Mac Apple e Intel, con Python già incluso.
# Uso: ./release.sh [cartella di uscita]
set -e
here=${0:A:h}; out=${${1:-$here/dist}:A}; mkdir -p $out
work=$(mktemp -d); trap 'rm -rf $work' EXIT

# Python di https://github.com/astral-sh/python-build-standalone, con impronta controllata.
version=3.14.11 build=20261215
typeset -A sum=(
  arm64  31560ea435133f1f81691492e56a84471e618ce242a835eb87e24c79c57c993c
  x86_64 9e108fdb39f20ebcd1e618c3ece8d34e9b98731429e5f81729c867e94604b191)
cache=${PYTHON_CACHE:-$here/dist/python}; mkdir -p $cache
for a in arm64 x86_64; do
  f=$cache/$version-$build-$a.tar.gz
  [[ -f $f ]] || curl -fL# -o $f https://github.com/astral-sh/python-build-standalone/releases/download/$build/cpython-$version%2B$build-${a/arm64/aarch64}-apple-darwin-install_only_stripped.tar.gz
  echo "$sum[$a]  $f" | shasum -a 256 -c - >/dev/null
  mkdir $work/$a; tar -xzf $f -C $work/$a
done

# Una sola copia della libreria standard, senza le parti che l'app non usa; i file binari valgono per entrambi i processori.
py=$work/python lib=lib/python3.14; mkdir -p $py/bin $py/$lib/lib-dynload
from=$work/x86_64/python; cp -R $from/$lib/ $py/$lib/
(cd $py/$lib; rm -rf site-packages idlelib tkinter ensurepip pydoc_data turtledemo turtle.py config-3.14-darwin _pyrepl unittest venv __phello__ lib-dynload/*)
for f in bin/python3.14 $lib/lib-dynload/${^${(f)"$(cd $from/$lib/lib-dynload; ls | grep -vE 'tkinter|test|curses|decimal|readline|dbm|lzma|zstd|bz2|xx')"}}; do
  lipo -create $work/{arm64,x86_64}/python/$f -output $py/$f; codesign --force --sign - $py/$f 2>/dev/null
done
ln -s python3.14 $py/bin/python3
cp $here/licenses/* $py/
find $py -name __pycache__ -prune -exec rm -rf {} +
$py/bin/python3 -m compileall -q --invalidation-mode unchecked-hash -s $py $py/$lib   # avvio più rapido

ARCHS="arm64 x86_64" PYTHON=$py $here/build.sh $work/app
app=($work/app/*.app)
zip=$out/${app:t:r}.zip; rm -f $zip
ditto -c -k --norsrc --noextattr --keepParent $app $zip

# Il DMG per chi scarica dal sito: una finestra in cui trascinare l'app su Applicazioni. Lo zip resta per Homebrew.
tool=$work/dmgbuild; python3 -m venv $tool; $tool/bin/pip install -q --disable-pip-version-check --require-hashes -r $here/dmg/requirements.txt
dmg=$out/${app:t:r}.dmg; rm -f $dmg
$tool/bin/dmgbuild -s $here/dmg/settings.py -D here=$here/dmg -D app=$app ${app:t:r} $dmg >/dev/null
shasum -a 256 $zip $dmg
