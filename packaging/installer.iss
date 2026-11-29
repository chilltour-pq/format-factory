; 轉檔工廠 Windows 安裝程式（Inno Setup）
#ifndef AppVersion
  #define AppVersion "1.0.0"
#endif
#ifndef OutName
  #define OutName "轉檔工廠安裝程式"
#endif

[Setup]
AppId={{6B7C2E1A-3F4D-4A5B-9C8D-FF2026112901}
AppName=轉檔工廠
AppVersion={#AppVersion}
AppPublisher=轉檔工廠
DefaultDirName={localappdata}\Programs\轉檔工廠
DefaultGroupName=轉檔工廠
PrivilegesRequired=lowest
DisableProgramGroupPage=yes
DisableDirPage=yes
OutputDir=..\dist
OutputBaseFilename={#OutName}
SetupIconFile=icon.ico
UninstallDisplayIcon={app}\轉檔工廠.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "zh"; MessagesFile: "ChineseTraditional.isl"

[Tasks]
Name: "desktopicon"; Description: "在桌面建立捷徑"; Flags: checkedonce

[Files]
Source: "..\dist\轉檔工廠\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\轉檔工廠"; Filename: "{app}\轉檔工廠.exe"
Name: "{autodesktop}\轉檔工廠"; Filename: "{app}\轉檔工廠.exe"; Tasks: desktopicon

[Registry]
; 解除安裝時，一併移除「用轉檔工廠開啟」右鍵選單（在設定頁開啟的）
Root: HKCU; Subkey: "Software\Classes\*\shell\FormatFactory"; Flags: uninsdeletekey dontcreatekey

[Run]
Filename: "{app}\轉檔工廠.exe"; Description: "立即打開轉檔工廠"; Flags: nowait postinstall skipifsilent
; 自動更新（安靜安裝）完成後自動重新打開
Filename: "{app}\轉檔工廠.exe"; Flags: nowait; Check: WizardSilent
