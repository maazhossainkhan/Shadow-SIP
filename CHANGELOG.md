# Changelog

## Unreleased
- Full Shadow SIP branding (Windows exe/installer, sign-in, tray, SIP
  User-Agent, call links, notifications) and new logo on Android, Windows,
  Linux, iOS and in-app.
- Privacy: SIP trace off by default and redacted, no silent transport
  downgrade, presence auto-subscribe opt-in, password-free account share by
  default, encrypted global TURN passwords, system fonts, private
  recordings with anonymous filenames, Windows database ACL restriction.

## 0.2.0
- Replaced the limited single-call starter with the Medut call-management base for Windows and Android.
- Added multi-account calling, Add Call, call waiting, hold/swap, blind and attended transfer, SIP messages, presence, diagnostics, native Android calling and Windows tray support.
- Added device-local 3-way call mixing: Android native PCM mix and Windows shared-mode WASAPI mix, with Merge/Unmerge controls.
- Android merge validates that both media legs have matching PCM formats; unsupported combinations fail safely rather than mixing incompatible buffers.
- Removed the incorrect PBX conference-room shortcut.
