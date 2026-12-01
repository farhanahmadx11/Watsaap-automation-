#define MyAppName "WhatsApp Automation"
#define MyAppVersion "0.7.1"
#define MyAppPublisher "WhatsApp Automation"
#define MyAppExeName "WhatsAppAutomation.exe"

[Setup]
AppId={{B64F94D1-2C81-4B63-8F3D-6A8B79A3C702}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
DefaultDirName={localappdata}\Programs\WhatsApp Automation
DefaultGroupName={#MyAppName}
OutputDir=..\installer_output
OutputBaseFilename=WhatsAppAutomation_Setup_v{#MyAppVersion}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64
PrivilegesRequired=lowest
DisableProgramGroupPage=yes

[Files]
Source: "..\dist\WhatsAppAutomation\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Dirs]
Name: "{app}\data"
Name: "{app}\logs"
Name: "{app}\WATCH_DIR"
Name: "{app}\Sent"
Name: "{app}\Problem"
Name: "{app}\Review"
Name: "{app}\browser_profile"

[Icons]
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MyAppExeName}"

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Launch {#MyAppName}"; Flags: postinstall nowait skipifsilent
