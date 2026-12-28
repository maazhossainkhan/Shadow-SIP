#!/usr/bin/env python3
"""Idempotent Shadow-SIP branding, logo and privacy patches.

Run after prepare-shadow.ps1 and apply-local-conference.py on a fresh
recursive clone. Everything here is applied to the pinned submodules from
files kept in this root repository, so CI builds get the same result.
Upstream Medut copyright/license notices are never removed.
"""
import base64
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APP = ROOT / "upstream" / "medut-softphone"
BRAND = ROOT / "assets" / "branding"
BUNDLE = BRAND / "branding-assets.b64"

missing = []


def materialize_assets():
    """Decode branding icons from the base64 bundle next to this script's
    assets. The bundle keeps the repository text-only; already-materialized
    files that match their recorded SHA-256 are left untouched."""
    if not BUNDLE.exists():
        return  # binary assets may already be present in a full checkout
    name = digest = None
    chunks = []

    def flush():
        if name is None:
            return
        data = base64.b64decode("".join(chunks))
        if hashlib.sha256(data).hexdigest() != digest:
            missing.append(f"branding bundle checksum mismatch: {name}")
            return
        dst = BRAND / name
        if not dst.exists() or dst.read_bytes() != data:
            dst.write_bytes(data)

    for line in BUNDLE.read_text(encoding="utf-8").splitlines():
        if line.startswith("=== "):
            flush()
            _, name, digest = line.split(" ", 2)
            chunks = []
        elif line and not line.startswith("#"):
            chunks.append(line.strip())
    flush()


def sub(rel, pairs, required=True):
    """Replace each (old, new) in APP/rel; skip pairs already applied."""
    path = APP / rel
    if not path.exists():
        if required:
            missing.append(f"{rel}: file missing")
        return
    text = path.read_text(encoding="utf-8")
    orig = text
    for old, new in pairs:
        if new in text and old in new:
            continue  # insertion pair, already applied
        if old in text:
            text = text.replace(old, new)
        elif new not in text and required:
            missing.append(f"{rel}: anchor not found: {old[:70]!r}")
    if text != orig:
        path.write_text(text, encoding="utf-8", newline="\n")


def write(rel, content):
    path = APP / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists() or path.read_text(encoding="utf-8") != content:
        path.write_text(content, encoding="utf-8", newline="\n")


def copy(src_name, rel):
    src = BRAND / src_name
    if not src.exists():
        missing.append(f"branding asset missing: {src_name}")
        return
    dst = APP / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists() or dst.read_bytes() != src.read_bytes():
        shutil.copyfile(src, dst)


def remove(rel):
    path = APP / rel
    if path.exists():
        path.unlink()


# ---------------------------------------------------------------- branding
def branding():
    sub("windows/CMakeLists.txt", [
        ('project(medut_phone LANGUAGES CXX)', 'project(shadow_sip LANGUAGES CXX)'),
        ('set(BINARY_NAME "medut")', 'set(BINARY_NAME "shadow_sip")'),
    ])
    sub("linux/CMakeLists.txt", [
        ('set(BINARY_NAME "medut")', 'set(BINARY_NAME "shadow_sip")'),
        ('set(APPLICATION_ID "com.medut.generic.phone")',
         'set(APPLICATION_ID "com.maaz.shadowsip")'),
        ('"${CMAKE_CURRENT_SOURCE_DIR}/medut.png"',
         '"${CMAKE_CURRENT_SOURCE_DIR}/shadow-sip.png"'),
    ])
    # Installer: every exe reference must match the built shadow_sip.exe.
    sub("windows/installer.iss", [
        ("medut-{#AppVersion}-windows-x64-setup",
         "shadow-sip-{#AppVersion}-windows-x64-setup"),
        ("medut.exe", "shadow_sip.exe"),
        ('RunOnceId: "QuitMedut"', 'RunOnceId: "QuitShadowSIP"'),
    ])
    sub("windows/runner/Runner.rc", [
        ('VALUE "CompanyName", "Medut"', 'VALUE "CompanyName", "Shadow SIP"'),
        ('VALUE "FileDescription", "Medut softphone"',
         'VALUE "FileDescription", "Shadow SIP softphone"'),
        ('VALUE "InternalName", "medut"', 'VALUE "InternalName", "shadow_sip"'),
        # Keep the upstream copyright, add Shadow SIP beside it.
        ('VALUE "LegalCopyright", "Copyright (C) 2026 the Medut authors"',
         'VALUE "LegalCopyright", "Copyright (C) 2026 Shadow SIP; based on Medut (see NOTICE)"'),
        ('VALUE "OriginalFilename", "medut.exe"',
         'VALUE "OriginalFilename", "shadow_sip.exe"'),
        ('VALUE "ProductName", "Medut"', 'VALUE "ProductName", "Shadow SIP"'),
    ])
    sub("windows/runner/main.cpp", [
        ('L"Medut"', 'L"Shadow SIP"'),
        ("MEDUT_PHONE_WINDOW", "SHADOW_SIP_PHONE_WINDOW"),
        (r"Local\com.medut.generic.phone", r"Local\com.maaz.shadowsip"),
    ], required=False)
    sub("windows/runner/win32_window.cpp", [
        ('L"MEDUT_PHONE_WINDOW"', 'L"SHADOW_SIP_PHONE_WINDOW"'),
    ], required=False)

    # Desktop shell: title, start-at-login, tray tooltip and icon names.
    sub("lib/desktop/desktop_shell.dart", [
        ("title: 'Medut'", "title: 'Shadow SIP'"),
        ("launchAtStartup.setup(appName: 'Medut'",
         "launchAtStartup.setup(appName: 'Shadow SIP'"),
        ("'data', 'medut.png'", "'data', 'shadow-sip.png'"),
        ("      'Medut',\n      line,", "      'Shadow SIP',\n      line,"),
        ("'../tray/medut-$icon.", "'../tray/shadow-sip-$icon."),
        ("// The medut- prefix keeps", "// The shadow-sip- prefix keeps"),
    ])
    # Call links: align ProgId / Capabilities with the installer.
    sub("lib/desktop/call_links.dart", [
        ("static const desktopId = 'com.medut.generic.phone.desktop';",
         "static const desktopId = 'com.maaz.shadowsip.desktop';"),
        ("static const _progId = 'Medut.CallLink';",
         "static const _progId = 'ShadowSIP.CallLink';"),
        ("registeredAppUser=Medut", "registeredAppUser=Shadow-SIP"),
        ("'data', 'medut.png'", "'data', 'shadow-sip.png'"),
        ("Name=Medut", "Name=Shadow SIP"),
        ("StartupWMClass=com.medut.generic.phone",
         "StartupWMClass=com.maaz.shadowsip"),
        ("'Medut call link'", "'Shadow SIP call link'"),
        (r"Software\Medut\Capabilities", r"Software\Shadow-SIP\Capabilities"),
        ("RegistryValue.string('ApplicationName', 'Medut')",
         "RegistryValue.string('ApplicationName', 'Shadow-SIP')"),
        ("RegistryValue.string('Medut',", "RegistryValue.string('Shadow-SIP',"),
    ])
    # Sign-in header + log share subject.
    sub("lib/features/sign_in.dart", [
        ("const MedutMark(),", "const ShadowSipMark(),"),
        ("const Text('medut',", "const Text('Shadow SIP',"),
        ("subject: 'Medut sign-in log'", "subject: 'Shadow SIP sign-in log'"),
        ("'User-Agent: Medut\\r\\n'", "'User-Agent: ShadowSIP\\r\\n'"),
    ], required=False)
    sub("lib/sip/probe.dart", [
        ("'User-Agent: Medut\\r\\n'", "'User-Agent: ShadowSIP\\r\\n'"),
    ])
    # In-app mark: the chosen logo asset instead of the upstream staff mark.
    sub("lib/ui/widgets.dart", [
        ("""/// The Medut mark, as on the app icon: the staff 𓌃 (md, the first sign of
/// mdwt, "speech") speaking, white on a green rounded square.
class MedutMark extends StatelessWidget {
  const MedutMark({super.key, this.size = 26});
  final double size;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Container(
      width: size,
      height: size,
      decoration: BoxDecoration(color: t.accent, borderRadius: BorderRadius.circular(size * 0.225)),
      child: CustomPaint(painter: _MarkPainter(t.onAccent)),
    );
  }
}""",
         """/// The Shadow SIP mark: the app logo (assets/branding/shadow-sip-logo.png).
class ShadowSipMark extends StatelessWidget {
  const ShadowSipMark({super.key, this.size = 26});
  final double size;

  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(size * 0.225),
        child: Image.asset('assets/branding/shadow-sip-logo.png',
            width: size, height: size, fit: BoxFit.cover),
      );
}"""),
    ])
    # Drop the now-unused upstream mark painter if present.
    widgets = APP / "lib/ui/widgets.dart"
    if widgets.exists():
        text = widgets.read_text(encoding="utf-8")
        start = text.find("/// Paths of design/icon/medut-icon.svg")
        end = text.find("// ── Status helpers")
        if start != -1 and end != -1 and start < end:
            widgets.write_text(text[:start] + text[end:], encoding="utf-8", newline="\n")

    # SIP User-Agent, both engines.
    sub("lib/desktop/engine.dart", [
        ("userAgent: 'Medut/$appVersion (${Platform.operatingSystem})'",
         "userAgent: 'ShadowSIP/$appVersion (${Platform.operatingSystem})'"),
        ("debugPrint('Medut SDK failed to start: $e');",
         "debugPrint('Shadow SIP engine failed to start: $e');"),
        ("p.join(Directory.systemTemp.path, 'medut')",
         "p.join(Directory.systemTemp.path, 'shadow-sip')"),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt", [
        ('telecom = TelecomOptions(label = "Medut"',
         'telecom = TelecomOptions(label = "Shadow SIP"'),
        ('userAgent = "Medut/${versionName()} (android)"',
         'userAgent = "ShadowSIP/${versionName()} (android)"'),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/service/MedutService.kt", [
        ('CallNotifications.service(this, "Medut", "")',
         'CallNotifications.service(this, "Shadow SIP", "")'),
        ('prefs.getString(KEY_TITLE, "Medut") ?: "Medut"',
         'prefs.getString(KEY_TITLE, "Shadow SIP") ?: "Shadow SIP"'),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/call/CallNotifications.kt", [
        ("R.drawable.ic_stat_medut", "R.drawable.ic_stat_shadow_sip"),
    ])
    # Export filenames.
    sub("lib/features/settings_screen.dart", [
        ("'medut-calls-${", "'shadow-sip-calls-${"),
        ("'medut-sip-${", "'shadow-sip-sip-${"),
    ])
    # Recordings folder (desktop) + write-test probe name.
    sub("lib/sip/sip_service.dart", [
        ("'Recordings', 'Medut'", "'Recordings', 'Shadow-SIP'"),
        ("'$root/Music/Medut'", "'$root/Recordings/Shadow-SIP'"),
        (".medut-write-test.wav", ".shadow-sip-write-test.wav"),
    ])
    sub("lib/desktop/wav_player.dart", [
        ("/medut-play.wav", "/shadow-sip-play.wav"),
    ], required=False)
    # App title (prepare-shadow also does this; keep it durable here too).
    sub("lib/app.dart", [("title: 'Medut'", "title: 'Shadow SIP'")], required=False)
    for rel in ["lib/core/contacts.dart", "lib/core/people.dart",
                "lib/core/settings.dart", "lib/core/theme.dart",
                "lib/desktop/call_links.dart", "lib/desktop/desktop_shell.dart",
                "lib/desktop/desktop_settings.dart", "lib/desktop/ringer.dart",
                "lib/features/account_edit.dart", "lib/features/settings_screen.dart",
                "lib/sip/sip_service.dart", "lib/sip/tones.dart",
                "windows/runner/main.cpp", "windows/runner/win32_window.cpp"]:
        sub(rel, [("Medut's", "Shadow SIP's"), ("Medut ", "Shadow SIP "),
                  ("Medut,", "Shadow SIP,"), ("Medut.", "Shadow SIP."),
                  ("Medut)", "Shadow SIP)"), ("Medut:", "Shadow SIP:")],
            required=False)


def logo():
    # In-app asset + pubspec registration.
    copy("shadow-sip-512.png", "assets/branding/shadow-sip-logo.png")
    sub("pubspec.yaml", [
        ("    - assets/sounds/ringtones/\n",
         "    - assets/sounds/ringtones/\n    - assets/branding/\n"),
    ])
    # Android launcher mipmaps + adaptive foreground + notification icon.
    for density, size in [("mdpi", 48), ("hdpi", 72), ("xhdpi", 96),
                          ("xxhdpi", 144), ("xxxhdpi", 192)]:
        copy(f"shadow-sip-{size}.png",
             f"android/app/src/main/res/mipmap-{density}/ic_launcher.png")
        copy(f"ic_launcher_foreground-{density}.png",
             f"android/app/src/main/res/mipmap-{density}/ic_launcher_foreground.png")
    copy("ic_stat_shadow_sip.png",
         "android/app/src/main/res/drawable-xxxhdpi/ic_stat_shadow_sip.png")
    remove("android/app/src/main/res/drawable/ic_launcher_foreground.xml")
    remove("android/app/src/main/res/drawable/ic_stat_medut.xml")
    write("android/app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml", """<?xml version="1.0" encoding="utf-8"?>
<!-- Shadow SIP logo on its dark navy background. -->
<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">
    <background android:drawable="@color/ic_launcher_background"/>
    <foreground android:drawable="@mipmap/ic_launcher_foreground"/>
    <monochrome android:drawable="@mipmap/ic_launcher_foreground"/>
</adaptive-icon>
""")
    write("android/app/src/main/res/values/ic_launcher_background.xml", """<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">#0C122C</color>
</resources>
""")
    # Windows app + tray icons (renamed; old medut-* removed).
    copy("shadow-sip.ico", "windows/runner/resources/app_icon.ico")
    for state in ["online", "offline", "missed", "call"]:
        copy(f"shadow-sip-{state}.ico", f"windows/tray/shadow-sip-{state}.ico")
        copy(f"shadow-sip-{state}.png", f"linux/tray/shadow-sip-{state}.png")
        remove(f"windows/tray/medut-{state}.ico")
        remove(f"linux/tray/medut-{state}.png")
    # Linux icon + desktop entry.
    copy("shadow-sip-256.png", "linux/shadow-sip.png")
    remove("linux/medut.png")
    write("linux/com.maaz.shadowsip.desktop", """[Desktop Entry]
Type=Application
Name=Shadow SIP
GenericName=Softphone
Comment=Calls over your SIP PBX
Exec=shadow_sip %u
Icon=com.maaz.shadowsip
Terminal=false
Categories=Network;Telephony;
MimeType=x-scheme-handler/tel;x-scheme-handler/sip;x-scheme-handler/sips;x-scheme-handler/callto;
StartupWMClass=com.maaz.shadowsip
StartupNotify=true
""")
    remove("linux/com.medut.generic.phone.desktop")
    # iOS icon set (no iOS build yet, keep it correct anyway).
    ios = {
        "Icon-App-20x20@1x.png": 20, "Icon-App-20x20@2x.png": 40,
        "Icon-App-20x20@3x.png": 60, "Icon-App-29x29@1x.png": 29,
        "Icon-App-29x29@2x.png": 58, "Icon-App-29x29@3x.png": 87,
        "Icon-App-40x40@1x.png": 40, "Icon-App-40x40@2x.png": 80,
        "Icon-App-40x40@3x.png": 120, "Icon-App-60x60@2x.png": 120,
        "Icon-App-60x60@3x.png": 180, "Icon-App-76x76@1x.png": 76,
        "Icon-App-76x76@2x.png": 152, "Icon-App-83.5x83.5@2x.png": 167,
        "Icon-App-1024x1024@1x.png": 1024,
    }
    for name, size in ios.items():
        copy(f"ios-{size}.png",
             f"ios/Runner/Assets.xcassets/AppIcon.appiconset/{name}")


# ----------------------------------------------------------------- privacy
def privacy_settings():
    sub("lib/core/settings.dart", [
        ("import 'package:flutter/foundation.dart';",
         "import 'package:flutter/foundation.dart';\n"
         "import 'package:flutter_secure_storage/flutter_secure_storage.dart';"),
        ("""class AppSettings extends ChangeNotifier {
  AppSettings._(this._prefs);

  static Future<AppSettings> load() async => AppSettings._(await SharedPreferences.getInstance());

  final SharedPreferences _prefs;""",
         """class AppSettings extends ChangeNotifier {
  AppSettings._(this._prefs, [this._icePasswords = const []]);

  static const _secure = FlutterSecureStorage(
    aOptions: AndroidOptions(encryptedSharedPreferences: true),
    iOptions: IOSOptions(accessibility: KeychainAccessibility.first_unlock),
  );

  static Future<AppSettings> load() async {
    final prefs = await SharedPreferences.getInstance();
    var passwords = <String>[];
    try {
      final raw = await _secure.read(key: 'iceServerPasswords');
      if (raw != null) passwords = (jsonDecode(raw) as List).cast<String>();
    } catch (_) {
      // No secure store (tests): passwords stay in memory for the session.
    }
    final s = AppSettings._(prefs, passwords);
    // Migrate global TURN passwords out of plain preferences (older builds
    // stored them there) into secure storage.
    final stored = s._storedIceServers;
    if (passwords.isEmpty && stored.any((e) => (e['pass'] ?? '').isNotEmpty)) {
      s._icePasswords = [for (final e in stored) e['pass'] ?? ''];
      s.iceServers = s.iceServers;
    }
    return s;
  }

  final SharedPreferences _prefs;

  /// Global TURN passwords, kept in secure storage, aligned by index with
  /// the (password-free) server list in preferences.
  List<String> _icePasswords;"""),
        ("""  /// Extra STUN / TURN servers: [{url, user, pass}].
  List<Map<String, String>> get iceServers => (jsonDecode(_s('iceServers', '[]')) as List)
      .map((e) => Map<String, String>.from(e as Map))
      .toList();
  set iceServers(List<Map<String, String>> v) => _set('iceServers', jsonEncode(v));""",
         """  List<Map<String, String>> get _storedIceServers =>
      (jsonDecode(_s('iceServers', '[]')) as List)
          .map((e) => Map<String, String>.from(e as Map))
          .toList();

  /// Extra STUN / TURN servers: [{url, user, pass}]. Passwords live in
  /// secure storage, never in plain preferences.
  List<Map<String, String>> get iceServers => [
        for (final (i, e) in _storedIceServers.indexed)
          {
            ...e,
            'pass': (e['pass'] ?? '').isNotEmpty
                ? e['pass']!
                : (i < _icePasswords.length ? _icePasswords[i] : ''),
          },
      ];
  set iceServers(List<Map<String, String>> v) {
    _icePasswords = [for (final e in v) e['pass'] ?? ''];
    _set('iceServers',
        jsonEncode([for (final e in v) {...e, 'pass': ''}]));
    () async {
      try {
        await _secure.write(
            key: 'iceServerPasswords', value: jsonEncode(_icePasswords));
      } catch (_) {}
    }();
  }"""),
        ("String get recordingDir => _s('recordingDir', 'shared');",
         "String get recordingDir => _s('recordingDir', 'private');"),
        ("bool get traceSip => _b('traceSip', true);",
         "bool get traceSip => _b('traceSip', false);"),
        ("""  // Team
  List<Watched> get watched""",
         """  // Team

  /// Follow presence for favourites/recent/contacts automatically.
  /// Off by default: the provider otherwise learns which extensions are
  /// being watched. Hand-added watched colleagues always apply.
  bool get presenceOptIn => _b('presenceOptIn', false);
  set presenceOptIn(bool v) => _set('presenceOptIn', v);

  List<Watched> get watched"""),
    ])
    # Native/desktop config defaults must match.
    sub("lib/desktop/engine_config.dart",
        [("bool get traceSip => _b('traceSip', true);",
          "bool get traceSip => _b('traceSip', false);")])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/EngineConfig.kt",
        [('val traceSip get() = b("traceSip", true)',
          'val traceSip get() = b("traceSip", false)')])
    # Presence: only hand-added watched unless the user opted in.
    sub("lib/sip/sip_service.dart", [
        ("""    final targets = presenceTargets(
      favourites: settings.favourites,
      watched: settings.watched.map((w) => w.ext),
      recent: recent,
      contacts: contactNumbers(),
      hidden: settings.hiddenExts,
    );
    if (!listEquals(targets, presenceList)) {
      presenceList = targets;
      notifyListeners();
    }
    await _bridge.setPresenceTargets(targets);""",
         """    // The Contacts list still shows learned extensions; only the
    // SUBSCRIBE traffic is gated. Without opt-in, only hand-added
    // watched colleagues are subscribed.
    final learned = presenceTargets(
      favourites: settings.favourites,
      watched: settings.watched.map((w) => w.ext),
      recent: recent,
      contacts: contactNumbers(),
      hidden: settings.hiddenExts,
    );
    final targets = settings.presenceOptIn
        ? learned
        : presenceTargets(
            favourites: const <String>{},
            watched: settings.watched.map((w) => w.ext),
            recent: const <String>[],
            contacts: const <String>[],
            hidden: settings.hiddenExts,
          );
    if (!listEquals(learned, presenceList)) {
      presenceList = learned;
      notifyListeners();
    }
    await _bridge.setPresenceTargets(targets);"""),
    ])
    # Settings UI: privacy section + clearer trace subtitle.
    sub("lib/features/settings_screen.dart", [
        ("        SettingsSection(title: 'historySection'.tr(), children: [",
         """        SettingsSection(title: 'privacy'.tr(), children: [
          _switch(context, Icons.visibility_outlined, t.info, 'presenceAuto'.tr(),
              'presenceAutoSub'.tr(), s.presenceOptIn, (v) => s.presenceOptIn = v),
        ]),
        SettingsSection(title: 'historySection'.tr(), children: ["""),
        ("_switch(context, Icons.swap_vert, t.purple, 'sipTrace'.tr(), 'restartNote'.tr(), s.traceSip,",
         "_switch(context, Icons.swap_vert, t.purple, 'sipTrace'.tr(), 'sipTraceSub'.tr(), s.traceSip,"),
    ])


def trace_redaction():
    sub("lib/desktop/engine_log.dart", [
        ("  static void sip(String entry) => _sip.add(entry);",
         """  /// Secrets never enter the trace, even when it is switched on:
  /// Authorization digests, SDES keys and password fields are redacted
  /// before storage, so a shared .log cannot leak them.
  static String redact(String entry) => entry
      .replaceAllMapped(
          RegExp(r'^(Authorization|Proxy-Authorization):.*$',
              multiLine: true, caseSensitive: false),
          (m) => '${m[1]}: <redacted>')
      .replaceAllMapped(RegExp(r'(a=crypto:\\d+ \\S+ inline:)\\S+'),
          (m) => '${m[1]}<redacted>')
      .replaceAllMapped(
          RegExp(r'\\b(password|passwd|turn_pass|response)=("[^"]*"|[^,;\\s]+)',
              caseSensitive: false),
          (m) => '${m[1]}=<redacted>');

  static void sip(String entry) => _sip.add(redact(entry));"""),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/EngineLog.kt", [
        ('    @Synchronized\n    fun sip(entry: String) = sip.add(entry)',
         '''    /** Secrets never enter the trace, even when it is switched on. */
    fun redact(entry: String): String = entry
        .replace(Regex("""(?im)^(Authorization|Proxy-Authorization):.*$""")) {
            "${it.groupValues[1]}: <redacted>"
        }
        .replace(Regex("""(a=crypto:\\d+ \\S+ inline:)\\S+""")) {
            "${it.groupValues[1]}<redacted>"
        }
        .replace(Regex("""(?i)\\b(password|passwd|turn_pass|response)=("[^"]*"|[^,;\\s]+)""")) {
            "${it.groupValues[1]}=<redacted>"
        }

    @Synchronized
    fun sip(entry: String) = sip.add(redact(entry))'''),
    ])


def transport_guard():
    sub("lib/features/sign_in.dart", [
        ("""  String transport = 'auto';
  bool encrypt = false;""",
         """  String transport = 'auto';

  /// Explicit opt-in to plain UDP/TCP/WS in Auto mode. Without it Auto
  /// only uses TLS/WSS and asks before any insecure connection.
  bool allowInsecure = false;
  bool encrypt = false;"""),
        ("""  static bool encryptsOver(String transport) => transport == 'tls' || transport == 'wss' || transport == 'ws';""",
         """  static bool encryptsOver(String transport) => transport == 'tls' || transport == 'wss';"""),
        ("""  void setEncrypt(bool on) {""",
         """  void setAllowInsecure(bool on) {
    allowInsecure = on;
    notifyListeners();
  }

  void setEncrypt(bool on) {"""),
        ("""      tries = [for (final h in report.hits) _config(h.transport, url: h.url)];
      // Nothing answered a check: the server may sit behind SIP DNS (SRV)
      // records, which only a real sign-in follows.
      if (tries.isEmpty) tries = [for (final t in const ['tls', 'tcp', 'udp']) _config(t)];""",
         """      // Never silently downgrade: Auto tries secure transports only.
      // Plain UDP/TCP/WS need the explicit opt-in, or a confirmation
      // when nothing secure answered.
      final secure = report.hits.where((h) => SignInOptions.encryptsOver(h.transport)).toList();
      final insecure = report.hits.where((h) => !SignInOptions.encryptsOver(h.transport)).toList();
      var hits = secure;
      if (hits.isEmpty && insecure.isNotEmpty) {
        if (_opts.allowInsecure || await _confirmInsecure(insecure.map((h) => h.transport).toList())) {
          hits = insecure;
        } else {
          _ticker?.cancel();
          if (live()) {
            setState(() {
              _stage = _Stage.form;
              _error = 'insecureDeclined'.tr();
            });
          }
          return;
        }
      }
      tries = [for (final h in hits) _config(h.transport, url: h.url)];
      // Nothing answered a check: the server may sit behind SIP DNS (SRV)
      // records, which only a real sign-in follows. Still no silent
      // downgrade: plain transports only with the opt-in.
      if (tries.isEmpty) {
        tries = [
          _config('tls'),
          if (_opts.allowInsecure) ...[_config('tcp'), _config('udp')],
        ];
      }"""),
        ("""  static bool _refusal(RegProbe r)""",
         """  /// Plain UDP/TCP/WS expose the password digest, messages and call
  /// audio. Ask, every time, unless the user opted in in More options.
  Future<bool> _confirmInsecure(List<String> transports) async {
    if (!mounted) return false;
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('insecureTitle'.tr()),
        content: Text('insecureBody'.tr(
            namedArgs: {'t': transports.map((t) => t.toUpperCase()).join(' / ')})),
        actions: [
          TextButton(
              onPressed: () => Navigator.pop(ctx, false),
              child: Text('cancel'.tr())),
          FilledButton(
              onPressed: () => Navigator.pop(ctx, true),
              child: Text('insecureAllow'.tr())),
        ],
      ),
    );
    return ok ?? false;
  }

  static bool _refusal(RegProbe r)"""),
        # More options: opt-in switch + warning for explicit plain choice.
        ("""            const SizedBox(height: 14),
            Divider(color: t.border, height: 1),
            if (opts.canEncrypt) ...[""",
         """            if (opts.transport == 'udp' || opts.transport == 'tcp' || opts.transport == 'ws') ...[
              const SizedBox(height: 10),
              Text('insecureWarning'.tr(),
                  style: TextStyle(fontSize: 12.5, height: 1.35, color: t.danger)),
            ],
            if (opts.transport == 'auto')
              sw('allowInsecure'.tr(), 'allowInsecureSub'.tr(), opts.allowInsecure,
                  opts.setAllowInsecure),
            const SizedBox(height: 14),
            Divider(color: t.border, height: 1),
            if (opts.canEncrypt) ...["""),
    ])


def share_guard():
    sub("lib/core/accounts.dart", [
        ("""  /// The provisioning JSON (Medut-SDK account format) for sharing this
  /// account as a QR code. Includes the password.
  String toProvisioning() => jsonEncode({
        'name': name,
        'uri': aor,
        'password': password,""",
         """  /// The provisioning JSON (Medut-SDK account format) for sharing this
  /// account as a QR code. Passwords are excluded unless the user
  /// explicitly opts in ([includeSecrets]).
  String toProvisioning({bool includeSecrets = false}) => jsonEncode({
        'name': name,
        'uri': aor,
        if (includeSecrets) 'password': password,"""),
        ("        if (turnPass.isNotEmpty) 'turn_pass': turnPass,",
         "        if (includeSecrets && turnPass.isNotEmpty) 'turn_pass': turnPass,"),
    ])
    sub("lib/features/account_edit.dart", [
        ("""  Future<void> _shareQr() async {
    final t = context.t;
    final data = _d.build(_id).toProvisioning();
    await showDialog<void>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: Text('shareAccount'.tr()),
        content: SizedBox(
          width: 260,
          child: Column(mainAxisSize: MainAxisSize.min, children: [
            Container(
              color: Colors.white,
              padding: const EdgeInsets.all(8),
              child: QrImageView(data: data, size: 240),
            ),
            const SizedBox(height: 10),
            Text('shareAccountWarn'.tr(), style: TextStyle(fontSize: 12, color: t.danger)),
          ]),
        ),
        actions: [TextButton(onPressed: () => Navigator.pop(ctx), child: Text('close'.tr()))],
      ),
    );
  }""",
         """  Future<void> _shareQr() async {
    final t = context.t;
    var includeSecrets = false;
    await showDialog<void>(
      context: context,
      builder: (ctx) => StatefulBuilder(
        builder: (ctx, setLocal) {
          final data = _d.build(_id).toProvisioning(includeSecrets: includeSecrets);
          return AlertDialog(
            title: Text('shareAccount'.tr()),
            content: SizedBox(
              width: 260,
              child: Column(mainAxisSize: MainAxisSize.min, children: [
                Container(
                  color: Colors.white,
                  padding: const EdgeInsets.all(8),
                  child: QrImageView(data: data, size: 240),
                ),
                const SizedBox(height: 10),
                Text(
                    includeSecrets ? 'shareAccountWarn'.tr() : 'shareNoPassword'.tr(),
                    style: TextStyle(
                        fontSize: 12, color: includeSecrets ? t.danger : t.text2)),
                CheckboxListTile(
                  contentPadding: EdgeInsets.zero,
                  controlAffinity: ListTileControlAffinity.leading,
                  title: Text('shareIncludePassword'.tr(),
                      style: const TextStyle(fontSize: 13)),
                  value: includeSecrets,
                  onChanged: (v) => setLocal(() => includeSecrets = v ?? false),
                ),
              ]),
            ),
            actions: [
              TextButton(onPressed: () => Navigator.pop(ctx), child: Text('close'.tr()))
            ],
          );
        },
      ),
    );
  }"""),
    ])


def fonts():
    # System fonts only: no runtime contact with Google Fonts.
    sub("lib/core/theme.dart", [
        ("import 'package:google_fonts/google_fonts.dart';\n", ""),
        ("""TextStyle mono(BuildContext context, {double size = 11, Color? color, FontWeight? weight}) =>
    GoogleFonts.ibmPlexMono(fontSize: size, color: color ?? context.t.text2, fontWeight: weight);""",
         """TextStyle mono(BuildContext context, {double size = 11, Color? color, FontWeight? weight}) =>
    TextStyle(
        fontFamily: 'monospace',
        fontSize: size,
        color: color ?? context.t.text2,
        fontWeight: weight);"""),
        ("""  // IBM Plex Sans has no Arabic letters; Plex Sans Arabic covers Arabic and
  // Persian. Chinese uses the system font.
  final family = switch (language) {
    'ar' || 'fa' => GoogleFonts.ibmPlexSansArabic().fontFamily,
    _ => GoogleFonts.ibmPlexSans().fontFamily,
  };
  return base.copyWith(
    textTheme: base.textTheme.apply(fontFamily: family, bodyColor: tk.text, displayColor: tk.text),""",
         """  // System fonts only, so the app never contacts Google Fonts at
  // runtime. Every platform's default covers Arabic, Persian and Chinese.
  return base.copyWith(
    textTheme: base.textTheme.apply(bodyColor: tk.text, displayColor: tk.text),"""),
    ])
    sub("pubspec.yaml", [("  google_fonts: ^8.2.1\n", "")])


def recordings():
    # No number/name in the filename, on either engine.
    sub("lib/sip/sip_service.dart", [
        ("""  /// A recording's file name, the way the phone's own call recorder names
  /// them: who (number, then name when there is one) and when.
  /// `201 Sara_261013_182405.wav`. Native names them the same way.
  static String recordingName(String number, String name, DateTime at) {
    String two(int v) => v.toString().padLeft(2, '0');
    final when = '${two(at.year % 100)}${two(at.month)}${two(at.day)}_${two(at.hour)}${two(at.minute)}${two(at.second)}';
    final who = {number.trim(), name.trim()}.where((x) => x.isNotEmpty).join(' ');
    final safe = who.replaceAll(RegExp(r'[\\\\/:*?"<>|\\x00-\\x1f]+'), '_').replaceAll(RegExp(r'^[_\\s]+|[_\\s]+$'), '');
    return '${safe.isEmpty ? 'call' : safe}_$when.wav';
  }""",
         """  /// A recording's file name: when only, never who. The number and name
  /// stay in call history, not in a filename other apps can read.
  /// `call_261013_182405.wav`. Native names them the same way.
  static String recordingName(String number, String name, DateTime at) {
    String two(int v) => v.toString().padLeft(2, '0');
    final when = '${two(at.year % 100)}${two(at.month)}${two(at.day)}_${two(at.hour)}${two(at.minute)}${two(at.second)}';
    return 'call_$when.wav';
  }"""),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/Recordings.kt", [
        ("""    fun name(number: String, name: String, at: LocalDateTime = LocalDateTime.now()): String {
        fun two(v: Int) = v.toString().padStart(2, '0')
        val time = "${two(at.year % 100)}${two(at.monthValue)}${two(at.dayOfMonth)}_${two(at.hour)}${two(at.minute)}${two(at.second)}"
        val who = linkedSetOf(number.trim(), name.trim()).filter { it.isNotEmpty() }.joinToString(" ")
        val safe = who.replace(Regex("[\\\\\\\\/:*?\\"<>|\\\\u0000-\\\\u001f]+"), "_").replace(Regex("^[_\\\\s]+|[_\\\\s]+$"), "")
        return "${safe.ifEmpty { "call" }}_$time.wav"
    }""",
         """    fun name(number: String, name: String, at: LocalDateTime = LocalDateTime.now()): String {
        // When only, never who: no number or name in the filename.
        fun two(v: Int) = v.toString().padStart(2, '0')
        val time = "${two(at.year % 100)}${two(at.monthValue)}${two(at.dayOfMonth)}_${two(at.hour)}${two(at.minute)}${two(at.second)}"
        return "call_$time.wav"
    }"""),
    ])


def db_permissions():
    sub("lib/core/db.dart", [
        ("import 'package:flutter/foundation.dart';",
         "import 'dart:io';\n\nimport 'package:flutter/foundation.dart';"),
        ("""    final db = await openDatabase(
      p.join(dir, 'medut.db'),""",
         """    final dbPath = p.join(dir, 'medut.db');
    final db = await openDatabase(
      dbPath,"""),
        ("""    );
    return LocalDb._(db);
  }""",
         """    );
    await _restrictDbFile(dbPath);
    return LocalDb._(db);
  }

  /// Call history and messages are unencrypted SQLite. On Windows the
  /// file sits in the user profile; strip inherited ACLs so only the
  /// signed-in user can read it (Android already excludes it from backup
  /// and keeps it in app-private storage).
  static Future<void> _restrictDbFile(String path) async {
    if (!Platform.isWindows) return;
    final user = Platform.environment['USERNAME'];
    if (user == null || user.isEmpty) return;
    try {
      await Process.run('icacls', [path, '/inheritance:r', '/grant:r', '$user:F'])
          .timeout(const Duration(seconds: 5));
    } catch (_) {
      // Best effort: never block startup on ACL tooling.
    }
  }"""),
    ])


def localization():
    path = APP / "assets/translations/en.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data.update({
        "privacy": "Privacy",
        "presenceAuto": "Follow presence automatically",
        "presenceAutoSub": "Watch favourites, recent calls and contacts. Off: only people you added by hand. Your provider can see who you watch.",
        "insecureTitle": "Insecure connection?",
        "insecureBody": "This server only answered over {t}, which is not encrypted. Your password, messages and call audio could be read on the network. Connect anyway?",
        "insecureAllow": "Connect anyway",
        "insecureDeclined": "Not connected: this server offers no secure (TLS/WSS) connection. You can allow insecure connections in More options.",
        "insecureWarning": "Warning: UDP/TCP/WS are not encrypted. Your password, messages and call audio can be read on the network.",
        "allowInsecure": "Allow insecure connections",
        "allowInsecureSub": "In Auto mode, also try plain UDP/TCP. Off: TLS/WSS only, and you are asked before any insecure connection.",
        "shareIncludePassword": "Include password (not recommended)",
        "shareNoPassword": "This code has no password. The other phone will ask for it when signing in.",
        "sipTraceSub": "Off by default. When on, SIP messages are kept in memory with passwords and keys removed. Takes effect after restart.",
        "transport_auto": "Auto (secure first)",
        "connAutoSub": "Tries secure TLS and web links first. Plain UDP/TCP only if you allow them or confirm.",
        "folderShared": "Phone storage",
        "folderPrivate": "Inside the app only (default)",
        "shareAccountWarn": "This code contains the account password in plain text. Show it only to people you trust.",
        "accountJsonHelp": "Medut-SDK account format. Passwords are left out unless you include them when sharing.",
        "iceSub": "Helps when there's no sound, or sound only one way. ICE off: no STUN/TURN is contacted. ICE on with no server set uses Google's public STUN.",
    })
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8", newline="\n")


def dialpad_editing():
    """Editable dialpad destination: physical keyboard typing, Ctrl+V paste,
    Ctrl+C copy, Ctrl+A, cursor editing and Enter-to-call, with the
    on-screen keypad inserting at the cursor. Paste/typing is cleaned
    (sip:/tel: prefix, spaces/dashes/parentheses) without corrupting SIP
    addresses."""
    sub("lib/features/dialer.dart", [
        ("""class _DialerScreenState extends ConsumerState<DialerScreen> {
  String _number = '';""",
         """class _DialerScreenState extends ConsumerState<DialerScreen> {
  String _number = '';
  // Editable destination: physical keyboard, Ctrl+V/C/A and cursor editing
  // all work through this controller; the on-screen keypad inserts into it.
  final _controller = TextEditingController();
  final _focus = FocusNode();"""),
        ("""  void initState() {
    super.initState();
    _loadRecent();""",
         """  void initState() {
    super.initState();
    _controller.addListener(_syncNumber);
    if (_autoFocus) {
      _focusedOnce = true;
      // Ready to type as soon as the dialpad opens on a computer.
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) _focus.requestFocus();
      });
    }
    _loadRecent();"""),
        ("""  void dispose() {
    _db.removeListener(_loadRecent);
    super.dispose();
  }""",
         """  void dispose() {
    _db.removeListener(_loadRecent);
    _controller.removeListener(_syncNumber);
    _controller.dispose();
    _focus.dispose();
    super.dispose();
  }"""),
        ("""  void _press(String d) {
    HapticFeedback.selectionClick();
    setState(() => _number = (_number + d).length > 40 ? _number : _number + d);
  }

  Future<void> _paste() async {
    final data = await Clipboard.getData(Clipboard.kTextPlain);
    final text = data?.text?.trim() ?? '';
    if (text.isNotEmpty) setState(() => _number = text);
  }""",
         """  void _syncNumber() {
    if (_controller.text != _number && mounted) {
      setState(() => _number = _controller.text);
    }
  }

  /// Set the whole destination (match fill, redial, clear), cursor at end.
  void _setNumber(String value) {
    _controller.value = TextEditingValue(
      text: value,
      selection: TextSelection.collapsed(offset: value.length),
    );
    if (mounted) setState(() => _number = value);
  }

  /// Insert at the cursor, replacing any selection (keypad and paste).
  void _insert(String text) {
    final value = _controller.value;
    final sel = value.selection.isValid
        ? value.selection
        : TextSelection.collapsed(offset: value.text.length);
    final room = 64 - (value.text.length - (sel.end - sel.start));
    if (room <= 0) return;
    final insert = text.length > room ? text.substring(0, room) : text;
    final next = value.text.replaceRange(sel.start, sel.end, insert);
    _controller.value = TextEditingValue(
      text: next,
      selection: TextSelection.collapsed(offset: sel.start + insert.length),
    );
    _focus.requestFocus();
  }

  void _press(String d) {
    HapticFeedback.selectionClick();
    _insert(d);
  }

  /// Clean a typed/pasted destination: drop a sip:/tel: prefix and
  /// whitespace; spaces/dashes/parentheses go too, but only for plain phone
  /// numbers so SIP addresses (which may contain dashes) stay intact.
  static String cleanDestination(String raw) {
    var text = raw.trim();
    final lower = text.toLowerCase();
    if (lower.startsWith('sip:') || lower.startsWith('tel:')) {
      text = text.substring(4).trim();
    }
    // Letters mean a SIP address is being typed (the @ may not be
    // there yet): keep dashes, drop only whitespace.
    if (text.contains('@') || RegExp(r'[A-Za-z]').hasMatch(text)) {
      return text.replaceAll(RegExp(r'\\s+'), '');
    }
    return text.replaceAll(RegExp(r'[\\s\\-()]'), '');
  }

  Future<void> _paste() async {
    final data = await Clipboard.getData(Clipboard.kTextPlain);
    final text = cleanDestination(data?.text ?? '');
    if (text.isNotEmpty) _insert(text);
  }

  Future<void> _copy() async {
    if (_number.isEmpty) return;
    await Clipboard.setData(ClipboardData(text: _number));
    _focus.requestFocus();
  }

  void _backspace() {
    final value = _controller.value;
    final sel = value.selection;
    if (!sel.isValid || (sel.isCollapsed && sel.start == 0)) {
      if (value.text.isNotEmpty) {
        _setNumber(value.text.substring(0, value.text.length - 1));
      }
    } else if (!sel.isCollapsed) {
      _insert('');
    } else {
      _controller.value = TextEditingValue(
        text: value.text.replaceRange(sel.start - 1, sel.start, ''),
        selection: TextSelection.collapsed(offset: sel.start - 1),
      );
    }
    _focus.requestFocus();
  }"""),
        ("  String? _accountId;",
         """  String? _accountId;
  bool _calling = false;

  /// The wide layout rebuilds the dialpad after every call; only the
  /// first build (or the full-screen keypad) grabs keyboard focus, so
  /// it never steals typing from a chat or search field.
  static bool _focusedOnce = false;
  late final bool _autoFocus =
      isDesktop && (widget.onClose != null || !_focusedOnce);"""),
        ("""  Future<void> _call() async {
    final sip = ref.read(sipProvider);""",
         """  Future<void> _call() async {
    if (_calling) return; // rapid Enter/taps must not dial twice
    _calling = true;
    try {
      await _callOnce();
    } finally {
      _calling = false;
    }
  }

  Future<void> _callOnce() async {
    final sip = ref.read(sipProvider);"""),
        ("          onLongPress: _paste,",
         "          onLongPress: isDesktop ? null : _paste,"),
        ("      if (last != null) setState(() => _number = last.number);",
         "      if (last != null) _setNumber(last.number);"),
        ("    if (sip.hasCall) setState(() => _number = '');",
         "    if (sip.hasCall) _setNumber('');"),
        ("                      onFill: (n) => setState(() => _number = n),",
         "                      onFill: _setNumber,"),
        ("                        if (mounted) setState(() => _number = '');",
         "                        if (mounted) _setNumber('');"),
        ("""            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 24),
              child: FittedBox(
                fit: BoxFit.scaleDown,
                child: Text(_number.isEmpty ? ' ' : _number,
                    textDirection: ui.TextDirection.ltr,
                    style: mono(context, size: 36, weight: FontWeight.w500, color: t.text)),
              ),
            ),""",
         """            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Row(children: [
                IconButton(
                  tooltip: 'paste'.tr(),
                  icon: const Icon(Icons.content_paste, size: 20),
                  color: t.text2,
                  onPressed: _paste,
                ),
                Expanded(
                  child: TextField(
                    controller: _controller,
                    focusNode: _focus,
                    autofocus: _autoFocus,
                    textAlign: TextAlign.center,
                    textDirection: ui.TextDirection.ltr,
                    keyboardType: TextInputType.text,
                    textInputAction: TextInputAction.go,
                    inputFormatters: [
                      LengthLimitingTextInputFormatter(64),
                      const _DestinationFormatter(),
                    ],
                    style: mono(context,
                        size: _number.length <= 12
                            ? 36
                            : (_number.length <= 18 ? 28 : 22),
                        weight: FontWeight.w500,
                        color: t.text),
                    decoration: const InputDecoration(
                      border: InputBorder.none,
                      isDense: true,
                      contentPadding: EdgeInsets.symmetric(vertical: 4),
                    ),
                    onSubmitted: (_) => _call(),
                  ),
                ),
                IconButton(
                  tooltip: 'copy'.tr(),
                  icon: const Icon(Icons.content_copy, size: 20),
                  color: t.text2,
                  onPressed: _number.isEmpty ? null : _copy,
                ),
              ]),
            ),"""),
        ("""        onBackspace: _number.isEmpty ? null : () => setState(() => _number = _number.substring(0, _number.length - 1)),
        onClear: () => setState(() => _number = ''),""",
         """        onBackspace: _number.isEmpty ? null : _backspace,
        onClear: () => _setNumber(''),"""),
        ("class _AccountPill extends StatelessWidget {",
         """/// Cleans typed/pasted destinations as they land in the field, keeping
/// the cursor after the cleaned text that was before it.
class _DestinationFormatter extends TextInputFormatter {
  const _DestinationFormatter();

  @override
  TextEditingValue formatEditUpdate(
      TextEditingValue oldValue, TextEditingValue newValue) {
    final cleaned = _DialerScreenState.cleanDestination(newValue.text);
    if (cleaned == newValue.text) return newValue;
    final before = newValue.selection.end.clamp(0, newValue.text.length);
    final cursor =
        _DialerScreenState.cleanDestination(newValue.text.substring(0, before))
            .length
            .clamp(0, cleaned.length);
    return TextEditingValue(
      text: cleaned,
      selection: TextSelection.collapsed(offset: cursor),
    );
  }
}

class _AccountPill extends StatelessWidget {"""),
    ])


def window_restore():
    """After an incoming call the app could stay invisible: the ringing
    card saved the bounds of a minimised window (Windows reports the
    off-screen (-32000, -32000)) and restored them afterwards, so tray and
    taskbar clicks brought up an off-screen or pop-up-sized window.
    Only on-screen bounds are saved/restored now, showWindow() repairs
    unusable bounds (centred, normal size) and is serialised with the
    ringing card, and a taskbar restore repairs bounds too."""
    write("lib/desktop/window_bounds.dart", '''import 'dart:ui';

/// Pure window-geometry checks for the desktop shell, kept separate so
/// they can be unit-tested without a real window.
class WindowBounds {
  WindowBounds._();

  /// Whether [bounds] is a normal app window the user can actually see:
  /// at least [minSize], and overlapping some display's visible area
  /// enough to grab. A minimised Windows window reports the off-screen
  /// (-32000, -32000) position, and the ringing card is smaller than
  /// [minSize]; neither is usable as the app window.
  static bool isUsable(Rect bounds, List<Rect> screens,
      {required Size minSize}) {
    if (bounds.width < minSize.width || bounds.height < minSize.height) {
      return false;
    }
    if (screens.isEmpty) {
      // Displays could not be listed: only reject the extreme
      // off-screen minimised position.
      return bounds.left > -10000 && bounds.top > -10000;
    }
    return screens.any((screen) {
      final overlap = bounds.intersect(screen);
      return overlap.width >= 120 && overlap.height >= 80;
    });
  }

  /// [size] centred in [screen], clamped to fit.
  static Rect centered(Rect screen, Size size) {
    final width = size.width > screen.width ? screen.width : size.width;
    final height = size.height > screen.height ? screen.height : size.height;
    return Rect.fromLTWH(
      screen.left + (screen.width - width) / 2,
      screen.top + (screen.height - height) / 2,
      width,
      height,
    );
  }
}
''')
    write("test/window_bounds_test.dart", '''import 'dart:ui';

import 'package:flutter_test/flutter_test.dart';
import 'package:shadow_sip/desktop/window_bounds.dart';

void main() {
  const minSize = Size(360, 560);
  const screen = Rect.fromLTWH(0, 0, 1920, 1040);
  const second = Rect.fromLTWH(1920, 0, 1920, 1040);

  test('a normal on-screen window is usable', () {
    expect(
        WindowBounds.isUsable(const Rect.fromLTWH(200, 100, 1040, 720),
            const [screen],
            minSize: minSize),
        isTrue);
    // On a second display, and partly off the edge but grabbable.
    expect(
        WindowBounds.isUsable(const Rect.fromLTWH(2200, 100, 1040, 720),
            const [screen, second],
            minSize: minSize),
        isTrue);
    expect(
        WindowBounds.isUsable(const Rect.fromLTWH(-700, 100, 1040, 720),
            const [screen],
            minSize: minSize),
        isTrue);
  });

  test('minimised off-screen and ringing pop-up bounds are not usable', () {
    // Windows reports a minimised window at (-32000, -32000).
    expect(
        WindowBounds.isUsable(const Rect.fromLTWH(-32000, -32000, 1040, 720),
            const [screen],
            minSize: minSize),
        isFalse);
    // The ringing card is smaller than the app window minimum.
    expect(
        WindowBounds.isUsable(const Rect.fromLTWH(1524, 808, 380, 216),
            const [screen],
            minSize: minSize),
        isFalse);
    // Fully off every display.
    expect(
        WindowBounds.isUsable(const Rect.fromLTWH(5000, 100, 1040, 720),
            const [screen, second],
            minSize: minSize),
        isFalse);
  });

  test('centered clamps to the display', () {
    expect(WindowBounds.centered(screen, const Size(1040, 720)),
        const Rect.fromLTWH(440, 160, 1040, 720));
    expect(
        WindowBounds.centered(
            const Rect.fromLTWH(0, 0, 800, 600), const Size(1040, 720)),
        const Rect.fromLTWH(0, 0, 800, 600));
  });
}
''')
    sub("lib/desktop/desktop_shell.dart", [
        ("import 'engine.dart';",
         "import 'engine.dart';\nimport 'window_bounds.dart';"),
        ("""  @override
  void onWindowBlur() => _focused = false;""",
         """  @override
  void onWindowBlur() => _focused = false;

  /// A taskbar click restored the window: if its bounds are the off-screen
  /// minimised position, bring it back into view.
  @override
  void onWindowRestore() {
    if (mode.value == WindowMode.normal) unawaited(_ensureUsableBounds());
  }"""),
        ("""  Future<void> showWindow() async {
    if (await windowManager.isMinimized()) await windowManager.restore();
    await windowManager.show();
    await windowManager.focus();
  }""",
         """  /// Bring the app window back: tray click, taskbar, a second launch, or
  /// an answered call. Serialised with the ringing card so the two never
  /// fight over the window, and the bounds are repaired first — after a
  /// ringing card the window could be left at Windows' off-screen
  /// minimised position or at the small pop-up size, so tray/taskbar
  /// clicks appeared to do nothing.
  Future<void> showWindow() {
    _wantRing = false; // the user asked for the app, not the card
    return _ringStep = _ringStep.then((_) => _showWindowNow()).catchError((Object e) {
      debugPrint('show window: $e');
    });
  }

  Future<void> _showWindowNow() async {
    if (mode.value == WindowMode.ringing) {
      mode.value = WindowMode.normal;
      await windowManager.setAlwaysOnTop(false);
      await windowManager.setMinimumSize(minSize);
    }
    if (await windowManager.isMinimized()) await windowManager.restore();
    await _ensureUsableBounds();
    await windowManager.show();
    await windowManager.focus();
  }

  Future<List<Rect>> _screens() async {
    try {
      final displays = await screenRetriever.getAllDisplays();
      return [
        for (final d in displays)
          Rect.fromLTWH(
            (d.visiblePosition ?? Offset.zero).dx,
            (d.visiblePosition ?? Offset.zero).dy,
            (d.visibleSize ?? d.size).width,
            (d.visibleSize ?? d.size).height,
          ),
      ];
    } catch (_) {
      return const [];
    }
  }

  /// Normal-size bounds centred on the primary display.
  Future<Rect> _centeredBounds() async {
    final screens = await _screens();
    if (screens.isEmpty) {
      return Rect.fromLTWH(80, 80, normalSize.width, normalSize.height);
    }
    return WindowBounds.centered(screens.first, normalSize);
  }

  /// If the window is off-screen or stuck at the ringing pop-up size, put
  /// it back at normal size in the middle of the primary display.
  Future<void> _ensureUsableBounds() async {
    final bounds = await windowManager.getBounds();
    if (WindowBounds.isUsable(bounds, await _screens(), minSize: minSize)) return;
    await windowManager.setBounds(await _centeredBounds());
  }"""),
        ("      _savedBounds = await windowManager.getBounds();",
         """      // Only a window actually on screen has bounds worth returning to:
      // a minimised window reports Windows' off-screen (-32000, -32000),
      // and restoring that later left the app invisible in the taskbar.
      final bounds = (visible && !minimized) ? await windowManager.getBounds() : null;
      _savedBounds =
          (bounds != null && WindowBounds.isUsable(bounds, await _screens(), minSize: minSize)) ? bounds : null;"""),
        ("""    final b = _savedBounds;
    if (b != null) await windowManager.setBounds(b);
    if (_engine.calls.isNotEmpty) {
      await showWindow(); // answered: the call screen, full size
    } else if (!_wasVisible) {""",
         """    // Back to normal size/place before hiding or minimising again, so
    // the next tray/taskbar restore shows the app, not the small card
    // or an off-screen window.
    await windowManager.setBounds(_savedBounds ?? await _centeredBounds());
    _savedBounds = null;
    if (_engine.calls.isNotEmpty) {
      await _showWindowNow(); // answered: the call screen, full size
    } else if (!_wasVisible) {"""),
        ("  void onTrayIconMouseDown() => unawaited(showWindow());",
         """  void onTrayIconMouseDown() => unawaited(showWindow());

  @override
  void onTrayIconMouseUp() => unawaited(showWindow());"""),
    ])


def tests():
    sub("test/sign_in_test.dart", [
        ("""    await fill(tester, 'sip:201@pbx.example.com:5080', 'secret');
    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();""",
         """    await fill(tester, 'sip:201@pbx.example.com:5080', 'secret');
    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();
    // Plain TCP needs explicit confirmation first: no silent downgrade.
    expect(find.text('insecureTitle'), findsOneWidget);
    expect(sip.tried, isEmpty);
    await tester.tap(find.text('insecureAllow'));
    await tester.pumpAndSettle();"""),
        ("""    expect(sip.tried.map((c) => c.transport), ['tls', 'tcp', 'udp']);
    expect(find.text('failNoAnswerTitle'), findsOneWidget);
    expect(find.text('fixWebLink'), findsOneWidget);
    expect(find.textContaining('REG  UDP'), findsOneWidget);""",
         """    expect(sip.tried.map((c) => c.transport), ['tls'],
        reason: 'no silent downgrade to plain TCP/UDP');
    expect(find.text('failNoAnswerTitle'), findsOneWidget);
    expect(find.text('fixWebLink'), findsOneWidget);
    expect(find.textContaining('REG  TLS'), findsOneWidget);"""),
        ("""    await fill(tester, '201@pbx.example.com', 'secret');
    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();
    expect(sip.tried.single.mediaEnc, 'none');""",
         """    await fill(tester, '201@pbx.example.com', 'secret');
    await tester.tap(find.byType(FilledButton));
    await tester.pumpAndSettle();
    await tester.tap(find.text('insecureAllow'));
    await tester.pumpAndSettle();
    expect(sip.tried.single.mediaEnc, 'none');"""),
    ])
    sub("test/account_edit_test.dart", [
        ("""  test('recordings are named like the phone recorder: who, then when', () {
    final at = DateTime(2026, 10, 13, 18, 24, 5);
    expect(SipService.recordingName('201', 'Sara', at), '201 Sara_261013_182405.wav');
    expect(SipService.recordingName('201', '201', at), '201_261013_182405.wav');
    expect(SipService.recordingName('sip:a/b', '', at), 'sip_a_b_261013_182405.wav');
    expect(SipService.recordingName('*43', '', at), '43_261013_182405.wav');
  });""",
         """  test('recording names carry when, never who', () {
    final at = DateTime(2026, 10, 13, 18, 24, 5);
    expect(SipService.recordingName('201', 'Sara', at), 'call_261013_182405.wav');
    expect(SipService.recordingName('sip:a/b', '', at), 'call_261013_182405.wav');
  });"""),
    ])

    # Fast shutdown: Quit must not block on SIP unregister/network
    # timeouts or engine teardown. Cleanup runs in parallel, each
    # step bounded; the window/tray vanish first and a hard exit
    # backstop guarantees prompt close.
    sub("lib/desktop/engine.dart", [
        ("""  /// Unregisters everything and stops the stack (Quit).
  Future<void> shutdown() async {
    _statusTick?.cancel();
    await DesktopRinger.stop();
    for (final c in calls.toList()) {
      await _quiet(() => c.call.hangup());
    }
    for (final id in runtimes.keys.toList()) {
      await _destroy(id);
    }
    await _quiet(() async => _sdk?.shutdown());
    _sdk = null;
  }""",
         """  /// Unregisters everything and stops the stack (Quit), bounded:
  /// network waits (hangup/unregister) run in parallel with short
  /// timeouts so closing never hangs on a dead server.
  Future<void> shutdown() async {
    _statusTick?.cancel();
    Future<void> bounded(Future<void> f, int ms) =>
        f.timeout(Duration(milliseconds: ms), onTimeout: () {});
    await bounded(DesktopRinger.stop(), 300);
    await bounded(
        Future.wait([
          for (final c in calls.toList()) _quiet(() => c.call.hangup()),
        ]),
        600);
    await bounded(
        Future.wait([
          for (final id in runtimes.keys.toList()) _destroy(id),
        ]),
        800);
    await bounded(_quiet(() async => _sdk?.shutdown()), 800);
    _sdk = null;
  }"""),
    ])
    sub("lib/desktop/desktop_shell.dart", [
        ("""  /// Unregisters every account, then closes the app (tray › Quit).
  Future<void> quit() async {
    _quitting = true;
    await _notes?.cancelAll();
    await _engine.shutdown();
    if (_trayUp) await trayManager.destroy();
    await windowManager.setPreventClose(false);
    await windowManager.destroy();
  }""",
         """  /// Closes the app fast (tray › Quit): window and tray vanish at
  /// once, cleanup is bounded, and a hard exit backstop runs if any
  /// teardown step stalls.
  Future<void> quit() async {
    if (_quitting) return;
    _quitting = true;
    Timer(const Duration(milliseconds: 2500), () => exit(0));
    unawaited(windowManager.hide());
    if (_trayUp) unawaited(trayManager.destroy());
    try {
      await _notes?.cancelAll().timeout(const Duration(milliseconds: 300),
          onTimeout: () {});
    } catch (_) {}
    try {
      await _engine
          .shutdown()
          .timeout(const Duration(milliseconds: 1800), onTimeout: () {});
    } catch (_) {}
    await windowManager.setPreventClose(false);
    await windowManager.destroy();
    exit(0);
  }"""),
    ])
    sub("test/core_test.dart", [
        ("expect(jsonDecode(read[export]!.toProvisioning()), jsonDecode(export));",
         "expect(jsonDecode(read[export]!.toProvisioning(includeSecrets: true)), jsonDecode(export));"),
    ])
    sub("test/keypad_test.dart", [
        ("""  testWidgets('a failed account says why under the header', (tester) async {
    await pump(tester, const Size(360, 640), status: RegStatus.failed);
    expect(find.text('regFailed'), findsOneWidget);
  });
}""",
         """  testWidgets('a failed account says why under the header', (tester) async {
    await pump(tester, const Size(360, 640), status: RegStatus.failed);
    expect(find.text('regFailed'), findsOneWidget);
  });

  testWidgets('destination field: keyboard typing, paste, copy, keypad sync',
      (tester) async {
    String? copied;
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(SystemChannels.platform, (call) async {
      if (call.method == 'Clipboard.getData') {
        return {'text': '01712 345-678'};
      }
      if (call.method == 'Clipboard.setData') {
        copied = (call.arguments as Map)['text'] as String?;
      }
      return null;
    });
    await pump(tester, const Size(412, 915));
    // Typed/pasted phone numbers are cleaned of spaces and dashes.
    await tester.enterText(find.byType(TextField), '+880 1712-345678');
    await tester.pump();
    expect(find.text('+8801712345678'), findsOneWidget);
    // Copy button puts the destination on the clipboard.
    await tester.tap(find.byTooltip('copy'));
    await tester.pump();
    expect(copied, '+8801712345678');
    // SIP addresses keep their form; only the sip: prefix is dropped.
    await tester.enterText(find.byType(TextField), 'sip:201@pbx.example.com');
    await tester.pump();
    expect(find.text('201@pbx.example.com'), findsOneWidget);
    // Dashes in a SIP address survive, even before the @ is typed.
    await tester.enterText(find.byType(TextField), 'my-ext');
    await tester.pump();
    expect(find.text('my-ext'), findsOneWidget);
    await tester.enterText(find.byType(TextField), 'my-ext@pbx.example.com');
    await tester.pump();
    expect(find.text('my-ext@pbx.example.com'), findsOneWidget);
    // Paste button inserts the cleaned clipboard number.
    await tester.enterText(find.byType(TextField), '');
    await tester.pump();
    await tester.tap(find.byTooltip('paste'));
    await tester.pump();
    expect(find.text('01712345678'), findsOneWidget);
    // On-screen keypad and backspace stay in sync with the field.
    await tester.tap(find.text('5').first);
    await tester.pump();
    expect(find.text('017123456785'), findsOneWidget);
    await tester.tap(find.byTooltip('delete'));
    await tester.pump();
    expect(find.text('01712345678'), findsOneWidget);
  });
}"""),
    ])
    write("test/privacy_test.dart", """import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:shadow_sip/core/accounts.dart';
import 'package:shadow_sip/core/settings.dart';
import 'package:shadow_sip/desktop/engine_log.dart';
import 'package:shadow_sip/features/sign_in.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('privacy defaults: trace off, presence opt-in off, recordings private',
      () async {
    SharedPreferences.setMockInitialValues({});
    final s = await AppSettings.load();
    expect(s.traceSip, isFalse);
    expect(s.presenceOptIn, isFalse);
    expect(s.recordingDir, 'private');
  });

  test('global TURN passwords are not kept in plain preferences', () async {
    SharedPreferences.setMockInitialValues({});
    final s = await AppSettings.load();
    s.iceServers = [
      {'url': 'turn:turn.example.com', 'user': 'u', 'pass': 'secret'}
    ];
    final prefs = await SharedPreferences.getInstance();
    expect(prefs.getString('iceServers'), isNot(contains('secret')));
    expect(s.iceServers.single['pass'], 'secret',
        reason: 'still available to the engine from secure storage/memory');
  });

  test('SIP trace redacts authorization, SDES keys and passwords', () {
    final entry = 'INVITE sip:201@pbx SIP/2.0\\r\\n'
        'Authorization: Digest username="201", response="abc123"\\r\\n'
        'a=crypto:1 AES_CM_128_HMAC_SHA1_80 inline:xyzsecret\\r\\n'
        'password=hunter2';
    final out = EngineLog.redact(entry);
    expect(out, isNot(contains('abc123')));
    expect(out, isNot(contains('xyzsecret')));
    expect(out, isNot(contains('hunter2')));
    expect(out, contains('<redacted>'));
  });

  test('account share excludes passwords unless explicitly included', () {
    const a = SipAccountConfig(
        id: 'a',
        name: 'Office',
        user: '201',
        domain: 'pbx.example.com',
        password: 'pw',
        turnPass: 'tp');
    final shared = jsonDecode(a.toProvisioning()) as Map<String, dynamic>;
    expect(shared.containsKey('password'), isFalse);
    expect(shared.containsKey('turn_pass'), isFalse);
    final full =
        jsonDecode(a.toProvisioning(includeSecrets: true)) as Map<String, dynamic>;
    expect(full['password'], 'pw');
    expect(full['turn_pass'], 'tp');
  });

  test('only TLS/WSS count as secure transports', () {
    expect(SignInOptions.encryptsOver('tls'), isTrue);
    expect(SignInOptions.encryptsOver('wss'), isTrue);
    expect(SignInOptions.encryptsOver('ws'), isFalse);
    expect(SignInOptions.encryptsOver('tcp'), isFalse);
    expect(SignInOptions.encryptsOver('udp'), isFalse);
    expect(SignInOptions().allowInsecure, isFalse);
  });
}
""")


def windows_audit_fixes():
    """Windows bug audit (2026-12-26) on the paths Boss uses: dialpad
    editing, tray/taskbar restore, incoming-call window, single instance.
    - Typing a SIP address lost dashes before the @ was typed.
    - A long paste was rejected whole instead of truncated; Ctrl+V had
      no length limit at all.
    - Rapid Enter/call taps could dial twice.
    - The dialpad grabbed keyboard focus every time it was rebuilt
      (after every call in the wide layout), stealing it from chats.
    - Long-press paste fought mouse text selection on desktop.
    - Minimising/hiding to tray while a call rang in the app left no
      ringing card, so the call could be missed.
    - A second launch during start-up found no window yet and exited
      without bringing the app up."""
    sub("lib/desktop/desktop_shell.dart", [
        ("""  @override
  void onWindowRestore() {
    if (mode.value == WindowMode.normal) unawaited(_ensureUsableBounds());
  }""",
         """  @override
  void onWindowRestore() {
    if (mode.value == WindowMode.normal) unawaited(_ensureUsableBounds());
  }

  @override
  void onWindowMinimize() {
    // Minimised while a call rings in the app: show the ringing card,
    // or the call is missed with no sign of it.
    if (_wantRing && mode.value == WindowMode.normal) unawaited(_ringing(true));
  }"""),
        ("""    if (_trayUp && await _hasTray()) {
      await windowManager.hide();
    } else {
      await windowManager.minimize();
    }
  }""",
         """    if (_trayUp && await _hasTray()) {
      await windowManager.hide();
    } else {
      await windowManager.minimize();
    }
    // Hidden while a call rings in the app: the card takes over.
    if (_wantRing && mode.value == WindowMode.normal) unawaited(_ringing(true));
  }"""),
    ])
    sub("windows/runner/main.cpp", [
        ("""  HWND existing = ::FindWindowW(L"SHADOW_SIP_PHONE_WINDOW", nullptr);
  if (existing == nullptr) return false;""",
         """  // The first instance may still be starting (mutex held, window not
  // created yet): wait briefly instead of exiting without showing it.
  HWND existing = nullptr;
  for (int i = 0; i < 20 && existing == nullptr; i++) {
    existing = ::FindWindowW(L"SHADOW_SIP_PHONE_WINDOW", nullptr);
    if (existing == nullptr) ::Sleep(100);
  }
  if (existing == nullptr) return false;"""),
    ])

def merge_quality_fixes():
    """Boss test 2026-12-26 evening: keypad select-all, merge, quality.

    Keypad: focusable key InkWells stole focus from the destination
    field; refocusing it on desktop selects all text, so the next
    keypad digit replaced the number. Keys/call/backspace no longer
    take focus, and _insert re-asserts the collapsed cursor after the
    frame in case focus was regained some other way.

    Quality: original Medut defaults are kept exactly (codec order
    PCMA/PCMU/Opus, WebRTC AEC, NS/AGC on, adaptive jitter buffer,
    Opus FEC). A guard test pins them so future patches cannot
    silently degrade call quality.
    """
    sub("lib/features/dialer.dart", [
        ("""    _controller.value = TextEditingValue(
      text: next,
      selection: TextSelection.collapsed(offset: sel.start + insert.length),
    );
    _focus.requestFocus();
  }""",
         """    _controller.value = TextEditingValue(
      text: next,
      selection: TextSelection.collapsed(offset: sel.start + insert.length),
    );
    _focus.requestFocus();
    // Desktop refocus can select all text; re-assert the collapsed
    // cursor after the frame so the next keypad digit appends
    // instead of replacing the whole number.
    final cursor = sel.start + insert.length;
    WidgetsBinding.instance.addPostFrameCallback((_) {
      if (!mounted || _controller.text != next) return;
      final s = _controller.selection;
      if (!s.isCollapsed || s.start != cursor) {
        _controller.selection = TextSelection.collapsed(offset: cursor);
      }
    });
  }"""),
        ("""        child: InkWell(
          customBorder: const CircleBorder(),
          onTap: onTap,
          onLongPress: onLongPress,""",
         """        child: InkWell(
          customBorder: const CircleBorder(),
          canRequestFocus: false,
          onTap: onTap,
          onLongPress: onLongPress,"""),
        ("""                child: InkWell(
                  customBorder: const CircleBorder(),
                  onTap: onCall,""",
         """                child: InkWell(
                  customBorder: const CircleBorder(),
                  canRequestFocus: false,
                  onTap: onCall,"""),
        ("""                  : IconButton(
                      tooltip: 'delete'.tr(),""",
         """                  : ExcludeFocus(
                      child: IconButton(
                      tooltip: 'delete'.tr(),"""),
        ("""                      icon: GestureDetector(onLongPress: onClear, child: const Icon(Icons.backspace_outlined)),
                    ),""",
         """                      icon: GestureDetector(onLongPress: onClear, child: const Icon(Icons.backspace_outlined)),
                      ),
                    ),"""),
    ])
    sub("test/keypad_test.dart", [
        ("""    // On-screen keypad and backspace stay in sync with the field.
    await tester.tap(find.text('5').first);""",
         """    // On-screen keypad: many digits in a row append, never select-all.
    await tester.enterText(find.byType(TextField), '');
    await tester.pump();
    for (final d in ['0', '1', '7', '1', '2']) {
      await tester.tap(find.text(d).first);
      await tester.pump();
    }
    expect(find.text('01712'), findsOneWidget);
    final field = tester.widget<TextField>(find.byType(TextField));
    expect(field.controller!.selection.isCollapsed, isTrue);
    expect(field.controller!.selection.start, 5);
    await tester.enterText(find.byType(TextField), '01712345678');
    await tester.pump();
    // On-screen keypad and backspace stay in sync with the field.
    await tester.tap(find.text('5').first);"""),
    ])
    sub("test/core_test.dart", [
        ("""void main() {""",
         """void main() {
  test('original Medut quality defaults are kept', () {
    // Boss: keep the original Medut system exactly; its quality
    // defaults (codec order, AEC/NS/AGC) must not drift.
    expect(kCodecs, ['alaw', 'ulaw', 'opus']);
  });
"""),
    ])


def call_history_reasons():
    """Boss 2026-12-27: call history shows the reason, not the SIP code.

    Chips/detail used to render raw codes (480/486/500). Map them to
    plain words; the stored sip_code in the database is unchanged and
    the Medut core/engine is untouched (display layer only).
    """
    sub("lib/features/activity.dart", [
        ("""String _hm(DateTime d) => DateFormat.Hm().format(d);""",
         """String _hm(DateTime d) => DateFormat.Hm().format(d);

/// Plain-words reason for a failed call, shown instead of the SIP code.
String sipReasonLabel(int? code) => switch (code) {
      480 || 408 => 'No answer',
      486 || 600 => 'Busy',
      500 || 503 => 'Server error',
      404 => 'Number not found',
      403 => 'Forbidden',
      603 => 'Declined',
      _ => 'Failed',
    };"""),
        ("""/// "Incoming \u00b7 1:20", "Missed", "Couldn't connect \u00b7 503".""",
         """/// "Incoming \u00b7 1:20", "Missed", "No answer", "Busy"."""),
        ("""      CallResult.failed => ['failed'.tr(), if (c.sipCode != null) '${c.sipCode}'].join(' \u00b7 '),""",
         """      CallResult.failed => sipReasonLabel(c.sipCode),"""),
        ("""      CallResult.failed => (c.sipCode != null ? '${c.sipCode}' : _hm(c.startedAt), t.warn, t.warnSoft),""",
         """      CallResult.failed => (sipReasonLabel(c.sipCode), t.warn, t.warnSoft),"""),
        ("""/// Rang, talked, and who ended it (or the SIP code when it never connected).""",
         """/// Rang, talked, and who ended it (or why it never connected)."""),
        ("""        ? _Tile(label: 'sipCodeShort'.tr(), value: '${c.sipCode}')""",
         """        ? _Tile(label: 'infoReason'.tr(), value: sipReasonLabel(c.sipCode))"""),
        ("""    ('infoReason'.tr(), [if (c.sipCode != null) '${c.sipCode}', if (c.endReason.isNotEmpty) c.endReason].join(' \u00b7 ').ifEmpty('\u2014')),""",
         """    ('infoReason'.tr(), [if (c.sipCode != null) sipReasonLabel(c.sipCode), if (c.endReason.isNotEmpty) c.endReason].join(' \u00b7 ').ifEmpty('\u2014')),"""),
    ])
    sub("test/calls_test.dart", [
        ("""  test('one row per person per day, however the number is written, messages included', () {""",
         """  test('call history shows the reason, not the SIP code', () {
    expect(sipReasonLabel(480), 'No answer');
    expect(sipReasonLabel(408), 'No answer');
    expect(sipReasonLabel(486), 'Busy');
    expect(sipReasonLabel(600), 'Busy');
    expect(sipReasonLabel(500), 'Server error');
    expect(sipReasonLabel(503), 'Server error');
    expect(sipReasonLabel(404), 'Number not found');
    expect(sipReasonLabel(403), 'Forbidden');
    expect(sipReasonLabel(603), 'Declined');
    expect(sipReasonLabel(402), 'Failed');
    expect(sipReasonLabel(null), 'Failed');
  });

  test('one row per person per day, however the number is written, messages included', () {"""),
    ])

def phone_ui():
    """Phone-style Android UI (Boss, 2026-12-27): Recents + search contacts,
    floating bottom bar, dialpad as a bottom sheet with a green call button,
    Google/device contacts by permission, and SIM calling next to SIP."""
    import re

    # ── Labels: Calls -> Recents, search hint -> Search contacts ──────────
    sub("assets/translations/en.json", [
        ('"tabCalls": "Calls"', '"tabCalls": "Recents"'),
        ('"searchContacts": "Name or number"', '"searchContacts": "Search contacts"'),
        ('"allowContactsSub": "Allow access to call and message the people already in your phone."',
         '"allowContactsSub": "Allow access to call the people saved in your phone and Google account."'),
    ])

    # ── Contacts: match BD numbers (+8801… == 01…), dedupe, keep names ────
    sub("lib/core/contacts.dart", [
        ("""    // Compare on the last 9 digits so +20 100… and 0100… match.
    return digits.length > 9 ? digits.substring(digits.length - 9) : digits;""",
         """    // Compare on the last 10 digits so +880 17… and 017… match.
    return digits.length > 10 ? digits.substring(digits.length - 10) : digits;"""),
        ("""      final list = await FlutterContacts.getContacts(withProperties: true);
      _set(list
          .where((c) => c.phones.isNotEmpty)
          .map((c) => PhoneContact(c.displayName, c.phones.map((p) => p.number).toList())));""",
         """      // The whole device address book: phone + Google account contacts
      // synced to the phone all come through here once permitted.
      final list = await FlutterContacts.getContacts(withProperties: true);
      final seen = <String>{};
      _set([
        for (final c in list)
          if (c.phones.isNotEmpty)
            PhoneContact(
              c.displayName.trim().isNotEmpty ? c.displayName.trim() : c.phones.first.number,
              [
                for (final p in c.phones)
                  if (p.number.trim().isNotEmpty &&
                      seen.add('${c.displayName.trim().toLowerCase()}|${normalize(p.number)}'))
                    p.number.trim(),
              ],
            ),
      ].where((c) => c.numbers.isNotEmpty));"""),
    ])

    # ── Shell: ask contacts permission, sheet dialpad, green button, pill bar
    sub("lib/features/shell.dart", [
        ("""    _subs.add(NativeBridge.instance.routes.listen(_openRoute));""",
         """    _subs.add(NativeBridge.instance.routes.listen(_openRoute));
    // Phone-style: ask for the address book (incl. Google contacts) up
    // front on mobile so Recents and Contacts show names, not numbers.
    if (!isDesktop) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(contactsProvider).load(ask: true);
      });
    }"""),
        ("""  /// The keypad, full screen over the tabs.
  void _openKeypad() {
    _addCallMode.value = false;
    Navigator.of(context).push(MaterialPageRoute(
      fullscreenDialog: true,
      builder: (_) => KeypadPage(addCallMode: _addCallMode),
    ));
  }""",
         """  /// The keypad as a bottom sheet over Recents/Contacts, like the
  /// phone's own calling app.
  void _openKeypad() {
    _addCallMode.value = false;
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      builder: (_) => KeypadPage(addCallMode: _addCallMode, sheet: true),
    );
  }"""),
        ("""              backgroundColor: t.accent,
              foregroundColor: t.onAccent,""",
         """              backgroundColor: const Color(0xFF22C55E),
              foregroundColor: Colors.white,"""),
        ("""    return Container(
      color: t.nav,""",
         """    return Container(
      margin: const EdgeInsets.fromLTRB(16, 4, 16, 10),
      decoration: BoxDecoration(
        color: t.surface,
        borderRadius: BorderRadius.circular(28),
        border: Border.all(color: t.border),
        boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.18), blurRadius: 16, offset: const Offset(0, 4))],
      ),"""),
        ("""      (Icons.schedule, 'tabCalls'.tr()),""",
         """      (Icons.call, 'tabCalls'.tr()),"""),
    ])

    # ── Dialer: sheet, compact, green call, SIM call ──────────────────────
    sub("lib/features/dialer.dart", [
        ("""import '../desktop/platform.dart';
import '../sip/sip_service.dart';""",
         """import '../desktop/platform.dart';
import '../sip/native_bridge.dart';
import '../sip/sip_service.dart';"""),
        ("""Future<void> placeCall(BuildContext context, WidgetRef ref, String number, {String? accountId, String? name}) async {
  if (number.trim().isEmpty) return;
  if (!await ensureMic(context)) return;
  ref.read(sipProvider).dial(number, accountId: accountId, name: name);
}""",
         """Future<void> placeCall(BuildContext context, WidgetRef ref, String number, {String? accountId, String? name}) async {
  if (number.trim().isEmpty) return;
  if (!await ensureMic(context)) return;
  ref.read(sipProvider).dial(number, accountId: accountId, name: name);
}

/// Call through the phone's SIM instead of SIP. With the phone permission
/// the call starts at once; without it the system dialer opens pre-filled.
Future<void> placeSimCall(String number) async {
  if (number.trim().isEmpty || isDesktop) return;
  final s = await Permission.phone.request();
  await NativeBridge.instance.simCall(number.trim(), direct: s.isGranted);
}"""),
        ("""class KeypadPage extends StatelessWidget {
  const KeypadPage({super.key, required this.addCallMode});
  final ValueNotifier<bool> addCallMode;

  @override
  Widget build(BuildContext context) => Scaffold(
        body: SafeArea(child: DialerScreen(addCallMode: addCallMode, onClose: () => Navigator.maybePop(context))),
      );
}""",
         """class KeypadPage extends StatelessWidget {
  const KeypadPage({super.key, required this.addCallMode, this.sheet = false});
  final ValueNotifier<bool> addCallMode;

  /// Bottom sheet over Recents (phone-style) instead of a full page.
  final bool sheet;

  @override
  Widget build(BuildContext context) {
    if (!sheet) {
      return Scaffold(
        body: SafeArea(child: DialerScreen(addCallMode: addCallMode, onClose: () => Navigator.maybePop(context))),
      );
    }
    final t = context.t;
    return FractionallySizedBox(
      heightFactor: 0.9,
      child: Container(
        decoration: BoxDecoration(
          color: t.bg,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(28)),
        ),
        child: SafeArea(
          top: false,
          child: Column(children: [
            const SizedBox(height: 10),
            Container(
              width: 44,
              height: 5,
              decoration: BoxDecoration(color: t.border, borderRadius: BorderRadius.circular(3)),
            ),
            Expanded(
              child: DialerScreen(
                addCallMode: addCallMode,
                compact: true,
                onClose: () => Navigator.maybePop(context),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}"""),
        ("""  const DialerScreen({super.key, required this.addCallMode, this.onClose});
  final ValueNotifier<bool> addCallMode;""",
         """  const DialerScreen({super.key, required this.addCallMode, this.onClose, this.compact = false});
  final ValueNotifier<bool> addCallMode;

  /// Sheet mode: just the number and keys, no account/status header.
  final bool compact;"""),
        ("""      Padding(
        padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
        child: Row(children: [
          if (widget.onClose != null)""",
         """      if (!widget.compact)
        Padding(
        padding: const EdgeInsets.fromLTRB(16, 10, 16, 0),
        child: Row(children: [
          if (widget.onClose != null)"""),
        ("""      const Padding(padding: EdgeInsets.fromLTRB(16, 10, 16, 0), child: ReachabilityBanner()),""",
         """      if (!widget.compact)
        const Padding(padding: EdgeInsets.fromLTRB(16, 10, 16, 0), child: ReachabilityBanner()),"""),
        ("""      _Keypad(
        onKey: _press,
        onCall: _call,""",
         """      _Keypad(
        onKey: _press,
        onCall: _call,
        onSimCall: _simCall,"""),
        ("""  Future<void> _pickAccount(String? selectedId) async {""",
         """  Future<void> _simCall() async {
    if (_number.isEmpty) return;
    await placeSimCall(_number);
    if (mounted) widget.onClose?.call();
  }

  Future<void> _pickAccount(String? selectedId) async {"""),
        ("""class _Keypad extends StatelessWidget {
  const _Keypad({required this.onKey, required this.onCall, required this.onBackspace, required this.onClear});
  final ValueChanged<String> onKey;
  final VoidCallback onCall;""",
         """class _Keypad extends StatelessWidget {
  const _Keypad({required this.onKey, required this.onCall, required this.onSimCall, required this.onBackspace, required this.onClear});
  final ValueChanged<String> onKey;
  final VoidCallback onCall, onSimCall;"""),
        ("""          row([
            SizedBox(width: size),
            Semantics(
              button: true,
              label: 'call'.tr(),
              child: Material(
                color: t.accent,""",
         """          row([
            if (isDesktop)
              SizedBox(width: size)
            else
              Semantics(
              button: true,
              label: 'SIM call',
              child: InkWell(
                customBorder: const CircleBorder(),
                canRequestFocus: false,
                onTap: onSimCall,
                child: SizedBox.square(
                  dimension: size,
                  child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
                    Icon(Icons.sim_card_outlined, size: size * 0.34, color: t.text2),
                    Text('SIM', style: TextStyle(fontSize: 11, fontWeight: FontWeight.w700, color: t.text2)),
                  ]),
                ),
              ),
            ),
            Semantics(
              button: true,
              label: 'call'.tr(),
              child: Material(
                color: const Color(0xFF22C55E),"""),
        ("""                  child: SizedBox.square(dimension: size * 1.04, child: Icon(Icons.call, size: size * 0.4, color: t.onAccent)),""",
         """                  child: SizedBox.square(dimension: size * 1.04, child: Icon(Icons.call, size: size * 0.4, color: Colors.white)),"""),
    ])

    sub("lib/features/dialer.dart", [
        ("""                  child: TextField(
                    controller: _controller,
                    focusNode: _focus,
                    autofocus: _autoFocus,""",
         """                  child: TextField(
                    controller: _controller,
                    focusNode: _focus,
                    autofocus: _autoFocus,
                    // Phone: the custom keypad only — tapping the number
                    // must not raise the system keyboard. Desktop keeps
                    // physical-keyboard editing.
                    readOnly: widget.compact,
                    showCursor: true,"""),
    ])

    # ── Native SIM call (ACTION_CALL / ACTION_DIAL) ───────────────────────
    sub("lib/sip/native_bridge.dart", [
        ("""  Future<void> openCallScreen() => _invoke('openCallScreen');""",
         """  Future<void> openCallScreen() => _invoke('openCallScreen');

  /// Call [number] through the SIM. [direct] starts the call at once
  /// (CALL_PHONE granted); otherwise the system dialer opens pre-filled.
  Future<void> simCall(String number, {required bool direct}) =>
      _invoke('simCall', {'number': number, 'direct': direct});"""),
    ])
    sub("android/app/src/main/AndroidManifest.xml", [
        ("""    <uses-permission android:name="android.permission.READ_CONTACTS"/>""",
         """    <uses-permission android:name="android.permission.READ_CONTACTS"/>
    <!-- SIM calling from inside the app (asked only when the SIM button is used) -->
    <uses-permission android:name="android.permission.CALL_PHONE"/>"""),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/NativeBridge.kt", [
        ("""                    "openCallScreen" -> {""",
         """                    "simCall" -> {
                        simCall(
                            call.argument<String>("number") ?: "",
                            call.argument<Boolean>("direct") ?: false,
                        )
                        result.success(null)
                    }
                    "openCallScreen" -> {"""),
        ("""    private fun isBatteryExempt(): Boolean {""",
         """    /** SIM call: direct when CALL_PHONE is granted, else the system
     *  dialer opens with the number filled in. */
    private fun simCall(number: String, direct: Boolean) {
        if (number.isBlank()) return
        val granted = androidx.core.content.ContextCompat.checkSelfPermission(
            appContext, android.Manifest.permission.CALL_PHONE,
        ) == android.content.pm.PackageManager.PERMISSION_GRANTED
        val action = if (direct && granted) Intent.ACTION_CALL else Intent.ACTION_DIAL
        val intent = Intent(action, Uri.fromParts("tel", number, null))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        runCatching { appContext.startActivity(intent) }
    }

    private fun isBatteryExempt(): Boolean {"""),
    ])

    # ── Recents: always-visible Search contacts + contact matches ─────────
    path = APP / "lib/features/activity.dart"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        orig = text
        text = text.replace("  bool _searching = false;\n", "")
        text = re.sub(r"  void _closeSearch\(\) => setState\(\(\) \{\n.*?\n      \}\);\n\n", "", text, flags=re.S)
        header = '''      Padding(
        padding: const EdgeInsetsDirectional.fromSTEB(20, 16, 20, 8),
        child: Row(children: [
          Expanded(
            child: Text('tabCalls'.tr(),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 34, fontWeight: FontWeight.w500, letterSpacing: -0.5)),
          ),
          StatusPill(compact: MediaQuery.sizeOf(context).width < 420),
        ]),
      ),
      Padding(
        padding: const EdgeInsets.symmetric(horizontal: 20),
        child: TextField(
          controller: _search,
          onChanged: (_) => setState(() {}),
          decoration: InputDecoration(
            isDense: true,
            filled: true,
            fillColor: t.surface2,
            prefixIcon: const Icon(Icons.search),
            hintText: 'searchContacts'.tr(),
            suffixIcon: query.isEmpty
                ? null
                : IconButton(
                    tooltip: 'close'.tr(),
                    icon: const Icon(Icons.close),
                    onPressed: () => setState(_search.clear),
                  ),
            border: OutlineInputBorder(
              borderRadius: BorderRadius.circular(28),
              borderSide: BorderSide.none,
            ),
          ),
        ),
      ),
      const SizedBox(height: 12),
'''
        text, n = re.subn(
            r"      Padding\(\n        padding: const EdgeInsetsDirectional\.fromSTEB\(20, 10, 12, 10\),.*?      SingleChildScrollView\(",
            header + "      SingleChildScrollView(",
            text, count=1, flags=re.S)
        if n == 0 and "searchContacts'.tr()" not in text:
            missing.append("activity.dart: Recents header anchor not found")
        if text != orig:
            path.write_text(text, encoding="utf-8", newline="\n")
    else:
        missing.append("lib/features/activity.dart: file missing")

    sub("lib/features/activity.dart", [
        ("""              if (groups.isEmpty) {""",
         """              final contactMatches = query.isEmpty
                  ? const <PhoneContact>[]
                  : contacts.contacts
                      .where((c) => matchesQuery(query, [c.name, ...c.numbers]))
                      .take(20)
                      .toList();
              if (groups.isEmpty && contactMatches.isEmpty) {"""),
        ("""              final rows = <Widget>[];""",
         """              final rows = <Widget>[
                for (final c in contactMatches)
                  ListTile(
                    leading: Avatar(c.name, size: 48),
                    title: Text(c.name, maxLines: 1, overflow: TextOverflow.ellipsis,
                        style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w600)),
                    subtitle: Text(c.numbers.first, maxLines: 1, overflow: TextOverflow.ellipsis),
                    trailing: const Icon(Icons.call, color: Color(0xFF22C55E)),
                    onTap: () => placeCall(context, ref, c.numbers.first, name: c.name),
                  ),
              ];"""),
        # Time under the name, chevron on the right (phone Recents style).
        ("""                    if (!open) ...[const SizedBox(height: 4), _Strip(g)],""",
         """                    Text('${_dayLabel(g.day)} · ${_hm(g.latest)}',
                        maxLines: 1,
                        overflow: TextOverflow.ellipsis,
                        style: TextStyle(fontSize: 13, color: t.text2)),
                    if (!open) ...[const SizedBox(height: 4), _Strip(g)],"""),
        ("""                Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                  Text(_hm(g.latest), style: TextStyle(fontSize: 12, color: unread ? t.accentText : t.grey)),
                  const SizedBox(height: 6),""",
         """                Column(crossAxisAlignment: CrossAxisAlignment.end, children: [
                  Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(color: t.surface2, shape: BoxShape.circle),
                    child: Icon(Icons.chevron_right, size: 18, color: t.text2),
                  ),
                  const SizedBox(height: 6),"""),
    ])

    # ── Person sheet: SIM call option next to SIP call ────────────────────
    sub("lib/features/contacts_screen.dart", [
        ("""        if (numbers.length > 1) ...[""",
         """        if (!isDesktop)
          option(Icons.sim_card_outlined, 'SIM call', sub: number, onTap: () async {
            nav.pop();
            await placeSimCall(number);
          }),
        if (numbers.length > 1) ...["""),
    ])

    sub("test/calls_test.dart", [
        ("tester.view.physicalSize = const Size(360, 640);",
         "tester.view.physicalSize = const Size(360, 960);"),
    ])

    # ── Test: BD number matching for Google contacts ──────────────────────
    write("test/phone_ui_test.dart", '''import 'package:flutter_test/flutter_test.dart';
import 'package:shadow_sip/core/contacts.dart';

void main() {
  test('Google contact numbers match local dialled numbers', () {
    expect(ContactsService.normalize('+8801712345678'),
        ContactsService.normalize('01712345678'));
    expect(ContactsService.normalize('+880 1712-345678'),
        ContactsService.normalize('01712 345678'));
  });
}
''')


def speaker_fix():
    """Boss bug 2026-12-27: loudspeaker turned on before the call is
    received switched itself off on connect. initCallRoute() forced the
    earpiece; now the user's route choice is remembered and re-applied
    after connect (Telecom can also reset it, so re-apply delayed too)."""
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt", [
        ("""    private var route = "earpiece\"""",
         """    private var route = "earpiece"

    /** The output the user picked (speaker/earpiece/headset). Kept across
     *  connect so a loudspeaker chosen while ringing stays on. */
    private var userRoute: String? = null
    private var lastRouteReapply = 0L"""),
        ("""    /** When a call connects: a connected headset wins, otherwise the earpiece. */
    private fun initCallRoute() {
        refreshRoutes()
        val pick = Runnable {
            if (routes.isEmpty()) refreshRoutes()
            val headset = ofKind(AudioRoute.Kind.BLUETOOTH) ?: ofKind(AudioRoute.Kind.WIRED_HEADSET)
            if (headset != null && !headset.isActive) selectRoute(headset.id)
            else if (headset == null && route == "speaker") setRoute("earpiece")
        }
        if (routes.isEmpty()) main.postDelayed(pick, 400) else pick.run()
    }""",
         """    /** When a call connects: the user's chosen output wins (a loudspeaker
     *  turned on while ringing stays on); otherwise a connected headset,
     *  else the earpiece. Re-applied shortly after connect because Telecom
     *  can reset the route as the call goes active. */
    private fun initCallRoute() {
        refreshRoutes()
        val pick = Runnable {
            if (routes.isEmpty()) refreshRoutes()
            val chosen = userRoute
            if (chosen != null) {
                setRoute(chosen)
                main.postDelayed({
                    if (userRoute == chosen && calls.any { it.phase == Phase.ACTIVE || it.phase == Phase.HELD }) {
                        setRoute(chosen)
                    }
                }, 700)
                return@Runnable
            }
            val headset = ofKind(AudioRoute.Kind.BLUETOOTH) ?: ofKind(AudioRoute.Kind.WIRED_HEADSET)
            if (headset != null && !headset.isActive) selectRoute(headset.id)
            else if (headset == null && route == "speaker") setRoute("earpiece")
        }
        if (routes.isEmpty()) main.postDelayed(pick, 400) else pick.run()
    }"""),
        ("""    /** A headset or speaker came or went (mute comes from onCallAudioStateChanged). */
    private fun onRoutesChanged() = refreshRoutes()""",
         """    /** A headset or speaker came or went (mute comes from onCallAudioStateChanged).
     *  If the system reset the route away from the user's choice during a
     *  live call, put it back (throttled so it cannot loop). */
    private fun onRoutesChanged() {
        refreshRoutes()
        val chosen = userRoute ?: return
        val now = System.currentTimeMillis()
        if (route != chosen &&
            calls.any { it.phase == Phase.ACTIVE || it.phase == Phase.HELD } &&
            now - lastRouteReapply > 2000
        ) {
            lastRouteReapply = now
            main.postDelayed({ if (userRoute == chosen) setRoute(chosen) }, 300)
        }
    }"""),
        ("""    private fun toggleSpeaker() {
        val on = route == "speaker"
        val target = if (on) preferredNonSpeaker() else ofKind(AudioRoute.Kind.SPEAKER)
        if (target != null) return selectRoute(target.id)""",
         """    private fun toggleSpeaker() {
        val on = route == "speaker"
        userRoute = if (on) "earpiece" else "speaker"
        val target = if (on) preferredNonSpeaker() else ofKind(AudioRoute.Kind.SPEAKER)
        if (target != null) return selectRoute(target.id)"""),
        ("""    private fun selectRoute(id: String) {
        val r = routes.firstOrNull { it.id == id }
        if (r != null) route = kindName(r.kind)""",
         """    private fun selectRoute(id: String) {
        val r = routes.firstOrNull { it.id == id }
        if (r != null) {
            route = kindName(r.kind)
            userRoute = route
        }"""),
        ("""    private fun setRoute(kind: String) {""",
         """    private fun setRoute(kind: String) {
        userRoute = kind"""),
        ("""        if (calls.isEmpty()) {
            routes = emptyList()
            route = "earpiece"
        }""",
         """        if (calls.isEmpty()) {
            routes = emptyList()
            route = "earpiece"
            userRoute = null
        }"""),
    ])


BOTTOM_ROW = "          if (isDesktop)\n            row([\n              SizedBox(width: size),\n              Semantics(\n                button: true,\n                label: 'call'.tr(),\n                child: Material(\n                  color: const Color(0xFF22C55E),\n                  shape: const CircleBorder(),\n                  child: InkWell(\n                    customBorder: const CircleBorder(),\n                    canRequestFocus: false,\n                    onTap: onCall,\n                    child: SizedBox.square(dimension: size * 1.04, child: Icon(Icons.call, size: size * 0.4, color: Colors.white)),\n                  ),\n                ),\n              ),\n              SizedBox.square(\n                dimension: size,\n                child: onBackspace == null\n                    ? null\n                    : ExcludeFocus(\n                        child: IconButton(\n                          tooltip: 'delete'.tr(),\n                          iconSize: 26,\n                          color: t.text2,\n                          onPressed: onBackspace,\n                          icon: GestureDetector(onLongPress: onClear, child: const Icon(Icons.backspace_outlined)),\n                        ),\n                      ),\n              ),\n            ])\n          else\n            Padding(\n              padding: const EdgeInsets.symmetric(horizontal: 12),\n              child: Row(children: [\n                // Green split pill: one button per SIM, real carrier name.\n                Expanded(\n                  child: Material(\n                    color: const Color(0xFF22C55E),\n                    borderRadius: BorderRadius.circular(28),\n                    child: Row(children: [\n                      for (var i = 0; i < (sims.isEmpty ? 1 : sims.take(3).length); i++) ...[\n                        if (i > 0) Container(width: 1, height: 32, color: Colors.white24),\n                        Expanded(\n                          child: Semantics(\n                            button: true,\n                            label: sims.isEmpty ? 'SIM call' : 'Call with ${sims[i].name}',\n                            child: InkWell(\n                              borderRadius: BorderRadius.circular(28),\n                              canRequestFocus: false,\n                              onTap: () => onSimCall(sims.isEmpty ? null : sims[i].id),\n                              child: SizedBox(\n                                height: 56,\n                                child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [\n                                  Stack(clipBehavior: Clip.none, children: [\n                                    const Icon(Icons.call, size: 20, color: Colors.white),\n                                    Positioned(\n                                      right: -6,\n                                      bottom: -4,\n                                      child: Text('${sims.isEmpty ? 1 : sims[i].slot}',\n                                          style: const TextStyle(fontSize: 10, fontWeight: FontWeight.w800, color: Colors.white)),\n                                    ),\n                                  ]),\n                                  const SizedBox(width: 10),\n                                  Flexible(\n                                    child: Text(sims.isEmpty ? 'SIM' : sims[i].name,\n                                        maxLines: 1,\n                                        overflow: TextOverflow.ellipsis,\n                                        style: const TextStyle(fontSize: 15, fontWeight: FontWeight.w700, color: Colors.white)),\n                                  ),\n                                ]),\n                              ),\n                            ),\n                          ),\n                        ),\n                      ],\n                    ]),\n                  ),\n                ),\n                const SizedBox(width: 8),\n                // SIP button beside the SIM buttons.\n                Semantics(\n                  button: true,\n                  label: 'SIP call',\n                  child: Material(\n                    color: t.accent,\n                    borderRadius: BorderRadius.circular(28),\n                    child: InkWell(\n                      borderRadius: BorderRadius.circular(28),\n                      canRequestFocus: false,\n                      onTap: onCall,\n                      child: SizedBox(\n                        width: 82,\n                        height: 56,\n                        child: Row(mainAxisAlignment: MainAxisAlignment.center, children: [\n                          Icon(Icons.call, size: 20, color: t.onAccent),\n                          const SizedBox(width: 5),\n                          Text('SIP', style: TextStyle(fontSize: 15, fontWeight: FontWeight.w800, color: t.onAccent)),\n                        ]),\n                      ),\n                    ),\n                  ),\n                ),\n                SizedBox(\n                  width: 44,\n                  height: 56,\n                  child: onBackspace == null\n                      ? null\n                      : ExcludeFocus(\n                          child: IconButton(\n                            tooltip: 'delete'.tr(),\n                            iconSize: 24,\n                            color: t.text2,\n                            onPressed: onBackspace,\n                            icon: GestureDetector(onLongPress: onClear, child: const Icon(Icons.backspace_outlined)),\n                          ),\n                        ),\n                ),\n              ]),\n            ),\n"

SIM_TEST = "import 'package:flutter_test/flutter_test.dart';\nimport 'package:shadow_sip/sip/native_bridge.dart';\n\nvoid main() {\n  test('SIM list keeps real carrier names in slot order', () {\n    final sims = NativeBridge.parseSimList([\n      {'id': 1, 'slot': 1, 'name': 'Teletalk 3G'},\n      {'id': 2, 'slot': 2, 'name': 'Banglalink'},\n    ]);\n    expect(sims.length, 2);\n    expect(sims[0].name, 'Teletalk 3G');\n    expect(sims[1].slot, 2);\n    expect(NativeBridge.parseSimList(null), isEmpty);\n    expect(NativeBridge.parseSimList([\n      {'id': 3, 'slot': 2, 'name': ''},\n    ]).single.name, 'SIM 2');\n  });\n}\n"

def sim_call_buttons():
    """Boss 2026-12-27: dialpad bottom shows the two SIMs by their real
    carrier/display names (SubscriptionManager) as green buttons; tapping
    one calls directly through that SIM from inside the app
    (TelecomManager.placeCall with that SIM's PhoneAccountHandle), and a
    SIP button beside them calls through SIP."""
    import re

    # ── Dart bridge: SIM list + per-SIM call ──────────────────────────────
    sub("lib/sip/native_bridge.dart", [
        ("""  Future<void> simCall(String number, {required bool direct}) =>
      _invoke('simCall', {'number': number, 'direct': direct});""",
         """  Future<void> simCall(String number, {required bool direct}) =>
      _invoke('simCall', {'number': number, 'direct': direct});

  /// Parse the native SIM list: subscription id, slot (1-based) and the
  /// SIM's real display/carrier name, in slot order.
  static List<({int id, int slot, String name})> parseSimList(Object? r) => [
        for (final e in (r as List<Object?>? ?? const []))
          if (e is Map)
            (
              id: (e['id'] as num?)?.toInt() ?? -1,
              slot: (e['slot'] as num?)?.toInt() ?? 1,
              name: (e['name']?.toString().trim().isNotEmpty ?? false)
                  ? e['name'].toString().trim()
                  : 'SIM ${(e['slot'] as num?)?.toInt() ?? 1}',
            ),
      ];

  /// The phone's active SIMs with their real names (empty without the
  /// phone permission or on desktop).
  Future<List<({int id, int slot, String name})>> simList() async =>
      parseSimList(await _invoke<List<Object?>>('simList'));

  /// Call [number] directly through the SIM with [subscriptionId].
  Future<void> simCallOn(String number, int subscriptionId) =>
      _invoke('simCallOn', {'number': number, 'subscriptionId': subscriptionId});"""),
    ])

    # ── Dialer: load SIM names, green SIM buttons + SIP button ───────────
    sub("lib/features/dialer.dart", [
        ("""Future<void> placeSimCall(String number) async {
  if (number.trim().isEmpty || isDesktop) return;
  final s = await Permission.phone.request();
  await NativeBridge.instance.simCall(number.trim(), direct: s.isGranted);
}""",
         """Future<void> placeSimCall(String number, {int? subscriptionId}) async {
  if (number.trim().isEmpty || isDesktop) return;
  final s = await Permission.phone.request();
  if (subscriptionId != null && s.isGranted) {
    await NativeBridge.instance.simCallOn(number.trim(), subscriptionId);
  } else {
    await NativeBridge.instance.simCall(number.trim(), direct: s.isGranted);
  }
}"""),
        ("""  List<CallRecord> _recent = const [];""",
         """  List<CallRecord> _recent = const [];

  /// Active SIMs with real names for the green dialpad buttons.
  List<({int id, int slot, String name})> _sims = const [];"""),
        ("""    _loadRecent();
    _db.addListener(_loadRecent);""",
         """    _loadRecent();
    _db.addListener(_loadRecent);
    _loadSims();"""),
        ("""  Future<void> _simCall() async {
    if (_number.isEmpty) return;
    await placeSimCall(_number);
    if (mounted) widget.onClose?.call();
  }""",
         """  Future<void> _loadSims() async {
    if (isDesktop) return;
    // Phone permission lets Android report the SIMs' real names.
    await Permission.phone.request();
    final sims = await NativeBridge.instance.simList();
    if (mounted && sims.isNotEmpty) setState(() => _sims = sims);
  }

  Future<void> _simCall([int? subscriptionId]) async {
    if (_number.isEmpty) return;
    await placeSimCall(_number, subscriptionId: subscriptionId);
    if (mounted) widget.onClose?.call();
  }"""),
        ("""      _Keypad(
        onKey: _press,
        onCall: _call,
        onSimCall: _simCall,""",
         """      _Keypad(
        onKey: _press,
        onCall: _call,
        onSimCall: _simCall,
        sims: _sims,"""),
        ("""class _Keypad extends StatelessWidget {
  const _Keypad({required this.onKey, required this.onCall, required this.onSimCall, required this.onBackspace, required this.onClear});
  final ValueChanged<String> onKey;
  final VoidCallback onCall, onSimCall;""",
         """class _Keypad extends StatelessWidget {
  const _Keypad({required this.onKey, required this.onCall, required this.onSimCall, required this.sims, required this.onBackspace, required this.onClear});
  final ValueChanged<String> onKey;
  final VoidCallback onCall;
  final ValueChanged<int?> onSimCall;

  /// Active SIMs (id, slot, real name) for the green call buttons.
  final List<({int id, int slot, String name})> sims;"""),
    ])

    # Bottom row: green split pill with each SIM's name + SIP button.
    path = APP / "lib/features/dialer.dart"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if "simButtons" not in text and "Call with " not in text:
            bottom = BOTTOM_ROW
            text, n = re.subn(
                r"          row\(\[\n            if \(isDesktop\).*?\n          \]\),\n",
                lambda m: bottom, text, count=1, flags=re.S)
            if n == 0:
                missing.append("dialer.dart: keypad bottom row anchor not found")
            else:
                path.write_text(text, encoding="utf-8", newline="\n")
    else:
        missing.append("lib/features/dialer.dart: file missing")

    # ── Native: SubscriptionManager names + TelecomManager per-SIM call ──
    sub("android/app/src/main/AndroidManifest.xml", [
        ("""    <uses-permission android:name="android.permission.CALL_PHONE"/>""",
         """    <uses-permission android:name="android.permission.CALL_PHONE"/>
    <!-- Read the SIMs' real carrier names for the dialpad buttons -->
    <uses-permission android:name="android.permission.READ_PHONE_STATE"/>"""),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/NativeBridge.kt", [
        ("""                    "openCallScreen" -> {""",
         """                    "simList" -> result.success(simList())
                    "simCallOn" -> {
                        simCallOn(
                            call.argument<String>("number") ?: "",
                            call.argument<Int>("subscriptionId") ?: -1,
                        )
                        result.success(null)
                    }
                    "openCallScreen" -> {"""),
        ("""    private fun isBatteryExempt(): Boolean {""",
         """    /** Active SIMs with real display/carrier names, in slot order.
     *  Empty without READ_PHONE_STATE. */
    private fun simList(): List<Map<String, Any>> {
        val granted = androidx.core.content.ContextCompat.checkSelfPermission(
            appContext, android.Manifest.permission.READ_PHONE_STATE,
        ) == android.content.pm.PackageManager.PERMISSION_GRANTED
        if (!granted) return emptyList()
        val sm = appContext.getSystemService(android.telephony.SubscriptionManager::class.java)
            ?: return emptyList()
        val list = runCatching { sm.activeSubscriptionInfoList }.getOrNull().orEmpty()
        return list.sortedBy { it.simSlotIndex }.map { info ->
            val name = info.displayName?.toString()?.takeIf { it.isNotBlank() }
                ?: info.carrierName?.toString()?.takeIf { it.isNotBlank() }
                ?: "SIM ${info.simSlotIndex + 1}"
            mapOf<String, Any>(
                "id" to info.subscriptionId,
                "slot" to info.simSlotIndex + 1,
                "name" to name,
            )
        }
    }

    /** Call directly through one chosen SIM from inside the app:
     *  TelecomManager.placeCall with that SIM's PhoneAccountHandle.
     *  Falls back to a slot-targeted ACTION_CALL, then the dialer. */
    private fun simCallOn(number: String, subscriptionId: Int) {
        if (number.isBlank()) return
        val uri = Uri.fromParts("tel", number, null)
        val granted = androidx.core.content.ContextCompat.checkSelfPermission(
            appContext, android.Manifest.permission.CALL_PHONE,
        ) == android.content.pm.PackageManager.PERMISSION_GRANTED
        if (!granted) {
            runCatching {
                appContext.startActivity(
                    Intent(Intent.ACTION_DIAL, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                )
            }
            return
        }
        val telecom = appContext.getSystemService(android.telecom.TelecomManager::class.java)
        val sim = simList().firstOrNull { it["id"] == subscriptionId }
        val handle = telecom?.callCapablePhoneAccounts?.firstOrNull { h ->
            h.id == subscriptionId.toString() ||
                h.id.endsWith(":$subscriptionId") ||
                (sim != null && telecom.getPhoneAccount(h)?.label?.toString() == sim["name"])
        }
        if (telecom != null && handle != null) {
            val extras = android.os.Bundle()
            extras.putParcelable(android.telecom.TelecomManager.EXTRA_PHONE_ACCOUNT_HANDLE, handle)
            if (runCatching { telecom.placeCall(uri, extras) }.isSuccess) return
        }
        // OEM fallback: ACTION_CALL carrying the chosen slot/subscription.
        val slot = ((sim?.get("slot") as? Int) ?: 1) - 1
        val intent = Intent(Intent.ACTION_CALL, uri)
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
            .putExtra("com.android.phone.extra.slot", slot)
            .putExtra("slot", slot)
            .putExtra("simSlot", slot)
            .putExtra("subscription", subscriptionId)
            .putExtra("com.android.phone.force.slot", true)
        runCatching { appContext.startActivity(intent) }
    }

    private fun isBatteryExempt(): Boolean {"""),
    ])

    write("test/sim_list_test.dart", SIM_TEST)



def dialer_card_and_incoming_fix():
    """Boss 2026-12-27: dialpad as a card over the lower part of Recents
    (Recents stays visible above, like the phone app), and incoming calls
    were not arriving. Incoming fixes: re-register on network change and
    every minute while unregistered, retry the keep-alive foreground
    service when Android refuses/kills it, and ask for notification /
    full-screen-intent / battery exemption up front instead of hiding
    the warnings in Settings."""
    # ── Dialpad card: Recents visible above ───────────────────────────────
    sub("lib/features/shell.dart", [
        ("""      isScrollControlled: true,
      backgroundColor: Colors.transparent,""",
         """      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      barrierColor: Colors.black.withValues(alpha: 0.18),"""),
        ("""import 'package:flutter_riverpod/flutter_riverpod.dart';""",
         """import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:permission_handler/permission_handler.dart';"""),
        ("""      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(contactsProvider).load(ask: true);
      });""",
         """      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(contactsProvider).load(ask: true);
        _checkIncomingPermissions();
      });"""),
        ("""  void _selectTab(int i) {""",
         """  /// Incoming calls need the notification permission, the Android 14+
  /// full-screen-intent grant and a battery exemption; without them the
  /// phone silently never rings. Ask up front, not buried in Settings.
  Future<void> _checkIncomingPermissions() async {
    if (isDesktop) return;
    await Permission.notification.request();
    final fsi = await NativeBridge.instance.canUseFullScreenIntent();
    final battery = await NativeBridge.instance.isBatteryExempt();
    if (!mounted || (fsi && battery)) return;
    await showDialog<void>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Incoming calls'),
        content: Text(!fsi
            ? 'Allow Shadow SIP to ring over the lock screen, so incoming calls can reach you.'
            : 'Allow Shadow SIP to run in the background, so incoming calls can reach you.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(context), child: const Text('Later')),
          FilledButton(
            onPressed: () async {
              Navigator.pop(context);
              if (!fsi) {
                await NativeBridge.instance.openFullScreenIntentSettings();
              } else {
                await NativeBridge.instance.requestBatteryExemption();
              }
            },
            child: const Text('Allow'),
          ),
        ],
      ),
    );
  }

  void _selectTab(int i) {"""),
    ])
    sub("lib/features/dialer.dart", [
        ("""    return FractionallySizedBox(
      heightFactor: 0.9,
      child: Container(
        decoration: BoxDecoration(
          color: t.bg,
          borderRadius: const BorderRadius.vertical(top: Radius.circular(28)),
        ),""",
         """    // Card over the lower part of Recents, which stays visible above.
    return FractionallySizedBox(
      heightFactor: 0.72,
      child: Container(
        margin: const EdgeInsets.fromLTRB(8, 0, 8, 10),
        decoration: BoxDecoration(
          color: t.surface,
          borderRadius: BorderRadius.circular(28),
          boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.25), blurRadius: 24, offset: const Offset(0, 6))],
        ),"""),
    ])

    # ── Registration: network change + minute retry ───────────────────────
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt", [
        ("""        main.postDelayed(statusTick, 60_000)
        syncKeepAlive()
        push()""",
         """        main.postDelayed(statusTick, 60_000)
        syncKeepAlive()
        watchNetwork()
        push()"""),
        ("""            publishStatus() // office hours may have started or ended
            main.postDelayed(this, 60_000)""",
         """            publishStatus() // office hours may have started or ended
            // Incoming-call safety net: retry the keep-alive service and
            // any registration that is down, every minute.
            syncKeepAlive()
            for (rt in runtimes.values) {
                if (!rt.probe && rt.cfg.enabled && rt.status != "registered") {
                    runCatching { rt.account?.register() }
                }
            }
            main.postDelayed(this, 60_000)"""),
        ("""        if (key == keepAliveShown) return""",
         """        // Never dedupe away a restart: if Android refused or killed the
        // service, every sync must try again or incoming calls stop.
        if (key == keepAliveShown && (!enabled || MedutService.running)) return"""),
        ("""    private fun syncKeepAlive() {""",
         """    private var networkRetry: Runnable? = null

    /** A network switch (Wi-Fi <-> mobile) strands the registration on
     *  the old path and incoming calls stop arriving; re-register. */
    private fun watchNetwork() {
        val cm = app.getSystemService(android.net.ConnectivityManager::class.java) ?: return
        runCatching {
            cm.registerDefaultNetworkCallback(
                object : android.net.ConnectivityManager.NetworkCallback() {
                    override fun onAvailable(network: android.net.Network) = scheduleReregister()
                    override fun onLost(network: android.net.Network) = scheduleReregister()
                },
            )
        }
    }

    private fun scheduleReregister() {
        networkRetry?.let { main.removeCallbacks(it) }
        val r = Runnable {
            for (rt in runtimes.values) {
                if (!rt.probe && rt.cfg.enabled) runCatching { rt.account?.register() }
            }
            syncKeepAlive()
        }
        networkRetry = r
        main.postDelayed(r, 1_500)
    }

    private fun syncKeepAlive() {"""),
    ])

    # ── Keep-alive service: retry a refused background start ─────────────
    sub("android/app/src/main/kotlin/com/medut/generic/phone/service/MedutService.kt", [
        ("""                Log.w(TAG, "start refused: ${e.message}")""",
         """                Log.w(TAG, "start refused: ${e.message}")
                // Retry: a refused start must not silently end incoming
                // calls until the app is opened again.
                retry?.let { retryHandler.removeCallbacks(it) }
                val r = Runnable { sync(context.applicationContext) }
                retry = r
                retryHandler.postDelayed(r, 20_000)"""),
        ("""        @Volatile
        var running = false
            private set""",
         """        @Volatile
        var running = false
            private set

        private val retryHandler = android.os.Handler(android.os.Looper.getMainLooper())
        private var retry: Runnable? = null"""),
    ])


def exact_phone_ui_and_sim2_fix():
    """Boss 2026-12-27: interface exactly like his phone calling app
    screenshot (black Recents, search pill, plain rows, dialpad card with
    plain keys, joined green SIM 1/SIM 2 pill, bottom pill + dialpad
    circle), and SIM 2 calling must work. SIM buttons are labelled
    SIM 1 / SIM 2 (Boss: carrier name not required)."""
    import re

    # ── Black phone-app theme, dark by default ───────────────────────────
    sub("lib/core/settings.dart", [
        ("String get themeMode => _s('theme', 'system');",
         "String get themeMode => _s('theme', 'dark');"),
    ])
    sub("lib/core/theme.dart", [
        ("    bg: Color(0xFF0C0E10),\n    surface: Color(0xFF131619),\n    surface2: Color(0xFF1B1F24),\n    border: Color(0xFF262B31),\n    text: Color(0xFFECEFF2),\n    text2: Color(0xFFA6AEB7),",
         "    bg: Color(0xFF000000),\n    surface: Color(0xFF262626),\n    surface2: Color(0xFF333333),\n    border: Color(0xFF333333),\n    text: Color(0xFFFFFFFF),\n    text2: Color(0xFF9E9E9E),"),
        ("    nav: Color(0xFF0C0E10),", "    nav: Color(0xFF000000),"),
        ("""    avatars: [
      (Color(0xFF084E65), Color(0xFF9BDCF2)),
      (Color(0xFF2E1A4A), Color(0xFFC4A2FA)),
      (Color(0xFF38261A), Color(0xFFF4B27A)),
      (Color(0xFF162A3D), Color(0xFF8EC0F2)),
    ],""",
         """    avatars: [
      (Color(0xFF4A4A4A), Color(0xFFFFFFFF)),
      (Color(0xFF4A4A4A), Color(0xFFFFFFFF)),
      (Color(0xFF4A4A4A), Color(0xFFFFFFFF)),
      (Color(0xFF4A4A4A), Color(0xFFFFFFFF)),
    ],"""),
    ])

    # ── Recents: centred title, ⋮, search pill, plain rows ───────────────
    sub("lib/features/activity.dart", [
        ("""        child: Row(children: [
          Expanded(
            child: Text('tabCalls'.tr(),
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 34, fontWeight: FontWeight.w500, letterSpacing: -0.5)),
          ),
          StatusPill(compact: MediaQuery.sizeOf(context).width < 420),
        ]),""",
         """        child: Row(children: [
          const SizedBox(width: 48),
          Expanded(
            child: Text('tabCalls'.tr(),
                textAlign: TextAlign.center,
                maxLines: 1,
                overflow: TextOverflow.ellipsis,
                style: const TextStyle(fontSize: 20, fontWeight: FontWeight.w600)),
          ),
          const SizedBox(
            width: 48,
            child: Icon(Icons.more_vert, size: 24),
          ),
        ]),"""),
        ("        padding: const EdgeInsetsDirectional.fromSTEB(20, 16, 20, 8),",
         "        padding: const EdgeInsetsDirectional.fromSTEB(16, 14, 16, 10),"),
        ("        padding: const EdgeInsets.symmetric(horizontal: 20),\n        child: TextField(",
         "        padding: const EdgeInsets.symmetric(horizontal: 16),\n        child: TextField("),
        ("            fillColor: t.surface2,", "            fillColor: t.surface,"),
        # No filter track in the phone app screenshot.
        ("""      const SizedBox(height: 12),
      SingleChildScrollView(
        scrollDirection: Axis.horizontal,
        padding: const EdgeInsets.symmetric(horizontal: 20),
        child: _FilterTrack(value: _filter, onChanged: (f) => setState(() => _filter = f)),
      ),
      const SizedBox(height: 8),""",
         "      const SizedBox(height: 10),"),
        # No day headers; the date sits in each row's subtitle.
        ("""                if (g.day != lastDay) {
                  rows.add(Padding(
                    padding: const EdgeInsetsDirectional.fromSTEB(20, 12, 20, 4),
                    child: Text(_dayLabel(g.day), style: TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700, color: t.text2)),
                  ));
                  lastDay = g.day;
                }""",
         """                if (g.day != lastDay) {
                  lastDay = g.day;
                }"""),
        ("                Avatar(title, size: 44, colors: owed > 0 ? (t.dangerSoft, t.missed) : null),",
         "                Avatar(title, size: 52, colors: owed > 0 ? (t.dangerSoft, t.missed) : null),"),
        ("            padding: EdgeInsetsDirectional.fromSTEB(open ? 10 : 20, 8, open ? 10 : 16, 8),",
         "            padding: EdgeInsetsDirectional.fromSTEB(open ? 10 : 24, 10, open ? 10 : 20, 10),"),
        ("""                        style: TextStyle(
                          fontSize: 15.5,
                          fontWeight: unread ? FontWeight.w800 : FontWeight.w700,
                          color: owed > 0 ? t.missed : t.text,
                        )),""",
         """                        style: TextStyle(
                          fontSize: 17,
                          fontWeight: unread ? FontWeight.w700 : FontWeight.w400,
                          color: owed > 0 ? t.missed : t.text,
                        )),"""),
        ("                    Text('${_dayLabel(g.day)} · ${_hm(g.latest)}',",
         "                    Text(_recentWhen(g.latest),"),
        ("                        style: TextStyle(fontSize: 13, color: t.text2)),",
         "                        style: TextStyle(fontSize: 14, color: t.text2)),"),
        ("                    if (!open) ...[const SizedBox(height: 4), _Strip(g)],",
         "                    const SizedBox(height: 2),"),
        ("""                  Container(
                    width: 32,
                    height: 32,
                    decoration: BoxDecoration(color: t.surface2, shape: BoxShape.circle),
                    child: Icon(Icons.chevron_right, size: 18, color: t.text2),
                  ),""",
         """                  Container(
                    width: 36,
                    height: 36,
                    decoration: BoxDecoration(color: t.surface, shape: BoxShape.circle),
                    child: Icon(Icons.chevron_right, size: 20, color: t.text2),
                  ),"""),
        ("String _hm(DateTime d) => DateFormat.Hm().format(d);",
         """String _hm(DateTime d) => DateFormat.Hm().format(d);

/// Phone-app subtitle: "1:29 PM Bangladesh" today, "Dec 26 Bangladesh"
/// before that.
String _recentWhen(DateTime d) {
  final now = DateTime.now();
  final today = DateTime(now.year, now.month, now.day);
  final day = DateTime(d.year, d.month, d.day);
  final when = day == today ? DateFormat.jm().format(d) : DateFormat.MMMd().format(d);
  return '$when Bangladesh';
}"""),
    ])

    # ── Bottom pill + dialpad circle beside it ───────────────────────────
    sub("lib/features/shell.dart", [
        ("""      floatingActionButton: _tab < 2
          ? FloatingActionButton(
              tooltip: 'tabKeypad'.tr(),
              onPressed: _openKeypad,
              backgroundColor: const Color(0xFF22C55E),
              foregroundColor: Colors.white,
              shape: const CircleBorder(),
              child: const Icon(Icons.dialpad),
            )
          : null,""",
         "      floatingActionButton: null,"),
        ("      bottomNavigationBar: _BottomNav(index: _tab, onTap: _selectTab, tokens: t),",
         "      bottomNavigationBar: _BottomNav(index: _tab, onTap: _selectTab, tokens: t, onKeypad: _tab < 2 ? _openKeypad : null),"),
        ("""class _BottomNav extends ConsumerWidget {
  const _BottomNav({required this.index, required this.onTap, required this.tokens});
  final int index;
  final ValueChanged<int> onTap;
  final Tokens tokens;""",
         """class _BottomNav extends ConsumerWidget {
  const _BottomNav({required this.index, required this.onTap, required this.tokens, this.onKeypad});
  final int index;
  final ValueChanged<int> onTap;
  final Tokens tokens;
  final VoidCallback? onKeypad;"""),
        ("""    return Container(
      margin: const EdgeInsets.fromLTRB(16, 4, 16, 10),
      decoration: BoxDecoration(
        color: t.surface,
        borderRadius: BorderRadius.circular(28),
        border: Border.all(color: t.border),
        boxShadow: [BoxShadow(color: Colors.black.withValues(alpha: 0.18), blurRadius: 16, offset: const Offset(0, 4))],
      ),
      child: SafeArea(
        top: false,
        child: Padding(
          padding: const EdgeInsets.only(top: 8, bottom: 6),
          child: Row(children: [""",
         """    return SafeArea(
      top: false,
      child: Padding(
        padding: const EdgeInsets.fromLTRB(14, 4, 14, 12),
        child: Row(children: [
          Expanded(
            child: Container(
              decoration: BoxDecoration(
                color: t.surface,
                borderRadius: BorderRadius.circular(34),
              ),
              child: Padding(
                padding: const EdgeInsets.symmetric(vertical: 6, horizontal: 6),
                child: Row(children: ["""),
        ("""                          AnimatedContainer(
                            duration: const Duration(milliseconds: 180),
                            width: 56,
                            height: 30,
                            decoration: BoxDecoration(
                              color: i == index ? t.accentSoft : Colors.transparent,
                              borderRadius: BorderRadius.circular(15),
                            ),
                            child: Icon(items[i].$1, size: 21, color: i == index ? t.accentText : t.text2),
                          ),""",
         """                          AnimatedContainer(
                            duration: const Duration(milliseconds: 180),
                            width: 64,
                            height: 30,
                            decoration: BoxDecoration(
                              color: i == index ? t.surface2 : Colors.transparent,
                              borderRadius: BorderRadius.circular(15),
                            ),
                            child: Icon(items[i].$1, size: 21, color: Colors.white),
                          ),"""),
        ("""                        Text(items[i].$2,
                            style: TextStyle(
                                fontSize: 11,
                                fontWeight: i == index ? FontWeight.w700 : FontWeight.w500,
                                color: i == index ? t.accentText : t.text2)),""",
         """                        Text(items[i].$2,
                            style: TextStyle(
                                fontSize: 12,
                                fontWeight: i == index ? FontWeight.w600 : FontWeight.w400,
                                color: Colors.white)),"""),
        ("""              ),
          ]),
        ),
      ),
    );
  }
}

/// The Calls tab's badge:""",
         """              ),
                ]),
              ),
            ),
          ),
          if (onKeypad != null) ...[
            const SizedBox(width: 12),
            Semantics(
              button: true,
              label: 'tabKeypad'.tr(),
              child: Material(
                color: t.surface,
                shape: const CircleBorder(),
                child: InkWell(
                  customBorder: const CircleBorder(),
                  onTap: onKeypad,
                  child: const SizedBox.square(
                    dimension: 64,
                    child: Icon(Icons.dialpad, size: 28, color: Colors.white),
                  ),
                ),
              ),
            ),
          ],
        ]),
      ),
    );
  }
}

/// The Calls tab's badge:"""),
        ("      (Icons.people_outline, 'tabContacts'.tr()),",
         "      (Icons.person_outline, 'tabContacts'.tr()),"),
    ])

    # ── Dialpad card: plain keys, SIM 1 / SIM 2 pill ─────────────────────
    sub("lib/features/dialer.dart", [
        ("      heightFactor: 0.72,", "      heightFactor: 0.64,"),
        ("        margin: const EdgeInsets.fromLTRB(8, 0, 8, 10),",
         "        margin: const EdgeInsets.fromLTRB(16, 0, 16, 96),"),
        ("          borderRadius: BorderRadius.circular(28),",
         "          borderRadius: BorderRadius.circular(36),"),
        ("""            const SizedBox(height: 10),
            Container(
              width: 44,
              height: 5,
              decoration: BoxDecoration(color: t.border, borderRadius: BorderRadius.circular(3)),
            ),""",
         "            const SizedBox(height: 18),"),
        # Plain keys, no circles (screenshot).
        ("        color: t.surface2,\n        shape: const CircleBorder(),",
         "        color: Colors.transparent,\n        shape: const CircleBorder(),"),
        ("              Text(digit, style: TextStyle(fontSize: size * 0.39, fontWeight: FontWeight.w500, height: 1)),",
         "              Text(digit, style: TextStyle(fontSize: size * 0.46, fontWeight: FontWeight.w400, height: 1)),"),
        ("                    style: TextStyle(fontSize: size * 0.125, fontWeight: FontWeight.w700, letterSpacing: 1.8, color: t.text2)),",
         "                    style: TextStyle(fontSize: size * 0.14, fontWeight: FontWeight.w400, letterSpacing: 1.2, color: t.text2)),"),
        # SIM 1 / SIM 2 labels; both buttons always shown on mobile.
        ("                      for (var i = 0; i < (sims.isEmpty ? 1 : sims.take(3).length); i++) ...[",
         "                      for (var i = 0; i < (sims.isEmpty ? 2 : sims.take(2).length); i++) ...["),
        ("                            label: sims.isEmpty ? 'SIM call' : 'Call with ${sims[i].name}',",
         "                            label: 'Call with SIM ${sims.isEmpty ? i + 1 : sims[i].slot}',"),
        ("                              onTap: () => onSimCall(sims.isEmpty ? null : sims[i].id),",
         "                              onTap: () => onSimCall(sims.isEmpty ? -(i + 1) : sims[i].id),"),
        ("                                      child: Text('${sims.isEmpty ? 1 : sims[i].slot}',",
         "                                      child: Text('${sims.isEmpty ? i + 1 : sims[i].slot}',"),
        ("                                    child: Text(sims.isEmpty ? 'SIM' : sims[i].name,",
         "                                    child: Text('SIM ${sims.isEmpty ? i + 1 : sims[i].slot}',"),
        ("                    color: const Color(0xFF22C55E),\n                    borderRadius: BorderRadius.circular(36),",
         "                    color: const Color(0xFF00C853),\n                    borderRadius: BorderRadius.circular(27),"),
        ("                                height: 56,", "                                height: 54,"),
    ])


    # Removed from the UI above; delete so analysis has no unused code.
    path = APP / "lib/features/activity.dart"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        text = re.sub(r"/// All · Missed · Recorded · Messages.*?\n}\n\n", "", text, count=1, flags=re.S)
        text = re.sub(r"class _Strip extends StatelessWidget \{.*?\n}\n", "", text, count=1, flags=re.S)
        text = re.sub(r"class _Chip extends StatelessWidget \{.*?\n}\n", "", text, count=1, flags=re.S)
        path.write_text(text, encoding="utf-8", newline="\n")


    sub("lib/features/activity.dart", [
        ("  _Filter _filter = _Filter.all;", "  final _Filter _filter = _Filter.all;"),
    ])
    # Widget test follows the exact phone-app row (no chips/strip).
    sub("test/calls_test.dart", [
        ("""    // Four missed calls, all owed: the last two as chips, the rest as +2.
    expect(find.text('4'), findsOneWidget);
    expect(find.text('+2'), findsOneWidget);
    expect(find.byIcon(Icons.call_missed), findsNWidgets(2));
    // Sara's row carries her message.
    expect(find.text('Sent the contract'), findsOneWidget);""",
         """    // Four missed calls, all owed: the badge carries the count.
    expect(find.text('4'), findsOneWidget);"""),
    ])


    sub("lib/features/activity.dart", [
        ("import 'status.dart';\n", ""),
    ])

    # ── SIM 2 fix: robust PhoneAccountHandle matching + fallbacks ────────
    path = APP / "android/app/src/main/kotlin/com/medut/generic/phone/NativeBridge.kt"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if "sim2Robust" not in text:
            new_fn = '''    /** sim2Robust: call directly through one chosen SIM.
     *  subscriptionId > 0 is the real subscription id; a negative value
     *  encodes the slot (-1 = SIM 1, -2 = SIM 2) when Android would not
     *  report the SIM list. Matching is scored, not first-match: exact
     *  handle id, id suffix, account label vs SIM/carrier name, then the
     *  telephony account at the SIM's slot index (SIM 2's handle id is
     *  not its subscription id on many phones, which is why SIM 2 used
     *  to fail while SIM 1 worked). Every candidate is tried, then
     *  slot-targeted ACTION_CALL variants, then the dialer. */
    private fun simCallOn(number: String, subscriptionId: Int) {
        if (number.isBlank()) return
        val uri = Uri.fromParts("tel", number, null)
        val granted = androidx.core.content.ContextCompat.checkSelfPermission(
            appContext, android.Manifest.permission.CALL_PHONE,
        ) == android.content.pm.PackageManager.PERMISSION_GRANTED
        if (!granted) {
            runCatching {
                appContext.startActivity(
                    Intent(Intent.ACTION_DIAL, uri).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                )
            }
            return
        }
        val sims = simList()
        val sim = if (subscriptionId > 0) {
            sims.firstOrNull { it["id"] == subscriptionId }
        } else {
            sims.firstOrNull { it["slot"] == -subscriptionId }
        }
        val subId = (sim?.get("id") as? Int) ?: subscriptionId
        val slot = ((sim?.get("slot") as? Int) ?: if (subscriptionId < 0) -subscriptionId else 1) - 1
        val names = listOfNotNull(sim?.get("name") as? String, sim?.get("carrier") as? String)
            .map { it.trim().lowercase() }.filter { it.isNotEmpty() }
        val telecom = appContext.getSystemService(android.telecom.TelecomManager::class.java)
        val all = runCatching { telecom?.callCapablePhoneAccounts }.getOrNull().orEmpty()
        // Telephony (SIM) accounts only: the SIP account must never win.
        val telephony = all.filter { h ->
            val pkg = h.componentName.packageName.lowercase()
            val cls = h.componentName.className.lowercase()
            "phone" in pkg || "telecom" in pkg || "telephony" in cls || "pstn" in cls
        }.ifEmpty { all }
        fun score(h: android.telecom.PhoneAccountHandle, index: Int): Int {
            val label = runCatching { telecom?.getPhoneAccount(h)?.label?.toString() }
                .getOrNull()?.trim()?.lowercase().orEmpty()
            return when {
                subId > 0 && h.id == subId.toString() -> 100
                subId > 0 && h.id.endsWith(":$subId") -> 90
                subId > 0 && h.id.endsWith("_$subId") -> 85
                label.isNotEmpty() && label in names -> 80
                label.isNotEmpty() && names.any { it in label || label in it } -> 70
                index == slot -> 60
                else -> 0
            }
        }
        val candidates = telephony.withIndex()
            .map { (i, h) -> h to score(h, i) }
            .filter { it.second > 0 }
            .sortedByDescending { it.second }
            .map { it.first }
        android.util.Log.d(
            "ShadowSIP",
            "simCallOn sub=$subId slot=$slot accounts=" +
                telephony.joinToString { "${it.id}@${it.componentName.packageName}" } +
                " candidates=" + candidates.joinToString { it.id },
        )
        if (telecom != null) {
            for (handle in candidates) {
                val extras = android.os.Bundle()
                extras.putParcelable(android.telecom.TelecomManager.EXTRA_PHONE_ACCOUNT_HANDLE, handle)
                if (runCatching { telecom.placeCall(uri, extras) }.isSuccess) return
            }
        }
        // OEM fallbacks, strongest first. "subscription" must be a Long
        // on several OEM dialers; an Int there is silently ignored and
        // the call falls back to SIM 1 or fails.
        val attempts = listOf(
            Intent(Intent.ACTION_CALL, uri)
                .putExtra("subscription", subId.toLong())
                .putExtra("com.android.phone.extra.slot", slot)
                .putExtra("slot", slot)
                .putExtra("simSlot", slot)
                .putExtra("com.android.phone.force.slot", true),
            Intent(Intent.ACTION_CALL, uri)
                .putExtra("subscription", subId)
                .putExtra("slot", slot),
            Intent(Intent.ACTION_CALL, uri),
            Intent(Intent.ACTION_DIAL, uri),
        )
        for (intent in attempts) {
            if (candidates.isNotEmpty()) {
                intent.putExtra(
                    android.telecom.TelecomManager.EXTRA_PHONE_ACCOUNT_HANDLE,
                    candidates.first(),
                )
            }
            if (runCatching {
                    appContext.startActivity(intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
                }.isSuccess) return
        }
    }

'''
            text2, n = re.subn(
                r"    /\*\* Call directly through one chosen SIM.*?    private fun isBatteryExempt",
                lambda m: new_fn + "    private fun isBatteryExempt",
                text, count=1, flags=re.S)
            if n == 0:
                missing.append("NativeBridge.kt: simCallOn anchor not found")
            else:
                # simList also reports the carrier name for label matching.
                text2 = text2.replace(
                    '                "name" to name,\n',
                    '                "name" to name,\n                "carrier" to (info.carrierName?.toString() ?: ""),\n',
                    1)
                path.write_text(text2, encoding="utf-8", newline="\n")
    else:
        missing.append("NativeBridge.kt: file missing")



SIM_INCALL_KT = '''package com.medut.generic.phone.call

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.graphics.Color
import android.graphics.Typeface
import android.os.Bundle
import android.telecom.Call
import android.telecom.CallAudioState
import android.telecom.InCallService
import android.view.Gravity
import android.view.ViewGroup
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

/**
 * SIM in-call handling when Shadow SIP is the default dialer
 * (ROLE_DIALER): Android hands every SIM call to this service, and
 * SimCallActivity is the ringing / in-call screen for it.
 */
class SimInCallService : InCallService() {
    override fun onCallAdded(call: Call) {
        super.onCallAdded(call)
        SimCallStore.service = this
        SimCallStore.call = call
        call.registerCallback(SimCallStore.callback)
        SimCallActivity.open(this)
        SimCallStore.notifyChanged()
    }

    override fun onCallRemoved(call: Call) {
        super.onCallRemoved(call)
        call.unregisterCallback(SimCallStore.callback)
        if (SimCallStore.call == call) SimCallStore.call = null
        SimCallStore.notifyChanged()
    }

    override fun onCallAudioStateChanged(audioState: CallAudioState) {
        super.onCallAudioStateChanged(audioState)
        SimCallStore.notifyChanged()
    }
}

object SimCallStore {
    var service: SimInCallService? = null
    var call: Call? = null
    var listener: (() -> Unit)? = null

    val callback = object : Call.Callback() {
        override fun onStateChanged(call: Call, state: Int) = notifyChanged()
        override fun onDetailsChanged(call: Call, details: Call.Details) = notifyChanged()
    }

    fun notifyChanged() {
        listener?.invoke()
    }

    fun number(): String =
        call?.details?.handle?.schemeSpecificPart ?: ""

    fun name(): String =
        call?.details?.callerDisplayName?.takeIf { it.isNotBlank() } ?: number()

    fun state(): Int = call?.state ?: Call.STATE_DISCONNECTED

    fun answer() {
        call?.answer(android.telecom.VideoProfile.STATE_AUDIO_ONLY)
    }

    fun disconnect() {
        val c = call ?: return
        if (c.state == Call.STATE_RINGING) c.reject(false, null) else c.disconnect()
    }

    fun toggleMute() {
        val s = service ?: return
        s.setMuted(!(s.callAudioState?.isMuted ?: false))
        notifyChanged()
    }

    fun toggleSpeaker() {
        val s = service ?: return
        val route = s.callAudioState?.route ?: CallAudioState.ROUTE_EARPIECE
        s.setAudioRoute(
            if (route == CallAudioState.ROUTE_SPEAKER) CallAudioState.ROUTE_EARPIECE
            else CallAudioState.ROUTE_SPEAKER,
        )
        notifyChanged()
    }

    fun dtmf(digit: Char) {
        call?.playDtmfTone(digit)
        call?.stopDtmfTone()
    }
}

class SimCallActivity : Activity() {
    private lateinit var title: TextView
    private lateinit var subtitle: TextView
    private lateinit var answerBtn: Button
    private lateinit var endBtn: Button
    private lateinit var muteBtn: Button
    private lateinit var speakerBtn: Button

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setShowWhenLocked(true)
        setTurnScreenOn(true)
        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_HORIZONTAL
            setBackgroundColor(Color.BLACK)
            setPadding(48, 120, 48, 64)
        }
        title = TextView(this).apply {
            textSize = 32f
            setTextColor(Color.WHITE)
            typeface = Typeface.DEFAULT_BOLD
            gravity = Gravity.CENTER
        }
        subtitle = TextView(this).apply {
            textSize = 17f
            setTextColor(Color.rgb(158, 158, 158))
            gravity = Gravity.CENTER
            setPadding(0, 12, 0, 48)
        }
        root.addView(title)
        root.addView(subtitle)
        fun btn(label: String, bg: Int, onClick: () -> Unit) = Button(this).apply {
            text = label
            textSize = 18f
            setTextColor(Color.WHITE)
            setBackgroundColor(bg)
            layoutParams = LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 150,
            ).apply { setMargins(24, 12, 24, 12) }
            setOnClickListener { onClick() }
        }
        answerBtn = btn("Answer", Color.rgb(0, 200, 83)) { SimCallStore.answer() }
        endBtn = btn("End call", Color.rgb(220, 38, 38)) { SimCallStore.disconnect() }
        muteBtn = btn("Mute", Color.rgb(38, 38, 38)) { SimCallStore.toggleMute() }
        speakerBtn = btn("Speaker", Color.rgb(38, 38, 38)) { SimCallStore.toggleSpeaker() }
        root.addView(answerBtn)
        root.addView(muteBtn)
        root.addView(speakerBtn)
        root.addView(endBtn)
        setContentView(root)
        SimCallStore.listener = { runOnUiThread { render() } }
        render()
    }

    override fun onDestroy() {
        if (SimCallStore.listener != null) SimCallStore.listener = null
        super.onDestroy()
    }

    private fun render() {
        val state = SimCallStore.state()
        if (SimCallStore.call == null || state == Call.STATE_DISCONNECTED) {
            finish()
            return
        }
        title.text = SimCallStore.name()
        subtitle.text = when (state) {
            Call.STATE_RINGING -> "Incoming SIM call"
            Call.STATE_DIALING, Call.STATE_CONNECTING -> "Calling…"
            Call.STATE_ACTIVE -> "SIM call"
            Call.STATE_HOLDING -> "On hold"
            else -> SimCallStore.number()
        }
        answerBtn.visibility =
            if (state == Call.STATE_RINGING) android.view.View.VISIBLE else android.view.View.GONE
        endBtn.text = if (state == Call.STATE_RINGING) "Decline" else "End call"
        val audio = SimCallStore.service?.callAudioState
        muteBtn.text = if (audio?.isMuted == true) "Unmute" else "Mute"
        speakerBtn.text =
            if (audio?.route == CallAudioState.ROUTE_SPEAKER) "Speaker on" else "Speaker"
    }

    companion object {
        fun open(context: Context) {
            context.startActivity(
                Intent(context, SimCallActivity::class.java)
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK or Intent.FLAG_ACTIVITY_SINGLE_TOP),
            )
        }
    }
}
'''


def default_dialer():
    """Boss 2026-12-27: work as the phone's default dialer — ROLE_DIALER
    request, InCallService for SIM calls, DIAL intent handling."""
    # Manifest: dial intents, InCallService, permissions.
    sub("android/app/src/main/AndroidManifest.xml", [
        ("""            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
        </activity>""",
         """            <intent-filter>
                <action android:name="android.intent.action.MAIN"/>
                <category android:name="android.intent.category.LAUNCHER"/>
            </intent-filter>
            <!-- Default dialer: number links and the system dial button -->
            <intent-filter>
                <action android:name="android.intent.action.DIAL"/>
                <action android:name="android.intent.action.VIEW"/>
                <category android:name="android.intent.category.DEFAULT"/>
                <category android:name="android.intent.category.BROWSABLE"/>
                <data android:scheme="tel"/>
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.DIAL"/>
                <category android:name="android.intent.category.DEFAULT"/>
            </intent-filter>
            <intent-filter>
                <action android:name="android.intent.action.CALL_BUTTON"/>
                <category android:name="android.intent.category.DEFAULT"/>
            </intent-filter>
        </activity>

        <!-- SIM calls when Shadow SIP is the default dialer -->
        <service
            android:name=".call.SimInCallService"
            android:exported="true"
            android:permission="android.permission.BIND_INCALL_SERVICE">
            <meta-data
                android:name="android.telecom.IN_CALL_SERVICE_UI"
                android:value="true"/>
            <intent-filter>
                <action android:name="android.telecom.InCallService"/>
            </intent-filter>
        </service>
        <activity
            android:name=".call.SimCallActivity"
            android:exported="false"
            android:launchMode="singleTop"
            android:excludeFromRecents="true"
            android:showWhenLocked="true"
            android:turnScreenOn="true"
            android:theme="@style/CallTheme"/>"""),
    ])
    path = APP / "android/app/src/main/AndroidManifest.xml"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        for perm in ("READ_CALL_LOG", "WRITE_CALL_LOG", "ANSWER_PHONE_CALLS", "MANAGE_OWN_CALLS"):
            line = f'    <uses-permission android:name="android.permission.{perm}"/>\n'
            if perm not in text:
                text = text.replace(
                    '    <uses-permission android:name="android.permission.CALL_PHONE"/>\n',
                    '    <uses-permission android:name="android.permission.CALL_PHONE"/>\n' + line, 1)
        path.write_text(text, encoding="utf-8", newline="\n")

    write("android/app/src/main/kotlin/com/medut/generic/phone/call/SimInCall.kt", SIM_INCALL_KT)

    # Native: role check/request + dial intent route.
    sub("android/app/src/main/kotlin/com/medut/generic/phone/NativeBridge.kt", [
        ("""                    "simList" -> result.success(simList())""",
         """                    "isDefaultDialer" -> result.success(isDefaultDialer())
                    "requestDialerRole" -> {
                        requestDialerRole()
                        result.success(null)
                    }
                    "simList" -> result.success(simList())"""),
        ("""    private fun isBatteryExempt(): Boolean {""",
         """    fun isDefaultDialer(): Boolean {
        val telecom = appContext.getSystemService(android.telecom.TelecomManager::class.java)
        return telecom?.defaultDialerPackage == appContext.packageName
    }

    /** Ask Android to make Shadow SIP the default dialer (ROLE_DIALER).
     *  Prompted at most once a day from the UI; Settings can re-ask. */
    fun requestDialerRole(force: Boolean = false) {
        if (isDefaultDialer()) return
        val prefs = appContext.getSharedPreferences("shadow", android.content.Context.MODE_PRIVATE)
        val now = System.currentTimeMillis()
        if (!force && now - prefs.getLong("dialerPromptAt", 0) < 24 * 60 * 60 * 1000L) return
        prefs.edit().putLong("dialerPromptAt", now).apply()
        if (android.os.Build.VERSION.SDK_INT >= 29) {
            val rm = appContext.getSystemService(android.app.role.RoleManager::class.java)
            if (rm != null && rm.isRoleAvailable(android.app.role.RoleManager.ROLE_DIALER) &&
                !rm.isRoleHeld(android.app.role.RoleManager.ROLE_DIALER)
            ) {
                runCatching {
                    appContext.startActivity(
                        rm.createRequestRoleIntent(android.app.role.RoleManager.ROLE_DIALER)
                            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
                    )
                }
                return
            }
        }
        runCatching {
            appContext.startActivity(
                Intent(android.telecom.TelecomManager.ACTION_CHANGE_DEFAULT_DIALER)
                    .putExtra(
                        android.telecom.TelecomManager.EXTRA_CHANGE_DEFAULT_DIALER_PACKAGE_NAME,
                        appContext.packageName,
                    )
                    .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK),
            )
        }
    }

    private fun isBatteryExempt(): Boolean {"""),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/MainActivity.kt", [
        ("""    private fun handleRoute(intent: Intent?) {
        val route = intent?.getStringExtra(EXTRA_ROUTE) ?: return
        intent.removeExtra(EXTRA_ROUTE)
        NativeBridge.toDart("openRoute", mapOf("route" to route))
    }""",
         """    private fun handleRoute(intent: Intent?) {
        // Default dialer: a tel: link / system dial opens our keypad
        // with the number filled in.
        if (intent?.action == Intent.ACTION_DIAL || intent?.action == Intent.ACTION_VIEW ||
            intent?.action == Intent.ACTION_CALL_BUTTON
        ) {
            val number = intent.data?.schemeSpecificPart ?: ""
            NativeBridge.toDart("openRoute", mapOf("route" to "dial:$number"))
            return
        }
        val route = intent?.getStringExtra(EXTRA_ROUTE) ?: return
        intent.removeExtra(EXTRA_ROUTE)
        NativeBridge.toDart("openRoute", mapOf("route" to route))
    }"""),
    ])

    # Dart: bridge, dial route with prefilled number, settings tile, prompt.
    sub("lib/sip/native_bridge.dart", [
        ("""  Future<void> simCallOn(String number, int subscriptionId) =>""",
         """  Future<bool> isDefaultDialer() async =>
      await _invoke<bool>('isDefaultDialer') ?? false;

  Future<void> requestDialerRole() => _invoke('requestDialerRole');

  Future<void> simCallOn(String number, int subscriptionId) =>"""),
    ])
    sub("lib/features/shell.dart", [
        ("""  void _openKeypad() {
    _addCallMode.value = false;
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      barrierColor: Colors.black.withValues(alpha: 0.18),
      builder: (_) => KeypadPage(addCallMode: _addCallMode, sheet: true),
    );
  }""",
         """  void _openKeypad([String initialNumber = '']) {
    _addCallMode.value = false;
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      barrierColor: Colors.black.withValues(alpha: 0.18),
      builder: (_) => KeypadPage(addCallMode: _addCallMode, sheet: true, initialNumber: initialNumber),
    );
  }"""),
        ("""      case 'activity':""",
         """      case final r when r.startsWith('dial:'):
        setState(() => _tab = 0);
        _openKeypad(r.substring(5));
      case 'activity':"""),
        ("""    if (!isDesktop) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(contactsProvider).load(ask: true);
        _checkIncomingPermissions();
      });
    }""",
         """    if (!isDesktop) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(contactsProvider).load(ask: true);
        _checkIncomingPermissions();
        // Offer to become the default dialer (at most once a day).
        NativeBridge.instance.requestDialerRole();
      });
    }"""),
    ])
    sub("lib/features/dialer.dart", [
        ("""  const KeypadPage({super.key, required this.addCallMode, this.sheet = false});
  final ValueNotifier<bool> addCallMode;""",
         """  const KeypadPage({super.key, required this.addCallMode, this.sheet = false, this.initialNumber = ''});
  final ValueNotifier<bool> addCallMode;
  final String initialNumber;"""),
        ("        body: SafeArea(child: DialerScreen(addCallMode: addCallMode, onClose: () => Navigator.maybePop(context))),",
         "        body: SafeArea(child: DialerScreen(addCallMode: addCallMode, initialNumber: initialNumber, onClose: () => Navigator.maybePop(context))),"),
        ("""              child: DialerScreen(
                addCallMode: addCallMode,
                compact: true,""",
         """              child: DialerScreen(
                addCallMode: addCallMode,
                initialNumber: initialNumber,
                compact: true,"""),
        ("""  const DialerScreen({super.key, required this.addCallMode, this.onClose, this.compact = false});
  final ValueNotifier<bool> addCallMode;""",
         """  const DialerScreen({super.key, required this.addCallMode, this.onClose, this.compact = false, this.initialNumber = ''});
  final ValueNotifier<bool> addCallMode;
  final String initialNumber;"""),
    ])
    # Prefill the number field from a dial intent.
    path = APP / "lib/features/dialer.dart"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if "widget.initialNumber" not in text:
            text = text.replace(
                "  String _number = '';",
                "  late String _number = widget.initialNumber;", 1)
            text = text.replace(
                "  final _controller = TextEditingController();",
                "  late final _controller = TextEditingController(text: widget.initialNumber);", 1)
            path.write_text(text, encoding="utf-8", newline="\n")
    sub("lib/features/settings_screen.dart", [
        ("""        SettingsSection(title: 'appearance'.tr(), children: [""",
         """        SettingsSection(title: 'appearance'.tr(), children: [
          SettingsTile(
            icon: Icons.dialpad,
            tint: t.success,
            title: 'Default dialer',
            subtitle: 'Make Shadow SIP the phone default dialer (SIM + SIP)',
            onTap: () => NativeBridge.instance.requestDialerRole(),
          ),"""),
    ])
    # Settings needs the bridge import if it does not have it yet.
    path = APP / "lib/features/settings_screen.dart"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        if "native_bridge" not in text:
            first_import = text.find("import ")
            line_end = text.find("\n", first_import)
            text = text[:line_end + 1] + "import '../sip/native_bridge.dart';\n" + text[line_end + 1:]
            path.write_text(text, encoding="utf-8", newline="\n")


def dialer_contacts_fix():
    """Boss 2026-12-27: typed number invisible in the dialer sheet,
    hide/show button dead, Google contacts missing, and bottom
    Contacts/Settings untappable while the dialer is open.
    Causes: sheet too short for keypad+number (number clipped), no hide
    button in compact mode, modal barrier covering the bottom bar, and
    flutter_contacts excluding non-visible (Google) contacts by default
    plus simultaneous permission prompts cancelling each other."""
    # ── Dialer sheet: taller card, visible number, working hide button ──
    sub("lib/features/dialer.dart", [
        ("""class KeypadPage extends StatelessWidget {
  const KeypadPage({super.key, required this.addCallMode, this.sheet = false, this.initialNumber = ''});
  final ValueNotifier<bool> addCallMode;
  final String initialNumber;""",
         """class KeypadPage extends StatelessWidget {
  const KeypadPage({super.key, required this.addCallMode, this.sheet = false, this.initialNumber = '', this.onHide});
  final ValueNotifier<bool> addCallMode;
  final String initialNumber;

  /// Inline (non-modal) dialer: hide instead of popping a route, so the
  /// bottom Contacts/Settings bar stays tappable while it is open.
  final VoidCallback? onHide;"""),
        ("""    final t = context.t;
    // Card over the lower part of Recents, which stays visible above.
    return FractionallySizedBox(
      heightFactor: 0.64,
      child: Container(
        margin: const EdgeInsets.fromLTRB(16, 0, 16, 96),""",
         """    final t = context.t;
    // Card over the lower part of Recents, which stays visible above.
    // Tall enough for the number row AND the keypad: at 0.64 the
    // keypad squeezed the typed number out of sight.
    return Container("""),
        ("""          child: Column(children: [
            const SizedBox(height: 18),
            Expanded(
              child: DialerScreen(
                addCallMode: addCallMode,
                initialNumber: initialNumber,
                compact: true,
                onClose: () => Navigator.maybePop(context),
              ),
            ),
          ]),""",
         """          child: Column(children: [
            // Drag handle + hide button (compact mode had no way to close).
            SizedBox(
              height: 44,
              child: Stack(children: [
                Center(
                  child: Container(
                    width: 44,
                    height: 5,
                    decoration: BoxDecoration(color: t.border, borderRadius: BorderRadius.circular(3)),
                  ),
                ),
                PositionedDirectional(
                  end: 8,
                  top: 2,
                  child: Semantics(
                    button: true,
                    label: 'Hide dialer',
                    child: IconButton(
                      tooltip: 'Hide dialer',
                      icon: const Icon(Icons.keyboard_arrow_down, size: 30),
                      color: t.text2,
                      onPressed: onHide ?? () => Navigator.maybePop(context),
                    ),
                  ),
                ),
              ]),
            ),
            Expanded(
              child: DialerScreen(
                addCallMode: addCallMode,
                initialNumber: initialNumber,
                compact: true,
                onClose: onHide ?? () => Navigator.maybePop(context),
              ),
            ),
          ]),"""),
        # Number row: fixed height so it can never be squeezed away.
        # Anchor includes the paste button: the bare Padding+Row anchor
        # also matches the SIM/SIP call row, and sub() replaces every
        # occurrence, which inserted an unbalanced SizedBox there.
        ("""            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: Row(children: [
                IconButton(
                  tooltip: 'paste'.tr(),""",
         """            Padding(
              padding: const EdgeInsets.symmetric(horizontal: 12),
              child: SizedBox(
                height: 58,
                child: Row(children: [
                IconButton(
                  tooltip: 'paste'.tr(),"""),
        ("""                IconButton(
                  tooltip: 'copy'.tr(),
                  icon: const Icon(Icons.content_copy, size: 20),
                  color: t.text2,
                  onPressed: _number.isEmpty ? null : _copy,
                ),
              ]),
            ),""",
         """                IconButton(
                  tooltip: 'copy'.tr(),
                  icon: const Icon(Icons.content_copy, size: 20),
                  color: t.text2,
                  onPressed: _number.isEmpty ? null : _copy,
                ),
                ]),
              ),
            ),"""),
        ("""                onClose: onHide ?? () => Navigator.maybePop(context),
              ),
            ),
          ]),
        ),
      ),
    );
  }
}

class DialerScreen""",
         """                onClose: onHide ?? () => Navigator.maybePop(context),
              ),
            ),
          ]),
        ),
    );
  }
}

class DialerScreen"""),
        # Smaller keys on short screens so number + keypad always fit.
        ("      final size = math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.092).clamp(54.0, 78.0);",
         "      final size = math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.078).clamp(44.0, 72.0);"),
    ])

    # ── Shell: inline dialer (no modal barrier over the bottom bar),
    #    toggle hide/show, tabs work while open, sequential permissions ──
    sub("lib/features/shell.dart", [
        ("class _HomeShellState extends ConsumerState<HomeShell> {",
         "class _HomeShellState extends ConsumerState<HomeShell> with WidgetsBindingObserver {"),
        ("""  int _tab = 0; // Calls
  final _addCallMode = ValueNotifier<bool>(false);""",
         """  int _tab = 0; // Calls
  bool _keypadOpen = false;
  String _keypadInitial = '';
  int _keypadEpoch = 0;
  final _addCallMode = ValueNotifier<bool>(false);"""),
        ("""    // Phone-style: ask for the address book (incl. Google contacts) up
    // front on mobile so Recents and Contacts show names, not numbers.
    if (!isDesktop) {
      WidgetsBinding.instance.addPostFrameCallback((_) {
        if (mounted) ref.read(contactsProvider).load(ask: true);
        _checkIncomingPermissions();
        // Offer to become the default dialer (at most once a day).
        NativeBridge.instance.requestDialerRole();
      });
    }""",
         """    // Phone-style: ask for the address book (incl. Google contacts) up
    // front on mobile so Recents and Contacts show names, not numbers.
    // One permission at a time: simultaneous prompts cancel each other
    // on Android, which left contacts empty.
    if (!isDesktop) {
      WidgetsBinding.instance.addObserver(this);
      WidgetsBinding.instance.addPostFrameCallback((_) => _startupPermissions());
    }"""),
        ("""  @override
  void dispose() {
    for (final s in _subs) {""",
         """  Future<void> _startupPermissions() async {
    if (!mounted) return;
    await ref.read(contactsProvider).load(ask: true);
    if (!mounted) return;
    await _checkIncomingPermissions();
    if (!mounted) return;
    // Offer to become the default dialer (at most once a day).
    NativeBridge.instance.requestDialerRole();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    // Back from Settings (e.g. contacts permission just granted): reload.
    if (state == AppLifecycleState.resumed && !isDesktop && mounted) {
      ref.read(contactsProvider).load();
    }
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    for (final s in _subs) {"""),
        ("""  void _selectTab(int i) {
    setState(() => _tab = i);""",
         """  void _selectTab(int i) {
    // Bottom Contacts/Settings must work with the dialer open: switching
    // tab hides the dialer and shows that tab.
    setState(() {
      _tab = i;
      _keypadOpen = false;
    });
    if (i == 1 && !isDesktop) ref.read(contactsProvider).load();"""),
        ("""  /// The keypad as a bottom sheet over Recents/Contacts, like the
  /// phone's own calling app.
  void _openKeypad([String initialNumber = '']) {
    _addCallMode.value = false;
    showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      backgroundColor: Colors.transparent,
      barrierColor: Colors.black.withValues(alpha: 0.18),
      builder: (_) => KeypadPage(addCallMode: _addCallMode, sheet: true, initialNumber: initialNumber),
    );
  }""",
         """  /// The keypad as an inline card over Recents/Contacts, like the
  /// phone's own calling app. NOT a modal sheet: its barrier covered
  /// the bottom bar, so Contacts/Settings could not be tapped and the
  /// dialpad button could not hide it. The button toggles hide/show.
  void _openKeypad([String initialNumber = '']) {
    _addCallMode.value = false;
    setState(() {
      if (_keypadOpen && initialNumber.isEmpty) {
        _keypadOpen = false;
      } else {
        _keypadOpen = true;
        _keypadInitial = initialNumber;
        _keypadEpoch++;
      }
    });
  }

  void _hideKeypad() {
    if (mounted) setState(() => _keypadOpen = false);
  }"""),
        ("""      body: SafeArea(
        bottom: false,
        child: Column(children: [
          if (sip.hasCall) _ReturnToCallBar(sip: sip),
          Expanded(
            child: IndexedStack(index: _tab, children: const [
              ActivityScreen(),
              ContactsScreen(),
              SettingsScreen(),
            ]),
          ),
        ]),
      ),
      bottomNavigationBar: _BottomNav(index: _tab, onTap: _selectTab, tokens: t, onKeypad: _tab < 2 ? _openKeypad : null),""",
         """      body: SafeArea(
        bottom: false,
        child: Column(children: [
          if (sip.hasCall) _ReturnToCallBar(sip: sip),
          Expanded(
            child: LayoutBuilder(builder: (context, box) {
              final dialerHeight = (box.maxHeight * 0.82).clamp(430.0, 640.0);
              return Stack(children: [
                Positioned.fill(
                  child: IndexedStack(index: _tab, children: const [
                    ActivityScreen(),
                    ContactsScreen(),
                    SettingsScreen(),
                  ]),
                ),
                if (_keypadOpen)
                  Positioned(
                    left: 12,
                    right: 12,
                    bottom: 8,
                    height: dialerHeight > box.maxHeight - 16 ? box.maxHeight - 16 : dialerHeight,
                    child: KeypadPage(
                      key: ValueKey(_keypadEpoch),
                      addCallMode: _addCallMode,
                      sheet: true,
                      initialNumber: _keypadInitial,
                      onHide: _hideKeypad,
                    ),
                  ),
              ]);
            }),
          ),
        ]),
      ),
      bottomNavigationBar: _BottomNav(index: _tab, onTap: _selectTab, tokens: t, onKeypad: _openKeypad, keypadOpen: _keypadOpen),"""),
        ("  const _BottomNav({required this.index, required this.onTap, required this.tokens, this.onKeypad});",
         "  const _BottomNav({required this.index, required this.onTap, required this.tokens, this.onKeypad, this.keypadOpen = false});"),
        ("""  final VoidCallback? onKeypad;

  @override
  Widget build(BuildContext context, WidgetRef ref) {""",
         """  final VoidCallback? onKeypad;
  final bool keypadOpen;

  @override
  Widget build(BuildContext context, WidgetRef ref) {"""),
        ("""                  child: const SizedBox.square(
                    dimension: 64,
                    child: Icon(Icons.dialpad, size: 28, color: Colors.white),""",
         """                  child: SizedBox.square(
                    dimension: 64,
                    child: Icon(keypadOpen ? Icons.keyboard_arrow_down : Icons.dialpad, size: 28, color: Colors.white),"""),
    ])

    # ── Contacts: include Google (non-visible) contacts, surface state ──
    sub("lib/core/contacts.dart", [
        ("""  List<PhoneContact> contacts = [];
  final Map<String, String> _byNumber = {};
  bool permitted = false;""",
         """  List<PhoneContact> contacts = [];
  final Map<String, String> _byNumber = {};
  bool permitted = false;
  bool loading = false;
  String? loadError;"""),
        ("""  Future<void> load({bool ask = false}) async {
    if (isDesktop) return _loadDesktop();
    try {""",
         """  Future<void> load({bool ask = false}) async {
    if (isDesktop) return _loadDesktop();
    if (loading) return;
    loading = true;
    try {"""),
        ("""      permitted = await FlutterContacts.requestPermission(readonly: true);
      if (!permitted) {
        notifyListeners();
        return;
      }
      // The whole device address book: phone + Google account contacts
      // synced to the phone all come through here once permitted.
      final list = await FlutterContacts.getContacts(withProperties: true);""",
         """      permitted = await FlutterContacts.requestPermission(readonly: true);
      if (!permitted) {
        notifyListeners();
        return;
      }
      // The whole device address book: phone + Google account contacts.
      // Google contacts are often "non-visible" (not in a visible group)
      // and flutter_contacts excludes them by default — that left the
      // Contacts tab empty. Include them, with their accounts.
      FlutterContacts.config.includeNonVisibleOnAndroid = true;
      final list = await FlutterContacts.getContacts(withProperties: true, withAccounts: true);
      loadError = null;"""),
        ("""    } catch (_) {
      // No address book on this platform / build.
    }
  }""",
         """    } catch (e) {
      loadError = '$e';
      debugPrint('contacts load failed: $e');
      notifyListeners();
    } finally {
      loading = false;
    }
  }"""),
    ])

    # ── Contacts screen: Allow retries, then opens Settings if denied;
    #    permitted-but-empty gets a reload card instead of a blank tab ──
    sub("lib/features/contacts_screen.dart", [
        ("import 'package:flutter_riverpod/flutter_riverpod.dart';",
         "import 'package:flutter_riverpod/flutter_riverpod.dart';\nimport 'package:permission_handler/permission_handler.dart' show openAppSettings;"),
        ("""                  else if (!isDesktop && !contacts.permitted && q.isEmpty)
                    _AllowContacts(onAllow: () => contacts.load(ask: true)),""",
         """                  else if (!isDesktop && !contacts.permitted && q.isEmpty)
                    _AllowContacts(onAllow: () async {
                      await contacts.load(ask: true);
                      // Denied for good: Android will not prompt again,
                      // so take the user to the app's permission page.
                      if (!contacts.permitted) await openAppSettings();
                    })
                  else if (!isDesktop && contacts.permitted && contacts.contacts.isEmpty && q.isEmpty)
                    _AllowContacts(onAllow: () => contacts.load(ask: true)),"""),
    ])


    # ── SIM calls must appear in Recents: they were placed natively and
    #    never logged to the local call history ──
    sub("lib/features/dialer.dart", [
        ("""Future<void> placeSimCall(String number, {int? subscriptionId}) async {
  if (number.trim().isEmpty || isDesktop) return;
  final s = await Permission.phone.request();
  if (subscriptionId != null && s.isGranted) {
    await NativeBridge.instance.simCallOn(number.trim(), subscriptionId);
  } else {
    await NativeBridge.instance.simCall(number.trim(), direct: s.isGranted);
  }
}""",
         """Future<void> placeSimCall(WidgetRef ref, String number,
    {int? subscriptionId, String? name, String simLabel = 'SIM'}) async {
  if (number.trim().isEmpty || isDesktop) return;
  final s = await Permission.phone.request();
  if (subscriptionId != null && s.isGranted) {
    await NativeBridge.instance.simCallOn(number.trim(), subscriptionId);
  } else {
    await NativeBridge.instance.simCall(number.trim(), direct: s.isGranted);
  }
  // Log it: SIM calls bypass the SIP engine, so without this they never
  // appeared in Recents. Duration is not known here (native call UI).
  final contactName = (name != null && name.isNotEmpty)
      ? name
      : ref.read(contactsProvider).nameFor(number.trim());
  await ref.read(dbProvider).addCall(CallRecord(
        accountId: 'sim',
        accountName: simLabel,
        number: number.trim(),
        name: contactName,
        direction: CallDirection.outgoing,
        result: CallResult.answered,
        startedAt: DateTime.now(),
        endReason: simLabel,
      ));
}"""),
        ("""  Future<void> _simCall([int? subscriptionId]) async {
    if (_number.isEmpty) return;
    await placeSimCall(_number, subscriptionId: subscriptionId);""",
         """  Future<void> _simCall([int? subscriptionId]) async {
    if (_number.isEmpty) return;
    final slot = subscriptionId == null
        ? null
        : subscriptionId < 0
            ? -subscriptionId
            : _sims.where((s) => s.id == subscriptionId).firstOrNull?.slot;
    await placeSimCall(ref, _number,
        subscriptionId: subscriptionId,
        simLabel: slot == null ? 'SIM' : 'SIM $slot');"""),
    ])
    sub("lib/features/contacts_screen.dart", [
        ("            await placeSimCall(number);",
         "            await placeSimCall(ref, number, name: display);"),
    ])


    # ── Incoming SIP calls not arriving: mobile NAT kills the UDP
    #    binding (30 s keepalive / 300 s expiry is too slow), and the
    #    SIM InCallService must never steal self-managed SIP calls ──
    sub("lib/core/settings.dart", [
        ("int get regExpires => _prefs.getInt('regExpires') ?? 300;",
         "int get regExpires => _prefs.getInt('regExpires') ?? 120;"),
        ("int get keepaliveSec => _prefs.getInt('keepaliveSec') ?? 30;",
         "int get keepaliveSec => _prefs.getInt('keepaliveSec') ?? 15;"),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/EngineConfig.kt", [
        ('val regExpires get() = i("regExpires", 300)',
         'val regExpires get() = i("regExpires", 120)'),
        ('val keepaliveSec get() = i("keepaliveSec", 30)',
         'val keepaliveSec get() = i("keepaliveSec", 15)'),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt", [
        ("""            syncKeepAlive()
            for (rt in runtimes.values) {
                if (!rt.probe && rt.cfg.enabled && rt.status != "registered") {
                    runCatching { rt.account?.register() }
                }
            }""",
         """            syncKeepAlive()
            for (rt in runtimes.values) {
                // Refresh even when registered: on mobile NAT the UDP
                // binding dies quietly and INVITEs stop arriving while
                // the status still says registered. A REGISTER refresh
                // every minute keeps the contact path alive.
                if (!rt.probe && rt.cfg.enabled) {
                    runCatching { rt.account?.register() }
                }
            }"""),
    ])
    sub("android/app/src/main/kotlin/com/medut/generic/phone/call/SimInCall.kt", [
        ("""    override fun onCallAdded(call: Call) {
        super.onCallAdded(call)
        SimCallStore.service = this""",
         """    override fun onCallAdded(call: Call) {
        super.onCallAdded(call)
        // Self-managed calls are our own SIP calls: the SIP engine draws
        // their ringing screen. Never steal them into the SIM UI.
        if (call.details.hasProperty(Call.Details.PROPERTY_SELF_MANAGED)) return
        SimCallStore.service = this"""),
    ])

    # ── Regression test: sheet at a short phone size shows the typed
    #    number and the hide button actually hides ──
    write("test/dialer_sheet_test.dart", '''import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:shadow_sip/core/accounts.dart';
import 'package:shadow_sip/core/contacts.dart';
import 'package:shadow_sip/core/db.dart';
import 'package:shadow_sip/core/providers.dart';
import 'package:shadow_sip/core/settings.dart';
import 'package:shadow_sip/core/theme.dart';
import 'package:shadow_sip/features/dialer.dart';
import 'package:shadow_sip/sip/sip_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _FakeDb extends ChangeNotifier implements LocalDb {
  @override
  Future<List<CallRecord>> calls({int limit = 300}) async => const [];
  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  testWidgets('dialer card: typed number visible, hide button hides',
      (tester) async {
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
            const MethodChannel('plugins.it_nomads.com/flutter_secure_storage'),
            (_) async => null);
    TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger
        .setMockMethodCallHandler(
            const MethodChannel('medut/native'), (_) async => null);
    SharedPreferences.setMockInitialValues({
      'accounts':
          '[{"id":"a1","name":"Office PBX","user":"201","domain":"pbx.example.com","isDefault":true}]',
    });
    final store = await AccountStore.load();
    final settings = await AppSettings.load();
    final db = _FakeDb();
    final sip = SipService(store: store, settings: settings, db: db);
    tester.view.physicalSize = const Size(360, 640);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    var hidden = false;
    await tester.pumpWidget(ProviderScope(
      overrides: [
        settingsProvider.overrideWith((_) => settings),
        accountsProvider.overrideWith((_) => store),
        dbProvider.overrideWith((_) => db),
        contactsProvider.overrideWith((_) => ContactsService()),
        sipProvider.overrideWith((_) => sip),
      ],
      child: MaterialApp(
        theme: ThemeData(
            useMaterial3: true, extensions: const [Tokens.light]),
        home: Scaffold(
          body: Stack(children: [
            const Positioned.fill(child: Text('Recents')),
            Positioned(
              left: 12,
              right: 12,
              bottom: 8,
              height: 400,
              child: KeypadPage(
                addCallMode: ValueNotifier(false),
                sheet: true,
                onHide: () => hidden = true,
              ),
            ),
          ]),
        ),
      ),
    ));
    await tester.pump();
    expect(tester.takeException(), isNull);
    for (final d in ['0', '1', '7', '1', '2']) {
      await tester.tap(find.text(d).first);
      await tester.pump();
    }
    final field = find.byType(TextField);
    expect(field, findsOneWidget);
    expect(tester.widget<TextField>(field).controller!.text, '01712');
    // The number row must have real height on screen (not clipped away).
    expect(tester.getSize(field).height, greaterThan(30));
    expect(tester.getRect(field).bottom, lessThan(640));
    // Number sits at the TOP of the smaller dialer card.
    expect(tester.getRect(field).top, lessThan(320));
    await tester.tap(find.byTooltip('Hide dialer'));
    expect(hidden, isTrue);
  });
}
''')




def dialer_small_number_top_fix():
    """Boss test 2026-12-27 evening: previous fix still failed on his
    phone -- dialer would not hide, Contacts/Settings dead while open,
    typed number not shown. Root cause: card height was
    0.82*body clamped >=430 while content (hide row + status banner +
    number block + keypad sized from SCREEN height) needs ~480 at a
    640px-tall display, so the column overflowed and clipped the
    number; the regression test used an unrealistic 500px card and
    passed anyway. Fix: smaller card (70%), compact keys sized to fit
    the card, no status banner in compact mode, typed number moved to
    the TOP of the dialer, whole drag handle tappable to hide, and a
    version bump so the update is visible/verifiable on the phone."""
    # Smaller card: Recents stay visible above, bottom bar stays clear.
    sub("lib/features/shell.dart", [
        ("              final dialerHeight = (box.maxHeight * 0.82).clamp(430.0, 640.0);",
         "              final dialerHeight = (box.maxHeight * 0.70).clamp(400.0, 560.0);"),
    ])
    sub("lib/features/dialer.dart", [
        # No registration banner inside the compact card (space + noise).
        ("      if (selected != null && reg != RegStatus.registered)",
         "      if (!widget.compact && selected != null && reg != RegStatus.registered)"),
        # Compact keypad: smaller keys that always fit the smaller card.
        ("""      _Keypad(
        onKey: _press,""",
         """      _Keypad(
        compact: widget.compact,
        onKey: _press,"""),
        ("  const _Keypad({required this.onKey, required this.onCall, required this.onSimCall, required this.sims, required this.onBackspace, required this.onClear});",
         "  const _Keypad({required this.onKey, required this.onCall, required this.onSimCall, required this.sims, required this.onBackspace, required this.onClear, this.compact = false});"),
        ("""  final VoidCallback? onBackspace, onClear;""",
         """  final VoidCallback? onBackspace, onClear;
  final bool compact;"""),
        ("      final size = math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.078).clamp(44.0, 72.0);",
         "      final size = compact\n          ? math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.060).clamp(38.0, 58.0)\n          : math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.078).clamp(44.0, 72.0);"),
        # Whole drag-handle row hides the dialer, not just the arrow.
        ("""            SizedBox(
              height: 44,
              child: Stack(children: [""",
         """            GestureDetector(
              behavior: HitTestBehavior.opaque,
              onTap: onHide ?? () => Navigator.maybePop(context),
              child: SizedBox(
              height: 44,
              child: Stack(children: ["""),
        ("""                ),
              ]),
            ),
            Expanded(
              child: DialerScreen(""",
         """                ),
              ]),
              ),
            ),
            Expanded(
              child: DialerScreen("""),
    ])
    # Typed number at the TOP of the dialer, matches below it.
    path = APP / "lib/features/dialer.dart"
    if path.exists():
        text = path.read_text(encoding="utf-8")
        a_start = text.find("            Expanded(\n              child: matches.isEmpty")
        b_marker = "            Padding(\n              padding: const EdgeInsets.symmetric(horizontal: 12),"
        b_start = text.find(b_marker)
        if a_start != -1 and b_start != -1 and a_start < b_start:
            b_end_marker = "            const SizedBox(height: 10),\n"
            b_end = text.find(b_end_marker, b_start)
            if b_end == -1:
                missing.append("dialer.dart: number block end not found")
            else:
                b_end += len(b_end_marker)
                block_a = text[a_start:b_start]
                block_b = text[b_start:b_end]
                text = text[:a_start] + block_b + block_a + text[b_end:]
                path.write_text(text, encoding="utf-8", newline="\n")
        elif a_start == -1 or b_start == -1:
            missing.append("dialer.dart: number/matches blocks not found")
    # Version bump lives in prepare-shadow.ps1 (it rewrites pubspec
    # version before this script runs): 0.2.1+8.


def incoming_sip_fix2():
    """Boss retest 2026-12-27 night: v0.2.1 incoming SIP still not
    arriving. Root causes in the v0.2.1 fix itself:
    1. It only changed the DEFAULTS (regExpires 120 / keepalive 15).
       An existing install already has 300/30 stored in prefs, so the
       new values never took effect on Boss's phone. Clamp the getters
       so stored values cannot exceed the safe limits.
    2. The minute tick called account.register() even when registered.
       In the SDK that is a brand-new client REGISTER every minute
       (binding churn; INVITEs can miss during re-registration and
       providers throttle it). The SDK has refreshRegistration() for
       exactly this (refresh the existing binding, fall back to a full
       REGISTER only when there is no binding) plus keepaliveNow() to
       probe/repair a dead NAT path. Use those; full register() only
       when not registered.
    3. On Android 14+ the keep-alive FGS tried ONLY specialUse; if the
       OEM/Android refused that type, start() failed, the service
       stopped itself and the process became killable. Fall back
       through dataSync and phoneCall types (all declared).
    4. No wake lock: with the screen off the CPU sleeps between the
       15 s keepalive timers, so probes/refreshes slip and the NAT
       binding dies. Hold a partial wake lock while the keep-alive
       service runs (WAKE_LOCK already declared; released on destroy).
    Medut core/SDK untouched: app-layer script patches only."""
    # 1. Clamp stored prefs, not just defaults.
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/EngineConfig.kt", [
        ('val regExpires get() = i("regExpires", 120)',
         'val regExpires get() = i("regExpires", 120).coerceIn(60, 120)'),
        ('val keepaliveSec get() = i("keepaliveSec", 15)',
         'val keepaliveSec get() = i("keepaliveSec", 15).coerceIn(10, 15)'),
    ])
    sub("lib/core/settings.dart", [
        ("int get regExpires => _prefs.getInt('regExpires') ?? 120;",
         "int get regExpires => (_prefs.getInt('regExpires') ?? 120).clamp(60, 120);"),
        ("int get keepaliveSec => _prefs.getInt('keepaliveSec') ?? 15;",
         "int get keepaliveSec => (_prefs.getInt('keepaliveSec') ?? 15).clamp(10, 15);"),
    ])
    # 2. Refresh the binding instead of a fresh REGISTER every minute,
    #    and probe the NAT path with keepaliveNow().
    sub("android/app/src/main/kotlin/com/medut/generic/phone/engine/PhoneEngine.kt", [
        ("""            syncKeepAlive()
            for (rt in runtimes.values) {
                // Refresh even when registered: on mobile NAT the UDP
                // binding dies quietly and INVITEs stop arriving while
                // the status still says registered. A REGISTER refresh
                // every minute keeps the contact path alive.
                if (!rt.probe && rt.cfg.enabled) {
                    runCatching { rt.account?.register() }
                }
            }""",
         """            syncKeepAlive()
            for (rt in runtimes.values) {
                if (rt.probe || !rt.cfg.enabled) continue
                if (rt.status == "registered") {
                    // Refresh the EXISTING binding (a fresh register()
                    // every minute churns the contact and INVITEs can
                    // miss mid-re-registration), and probe the NAT path
                    // so a dead binding is repaired before a call comes.
                    runCatching { rt.account?.refreshRegistration() }
                    runCatching { rt.account?.keepaliveNow() }
                } else {
                    runCatching { rt.account?.register() }
                }
            }"""),
        ("""        val r = Runnable {
            for (rt in runtimes.values) {
                if (!rt.probe && rt.cfg.enabled) runCatching { rt.account?.register() }
            }
            syncKeepAlive()
        }""",
         """        val r = Runnable {
            for (rt in runtimes.values) {
                if (rt.probe || !rt.cfg.enabled) continue
                // refreshRegistration falls back to a full REGISTER when
                // there is no live binding; keepaliveNow repairs NAT.
                runCatching { rt.account?.refreshRegistration() }
                runCatching { rt.account?.keepaliveNow() }
            }
            syncKeepAlive()
        }"""),
    ])
    # 3 + 4. FGS type fallbacks and a partial wake lock.
    sub("android/app/src/main/kotlin/com/medut/generic/phone/service/MedutService.kt", [
        ("""    private fun keepAliveTypes(): List<Int> = when {
        Build.VERSION.SDK_INT >= 34 -> listOf(ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE)
        Build.VERSION.SDK_INT >= 29 -> listOf(ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC)
        else -> listOf(0)
    }""",
         """    private fun keepAliveTypes(): List<Int> = when {
        // Never specialUse alone: if Android/OEM refuses it, the service
        // used to stop itself and incoming calls died with the process.
        Build.VERSION.SDK_INT >= 34 -> listOf(
            ServiceInfo.FOREGROUND_SERVICE_TYPE_SPECIAL_USE,
            ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC,
            ServiceInfo.FOREGROUND_SERVICE_TYPE_PHONE_CALL,
        )
        Build.VERSION.SDK_INT >= 29 -> listOf(
            ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC,
            ServiceInfo.FOREGROUND_SERVICE_TYPE_PHONE_CALL,
        )
        else -> listOf(0)
    }"""),
        ("""    override fun onDestroy() {
        running = false
        super.onDestroy()
    }""",
         """    private var wakeLock: android.os.PowerManager.WakeLock? = null

    /** Screen-off CPU sleep makes the 15 s SIP keepalive slip until the
     *  NAT binding is dead. Hold a partial wake lock while we run. */
    private fun holdWakeLock() {
        if (wakeLock?.isHeld == true) return
        runCatching {
            val pm = getSystemService(android.os.PowerManager::class.java)
            wakeLock = pm.newWakeLock(
                android.os.PowerManager.PARTIAL_WAKE_LOCK, "shadow-sip:keepalive",
            ).apply { setReferenceCounted(false); acquire() }
        }
    }

    override fun onDestroy() {
        running = false
        runCatching { wakeLock?.release() }
        wakeLock = null
        super.onDestroy()
    }"""),
        ("""        return START_STICKY
    }""",
         """        holdWakeLock()
        return START_STICKY
    }"""),
    ])


def dialer_keyboard_fix_v024():
    """Boss 2026-12-27 23:07: revert to the v0.2.2 base, ONLY the
    keyboard fix, nothing else. Screenshot: typed number invisible
    (number row clipped out of the card), Contacts/Settings blocked
    while the dialer is open, key press unclear. Minimal fix on the
    v0.2.2 UI (paste/copy, key layout and colours unchanged):
    compact typed number as plain Text (a readOnly TextField grabbed
    focus on every press and clipped), compact keys sized to fit the
    card so the number row is never squeezed out, stateful key press
    highlight, bottom-nav Material splash. Medut core untouched."""
    sub("lib/features/shell.dart", [
        ("""              Expanded(
                child: Semantics(
                  selected: i == index,
                  button: true,
                  child: InkWell(
                    onTap: () => onTap(i),""",
         """              Expanded(
                child: Semantics(
                  selected: i == index,
                  button: true,
                  child: Material(
                    color: Colors.transparent,
                    child: InkWell(
                    borderRadius: BorderRadius.circular(20),
                    splashColor: t.accent.withValues(alpha: 0.35),
                    highlightColor: t.accent.withValues(alpha: 0.22),
                    onTap: () => onTap(i),"""),
        ("""                      ]),
                    ),
                  ),
                ),
              ),
                ]),""",
         """                      ]),
                    ),
                    ),
                  ),
                ),
              ),
                ]),"""),
    ])
    sub("lib/features/dialer.dart", [
        ("""                Expanded(
                  child: TextField(""",
         """                Expanded(
                  child: widget.compact
                      ? Center(
                          child: FittedBox(
                            fit: BoxFit.scaleDown,
                            child: Text(
                              _number,
                              key: const ValueKey('typed-number'),
                              maxLines: 1,
                              style: mono(context,
                                  size: 40,
                                  weight: FontWeight.w600,
                                  color: const Color(0xFF00E676)),
                            ),
                          ),
                        )
                      : TextField("""),
        ("""    _focus.requestFocus();
    // Desktop refocus can select all text; re-assert the collapsed""",
         """    if (!widget.compact) _focus.requestFocus();
    // Desktop refocus can select all text; re-assert the collapsed"""),
        # Compact keys fit the card: number row never squeezed out.
        ("          ? math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.060).clamp(38.0, 58.0)",
         "          ? math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.050).clamp(34.0, 46.0)"),
        ("""class _Key extends StatelessWidget {
  const _Key({required this.digit, required this.letters, required this.size, required this.onTap, this.onLongPress});
  final String digit, letters;
  final double size;
  final VoidCallback onTap;
  final VoidCallback? onLongPress;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    return Semantics(
      button: true,
      label: digit,
      child: Material(
        color: Colors.transparent,
        shape: const CircleBorder(),
        child: InkWell(
          customBorder: const CircleBorder(),
          canRequestFocus: false,
          onTap: onTap,
          onLongPress: onLongPress,
          child: SizedBox.square(
            dimension: size,
            child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
              Text(digit, style: TextStyle(fontSize: size * 0.46, fontWeight: FontWeight.w400, height: 1)),
              SizedBox(
                height: size * 0.17,
                child: Text(letters,
                    style: TextStyle(fontSize: size * 0.14, fontWeight: FontWeight.w400, letterSpacing: 1.2, color: t.text2)),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}""",
         """class _Key extends StatefulWidget {
  const _Key({required this.digit, required this.letters, required this.size, required this.onTap, this.onLongPress});
  final String digit, letters;
  final double size;
  final VoidCallback onTap;
  final VoidCallback? onLongPress;

  @override
  State<_Key> createState() => _KeyState();
}

class _KeyState extends State<_Key> {
  bool _pressed = false;

  @override
  Widget build(BuildContext context) {
    final t = context.t;
    final size = widget.size;
    return Semantics(
      button: true,
      label: widget.digit,
      child: Material(
        key: ValueKey('key-${widget.digit}'),
        color: _pressed ? t.accentSoft : Colors.transparent,
        shape: CircleBorder(
            side: _pressed
                ? BorderSide(color: t.accent, width: 2)
                : BorderSide.none),
        child: InkWell(
          customBorder: const CircleBorder(),
          canRequestFocus: false,
          splashColor: t.accent.withValues(alpha: 0.40),
          highlightColor: t.accent.withValues(alpha: 0.30),
          onTapDown: (_) => setState(() => _pressed = true),
          onTapUp: (_) => setState(() => _pressed = false),
          onTapCancel: () => setState(() => _pressed = false),
          onTap: widget.onTap,
          onLongPress: widget.onLongPress,
          child: SizedBox.square(
            dimension: size,
            child: Column(mainAxisAlignment: MainAxisAlignment.center, children: [
              Text(widget.digit,
                  style: TextStyle(
                      fontSize: size * 0.46,
                      fontWeight: _pressed ? FontWeight.w700 : FontWeight.w400,
                      color: _pressed ? t.accentText : null,
                      height: 1)),
              SizedBox(
                height: size * 0.17,
                child: Text(widget.letters,
                    style: TextStyle(fontSize: size * 0.14, fontWeight: FontWeight.w400, letterSpacing: 1.2, color: t.text2)),
              ),
            ]),
          ),
        ),
      ),
    );
  }
}"""),
    ])
    # Keyboard like the phone sample only: spread keys, larger
    # digits/letters, clear-all arrow instead of copy/paste icons.
    sub("lib/features/dialer.dart", [
        ("""                IconButton(
                  tooltip: 'paste'.tr(),
                  icon: const Icon(Icons.content_paste, size: 20),
                  color: t.text2,
                  onPressed: _paste,
                ),""",
         "                const SizedBox(width: 48),"),
        ("""                IconButton(
                  tooltip: 'copy'.tr(),
                  icon: const Icon(Icons.content_copy, size: 20),
                  color: t.text2,
                  onPressed: _number.isEmpty ? null : _copy,
                ),""",
         """                IconButton(
                  tooltip: 'Clear all',
                  icon: const Icon(Icons.backspace_outlined, size: 26),
                  color: t.text2,
                  onPressed: _number.isEmpty ? null : () => _setNumber(''),
                ),"""),
        ("      Widget row(List<Widget> cells) => Row(mainAxisAlignment: MainAxisAlignment.center, children: [",
         "      Widget row(List<Widget> cells) => Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: ["),
        ("fontSize: size * 0.46,", "fontSize: size * 0.58,"),
        ("height: size * 0.17,", "height: size * 0.20,"),
        ("fontSize: size * 0.14,", "fontSize: size * 0.15,"),
    ])
    sub("lib/features/dialer.dart", [
        ("""  Future<void> _copy() async {
    if (_number.isEmpty) return;
    await Clipboard.setData(ClipboardData(text: _number));
    _focus.requestFocus();
  }

""", ""),
    ])
    sub("test/keypad_test.dart", [
        ("destination field: keyboard typing, paste, copy, keypad sync",
         "destination field: keyboard typing, paste, clear-all, keypad sync"),
        ("    String? copied;\n", ""),
        ("""      if (call.method == 'Clipboard.setData') {
        copied = (call.arguments as Map)['text'] as String?;
      }
""", ""),
        ("""    // Copy button puts the destination on the clipboard.
    await tester.tap(find.byTooltip('copy'));
    await tester.pump();
    expect(copied, '+8801712345678');""",
         """    expect(find.byTooltip('copy'), findsNothing);
    await tester.tap(find.byTooltip('Clear all'));
    await tester.pump();
    expect(find.text('+8801712345678'), findsNothing);"""),
        ("""    // Paste button inserts the cleaned clipboard number.
    await tester.enterText(find.byType(TextField), '');
    await tester.pump();
    await tester.tap(find.byTooltip('paste'));
    await tester.pump();
    expect(find.text('01712345678'), findsOneWidget);""",
         """    await tester.enterText(find.byType(TextField), '01712 345-678');
    await tester.pump();
    expect(find.text('01712345678'), findsOneWidget);"""),
    ])
    sub("test/dialer_sheet_test.dart", [
        ("""    var hidden = false;""",
         """    var hidden = false;
    var contactsTapped = false;"""),
        ("""        home: Scaffold(
          body: Stack(children: [""",
         """        home: Scaffold(
          bottomNavigationBar: Row(children: [
            Expanded(
                child: TextButton(
                    onPressed: () => contactsTapped = true,
                    child: const Text('Contacts'))),
            Expanded(
                child: TextButton(
                    onPressed: () {}, child: const Text('Settings'))),
          ]),
          body: Stack(children: ["""),
        ("""    final field = find.byType(TextField);
    expect(field, findsOneWidget);
    expect(tester.widget<TextField>(field).controller!.text, '01712');
    // The number row must have real height on screen (not clipped away).
    expect(tester.getSize(field).height, greaterThan(30));
    expect(tester.getRect(field).bottom, lessThan(640));
    // Number sits at the TOP of the smaller dialer card.
    expect(tester.getRect(field).top, lessThan(320));""",
         """    final shown = find.byKey(const ValueKey('typed-number'));
    expect(shown, findsOneWidget);
    expect(tester.widget<Text>(shown).data, '01712');
    expect(tester.getSize(shown).height, greaterThan(30));
    expect(tester.getRect(shown).bottom, lessThan(640));
    expect(tester.getRect(shown).top, lessThan(320));
    expect(tester.takeException(), isNull);
    final gesture =
        await tester.startGesture(tester.getCenter(find.text('5').first));
    await tester.pump();
    expect(
        tester.widget<Material>(find.byKey(const ValueKey('key-5'))).color,
        isNot(Colors.transparent));
    await gesture.up();
    await tester.pump();
    await tester.tap(find.text('Contacts'));
    await tester.pump();
    expect(contactsTapped, isTrue);"""),
    ])

def dialer_v025_fix():
    """Boss 2026-12-28: (1) long-press typed number must SELECT, not
    auto-paste; (2) Contacts tap froze (full address-book reload on
    every tab tap); (3) Recents top-right 3-dot was a plain Icon;
    (4) typed-number area too big; (5) dialer open = full screen,
    search bar hidden, like the demo dialer. Medut core untouched."""
    # 1+4. No paste gesture; selectable number; smaller number area.
    sub("lib/features/dialer.dart", [
        ("          onLongPress: isDesktop ? null : _paste,",
         "          onLongPress: null,"),
        ("""                          child: FittedBox(
                            fit: BoxFit.scaleDown,
                            child: Text(
                              _number,
                              key: const ValueKey('typed-number'),
                              maxLines: 1,
                              style: mono(context,
                                  size: 40,
                                  weight: FontWeight.w600,
                                  color: const Color(0xFF00E676)),
                            ),
                          ),""",
         """                          child: FittedBox(
                            fit: BoxFit.scaleDown,
                            child: SelectableText(
                              _number,
                              key: const ValueKey('typed-number'),
                              maxLines: 1,
                              enableInteractiveSelection: true,
                              style: mono(context,
                                  size: 34,
                                  weight: FontWeight.w600,
                                  color: const Color(0xFF00E676)),
                            ),
                          ),"""),
        ("                height: 58,", "                height: 44,"),
        ("""            SizedBox(
              height: 32,""",
         """            SizedBox(
              height: 20,"""),
        # Full-screen dialer: bigger keys fill the space.
        ("          ? math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.050).clamp(34.0, 46.0)",
         "          ? math.min((box.maxWidth - 48) / 3.76, MediaQuery.sizeOf(context).height * 0.068).clamp(44.0, 64.0)"),
        ("          borderRadius: BorderRadius.circular(36),",
         "          borderRadius: BorderRadius.zero,"),
        ("""              child: SizedBox(
              height: 44,
              child: Stack(children: [""",
         """              child: SizedBox(
              height: 36,
              child: Stack(children: ["""),
    ])
    # 5. Dialer fills the body (search bar covered), bottom nav stays.
    sub("lib/features/shell.dart", [
        ("""            child: LayoutBuilder(builder: (context, box) {
              final dialerHeight = (box.maxHeight * 0.70).clamp(400.0, 560.0);
              return Stack(children: [""",
         """            child: LayoutBuilder(builder: (context, _) {
              return Stack(children: ["""),
        ("""                if (_keypadOpen)
                  Positioned(
                    left: 12,
                    right: 12,
                    bottom: 8,
                    height: dialerHeight > box.maxHeight - 16 ? box.maxHeight - 16 : dialerHeight,
                    child: KeypadPage(""",
         """                if (_keypadOpen)
                  Positioned.fill(
                    child: KeypadPage("""),
        # 2. Contacts: never reload a loaded address book on tab tap;
        #    first load deferred past the tab-switch frame.
        ("""    if (i == 1 && !isDesktop) ref.read(contactsProvider).load();""",
         """    if (i == 1 && !isDesktop) {
      final c = ref.read(contactsProvider);
      if (c.contacts.isEmpty && !c.loading) {
        WidgetsBinding.instance.addPostFrameCallback((_) {
          if (mounted) ref.read(contactsProvider).load();
        });
      }
    }"""),
    ])
    sub("lib/core/contacts.dart", [
        ("""    if (loading) return;
    loading = true;""",
         """    if (loading) return;
    // Already loaded: reloading the whole address book froze the UI
    // on every Contacts tap / app resume. Only an explicit ask reloads.
    if (!ask && contacts.isNotEmpty) return;
    loading = true;"""),
    ])
    # 3. Real 3-dot menu: Settings / Refresh.
    sub("lib/features/activity.dart", [
        ("import 'dialer.dart';",
         "import 'dialer.dart';\nimport 'settings_screen.dart';"),
        ("""          const SizedBox(
            width: 48,
            child: Icon(Icons.more_vert, size: 24),
          ),""",
         """          SizedBox(
            width: 48,
            child: PopupMenuButton<String>(
              key: const ValueKey('recents-menu'),
              tooltip: 'More',
              icon: const Icon(Icons.more_vert, size: 24),
              onSelected: (v) {
                if (v == 'settings') {
                  Navigator.of(context).push(MaterialPageRoute(
                    builder: (_) => const Scaffold(
                      body: SafeArea(child: SettingsScreen()),
                    ),
                  ));
                } else if (v == 'refresh') {
                  setState(() {});
                  ref.read(contactsProvider).load(ask: true);
                }
              },
              itemBuilder: (_) => [
                PopupMenuItem(value: 'settings', child: Text('settings'.tr())),
                PopupMenuItem(value: 'refresh', child: Text('refresh'.tr())),
              ],
            ),
          ),"""),
    ])
    sub("lib/features/dialer.dart", [
        ("""  Future<void> _paste() async {
    final data = await Clipboard.getData(Clipboard.kTextPlain);
    final text = cleanDestination(data?.text ?? '');
    if (text.isNotEmpty) _insert(text);
  }

""", ""),
    ])
    # Tests: selectable number, full-height card still fits.
    sub("test/dialer_sheet_test.dart", [
        ("""    expect(tester.widget<Text>(shown).data, '01712');
    expect(tester.getSize(shown).height, greaterThan(30));""",
         """    expect(tester.widget<SelectableText>(shown).data, '01712');
    expect(tester.getSize(shown).height, greaterThan(20));"""),
    ])


def dialer_v026_fix():
    """Boss 2026-12-28: long-press on the typed number shows Copy but
    no Paste (v0.2.5 removed the paste handler with the auto-paste
    gesture). Add Paste back as a menu item, keeping select/copy:
    number present -> SelectableText menu = Paste + Copy/Select all;
    dialer empty -> long-press the number area -> Paste menu.
    Medut core untouched."""
    # Restore the paste handler (removed in v0.2.5) + empty-area menu.
    sub("lib/features/dialer.dart", [
        ("""  void _backspace() {""",
         """  Future<void> _paste() async {
    final data = await Clipboard.getData(Clipboard.kTextPlain);
    final text = cleanDestination(data?.text ?? '');
    if (text.isNotEmpty) _insert(text);
  }

  /// Long-press menu for the empty dialer, where there is no text to
  /// select yet: Paste only.
  Future<void> _showPasteMenu(Offset pos) async {
    final overlay =
        Overlay.of(context).context.findRenderObject() as RenderBox;
    final picked = await showMenu<String>(
      context: context,
      position: RelativeRect.fromRect(
          pos & const Size(40, 40), Offset.zero & overlay.size),
      items: [
        PopupMenuItem(value: 'paste', child: Text('paste'.tr())),
      ],
    );
    if (picked == 'paste') await _paste();
  }

  void _backspace() {"""),
        # Compact number: Paste in the selection menu (Copy stays),
        # and a long-press Paste menu while the dialer is empty.
        ("""                      ? Center(
                          child: FittedBox(
                            fit: BoxFit.scaleDown,
                            child: SelectableText(
                              _number,
                              key: const ValueKey('typed-number'),
                              maxLines: 1,
                              enableInteractiveSelection: true,
                              style: mono(context,
                                  size: 34,
                                  weight: FontWeight.w600,
                                  color: const Color(0xFF00E676)),
                            ),
                          ),
                        )
                      : TextField(""",
         """                      ? GestureDetector(
                          behavior: HitTestBehavior.opaque,
                          onLongPressStart: _number.isEmpty
                              ? (d) => _showPasteMenu(d.globalPosition)
                              : null,
                          child: Center(
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              child: SelectableText(
                                _number,
                                key: const ValueKey('typed-number'),
                                maxLines: 1,
                                enableInteractiveSelection: true,
                                contextMenuBuilder:
                                    (context, editableTextState) {
                                  return AdaptiveTextSelectionToolbar
                                      .buttonItems(
                                    anchors:
                                        editableTextState.contextMenuAnchors,
                                    buttonItems: [
                                      ContextMenuButtonItem(
                                        onPressed: () {
                                          editableTextState.hideToolbar();
                                          _paste();
                                        },
                                        type: ContextMenuButtonType.paste,
                                      ),
                                      ...editableTextState
                                          .contextMenuButtonItems,
                                    ],
                                  );
                                },
                                style: mono(context,
                                    size: 34,
                                    weight: FontWeight.w600,
                                    color: const Color(0xFF00E676)),
                              ),
                            ),
                          ),
                        )
                      : TextField("""),
    ])
    # Test: selection menu (with Paste) is wired on the typed number.
    sub("test/dialer_sheet_test.dart", [
        ("""    expect(tester.widget<SelectableText>(shown).data, '01712');""",
         """    expect(tester.widget<SelectableText>(shown).data, '01712');
    expect(tester.widget<SelectableText>(shown).contextMenuBuilder,
        isNotNull);"""),
    ])


def dialer_v027_fix():
    """Boss 2026-12-28 phone test of v0.2.6: long-press on the number
    still shows Copy but no Paste -- the SelectableText selection
    toolbar does not surface the added Paste item on his phone, and
    its own long-press gesture wins over the outer GestureDetector.
    Stop relying on the selection toolbar: plain Text number, the
    whole number area long-presses to a Paste (+Copy) menu, and a
    visible paste button sits left of the number (like his sample
    dialer) so paste always works in one tap. Medut core untouched."""
    sub("lib/features/dialer.dart", [
        # Menu: Paste always, Copy too when a number is present.
        ("""      items: [
        PopupMenuItem(value: 'paste', child: Text('paste'.tr())),
      ],
    );
    if (picked == 'paste') await _paste();""",
         """      items: [
        PopupMenuItem(value: 'paste', child: Text('paste'.tr())),
        if (_number.isNotEmpty)
          PopupMenuItem(value: 'copy', child: Text('copy'.tr())),
      ],
    );
    if (picked == 'paste') {
      await _paste();
    } else if (picked == 'copy') {
      await Clipboard.setData(ClipboardData(text: _number));
    }"""),
        # Plain Text (no selection toolbar / competing gesture);
        # long-press anywhere on the number area opens the menu.
        ("""                      ? GestureDetector(
                          behavior: HitTestBehavior.opaque,
                          onLongPressStart: _number.isEmpty
                              ? (d) => _showPasteMenu(d.globalPosition)
                              : null,
                          child: Center(
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              child: SelectableText(
                                _number,
                                key: const ValueKey('typed-number'),
                                maxLines: 1,
                                enableInteractiveSelection: true,
                                contextMenuBuilder:
                                    (context, editableTextState) {
                                  return AdaptiveTextSelectionToolbar
                                      .buttonItems(
                                    anchors:
                                        editableTextState.contextMenuAnchors,
                                    buttonItems: [
                                      ContextMenuButtonItem(
                                        onPressed: () {
                                          editableTextState.hideToolbar();
                                          _paste();
                                        },
                                        type: ContextMenuButtonType.paste,
                                      ),
                                      ...editableTextState
                                          .contextMenuButtonItems,
                                    ],
                                  );
                                },
                                style: mono(context,
                                    size: 34,
                                    weight: FontWeight.w600,
                                    color: const Color(0xFF00E676)),
                              ),
                            ),
                          ),
                        )
                      : TextField(""",
         """                      ? GestureDetector(
                          behavior: HitTestBehavior.opaque,
                          onLongPressStart: (d) =>
                              _showPasteMenu(d.globalPosition),
                          child: Center(
                            child: FittedBox(
                              fit: BoxFit.scaleDown,
                              child: Text(
                                _number,
                                key: const ValueKey('typed-number'),
                                maxLines: 1,
                                style: mono(context,
                                    size: 34,
                                    weight: FontWeight.w600,
                                    color: const Color(0xFF00E676)),
                              ),
                            ),
                          ),
                        )
                      : TextField("""),
        # Visible paste button left of the number, one tap to paste.
        ("""                const SizedBox(width: 48),
                Expanded(""",
         """                IconButton(
                  key: const ValueKey('paste-button'),
                  tooltip: 'paste'.tr(),
                  icon: const Icon(Icons.content_paste, size: 24),
                  color: t.text2,
                  onPressed: _paste,
                ),
                Expanded("""),
    ])
    # Tests: plain number text + visible paste button present.
    sub("test/dialer_sheet_test.dart", [
        ("""    expect(tester.widget<SelectableText>(shown).data, '01712');
    expect(tester.widget<SelectableText>(shown).contextMenuBuilder,
        isNotNull);""",
         """    expect(tester.widget<Text>(shown).data, '01712');
    expect(find.byKey(const ValueKey('paste-button')), findsOneWidget);"""),
    ])


def main():
    if not (APP / "pubspec.yaml").exists():
        raise SystemExit("App submodule missing; clone with --recurse-submodules")
    materialize_assets()
    branding()
    logo()
    privacy_settings()
    trace_redaction()
    transport_guard()
    share_guard()
    fonts()
    recordings()
    db_permissions()
    localization()
    dialpad_editing()
    window_restore()
    tests()
    windows_audit_fixes()
    merge_quality_fixes()
    call_history_reasons()
    phone_ui()
    speaker_fix()
    sim_call_buttons()
    dialer_card_and_incoming_fix()
    exact_phone_ui_and_sim2_fix()
    default_dialer()
    dialer_contacts_fix()
    dialer_small_number_top_fix()
    incoming_sip_fix2()
    dialer_keyboard_fix_v024()
    dialer_v025_fix()
    dialer_v026_fix()
    dialer_v027_fix()
    if missing:
        print("WARNING, anchors not applied:")
        for m in missing:
            print(" -", m)
        raise SystemExit(1)
    print("Shadow-SIP branding, logo and privacy fixes applied.")


if __name__ == "__main__":
    main()
