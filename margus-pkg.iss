; MARGUS Setup - Inno Setup script - PKG variant
; Source = clean staging (softbuild\public\Margus): no user data is shipped.
; Per-user install: no admin rights needed, the data folder stays writable.
; Folder and version from outside: ISCC /DSrcRoot=D:\a\margus /DAppVer=1.2.3 margus-pkg.iss (GitHub Actions)
#ifndef SrcRoot
  #define SrcRoot "C:\Margus"
#endif
#ifndef AppVer
  #define AppVer "1.0"
#endif

[Setup]
AppId={{6E2B7C1A-4D3F-4B8E-9A51-3C7D0F2E8B19}
AppName=Margus - Voice Assistant + AI Agent
AppVersion={#AppVer}
AppVerName=Margus {#AppVer}
AppPublisher=Margus
AppPublisherURL=https://github.com/itsanusrafiq/margus-voice-assistant
AppSupportURL=https://github.com/itsanusrafiq/margus-voice-assistant/issues
VersionInfoVersion={#AppVer}
VersionInfoDescription=Margus - Voice Assistant + AI Agent
DefaultDirName={localappdata}\Programs\Margus
DefaultGroupName=Margus
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir={#SrcRoot}\softbuild\installer
OutputBaseFilename=MargusSetup
SetupIconFile={#SrcRoot}\margus.ico
UninstallDisplayIcon={app}\Margus.exe
Compression=lzma2/normal
SolidCompression=no
WizardStyle=modern
; Updates from inside Margus: close any Margus still running, then open it again (/RELAUNCH=1)
CloseApplications=force
RestartApplications=no

[Files]
Source: "{#SrcRoot}\softbuild\public\Margus\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"
Name: "startup"; Description: "Start Margus when Windows starts (you can change this later in Settings > Startup)"

[Icons]
Name: "{userdesktop}\Margus"; Filename: "{app}\Margus.exe"; IconFilename: "{app}\Margus.exe"; Tasks: desktopicon
Name: "{userprograms}\Margus"; Filename: "{app}\Margus.exe"; IconFilename: "{app}\Margus.exe"

[Registry]
; Same value the app's own Settings > Startup switch uses, so that switch really turns it off.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "Margus"; ValueData: """{app}\Margus.exe"" --autostart"; Flags: uninsdeletevalue; Tasks: startup

[Run]
Filename: "{app}\Margus.exe"; Description: "Start Margus"; Flags: nowait postinstall skipifsilent
Filename: "{app}\Margus.exe"; Flags: nowait; Check: IsRelaunch

[Code]
function IsRelaunch(): Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;
