; PadDesk installer for Windows (Inno Setup 6) — built by .github/workflows/release.yml
; Local build:  iscc /DAppVersion=3.3.0 installer\PadDesk.iss   (after build_exe.bat)

#ifndef AppVersion
  #define AppVersion "3.3.0"
#endif

[Setup]
AppId={{8C1F3B52-6D2E-4E4A-9B7E-5A1D2C3B4F60}
AppName=PadDesk
AppVersion={#AppVersion}
AppPublisher=PadDesk contributors
AppPublisherURL=https://github.com
DefaultDirName={localappdata}\Programs\PadDesk
DefaultGroupName=PadDesk
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=PadDesk-Setup-{#AppVersion}
SetupIconFile=..\assets\icon.ico
UninstallDisplayIcon={app}\PadDesk.exe
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "pt"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"
Name: "fr"; MessagesFile: "compiler:Languages\French.isl"
Name: "de"; MessagesFile: "compiler:Languages\German.isl"

[CustomMessages]
es.Autostart=Abrir PadDesk al iniciar sesión en Windows
en.Autostart=Open PadDesk when I sign in to Windows
pt.Autostart=Abrir o PadDesk ao entrar no Windows
fr.Autostart=Ouvrir PadDesk à l’ouverture de session
de.Autostart=PadDesk bei der Anmeldung starten
es.Firewall=Permitir que la tablet se conecte (regla de firewall para redes privadas, pide permiso de administrador)
en.Firewall=Let the tablet connect (firewall rule for private networks, asks for admin rights)
pt.Firewall=Permitir que o tablet se conecte (regra de firewall para redes privadas, pede administrador)
fr.Firewall=Autoriser la tablette à se connecter (règle de pare-feu pour réseaux privés, demande les droits admin)
de.Firewall=Tablet verbinden lassen (Firewall-Regel für private Netzwerke, fragt nach Administratorrechten)

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "autostart"; Description: "{cm:Autostart}"
Name: "firewall"; Description: "{cm:Firewall}"

[Files]
Source: "..\dist\PadDesk.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\plugins\*"; DestDir: "{app}\plugins"; Flags: onlyifdoesntexist recursesubdirs; Excludes: "*_state.json,__pycache__\*"

[Icons]
Name: "{group}\PadDesk"; Filename: "{app}\PadDesk.exe"
Name: "{group}\{cm:UninstallProgram,PadDesk}"; Filename: "{uninstallexe}"
Name: "{userdesktop}\PadDesk"; Filename: "{app}\PadDesk.exe"; Tasks: desktopicon

[Registry]
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "PadDesk"; \
  ValueData: """{app}\PadDesk.exe"""; Flags: uninsdeletevalue; Tasks: autostart

[Run]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""PadDesk"" dir=in action=allow program=""{app}\PadDesk.exe"" enable=yes profile=private"; \
  Flags: runhidden shellexec waituntilterminated; Verb: runas; Tasks: firewall
Filename: "{app}\PadDesk.exe"; Description: "{cm:LaunchProgram,PadDesk}"; Flags: nowait postinstall skipifsilent
; 3.10.3: after an in-app update (silent install) open PadDesk again
Filename: "{app}\PadDesk.exe"; Flags: nowait; Check: WizardSilent

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""PadDesk"""; Flags: runhidden; RunOnceId: "fw"

[UninstallDelete]
Type: files; Name: "{app}\PadDesk.log"
