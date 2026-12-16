; Skyfall installer — Inno Setup 6
#define AppName "Skyfall"
#define AppVersion "1.0.0"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
AppPublisher=Skyfall contributors
DefaultDirName={autopf}\Skyfall
DefaultGroupName=Skyfall
OutputDir=..\dist
OutputBaseFilename=Skyfall-Setup
SetupIconFile=..\assets\skyfall.ico
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
PrivilegesRequired=lowest

[Files]
Source: "..\dist\Skyfall.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\README.md"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\LICENSE"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\Skyfall"; Filename: "{app}\Skyfall.exe"; IconFilename: "{app}\Skyfall.exe"
Name: "{autodesktop}\Skyfall"; Filename: "{app}\Skyfall.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Desktop shortcut banao"; GroupDescription: "Shortcuts:"

[Run]
Filename: "{app}\Skyfall.exe"; Description: "Skyfall chalao"; Flags: nowait postinstall skipifsilent
