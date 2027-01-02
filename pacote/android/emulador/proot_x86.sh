#!/usr/bin/env bash
# O proot e o loader em x86_64, só para o teste que abre o app num Android emulado (o APK de verdade é só arm64, com os
# binários prontos do proot.sh). Da mesma fonte deles: o patches/build-proot-android do Local Desktop, no mesmo commit, com o NDK.
# uso: ANDROID_NDK_HOME=… pacote/android/emulador/proot_x86.sh <pasta jniLibs/x86_64>
set -euo pipefail
DEST=${1:?"uso: pacote/android/emulador/proot_x86.sh <pasta>"}; mkdir -p "$DEST"; DEST="$(cd "$DEST" && pwd)"
COMMIT=$(sed -n 's/^COMMIT=//p' "$(dirname "$0")/../apk/proot.sh")
W=$(mktemp -d); trap 'rm -rf "$W"' EXIT
git init -q "$W/ld"; git -C "$W/ld" sparse-checkout set patches/build-proot-android
git -C "$W/ld" fetch -q --depth 1 --filter=blob:none https://github.com/localdesktop/localdesktop "$COMMIT"; git -C "$W/ld" checkout -q FETCH_HEAD
cd "$W/ld/patches/build-proot-android"
sed -i "s/^ARCHS=.*/ARCHS='x86_64'/" config
for p in make-talloc-static.sh make-proot.sh; do bash "./$p" > "$W/log" 2>&1 || { tail -40 "$W/log" >&2; exit 1; }; done
I=build/root-x86_64/root
cp "$I/bin/proot" "$DEST/libproot.so"; cp "$I/libexec/proot/loader" "$DEST/libproot_loader.so"
file "$DEST"/*.so; echo "proot x86_64: $DEST"
