[app]

title = Mini Shazam Offline
package.name = minishazam
package.domain = org.minishazam

source.dir = .
source.include_exts = py,png,jpg,kv,atlas

version = 1.0.0
requirements = python3,kivy,numpy,pyjnius,android,sqlite3,openssl

orientation = portrait
osx.package_name = MiniShazamOffline
osx.bundle_identifier = org.minishazam.minishazam

android.api = 34
android.minapi = 26
android.sdk = 34
android.ndk = 25c
android.gradle_dependencies = 'androidx.documentfile:documentfile:1.0.1'
android.permissions = RECORD_AUDIO,READ_MEDIA_AUDIO,INTERNET
android.archs = arm64-v8a
android.wakelock = False
android.add_src =
android.add_src_top =
android.private_storage_path =
android.allow_backup = True
android.manifest_placeholders =
android.enable_androidx = True

presplash.filename =
icon.filename =

[buildozer]

log_level = 2
warn_on_root = 1
