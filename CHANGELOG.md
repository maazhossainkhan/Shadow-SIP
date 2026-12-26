# Changelog

## Unreleased
- Quit/close is fast now: window and tray vanish immediately,
  hangup/unregister/engine teardown run in parallel with short
  timeouts, and a hard exit backstop prevents hanging on a dead
  server.
- Merged calls now truly bridge audio on Windows: each remote party
  hears the local microphone plus the other party (mix-minus in the
  Medut SDK, inactive outside a merge; original single-call audio and
  codec defaults unchanged). Merge resume no longer times out waiting
  for a state event that never comes.
- On-screen keypad no longer selects the whole number: typing many
  digits in a row appends them instead of replacing the previous one.
- Windows bug audit fixes: SIP-address dashes no longer vanish while
  typing, long pastes truncate instead of being rejected, rapid
  Enter/call taps cannot dial twice, the dialpad no longer steals
  keyboard focus after every call, minimising/hiding while a call
  rings now shows the ringing card, and relaunching during start-up
  reliably brings the window up.
- Fixed the app staying invisible after an incoming call: the ringing
  card could save a minimised window's off-screen bounds and restore
  them afterwards, so tray/taskbar clicks appeared to do nothing. Tray
  click, taskbar restore and relaunch now reliably bring the window
  back on screen at normal size, including during/after a call.
- Dialpad destination is now an editable field: type with a computer
  keyboard, paste (Ctrl+V or the paste button), copy (Ctrl+C or the copy
  button), select all, edit at the cursor and press Enter to call. Pasted
  numbers are cleaned of spaces/dashes/parentheses; SIP addresses stay
  intact.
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
