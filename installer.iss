; ===================================================================
; Inno Setup script for imgpdf2word
;
; Prerequisites:
;   1. Run build.bat first to create dist/imgpdf2word/
;   2. Install Inno Setup 6: https://jrsoftware.org/isinfo.php
;
; Build command:
;   iscc installer.iss
;
; Output:
;   Output/imgpdf2word-setup.exe
; ===================================================================

#define MyAppName "imgpdf2word"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "imgpdf2word"
#define MyAppURL "http://127.0.0.1:5000"
#define MyAppExeName "imgpdf2word.exe"

[Setup]
AppId={{A1B2C3D4-E5F6-7890-ABCD-EF1234567890}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
AllowNoIcons=yes
OutputDir=Output
OutputBaseFilename=imgpdf2word-setup
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
; Allow install without admin (user can choose non-protected path)
PrivilegesRequired=lowest
; 安装器语言
ShowLanguageDialog=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "额外图标:"; Flags: checkedonce

[Files]
Source: "dist\imgpdf2word\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{commondesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent shellexec

[UninstallDelete]
Type: filesandordirs; Name: "{localappdata}\imgpdf2word"

[Code]
function GetLocalAppDataPath(Param: string): string;
begin
  Result := GetEnv('LOCALAPPDATA') + '\imgpdf2word';
end;
