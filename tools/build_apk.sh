#!/bin/bash
# Debug APK: Godot export, then repack so the world data is stored uncompressed (the game seeks
# around inside those files; deflated APK assets would have to be re-inflated on every seek).
set -e
cd "$(dirname "$0")/.."
E=${GODOT:-/tmp/claude-0/engine/Godot_v4.7.2-stable_linux.x86_64}
KS=${KEYSTORE:-$HOME/.local/share/godot/keystores/debug.keystore}
mkdir -p build
$E --headless --path . --import >/dev/null 2>&1 || true
$E --headless --path . --export-debug "Android" build/godot-export.apk
python3 - <<'PY'
import zipfile
src = zipfile.ZipFile('build/godot-export.apk')
dst = zipfile.ZipFile('build/repack.apk', 'w')
for i in src.infolist():
    if i.filename.startswith('META-INF/') and i.filename.rsplit('.', 1)[-1] in ('SF', 'RSA', 'MF', 'EC', 'DSA'):
        continue
    ni = zipfile.ZipInfo(i.filename, i.date_time)
    ni.external_attr = i.external_attr
    stored = i.compress_type == zipfile.ZIP_STORED or i.filename.endswith(('.swld', '.wcol'))
    ni.compress_type = zipfile.ZIP_STORED if stored else zipfile.ZIP_DEFLATED
    dst.writestr(ni, src.read(i.filename))
dst.close()
PY
zipalign -p -f 4 build/repack.apk build/aligned.apk
apksigner sign --ks "$KS" --ks-pass pass:android --ks-key-alias androiddebugkey --key-pass pass:android \
    --out build/shipsim-debug.apk build/aligned.apk
apksigner verify build/shipsim-debug.apk
rm -f build/godot-export.apk build/godot-export.apk.idsig build/repack.apk build/aligned.apk build/shipsim-debug.apk.idsig
ls -la build/shipsim-debug.apk
