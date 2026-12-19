#define MyAppName "WISAM HR"
#define MyAppVersion "1.0.0"
#define MyAppPublisher "Wisam AbdulSattar Hussein"
#define MyAppExeName "WISAM HR.exe"

[Setup]
AppId={{B3A64E42-2F1B-4C9D-8E1B-6A7F5C91D204}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\WISAM HR
DefaultGroupName={#MyAppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=installer-output
OutputBaseFilename=WISAM-HR-Setup-{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\WISAM HR.exe
ArchitecturesInstallIn64BitMode=x64
SetupIconFile=

[Files]
Source: "dist\WISAM HR\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\WISAM HR"; Filename: "{app}\WISAM HR.exe"; WorkingDir: "{app}"
Name: "{autodesktop}\WISAM HR"; Filename: "{app}\WISAM HR.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "إنشاء اختصار على سطح المكتب"; GroupDescription: "اختصارات إضافية:"

[Run]
Filename: "{app}\WISAM HR.exe"; Description: "تشغيل WISAM HR الآن"; Flags: postinstall nowait skipifsilent
