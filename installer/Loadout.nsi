Unicode true

!include "MUI2.nsh"
!include "FileFunc.nsh"
!include "LogicLib.nsh"

!define APP_NAME      "Loadout"
; 版本号由 build.py 通过 /DAPP_VERSION=x.y.z 传入，脚本里不再写死，
; 避免「exe 是 1.1.0、安装包还是 1.0.0」这种对不上的情况。
!ifndef APP_VERSION
  !define APP_VERSION "1.0.0"
!endif
!define APP_VERSION4  "${APP_VERSION}.0"
!define APP_PUBLISHER "Loadout"
!define APP_EXE       "Loadout.exe"
!define APP_REGKEY    "Software\Loadout"
!define UNINST_KEY    "Software\Microsoft\Windows\CurrentVersion\Uninstall\Loadout"
!define RUN_KEY       "Software\Microsoft\Windows\CurrentVersion\Run"

Name "${APP_NAME}"
BrandingText "${APP_NAME} ${APP_VERSION}"
OutFile "../dist/Loadout-Setup-${APP_VERSION}.exe"

; per-user 安装：装到当前用户目录，全程不需要管理员权限
InstallDir "$LOCALAPPDATA\Programs\Loadout"
InstallDirRegKey HKCU "${APP_REGKEY}" "InstallDir"
RequestExecutionLevel user

SetCompressor /SOLID lzma
SetCompressorDictSize 64

VIProductVersion "${APP_VERSION4}"
VIAddVersionKey "ProductName"     "${APP_NAME}"
VIAddVersionKey "FileDescription" "${APP_NAME} 安装程序"
VIAddVersionKey "FileVersion"     "${APP_VERSION}"
VIAddVersionKey "ProductVersion"  "${APP_VERSION}"
VIAddVersionKey "LegalCopyright"   "Copyright (C) 2026 Loadout"
VIAddVersionKey "OriginalFilename" "Loadout-Setup-${APP_VERSION}.exe"

!define MUI_ICON   "../app.ico"
!define MUI_UNICON "../app.ico"
!define MUI_ABORTWARNING

!define MUI_WELCOMEFINISHPAGE_BITMAP "welcome.bmp"

!define MUI_HEADERIMAGE
!define MUI_HEADERIMAGE_RIGHT
!define MUI_HEADERIMAGE_BITMAP "header.bmp"

!define MUI_WELCOMEPAGE_TITLE "欢迎安装 ${APP_NAME}"
!define MUI_WELCOMEPAGE_TEXT "$\r$\n${APP_NAME} 把常用程序编成一套，一键按顺序启动。$\r$\n$\r$\n安装后会创建开始菜单入口和桌面快捷方式，随时可以在「设置 - 应用」里卸载。$\r$\n$\r$\n安装到当前用户目录，不需要管理员权限。$\r$\n$\r$\n点击「下一步」继续。"

!define MUI_FINISHPAGE_TITLE "安装完成"

!define MUI_FINISHPAGE_RUN "$INSTDIR\${APP_EXE}"
!define MUI_FINISHPAGE_RUN_TEXT "立即运行 ${APP_NAME}"
!define MUI_FINISHPAGE_TEXT "$\r$\n${APP_NAME} 已安装完成。$\r$\n$\r$\n首次打开是空列表，把程序的快捷方式直接拖进窗口就能添加。详细用法见安装目录的「使用说明.md」。"


!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES

!insertmacro MUI_LANGUAGE "SimpChinese"

; ---- 目录页：拦下不可写的位置，避免装到一半失败 ----
Function .onVerifyInstDir
  ClearErrors
  CreateDirectory "$INSTDIR"
  FileOpen $9 "$INSTDIR\.wb_write_test" "w"
  IfErrors 0 write_ok
    MessageBox MB_OK|MB_ICONEXCLAMATION "这个位置没有写入权限，请换一个目录。$\r$\n$\r$\n建议保持默认位置（当前用户目录），不需要管理员权限。"
    Abort
  write_ok:
  FileClose $9
  Delete "$INSTDIR\.wb_write_test"
FunctionEnd

; ---- 主程序 ----
Section "主程序（必需）" SEC_MAIN
  SectionIn RO
  SetShellVarContext current

  ; 程序正在运行时无法覆盖 exe，先拦下来
  IfFileExists "$INSTDIR\${APP_EXE}" 0 no_runcheck
    ClearErrors
    FileOpen $9 "$INSTDIR\${APP_EXE}" "a"
    IfErrors 0 runcheck_ok
      IfSilent silent_abort
      MessageBox MB_OK|MB_ICONSTOP "${APP_NAME} 正在运行，请先退出（托盘图标右键 → 退出），再重新安装。" IDOK
      silent_abort:
      Abort
    runcheck_ok:
    FileClose $9
  no_runcheck:

  SetOutPath "$INSTDIR"
  File /r "..\dist\Loadout\*.*"

  WriteUninstaller "$INSTDIR\Uninstall.exe"

  ; 开始菜单
  CreateDirectory "$SMPROGRAMS\${APP_NAME}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
  CreateShortCut "$SMPROGRAMS\${APP_NAME}\卸载 ${APP_NAME}.lnk" "$INSTDIR\Uninstall.exe"

  ; 记录安装位置与版本
  WriteRegStr HKCU "${APP_REGKEY}" "InstallDir" "$INSTDIR"
  WriteRegStr HKCU "${APP_REGKEY}" "Version" "${APP_VERSION}"

  ; 控制面板「应用和功能」里的条目
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayName"     "${APP_NAME}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayVersion"  "${APP_VERSION}"
  WriteRegStr HKCU "${UNINST_KEY}" "Publisher"       "${APP_PUBLISHER}"
  WriteRegStr HKCU "${UNINST_KEY}" "DisplayIcon"     "$INSTDIR\${APP_EXE}"
  WriteRegStr HKCU "${UNINST_KEY}" "InstallLocation" "$INSTDIR"
  WriteRegStr HKCU "${UNINST_KEY}" "UninstallString" '"$INSTDIR\Uninstall.exe"'
  WriteRegStr HKCU "${UNINST_KEY}" "QuietUninstallString" '"$INSTDIR\Uninstall.exe" /S'
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoModify" 1
  WriteRegDWORD HKCU "${UNINST_KEY}" "NoRepair" 1
  ${GetSize} "$INSTDIR" "/S=0K" $0 $1 $2
  IntFmt $0 "0x%08X" $0
  WriteRegDWORD HKCU "${UNINST_KEY}" "EstimatedSize" "$0"
SectionEnd

; ---- 桌面快捷方式 ----
Section "桌面快捷方式" SEC_DESKTOP
  SetShellVarContext current
  CreateShortCut "$DESKTOP\${APP_NAME}.lnk" "$INSTDIR\${APP_EXE}"
SectionEnd

!insertmacro MUI_FUNCTION_DESCRIPTION_BEGIN
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_MAIN} "程序本体，包括运行库。这一项必须安装。"
  !insertmacro MUI_DESCRIPTION_TEXT ${SEC_DESKTOP} "在桌面放一个 ${APP_NAME} 的快捷方式。"
!insertmacro MUI_FUNCTION_DESCRIPTION_END

; ---- 卸载 ----
Section "Uninstall"
  SetShellVarContext current

  IfFileExists "$INSTDIR\${APP_EXE}" 0 no_runcheck_u
    ClearErrors
    FileOpen $9 "$INSTDIR\${APP_EXE}" "a"
    IfErrors 0 runcheck_ok_u
      IfSilent silent_abort_u
      MessageBox MB_OK|MB_ICONSTOP "${APP_NAME} 正在运行，请先退出（托盘图标右键 → 退出），再卸载。" IDOK
      silent_abort_u:
      Abort
    runcheck_ok_u:
    FileClose $9
  no_runcheck_u:

  ; 场景配置存在安装目录里，卸载前问一句要不要备份
  IfFileExists "$INSTDIR\config\launcher.json" 0 no_cfg
    IfSilent no_cfg
    MessageBox MB_YESNO|MB_ICONQUESTION "检测到你的场景配置。$\r$\n$\r$\n是否把它备份到桌面？$\r$\n选择「否」将继续卸载并删除配置。" IDNO no_cfg
    CopyFiles /SILENT "$INSTDIR\config\launcher.json" "$DESKTOP\${APP_NAME}-配置备份.json"
  no_cfg:

  Delete "$DESKTOP\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\${APP_NAME}.lnk"
  Delete "$SMPROGRAMS\${APP_NAME}\卸载 ${APP_NAME}.lnk"
  RMDir "$SMPROGRAMS\${APP_NAME}"

  DeleteRegKey HKCU "${UNINST_KEY}"
  DeleteRegKey HKCU "${APP_REGKEY}"
  ; 程序里开过开机自启的话，这里一并清掉，避免卸载后开机报错
  DeleteRegValue HKCU "${RUN_KEY}" "${APP_NAME}"
  DeleteRegValue HKCU "${RUN_KEY}" "StreamLauncher"

  ; 只有确认是我们的安装目录才整个删除，防止路径异常时误删
  IfFileExists "$INSTDIR\${APP_EXE}" 0 no_full_rm
    RMDir /r "$INSTDIR"
    Goto done
  no_full_rm:
    Delete "$INSTDIR\Uninstall.exe"
  done:
SectionEnd