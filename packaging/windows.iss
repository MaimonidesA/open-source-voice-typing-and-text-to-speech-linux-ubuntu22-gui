[Setup]
AppId={{1EB59680-C2F2-456E-A975-C2F80190E104}
AppName=Voice Studio
AppVersion=0.2.0
AppPublisher=Voice Studio contributors
DefaultDirName={localappdata}\Programs\Voice Studio
DefaultGroupName=Voice Studio
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..\dist
OutputBaseFilename=VoiceStudio-Setup-windows-x64
Compression=lzma2/fast
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\VoiceStudio.exe
CloseApplications=yes
SetupLogging=yes

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
Name: autostart; Description: "Start Voice Studio when I sign in"; Flags: unchecked

[Files]
Source: "..\dist\VoiceStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\INSTALL.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "THIRD_PARTY.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Voice Studio"; Filename: "{app}\VoiceStudio.exe"
Name: "{group}\Uninstall Voice Studio"; Filename: "{uninstallexe}"
Name: "{autodesktop}\Voice Studio"; Filename: "{app}\VoiceStudio.exe"; Tasks: desktopicon
Name: "{userstartup}\Voice Studio"; Filename: "{app}\VoiceStudio.exe"; Tasks: autostart

[Run]
Filename: "{app}\VoiceStudio.exe"; Description: "Open Voice Studio"; Flags: nowait postinstall skipifsilent
