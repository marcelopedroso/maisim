#!/usr/bin/env bash
# A prova da base do app do Android (pacote/android/base/monta.sh), na arquitetura da máquina e SEM REDE: o MaiSim do pacote
# (a pasta maisim-app do .tar.gz) sobe dentro dela, como root, e passa o mesmo teste de fumaça do Linux (o buck, o PDF do
# Figuras, o controle em C, os exemplos). Se faltasse algo na base, o AppRun tentaria o apt, que sem rede falha.
# Com PROOT=1, em vez do docker, o proot do Termux com as opções do app (Proot.kt), como no celular: compilado aqui, do mesmo
# commit da fonte do que vai no APK (o do APK é ligado ao Android e não roda num Linux comum). Pede o sudo (a rede
# desligada), o gcc, o make e o libtalloc-dev.
# uso: [PROOT=1] pacote/android/base/prova.sh <base.tar.gz> <pasta do pacote: maisim-app, ou pacote/.build/MaiSim.AppDir>
set -euo pipefail
R="$(cd "$(dirname "$0")/../../.." && pwd)"
. "$R/config/fala.sh"
A="$(cd "$2" && pwd)"
# (o python3 que fala com a API é o do pacote: a base não tem)
DENTRO='export PATH="$PATH:/root/maisim-app/python/bin"; exec bash /repo/pacote/linux/fumaca.sh /root/maisim-app'
falhou() { fala "base: FALHOU — o MaiSim não passou na base do Android, sem rede ($1)" "base: FAILED — MaiSim did not pass on the Android base, with no network ($1)" >&2; exit 1; }
if [ -z "${PROOT:-}" ]; then
  I="maisim-base-prova-$$"; trap 'docker rmi -f "$I" > /dev/null 2>&1 || true' EXIT
  docker import "$1" "$I" > /dev/null
  docker run --rm --network none -e LANG=C.UTF-8 -v "$A:/root/maisim-app:ro" -v "$R:/repo:ro" "$I" /bin/bash -c "$DENTRO" || falhou docker
else
  W=$(mktemp -d); trap 'chmod -R u+w "$W" 2> /dev/null; rm -rf "$W"' EXIT
  git init -q "$W/fonte"; git -C "$W/fonte" fetch -q --depth 1 https://github.com/termux/proot ab2e3464d04483b98a0614b470f3f8950d5a6468
  git -C "$W/fonte" checkout -q FETCH_HEAD
  sed -i '/HAS_LOADER_32BIT))$/d' "$W/fonte/src/GNUmakefile"           # sem o loader de 32 bits (o gcc daqui não tem o -m32)
  make -s -C "$W/fonte/src" proot > "$W/proot.log" 2>&1 || { tail -20 "$W/proot.log" >&2; falhou proot; }
  U="$W/base"; F="$W/falsos"; mkdir -p "$U" "$F/selinux" "$W/dados" "$W/tmp"
  tar -xzf "$1" -C "$U"; chmod 1777 "$U/tmp"
  cp -a "$A" "$U/root/maisim-app"
  echo "0.12 0.07 0.02 2/165 765" > "$F/loadavg"; echo "124.08 932.80" > "$F/uptime"; echo 40 > "$F/cap_last_cap"; echo 4096 > "$F/max_user_watches"
  { echo "cpu  1957 0 2877 93280 262 342 254 87 0 0"; for i in $(seq 0 $(($(nproc) - 1))); do echo "cpu$i 1957 0 2877 93280 262 342 254 87 0 0"; done
    printf 'intr 0\nctxt 0\nbtime 1700000000\nprocesses 1\nprocs_running 1\nprocs_blocked 0\n'; } > "$F/stat"
  echo "Linux version 6.2.1-MaiSim (proot) #1 SMP PREEMPT_DYNAMIC" > "$F/version"; echo "nr_free_pages 136352" > "$F/vmstat"
  LINHA=(env -i "PROOT_TMP_DIR=$W/tmp" "$W/fonte/src/proot" --link2symlink --sysvipc -L --root-id "--rootfs=$U" --cwd=/root
    --bind=/dev --bind=/proc --bind=/sys --bind=/dev/urandom:/dev/random --bind=/proc/self/fd:/dev/fd
    --bind=/proc/self/fd/0:/dev/stdin --bind=/proc/self/fd/1:/dev/stdout --bind=/proc/self/fd/2:/dev/stderr "--bind=$U/tmp:/dev/shm"
    "--bind=$F/loadavg:/proc/loadavg" "--bind=$F/stat:/proc/stat" "--bind=$F/uptime:/proc/uptime" "--bind=$F/version:/proc/version"
    "--bind=$F/vmstat:/proc/vmstat" "--bind=$F/cap_last_cap:/proc/sys/kernel/cap_last_cap"
    "--bind=$F/max_user_watches:/proc/sys/fs/inotify/max_user_watches" "--bind=$F/selinux:/sys/fs/selinux"
    "--bind=$W/dados:/root/MaiSim" "--bind=$R:/repo"
    /usr/bin/env -i HOME=/root LANG=C.UTF-8 TMPDIR=/tmp TERM=dumb PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
    MAISIM_FUMACA_S=6 /bin/bash -c "$DENTRO")
  sudo unshare -n -- bash -c 'ip link set lo up; u=$1; shift; exec sudo -u "$u" "$@"' _ "$(id -un)" "${LINHA[@]}" || falhou proot
fi
fala "base: ok — o MaiSim subiu na base do Android, sem rede" "base: ok — MaiSim started on the Android base, with no network"
