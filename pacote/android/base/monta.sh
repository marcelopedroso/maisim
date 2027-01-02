#!/usr/bin/env bash
# A base Linux que vai DENTRO do app do Android (pacote/android/apk): uma Debian 13 (trixie) mínima já com tudo o que o MaiSim
# precisa do sistema (a tela virtual do Gecko, as bibliotecas de janela do Java, as fontes, o curl e os certificados). Até a
# 0.10.1 o celular baixava o Ubuntu Base e instalava esses pacotes com o apt na primeira abertura: dois servidores e mais de
# 100 MB antes de o MaiSim começar a baixar. Agora o app só extrai este arquivo, sem internet.
# Debian, e não Ubuntu: a política da Canonical não deixa distribuir um Ubuntu modificado com o nome dele; a Debian deixa.
# Sai daqui a aceleração de vídeo do Mesa (o LLVM, o gallium e o z3, uns 190 MB): o Xvfb só desenha janelas comuns. O dpkg
# continua a contar esses pacotes como instalados (um "apt install --reinstall" os traz de volta). As licenças de cada pacote
# ficam em /usr/share/doc/*/copyright, e a lista com as versões, em /usr/share/doc/maisim-base/pacotes.txt.
# Precisa do docker, na arquitetura da máquina (no CI, arm64 num runner ARM).
# uso: pacote/android/base/monta.sh [saída]   →   pacote/dist/base-<arm64|amd64>.tar.gz (+ .sha256)
set -euo pipefail
R="$(cd "$(dirname "$0")/../../.." && pwd)"
. "$R/config/fala.sh"
case "$(uname -m)" in aarch64|arm64) ARQ=arm64;; x86_64) ARQ=amd64;;
  *) fala "base: arquitetura não suportada: $(uname -m)" "base: unsupported architecture: $(uname -m)" >&2; exit 1;; esac
OUT="${1:-$R/pacote/dist/base-$ARQ.tar.gz}"; mkdir -p "$(dirname "$OUT")"
IMAGEM=debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979   # (o índice: as duas arquiteturas)
N="maisim-base-$$"; trap 'docker rm -f "$N" > /dev/null 2>&1 || true' EXIT

docker run --name "$N" -i "$IMAGEM" bash -s <<'DENTRO' || { fala "base: não deu para montar" "base: could not build" >&2; exit 1; }
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive LC_ALL=C
printf 'Acquire::Retries "5";\n' > /etc/apt/apt.conf.d/80-tentativas
apt-get update -qq; apt-get -y -qq upgrade > /dev/null
# o mesmo PRECISA do AppRun (pacote/linux/monta.sh), mais o curl e os certificados (os instaladores das IAs)
apt-get install -y -qq --no-install-recommends curl ca-certificates xvfb libxtst6 libxrender1 libxi6 libxext6 fontconfig fonts-dejavu-core > /dev/null
rm -f /usr/lib/*/libLLVM*.so* /usr/lib/*/libgallium*.so* /usr/lib/*/libz3.so* /usr/lib/*/dri/*
fc-cache -f
# no proot não há troca de usuário: o apt roda como o root de mentira
printf 'APT::Sandbox::User "root";\n' > /etc/apt/apt.conf.d/01-maisim
D=/usr/share/doc/maisim-base; mkdir -p "$D"
{ echo "Debian $(cat /etc/debian_version) ($(dpkg --print-architecture)). Source code of each package, by name and version: https://snapshot.debian.org"
  dpkg-query -W -f='${Package} ${Version} ${source:Package} ${source:Version}\n'; } > "$D/pacotes.txt"
apt-get clean
rm -rf /var/lib/apt/lists/* /var/cache/debconf/*-old /var/log/apt /var/log/*.log /var/lib/dpkg/*-old /usr/share/man/* /tmp/* /var/tmp/* /root/.cache /etc/apt/apt.conf.d/80-tentativas
find /usr/share/locale -mindepth 1 -maxdepth 1 -type d -exec rm -rf {} +
DENTRO
docker export "$N" | python3 -c '
# o tar do docker sem os dispositivos e sem o que o docker põe na raiz; a mesma ordem, os mesmos donos e datas: o mesmo arquivo
import gzip, sys, tarfile
ent = tarfile.open(fileobj=sys.stdin.buffer, mode="r|")
with gzip.GzipFile(sys.argv[1], "wb", 9, mtime=0) as z, tarfile.open(fileobj=z, mode="w|", format=tarfile.GNU_FORMAT) as sai:
    for m in ent:
        if m.name in (".dockerenv",) or not (m.isfile() or m.isdir() or m.issym() or m.islnk()) or m.name.startswith(("dev/", "proc/", "sys/")):
            continue
        m.uid = m.gid = 0; m.uname = m.gname = "root"
        sai.addfile(m, ent.extractfile(m) if m.isfile() else None)
' "$OUT.parcial"
mv "$OUT.parcial" "$OUT"
(cd "$(dirname "$OUT")" && sha256sum "$(basename "$OUT")" > "$(basename "$OUT").sha256")
fala "base: pronta → $OUT ($(du -h "$OUT" | cut -f1))" "base: done → $OUT ($(du -h "$OUT" | cut -f1))"
