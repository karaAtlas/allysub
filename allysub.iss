[Setup]
AppName=AllySub
AppVersion=0.1.0
AppPublisher=AllySub
DefaultDirName={autopf}\AllySub
DefaultGroupName=AllySub
OutputDir=Output
OutputBaseFilename=AllySub_Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
WizardStyle=modern

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "dist\AllySub\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\AllySub"; Filename: "{app}\AllySub.exe"
Name: "{autodesktop}\AllySub"; Filename: "{app}\AllySub.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\AllySub.exe"; Description: "{cm:LaunchProgram,AllySub}"; Flags: nowait postinstall skipifsilent