; 影音播放器 Inno Setup 安装脚本（按用户安装，无需管理员权限）
#define MyAppName "影音播放器"
#define MyAppVersion "1.3.4"
#define MyAppPublisher "YingYinPlayer Contributors"
#define MyAppExeName "影音播放器.exe"

[Setup]
AppId={{8E4C7B9A-5F0D-4C2B-9F6A-2D1E7C4A9B31}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppVerName={#MyAppName} {#MyAppVersion}
AppPublisher={#MyAppPublisher}
VersionInfoVersion=1.3.4.0
VersionInfoDescription={#MyAppName} 安装程序
VersionInfoProductName={#MyAppName}
DefaultDirName={autopf}\{#MyAppName}
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
DisableDirPage=no
PrivilegesRequired=lowest
OutputDir=..\release
OutputBaseFilename=影音播放器-{#MyAppVersion}-安装包
SetupIconFile=..\assets\app.ico
UninstallDisplayIcon={app}\{#MyAppExeName}
UninstallDisplayName={#MyAppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
ShowLanguageDialog=no
DisableWelcomePage=no
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "chinesesimplified"; MessagesFile: "ChineseSimplified.isl"

[Tasks]
Name: "desktopicon"; Description: "创建桌面快捷方式"; GroupDescription: "附加任务："
Name: "fileassoc"; Description: "加入音视频文件的“打开方式”与系统“默认应用”候选"; GroupDescription: "附加任务："; Flags: checkedonce

[Files]
Source: "..\dist\YingYinPlayer\YingYinPlayer.exe"; DestDir: "{app}"; DestName: "{#MyAppExeName}"; Flags: ignoreversion
Source: "..\dist\YingYinPlayer\_internal\*"; DestDir: "{app}\_internal"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; 升级时清掉旧版本残留的 Qt 组件，避免无用文件堆积
Type: filesandordirs; Name: "{app}\_internal\PySide6"

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"
Name: "{autoprograms}\卸载 {#MyAppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"; WorkingDir: "{app}"; Tasks: desktopicon

[Registry]
; ---- ProgID / 打开方式命令 ----
Root: HKCU; Subkey: "Software\Classes\YingYinPlayer.Media"; ValueType: string; ValueName: ""; ValueData: "影音媒体文件"; Flags: uninsdeletekey; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\YingYinPlayer.Media"; ValueType: string; ValueName: "FriendlyTypeName"; ValueData: "影音媒体文件"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\YingYinPlayer.Media\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#MyAppExeName},0"; Flags: uninsdeletekey; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\YingYinPlayer.Media\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#MyAppExeName}"" ""%1"""; Flags: uninsdeletekey; Tasks: fileassoc
; ---- 注册为“默认应用”候选 ----
Root: HKCU; Subkey: "Software\RegisteredApplications"; ValueType: string; ValueName: "影音播放器"; ValueData: "Software\YingYinPlayer\Capabilities"; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer"; ValueType: none; Flags: uninsdeletekey; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities"; ValueType: string; ValueName: "ApplicationName"; ValueData: "影音播放器"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities"; ValueType: string; ValueName: "ApplicationDescription"; ValueData: "基于 mpv 内核的本地影音播放器（视频 / 音频）"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mp4"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mp4"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mkv"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".avi"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mov"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".wmv"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".flv"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".webm"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mpg"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mpeg"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".m4v"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".ts"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".m2ts"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".3gp"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".rmvb"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".ogv"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".vob"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".mp3"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".flac"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".wav"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".m4a"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".aac"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".ogg"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".opus"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".ape"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
Root: HKCU; Subkey: "Software\YingYinPlayer\Capabilities\FileAssociations"; ValueType: string; ValueName: ".wma"; ValueData: "YingYinPlayer.Media"; Tasks: fileassoc
; ---- 各扩展名的“打开方式”候选 ----
Root: HKCU; Subkey: "Software\Classes\.mp4\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.mkv\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.avi\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.mov\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.wmv\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.flv\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.webm\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.mpg\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.mpeg\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.m4v\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.ts\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.m2ts\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.3gp\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.rmvb\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.ogv\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.vob\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.mp3\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.flac\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.wav\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.m4a\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.aac\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.ogg\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.opus\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.ape\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc
Root: HKCU; Subkey: "Software\Classes\.wma\OpenWithProgids"; ValueType: string; ValueName: "YingYinPlayer.Media"; ValueData: ""; Flags: uninsdeletevalue; Tasks: fileassoc

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "立即运行 {#MyAppName}"; Flags: nowait postinstall skipifsilent
