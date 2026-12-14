# Code signing policy

**English** | [Português](#política-de-assinatura-de-código)

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org)

> **Status:** MaiSim is applying to the SignPath Foundation program. Until the first signed release, the Windows
> installer is not code-signed (Windows SmartScreen may warn: **More info → Run anyway**). Every release keeps its
> `.sha256` and the provenance attestation signed by GitHub (see [SECURITY.md](SECURITY.md)).

## What is signed

- **Only the Windows installer**, `MaiSim-Setup-<version>.exe`, of the
  [releases](https://github.com/marcelopedroso/maisim/releases) of this repository.
- It is built by the [`packages`](.github/workflows/pacotes.yml) workflow, on GitHub-hosted runners, from the release
  tag of this repository. Nothing built on a personal machine is signed.
- The build scripts are part of this repository: [`pacote/windows/monta.sh`](pacote/windows/monta.sh) and
  [`pacote/windows/MaiSim.iss`](pacote/windows/MaiSim.iss).
- The installer carries third-party open-source runtimes. They are downloaded from their official sources, checked
  against a pinned SHA-256 ([`pacote/windows/sha256.txt`](pacote/windows/sha256.txt)), and are **not** signed with this
  certificate:
  - Python ([python.org](https://www.python.org));
  - Eclipse Temurin Java ([adoptium.net](https://adoptium.net));
  - Tiny C Compiler ([savannah.gnu.org](https://savannah.gnu.org/projects/tinycc));
  - the Python packages listed in the build script.
- GeckoCIRCUITS, the simulation engine (GPL), is built in the same workflow from the source and patches in
  [`gecko/`](gecko/).
- **Not signed:**
  - the Linux AppImages and the ARM folder (they have the `.sha256` and the provenance attestation);
  - the Android APK (signed with the project's own Android key, registered with Google).

## Team roles

| Role | Who |
|---|---|
| Committers and reviewers | [Marcelo Dias Pedroso](https://github.com/marcelopedroso) (maintainer) |
| Approvers | [Marcelo Dias Pedroso](https://github.com/marcelopedroso) |

- **Reviewers:** a pull request from anyone who is not a committer is reviewed by the maintainer before it is merged
  ([CONTRIBUTING.md](CONTRIBUTING.md)).
- **Approvers:** every signing request is approved by hand, one release at a time.
- **Accounts:** all team members use multi-factor authentication on GitHub and on SignPath.

## Privacy

This program will not transfer any information to other networked systems unless specifically requested by the user or
the person installing or operating it, with this exception:

- **Update check.** At start and every 6 hours, MaiSim asks GitHub's public API for this repository's releases to tell
  you when a new version exists. The request carries no account, file or circuit data (only the `User-Agent: MaiSim`
  header); like any connection, it shows GitHub your IP address and the time of the request.
  - **It can be turned off:** the **Check for new versions automatically** option, on the Windows installer's
    **Privacy and updates** page (shown whenever someone runs the installer, updates included), in the update window
    (click the version under the MaiSim logo) and on the phone. Turned off, MaiSim only checks when you click
    **Check now**.
  - Downloading the new version only happens when you click **Update**.
  - Without internet, it stays quiet.

Things that reach other systems only when you ask for them:

- **MaiSim account and cloud** ([maisim.io](https://maisim.io), [privacy policy](https://maisim.io/privacidade)):
  only if you sign in. Your circuits go to the cloud only when you upload them, or when you share them.
- **AI assistants** (Claude, DeepSeek, Cursor): only if you connect an account. Then the circuit, the control
  code and the runs you ask about go to that provider, under that provider's terms and privacy policy, which MaiSim
  shows before you connect.

The website [maisim.org](https://maisim.org) has its own [privacy page](https://maisim.org/privacidade).

---

# Política de assinatura de código

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org)

> **Situação:** o MaiSim está pedindo para entrar no programa da SignPath Foundation. Até a primeira versão assinada, o
> instalador do Windows não tem assinatura (o SmartScreen pode avisar: **Mais informações → Executar assim mesmo**).
> Toda versão mantém o `.sha256` e o atestado de procedência assinado pelo GitHub ([SECURITY.md](SECURITY.md)).

**O que é assinado:** só o instalador do Windows, `MaiSim-Setup-<versão>.exe`.
- Ele é montado pelo workflow [`packages`](.github/workflows/pacotes.yml), nas máquinas do GitHub, a partir da tag da
  versão.
- Os componentes de terceiros que ele leva vão sem esta assinatura: Python, Java Temurin, TinyCC e os pacotes Python.
  Todos são de código aberto, baixados das fontes oficiais e conferidos pelo SHA-256.
- Os AppImages e o APK do Android também não usam este certificado. O APK tem a chave Android do próprio projeto.

**Papéis:**
- **Quem altera e revisa:** Marcelo Dias Pedroso. Um PR de quem não é do time é revisado por ele antes do merge.
- **Quem aprova a assinatura:** Marcelo Dias Pedroso, versão por versão.
- **Contas:** todos usam autenticação em dois fatores no GitHub e na SignPath.

**Privacidade:** o programa não manda informação para outros sistemas, a não ser quando a pessoa que o usa pede. A
exceção é a **procura de versão nova**:
- na partida e a cada 6 horas, ele consulta a API pública do GitHub. O pedido não leva conta, arquivo nem circuito
  (só o cabeçalho `User-Agent: MaiSim`); como toda conexão, mostra ao GitHub o seu endereço IP e a hora do pedido;
- **dá para desligar:** a opção **Procurar versões novas sozinho**, na página **Privacidade e atualizações** do
  instalador do Windows (aparece sempre que alguém roda o instalador, atualizações também), na janela de atualização
  (clique na versão, sob a marca do MaiSim) e no celular. Desligada, o MaiSim só procura quando você clica em
  **Procurar agora**;
- baixar a versão nova só acontece quando você clica em **Atualizar**.

Só quando você pede:
- **Conta MaiSim e nuvem** ([política](https://maisim.io/privacidade)): só se você entrar na conta.
- **Assistentes de IA:** só se você conectar uma conta. O MaiSim mostra os termos e a política do provedor antes.
