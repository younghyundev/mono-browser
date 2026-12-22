[Setup]
AppId=dev.younghyundev.monobrowser
AppName=Mono Browser
AppVersion={#GetEnv("MONO_VERSION")}
DefaultDirName={localappdata}\Programs\Mono Browser
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir=..
OutputBaseFilename=Mono-Windows-x64-Setup
SetupIconFile=..\assets\Speed.ico
Compression=lzma2/fast
DisableProgramGroupPage=yes
CloseApplications=yes
RestartApplications=no
UninstallDisplayIcon={app}\MonoBrowser.exe

[Files]
Source: "..\build-win\tests\cefsimple\Release\*"; DestDir: "{app}"; Excludes: "*.pdb,*.lib,*.exp"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{userprograms}\Mono Browser"; Filename: "{app}\MonoBrowser.exe"

[Run]
Filename: "{app}\MonoBrowser.exe"; Description: "Start Mono Browser"; Flags: nowait postinstall skipifsilent
