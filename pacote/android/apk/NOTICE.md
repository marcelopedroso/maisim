# MaiSim para Android: o que vem de terceiros dentro do APK

- **proot** (`lib/arm64-v8a/libproot.so` e `libproot_loader.so`): o PRoot do Termux, GPL-2.0.
  Código-fonte: https://github.com/termux/proot. Os binários são os do Local Desktop
  (https://github.com/localdesktop/localdesktop, commit `99f46b3bfd0cb2ede8a6da7108f40292e4110a8c`, `assets/libs/arm64-v8a/`),
  compilados pelo build-proot-android (MIT, https://github.com/green-green-avk/build-proot-android; a versão do Local
  Desktop fica em `patches/build-proot-android` no mesmo commit), com o **talloc** estático (LGPL-3.0, https://talloc.samba.org).
- **Debian 13 (trixie)**, a base Linux (`assets/base.bin`, um `.tar.gz`), montada por `pacote/android/base/monta.sh` a partir da
  imagem oficial `debian:trixie-slim` com pacotes da própria Debian: o curl, os certificados, o Xvfb, as bibliotecas de janela do
  X11, o fontconfig e as fontes DejaVu, sem os arquivos de aceleração de vídeo do Mesa, os manuais e as traduções. Cada pacote tem
  a sua licença em `/usr/share/doc/<pacote>/copyright`, dentro da base. A lista dos pacotes, com a versão e o nome do código-fonte
  de cada um, está em `/usr/share/doc/maisim-base/pacotes.txt`; o código-fonte de todos, por nome e versão, em
  https://snapshot.debian.org. O MaiSim não é um produto da Debian nem é endossado por ela.
- **Apache Commons Compress** (Apache-2.0), para extrair a base e o MaiSim.

Na primeira abertura, o app baixa o **MaiSim** (GPL-3.0, este repositório).
