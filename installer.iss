; Inno Setup script: turns the PyInstaller build into a normal Windows installer.
[Setup]
AppName=MKV to MP4
AppVersion=1.0
AppPublisher=MKV to MP4
DefaultDirName={autopf}\MKV to MP4
DefaultGroupName=MKV to MP4
UninstallDisplayIcon={app}\MKV to MP4.exe
OutputBaseFilename=MKV-to-MP4-Setup
Compression=lzma2
SolidCompression=yes
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
WizardStyle=modern

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Files]
Source: "dist\MKV to MP4\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{group}\MKV to MP4"; Filename: "{app}\MKV to MP4.exe"
Name: "{group}\Uninstall MKV to MP4"; Filename: "{uninstallexe}"
Name: "{autodesktop}\MKV to MP4"; Filename: "{app}\MKV to MP4.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MKV to MP4.exe"; Description: "Open MKV to MP4"; Flags: nowait postinstall skipifsilent
