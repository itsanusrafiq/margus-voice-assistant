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
WizardImageFile={#SrcRoot}\assets\logo\wizard.bmp,{#SrcRoot}\assets\logo\wizard@2x.bmp
WizardSmallImageFile={#SrcRoot}\assets\logo\wizard-small.bmp,{#SrcRoot}\assets\logo\wizard-small@2x.bmp
UninstallDisplayIcon={app}\Margus.exe
Compression=lzma2/normal
SolidCompression=no
WizardStyle=modern
; Update ke baad Windows icons taaza kare (warna taskbar par pin kiya purana icon reh jata hai)
ChangesAssociations=yes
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

[UninstallRun]
; Margus chal raha ho to pehle band (warna files nahi hatengi)
Filename: "{sys}\taskkill.exe"; Parameters: "/IM Margus.exe /T /F"; Flags: runhidden waituntilterminated; RunOnceId: "StopMargus"

[Code]
function IsRelaunch(): Boolean;
begin
  Result := ExpandConstant('{param:relaunch|0}') = '1';
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then
  begin
    { App ki apni "Windows ke saath shuru ho" entry bhi hatao (Settings > Startup ne banayi ho to) }
    RegDeleteValue(HKEY_CURRENT_USER, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Margus');
    { User ka data sirf poochh kar - default jawab NO (chupke se uninstall me data rehta hai) }
    if MsgBox('Also delete your Margus data?' + #13#10 + #13#10 +
              'This removes your memory, contacts, notes, reminders, keys and settings from this PC. It cannot be undone.',
              mbConfirmation, MB_YESNO or MB_DEFBUTTON2) = IDYES then
      DelTree(ExpandConstant('{app}'), True, True, True);
  end;
end;
