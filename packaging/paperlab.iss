; PaperLab Inno Setup 安装脚本
; 构建命令：
;   "D:\dev\InnoSetup\ISCC.exe" packaging\paperlab.iss
; 产物：installer\PaperLab-Setup-0.1.0.exe

#define MyAppName "PaperLab"
#define MyAppVersion "0.1.0"
#define MyAppPublisher "PaperLab"
#define MyAppExeName "PaperLab.exe"

[Setup]
AppId={{8F3B2A6C-PAPERLAB-0420-9F31-7C2E5A1B0001}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
OutputDir=..\installer
OutputBaseFilename=PaperLab-Setup-{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
SetupIconFile=..\paperlab\resources\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
; 单机安装无需管理员权限时可改用 localappdata，这里保持 Program Files 惯例
PrivilegesRequired=lowest

[Languages]
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加图标:"

[Files]
Source: "..\dist\PaperLab\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{group}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即启动 {#MyAppName}"; Flags: nowait postinstall skipifsilent
