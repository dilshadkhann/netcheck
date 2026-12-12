[app]
p4a.branch = develop
title = NetCheck
package.name = netcheck
package.domain = org.dkonio
source.dir = .
source.include_exts = py,kv,png,jpg,jpeg,atlas,ttf
version = 2.2.1
requirements = python3,kivy,certifi
orientation = portrait
fullscreen = 0
android.permissions = INTERNET
android.api = 35
android.minapi = 24
android.archs = arm64-v8a
android.debug_artifact = apk
android.allow_backup = True
android.skip_update = True

[buildozer]
log_level = 2
warn_on_root = 1
