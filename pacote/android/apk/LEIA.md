# MaiSim para Android (o APK, pacote `app.maisim`)

O celular mínimo: Android 10+ (minSdk 29), ARM de 64 bits (só arm64-v8a; o instalador do Android recusa os outros),
1 GB livre (1,5 GB com a IA), 4 GB de RAM (3 GB no mínimo; abaixo disso o app avisa) e internet na primeira abertura; sem
espaço para o que falta montar, a preparação para com a mensagem, antes de baixar.

Um app que traz dentro dele o proot (o Linux sem root do Termux) e a base Linux já com tudo o que o MaiSim precisa do
sistema (`assets/base.bin`: uma Debian 13 mínima, `pacote/android/base/monta.sh`). Na primeira abertura, ele extrai a base, sem
internet, e baixa um arquivo só: o MaiSim ARM desta versão (`MaiSim-<versão>-aarch64.tar.gz`, uns 175 MB, conferido pelo
SHA-256). Depois mostra a tela do celular (`/movel.html`) numa WebView. Um serviço em primeiro plano mantém o MaiSim ligado; os
circuitos ficam fora da base (`files/MaiSim`), e o botão Atualizar do MaiSim troca só o programa. Sem Termux.

A internet do celular cai: o download continua de onde parou (o pedaço fica em `files/*.parte`), sozinho quando a rede volta, e
a tela diz quantos MB já vieram. Sem avançar nada por 10 minutos, aparece o erro com o **Tentar de novo**, que também continua
dali. Até a 0.10.1 a primeira abertura baixava o Ubuntu Base da Canonical e uns 70 pacotes pelo apt, antes do MaiSim: quem já
montou assim segue com o Ubuntu dele; quem parou no meio recomeça com a base do app.

O Atualizar não deixa o celular sem MaiSim: a pasta do programa de antes (`root/.maisim-app.antigo`) fica até a nova subir
com o Gecko e o motor; se a nova não subir em duas partidas, o AppRun dela volta sozinho para a de antes (e a janela da
atualização avisa); se o Android matar tudo no meio da troca, o app põe a de antes no lugar, sem baixar de novo. Se o Android
fechar o MaiSim com o app em segundo plano (memória, bateria), ele liga de novo sozinho. Na tela de
erro (e na notificação) há o **Religar o MaiSim** e o **Enviar os registros** (o fim do registro do app e dos do MaiSim,
pelo compartilhar do Android); sem responder em 20 minutos, o app avisa.

Montar (precisa do JDK 17 e do Android SDK; `ANDROID_HOME` ou `local.properties` com `sdk.dir`):

    ./proot.sh                    # o proot e o loader, conferidos (jniLibs; fora do git)
    ../base/monta.sh              # a base Linux (com o docker, numa máquina arm64): pacote/dist/base-arm64.tar.gz
    mkdir -p app/src/main/assets && cp ../../dist/base-arm64.tar.gz app/src/main/assets/base.bin
    ./gradlew assembleDebug       # app/build/outputs/apk/debug/app-debug.apk (a chave de teste)

A versão do app é o `VERSION` do MaiSim. No CI (`.github/workflows/pacotes.yml`, job android) o `assembleRelease` assina
com a chave oficial (os segredos `ANDROID_KEYSTORE_B64`, `ANDROID_KEYSTORE_SENHA`, `ANDROID_CHAVE_NOME`,
`ANDROID_CHAVE_SENHA`) e confere a impressão digital contra `chave.sha256` (a registrada no Android Developer Console)
antes de anexar o `MaiSim-Android-<versão>.apk` à release. Terceiros: `NOTICE.md`.

Os testes, no mesmo workflow (os três impedem a publicação se falharem):

- `pacote/android/base/prova.sh`, no runner ARM: o MaiSim do pacote sobe dentro da base, sem rede, e roda o teste de fumaça
  (o buck, o PDF, o controle em C, os exemplos), no docker e no proot com as opções do app.
- `pacote/android/emulador/prova.sh`, job android-emulator: abre o app num Android 10 e num Android 15 (o emulador do Google,
  com um APK de teste x86_64), sem internet, com um servidor que derruba o download duas vezes; confere que ele continuou de
  onde parou, usa a tela do app com o dedo (`tela.js`), roda o teste de fumaça no MaiSim do app e abre o app de novo. As fotos
  da tela ficam nos artefatos da rodada.
- `pacote/android/emulador/sustos.sh`, no mesmo job: o app morto no meio de montar a base, de baixar e de instalar; o MaiSim
  fechado pelo Android em segundo plano; sem espaço; e um pacote estragado. Abrir de novo (ou o Tentar de novo) tem de resolver,
  com os circuitos no lugar.
