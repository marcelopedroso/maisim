; O instalador do MaiSim para Windows (Inno Setup 6), montado por pacote/windows/monta.sh. Instala só para quem usa
; (sem pedir administrador) em %LOCALAPPDATA%\Programs\MaiSim, com tudo dentro (Python + NumPy, Java, o Gecko, o motor,
; o Monaco). Pergunta a pasta dos circuitos (Documentos\MaiSim) e a porta (7100; confere se está livre — o WSL repassa as
; portas do MaiSim de lá para o Windows) e grava as duas em %APPDATA%\MaiSim\maisim.env (a config pessoal do perfil
; produto, que fica nas atualizações). Mostra o que o MaiSim manda pela internet (a página "Privacidade e atualizações",
; também nas atualizações) com a caixa "Procurar versões novas sozinho", gravada como MAISIM_ATUALIZA_SOZINHO=0|1 no mesmo
; maisim.env (simu/atualizacao.py: vale quando muda) e, numa atualização, também na escolha guardada pelo MaiSim (o
; atualizacao.json). Em silêncio, /PROCURA=0|1 marca a caixa (sem ele, fica como está). Desinstalar pergunta se apaga
; também os dados (o padrão: não).
#ifndef Versao
  #define Versao "0.0.0"
#endif
#ifndef Fonte
  #define Fonte "..\.build\win\MaiSim"
#endif
#ifndef Imagens
  #define Imagens "..\.build\win\imagens"
#endif
#define Nome "MaiSim"
#define Pythonw "{app}\python\pythonw.exe"
#define Lancador "{app}\maisim\app\lancador.py"

[Setup]
AppId={{8E3F2A61-5C4D-4B7E-9F1A-2D6C8B0E4A57}
AppName={#Nome}
AppVersion={#Versao}
AppVerName={#Nome} {#Versao}
AppPublisher=Marcelo Pedroso
AppPublisherURL=https://maisim.org
DefaultDirName={localappdata}\Programs\{#Nome}
DefaultGroupName={#Nome}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=MaiSim-Setup-{#Versao}
SetupIconFile={#Imagens}\maisim.ico
UninstallDisplayIcon={app}\maisim.ico
UninstallDisplayName={#Nome}
WizardStyle=modern
WizardImageFile={#Imagens}\wizard.bmp,{#Imagens}\wizard_200.bmp
WizardSmallImageFile={#Imagens}\wizard_pequeno.bmp,{#Imagens}\wizard_pequeno_200.bmp
LicenseFile=..\..\LICENSE
Compression=lzma2/max
SolidCompression=yes
LZMANumBlockThreads=4
; o MaiSim no ar é desligado no PrepareToInstall (o Restart Manager do Windows não fecha processos sem janela, como os
; do MaiSim)
CloseApplications=no
; uma atualização (o MaiSim já instalado) vai para a mesma pasta, sem perguntar
UsePreviousAppDir=yes
DisableDirPage=auto
ShowLanguageDialog=yes

[Languages]
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"; InfoAfterFile: "creditos_pt.txt"
Name: "en"; MessagesFile: "compiler:Default.isl"; InfoAfterFile: "creditos_en.txt"

[CustomMessages]
pt.DadosTitulo=Onde ficam os seus circuitos
pt.DadosSub=Os circuitos, as rodadas e os contextos da IA ficam numa pasta à vista.
pt.DadosTexto=O MaiSim guarda o que você faz nesta pasta (ela fica mesmo se você desinstalar):
pt.DadosNoPrograma=Escolha uma pasta fora da pasta do programa (%1): a pasta do programa é trocada a cada atualização.
pt.PortaTitulo=Porta
pt.PortaSub=O endereço do MaiSim no seu navegador: http://localhost:<porta>
pt.PortaTexto=O MaiSim usa esta porta e as 6 seguintes. Se você já roda outro MaiSim (no WSL, por exemplo), escolha outra.
pt.PortaRotulo=Porta (1024 a 65000):
pt.PortaInvalida=A porta precisa ser um número de 1024 a 65000.
pt.PortaBloqueada=A porta %1 é recusada pelos navegadores (o MaiSim usa ela e as 6 seguintes). Usar a %2?
pt.PortaOcupada=A porta %1 já está em uso neste computador (outro MaiSim, ou o WSL repassando a porta de lá). Usar a %2?
pt.Abrir=Abrir o MaiSim agora (a primeira vez leva até um minuto)
pt.Desligar=Desligar o MaiSim
pt.PastaCircuitos=Pasta dos meus circuitos
pt.FecharSemSalvar=O MaiSim ainda está aberto (talvez com um circuito sem salvar). Fechar para atualizar? As mudanças não salvas se perdem.
pt.Aberto=Feche o MaiSim e rode o instalador de novo.
pt.ApagarDados=Apagar também os seus circuitos, rodadas e configurações (%1)? Isso não dá para desfazer.
pt.PrivTitulo=Privacidade e atualizações
pt.PrivSub=O que o MaiSim manda pela internet.
pt.PrivTexto=O MaiSim não manda nada sobre você nem sobre os seus circuitos para outros sistemas, a não ser quando você pede: entrar na conta MaiSim, enviar um circuito para a nuvem ou conectar uma IA.%n%nA única exceção é a procura de versões novas: na partida e a cada 6 horas, o MaiSim consulta a lista de versões dele no GitHub, sem nenhum dado seu. Uma versão nova só é instalada quando você clica em Atualizar.
pt.PrivProcurar=Procurar versões novas sozinho (dá para mudar depois: clique na versão, sob a marca do MaiSim)
en.DadosTitulo=Where your circuits are kept
en.DadosSub=Circuits, runs and the AI contexts are kept in a visible folder.
en.DadosTexto=MaiSim keeps your work in this folder (it stays even if you uninstall):
en.DadosNoPrograma=Pick a folder outside the program folder (%1): the program folder is replaced on every update.
en.PortaTitulo=Port
en.PortaSub=MaiSim's address in your browser: http://localhost:<port>
en.PortaTexto=MaiSim uses this port and the next 6. If you already run another MaiSim (in WSL, for instance), pick another one.
en.PortaRotulo=Port (1024 to 65000):
en.PortaInvalida=The port must be a number from 1024 to 65000.
en.PortaBloqueada=Port %1 is refused by browsers (MaiSim uses it and the next 6). Use %2 instead?
en.PortaOcupada=Port %1 is already in use on this computer (another MaiSim, or WSL forwarding its port). Use %2 instead?
en.Abrir=Open MaiSim now (the first time takes up to a minute)
en.Desligar=Stop MaiSim
en.PastaCircuitos=My circuits folder
en.FecharSemSalvar=MaiSim is still running (maybe with an unsaved circuit). Close it to update? Unsaved changes will be lost.
en.Aberto=Close MaiSim and run the installer again.
en.ApagarDados=Also delete your circuits, runs and settings (%1)? This cannot be undone.
en.PrivTitulo=Privacy and updates
en.PrivSub=What MaiSim sends over the internet.
en.PrivTexto=MaiSim sends nothing about you or your circuits to other systems unless you ask: signing in to a MaiSim account, uploading a circuit to the cloud or connecting an AI.%n%nThe one exception is the check for new versions: at start and every 6 hours, MaiSim reads the list of its versions on GitHub, with no data about you. A new version is only installed when you click Update.
en.PrivProcurar=Check for new versions automatically (you can change it later: click the version under the MaiSim logo)

[Files]
Source: "{#Fonte}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "{#Imagens}\maisim.ico"; DestDir: "{app}"; Flags: ignoreversion

[InstallDelete]
; uma atualização troca o programa inteiro (os dados ficam fora: Documentos\MaiSim, %APPDATA%\MaiSim, %LOCALAPPDATA%\MaiSim\Cache)
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\jre"
Type: filesandordirs; Name: "{app}\maisim"

[Icons]
; o AppUserModelID é o mesmo que o lançador põe na janela do navegador (marca_janela): fixar o atalho ou a janela na
; barra de tarefas dá um botão só, com o maisim.ico nítido
Name: "{autodesktop}\{#Nome}"; Filename: "{#Pythonw}"; Parameters: """{#Lancador}"" --produto --abrir"; WorkingDir: "{app}"; IconFilename: "{app}\maisim.ico"; AppUserModelID: "MaiSim.MaiSim"
Name: "{group}\{#Nome}"; Filename: "{#Pythonw}"; Parameters: """{#Lancador}"" --produto --abrir"; WorkingDir: "{app}"; IconFilename: "{app}\maisim.ico"; AppUserModelID: "MaiSim.MaiSim"
Name: "{group}\{cm:Desligar}"; Filename: "{#Pythonw}"; Parameters: """{#Lancador}"" --produto --parar"; WorkingDir: "{app}"; IconFilename: "{app}\maisim.ico"
Name: "{group}\{cm:PastaCircuitos}"; Filename: "{code:PastaDados}"

[Run]
Filename: "{#Pythonw}"; Parameters: """{#Lancador}"" --produto --abrir"; WorkingDir: "{app}"; Description: "{cm:Abrir}"; Flags: postinstall nowait skipifsilent

[UninstallRun]
Filename: "{#Pythonw}"; Parameters: """{#Lancador}"" --produto --parar --forcar"; WorkingDir: "{app}"; Flags: runhidden waituntilterminated; RunOnceId: "Desligar"

[UninstallDelete]
; só o que o instalador pôs (a pasta do programa some sozinha se ficar vazia): se alguém escolheu guardar os circuitos
; dentro dela, eles ficam
Type: filesandordirs; Name: "{app}\python"
Type: filesandordirs; Name: "{app}\jre"
Type: filesandordirs; Name: "{app}\maisim"

[Code]
var
  PaginaDados: TInputDirWizardPage;
  PaginaPorta: TInputQueryWizardPage;
  PaginaPriv: TInputOptionWizardPage;

function ArquivoConfig: String;
begin
  Result := ExpandConstant('{userappdata}\MaiSim\maisim.env');
end;

{ o valor de NOME=valor na config pessoal (a de uma instalação anterior), ou Padrao }
function LeConfig(Nome, Padrao: String): String;
var Linhas: TArrayOfString; I: Integer;
begin
  Result := Padrao;
  if LoadStringsFromFile(ArquivoConfig, Linhas) then
    for I := 0 to GetArrayLength(Linhas) - 1 do
      if Pos(Nome + '=', Linhas[I]) = 1 then
        Result := Copy(Linhas[I], Length(Nome) + 2, MaxInt);
end;

{ já há um MaiSim instalado com a config pessoal: é uma atualização — a pasta dos circuitos e a porta ficam como estão }
function Atualizacao: Boolean;
begin
  Result := FileExists(ArquivoConfig);
end;

{ uma pasta dentro do que a atualização troca inteiro (maisim, python e jre da pasta do programa: o [InstallDelete]) }
function EmPastaTrocada(Pasta: String): Boolean;
var D, A: String;
begin
  D := Lowercase(AddBackslash(Pasta));
  A := Lowercase(AddBackslash(WizardDirValue));
  Result := (Pos(A + 'maisim\', D) = 1) or (Pos(A + 'python\', D) = 1) or (Pos(A + 'jre\', D) = 1);
end;

{ a escolha guardada pelo MaiSim (o canal e a procura sozinha), na pasta dos circuitos: gravada pelo json.dumps do
  simu/atualizacao.py, só com ASCII, como "sozinho": false ou "sozinho": true }
function ArquivoAtualizacao(Pasta: String): String;
begin
  Result := AddBackslash(Pasta) + 'atualizacao.json';
end;

{ a caixa "Procurar versões novas sozinho" como está agora: a escolha da janela de atualização (o atualizacao.json), senão a
  do instalador de antes (o padrão: sim). Assim, Avançar sem mexer (ou a atualização em silêncio) não desfaz o que a
  pessoa escolheu no MaiSim }
function ProcuraSozinho: Boolean;
var J: AnsiString;
begin
  Result := LeConfig('MAISIM_ATUALIZA_SOZINHO', '1') <> '0';
  if LoadStringFromFile(ArquivoAtualizacao(LeConfig('MAISIM_DADOS', ExpandConstant('{userdocs}\MaiSim'))), J) then begin
    if Pos('"sozinho": false', String(J)) > 0 then Result := False
    else if Pos('"sozinho": true', String(J)) > 0 then Result := True;
  end;
end;

{ a caixa vale já: troca a escolha guardada no atualizacao.json. Só o MAISIM_ATUALIZA_SOZINHO não bastava: o MaiSim o
  aplica quando muda, e quem desligou na janela e depois marcou de novo a caixa gravava o mesmo valor da instalação
  anterior, que ele não aplicava. Sem o arquivo (uma instalação nova, outra pasta), vale o MAISIM_ATUALIZA_SOZINHO }
procedure GravaProcura(Pasta: String; Ligada: Boolean);
var J: AnsiString; Texto: String; Trocas: Integer;
begin
  if LoadStringFromFile(ArquivoAtualizacao(Pasta), J) then begin
    Texto := String(J);
    if Ligada then Trocas := StringChangeEx(Texto, '"sozinho": false', '"sozinho": true', True)
    else Trocas := StringChangeEx(Texto, '"sozinho": true', '"sozinho": false', True);
    if Trocas > 0 then SaveStringToFile(ArquivoAtualizacao(Pasta), AnsiString(Texto), False);
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  { numa atualização, a pasta dos circuitos só é perguntada de novo se estiver onde a atualização apagaria }
  Result := Atualizacao and (((PageID = PaginaDados.ID) and not EmPastaTrocada(PaginaDados.Values[0])) or (PageID = PaginaPorta.ID));
end;

function PastaDados(Param: String): String;
begin
  if PaginaDados <> nil then Result := PaginaDados.Values[0]
  else Result := LeConfig('MAISIM_DADOS', ExpandConstant('{userdocs}\MaiSim'));
end;

{ alguma das sete portas (Porta…Porta+6) é recusada pelos navegadores (ERR_UNSAFE_PORT)? a mesma lista de
  PORTAS_BLOQUEADAS em config/ler_config.py }
function PortaBloqueada(Porta: Integer): Boolean;
var Lista: String; I: Integer;
begin
  Result := False;
  Lista := ',1719,1720,1723,2049,3659,4045,4190,5060,5061,6000,6566,6665,6666,6667,6668,6669,6679,6697,10080,';
  for I := Porta to Porta + 6 do
    if Pos(',' + IntToStr(I) + ',', Lista) > 0 then Result := True;
end;

{ a porta está em uso? (netstat: algo escutando nela — outro MaiSim, ou o WSL repassando a porta de lá) }
function PortaOcupada(Porta: Integer): Boolean;
var Saida, Texto: String; Cod: Integer; Ansi: AnsiString;
begin
  Result := False;
  Saida := ExpandConstant('{tmp}\netstat.txt');
  if Exec(ExpandConstant('{cmd}'), '/C netstat -ano -p TCP > "' + Saida + '"', '', SW_HIDE, ewWaitUntilTerminated, Cod) then
    if LoadStringFromFile(Saida, Ansi) then begin
      Texto := String(Ansi);
      Result := (Pos(':' + IntToStr(Porta) + ' ', Texto) > 0) and (Pos('LISTENING', Texto) > 0);
    end;
end;

procedure InitializeWizard;
var Procura: String;
begin
  PaginaDados := CreateInputDirPage(wpSelectDir, CustomMessage('DadosTitulo'), CustomMessage('DadosSub'), CustomMessage('DadosTexto'), False, '');
  PaginaDados.Add('');
  PaginaDados.Values[0] := LeConfig('MAISIM_DADOS', ExpandConstant('{userdocs}\MaiSim'));
  PaginaPorta := CreateInputQueryPage(PaginaDados.ID, CustomMessage('PortaTitulo'), CustomMessage('PortaSub'), CustomMessage('PortaTexto'));
  PaginaPorta.Add(CustomMessage('PortaRotulo'), False);
  PaginaPorta.Values[0] := LeConfig('MAISIM_PORTA', '7100');
  { a privacidade: em toda instalação com janela (também nas atualizações), com a caixa da procura sozinha }
  PaginaPriv := CreateInputOptionPage(PaginaPorta.ID, CustomMessage('PrivTitulo'), CustomMessage('PrivSub'), CustomMessage('PrivTexto'), False, False);
  PaginaPriv.Add(CustomMessage('PrivProcurar'));
  PaginaPriv.Values[0] := ProcuraSozinho;
  { /PROCURA=0|1: a caixa numa instalação em silêncio (um laboratório, o teste de fumaça); sem ele, a de agora }
  Procura := ExpandConstant('{param:PROCURA|}');
  if Procura = '0' then PaginaPriv.Values[0] := False
  else if Procura = '1' then PaginaPriv.Values[0] := True;
end;

function NextButtonClick(CurPageID: Integer): Boolean;
var P, Livre: Integer; Chave, D, A: String;
begin
  Result := True;
  if CurPageID = PaginaDados.ID then begin
    { os circuitos nunca dentro da pasta do programa (nem ela dentro deles): a atualização e o desinstalar mexem nela }
    D := Lowercase(AddBackslash(PaginaDados.Values[0]));
    A := Lowercase(AddBackslash(WizardDirValue));
    { instalação nova: fora da pasta do programa; atualização: só fora do que ela troca inteiro (a de antes, dentro da
      pasta do programa, era aceita e fica onde está) }
    if (not Atualizacao and ((Pos(A, D) = 1) or (Pos(D, A) = 1))) or EmPastaTrocada(PaginaDados.Values[0]) then begin
      MsgBox(FmtMessage(CustomMessage('DadosNoPrograma'), [WizardDirValue]), mbError, MB_OK);
      Result := False;
    end;
  end;
  if CurPageID = PaginaPorta.ID then begin
    P := StrToIntDef(PaginaPorta.Values[0], 0);
    if (P < 1024) or (P > 65000) then begin
      MsgBox(CustomMessage('PortaInvalida'), mbError, MB_OK);
      Result := False;
    end else if PortaBloqueada(P) or ((IntToStr(P) <> LeConfig('MAISIM_PORTA', '')) and PortaOcupada(P)) then begin
      Livre := P + 100;
      while (Livre <= 64900) and (PortaBloqueada(Livre) or PortaOcupada(Livre)) do Livre := Livre + 100;
      if PortaBloqueada(P) then Chave := 'PortaBloqueada' else Chave := 'PortaOcupada';
      if MsgBox(FmtMessage(CustomMessage(Chave), [IntToStr(P), IntToStr(Livre)]), mbConfirmation, MB_YESNO) = IDYES then
        PaginaPorta.Values[0] := IntToStr(Livre);
      Result := False;   { mostra a porta nova na página antes de seguir }
    end;
  end;
end;

{ os processos rodando de dentro da pasta do programa (o Python e o Java do MaiSim), pelo caminho: acha também um MaiSim
  cuja instalação anterior parou no meio (sem o lancador.py) }
function ProcessosNoPrograma(Matar: Boolean): Boolean;
var Saida, Cmd: String; Cod: Integer; Ansi: AnsiString;
begin
  Saida := ExpandConstant('{tmp}\processos.txt');
  Cmd := '$p = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.Path -like ''' + ExpandConstant('{app}') + '\*'' }; ';
  if Matar then Cmd := Cmd + '$p | Stop-Process -Force; Start-Sleep -Seconds 2; ';
  Cmd := Cmd + '@($p).Count | Out-File -Encoding ascii ''' + Saida + '''';
  Result := False;
  if Exec('powershell.exe', '-NoProfile -ExecutionPolicy Bypass -Command "' + Cmd + '"', '', SW_HIDE, ewWaitUntilTerminated, Cod) then
    if LoadStringFromFile(Saida, Ansi) then
      Result := StrToIntDef(Trim(String(Ansi)), 0) > 0;
end;

{ uma atualização com o MaiSim no ar: desliga ele antes de trocar os arquivos (o Windows não deixa trocar um arquivo em
  uso — "Acesso negado" no jre\bin\awt.dll). Primeiro o --parar (desliga direito; guarda o Gecko se houver circuito sem
  salvar); se ainda sobrar processo, pergunta e encerra }
function PrepareToInstall(var NeedsRestart: Boolean): String;
var Py, Lanc: String; Cod: Integer;
begin
  Result := '';
  Py := ExpandConstant('{app}\python\pythonw.exe');
  Lanc := ExpandConstant('{app}\maisim\app\lancador.py');
  if FileExists(Py) and FileExists(Lanc) then
    Exec(Py, '"' + Lanc + '" --produto --parar', ExpandConstant('{app}'), SW_HIDE, ewWaitUntilTerminated, Cod);
  if ProcessosNoPrograma(False) then begin
    if WizardSilent or (MsgBox(CustomMessage('FecharSemSalvar'), mbConfirmation, MB_YESNO) = IDYES) then
      ProcessosNoPrograma(True);
    if ProcessosNoPrograma(False) then
      Result := CustomMessage('Aberto');
  end;
end;

{ a config pessoal em UTF-8 (sem BOM), que é como o MaiSim a lê (config/ler_config.py). O SaveStringToFile gravava na
  página de código do Windows (cp1252): uma pasta com acento (C:\Users\João\...) virava bytes que não são UTF-8, e o
  MaiSim não abria. O LoadStringsFromFile do LeConfig lê os dois (UTF-8 e o antigo): atualizar por cima conserta o arquivo }
procedure CurStepChanged(CurStep: TSetupStep);
var Linhas: TArrayOfString; Procura: String;
begin
  if CurStep = ssPostInstall then begin
    ForceDirectories(ExpandConstant('{userappdata}\MaiSim'));
    ForceDirectories(PaginaDados.Values[0]);
    if PaginaPriv.Values[0] then Procura := '1' else Procura := '0';
    SetArrayLength(Linhas, 4);
    Linhas[0] := '# MaiSim: a porta, a pasta dos seus circuitos e a procura de versões novas (o instalador grava; pode editar)';
    Linhas[1] := 'MAISIM_PORTA=' + PaginaPorta.Values[0];
    Linhas[2] := 'MAISIM_DADOS=' + PaginaDados.Values[0];
    Linhas[3] := 'MAISIM_ATUALIZA_SOZINHO=' + Procura;
    SaveStringsToUTF8FileWithoutBOM(ArquivoConfig, Linhas, False);
    GravaProcura(PaginaDados.Values[0], PaginaPriv.Values[0]);
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var Dados: String;
begin
  if CurUninstallStep = usPostUninstall then begin
    Dados := LeConfig('MAISIM_DADOS', ExpandConstant('{userdocs}\MaiSim'));
    if MsgBox(FmtMessage(CustomMessage('ApagarDados'), [Dados]), mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then begin
      DelTree(Dados, True, True, True);
      DelTree(ExpandConstant('{userappdata}\MaiSim'), True, True, True);
      DelTree(ExpandConstant('{localappdata}\MaiSim\Cache'), True, True, True);   { só o cache: o resto de %LOCALAPPDATA%\MaiSim não é nosso }
    end;
  end;
end;
