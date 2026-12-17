# Devices: simulators, emulators, builds and device commands

Everything here targets local simulators and emulators. Physical devices and device clouds work with the same drivers but need signing, provisioning or accounts, which are the user's to set up.

## Contents

- iOS simulators
- Android emulators
- Building and installing a debug build, per stack
- Finding the app id
- Logs and crashes
- Changing device settings, and putting them back
- Which backend is this build talking to?

## iOS simulators (macOS with Xcode only)

```bash
xcrun simctl list devices available            # what exists; "Booted" marks running ones
xcrun simctl boot <UDID>                       # boot without a window
xcrun simctl bootstatus <UDID> -b              # wait until it is ready
open -a Simulator                              # show the window (optional)

xcrun simctl install booted path/to/App.app
xcrun simctl launch booted com.example.app
xcrun simctl terminate booted com.example.app
xcrun simctl uninstall booted com.example.app  # removes the app and its data

xcrun simctl io booted screenshot .mobile-ship/reports/shot.png
xcrun simctl io booted recordVideo .mobile-ship/reports/run.mp4     # Ctrl-C to stop
xcrun simctl openurl booted "myapp://orders/42"                     # deep links and universal links
xcrun simctl privacy booted grant photos com.example.app            # grant | revoke | reset
xcrun simctl push booted com.example.app payload.json               # simulated push notification
xcrun simctl location booted set 48.1486,17.1077
xcrun simctl ui booted appearance dark                              # light | dark
xcrun simctl ui booted content_size extra-extra-extra-large         # Dynamic Type
xcrun simctl status_bar booted override --time "9:41"               # stable screenshots
```

- Address simulators by UDID. `booted` works when exactly one is running.
- `xcrun simctl erase <UDID>` wipes a simulator completely. Only do that to one created for testing, never to one the user works with.
- There is no airplane mode on a simulator; it shares the Mac's network. Test offline behaviour through the app's own switches or a network proxy, and say that true offline was not tested.
- Simulators do not have a camera, real push delivery, or the performance of a phone.

## Android emulators

```bash
emulator -list-avds
emulator -avd <name> -no-snapshot-save -no-boot-anim &             # add -no-window for headless
adb wait-for-device shell 'while [[ -z $(getprop sys.boot_completed) ]]; do sleep 1; done'
adb devices                                                         # serials; use -s <serial> when several run

adb install -r path/to/app-debug.apk
adb shell monkey -p com.example.app -c android.intent.category.LAUNCHER 1   # launch
adb shell am force-stop com.example.app
adb shell pm clear com.example.app                                  # wipe the app's data
adb uninstall com.example.app

adb exec-out screencap -p > .mobile-ship/reports/shot.png
adb shell screenrecord /sdcard/run.mp4                              # Ctrl-C, then: adb pull /sdcard/run.mp4
adb shell uiautomator dump /sdcard/ui.xml && adb pull /sdcard/ui.xml # view hierarchy
adb shell am start -a android.intent.action.VIEW -d "myapp://orders/42" com.example.app
adb shell pm grant com.example.app android.permission.CAMERA        # or: pm revoke
adb shell input keyevent KEYCODE_BACK
```

- `emulator` and `adb` live in the Android SDK (`$ANDROID_HOME/emulator`, `$ANDROID_HOME/platform-tools`); add them to `PATH` for the session if they are not found.
- No AVD yet? Creating one downloads a system image of more than a gigabyte (`sdkmanager "system-images;android-35;google_apis;arm64-v8a"`, then `avdmanager create avd ...`). Ask first. `maestro start-device --platform=android` is a shortcut when Maestro is installed.
- Use a Google APIs image when the app needs Google Play services (maps, Firebase messaging, sign-in).

## Building and installing a debug build, per stack

Build once, install the artifact, and reuse it for all flows. Rebuilding for every flow wastes most of the run time.

**Flutter**
```bash
flutter build apk --debug                 # build/app/outputs/flutter-apk/app-debug.apk
flutter build ios --simulator --debug     # build/ios/iphonesimulator/Runner.app
```
Add `--flavor <name> -t lib/main_<name>.dart` when the project uses flavors. Debug builds are slow by design; do not judge performance from them. Profile mode is not available on the iOS simulator.

**React Native (bare)**
```bash
cd android && ./gradlew assembleDebug     # android/app/build/outputs/apk/debug/app-debug.apk
xcodebuild -workspace ios/App.xcworkspace -scheme App -configuration Debug \
  -sdk iphonesimulator -destination "id=<UDID>" -derivedDataPath .mobile-ship/dd build CODE_SIGNING_ALLOWED=NO
# .mobile-ship/dd/Build/Products/Debug-iphonesimulator/App.app
```
A debug build loads its JavaScript from Metro, so `npx react-native start` must be running (and stays running, in the background). For runs that should not depend on Metro, build the release variant.

**Expo**
`npx expo run:ios` / `npx expo run:android` builds and installs a development build. Projects without committed `ios/` and `android/` folders generate them with `npx expo prebuild`; check `.gitignore` to see whether those folders are meant to be committed before you leave them behind. Expo Go is not suitable for E2E tests of apps with custom native code.

**Native iOS**
```bash
xcodebuild -workspace App.xcworkspace -scheme App -configuration Debug \
  -sdk iphonesimulator -destination "id=<UDID>" -derivedDataPath .mobile-ship/dd build CODE_SIGNING_ALLOWED=NO
```

**Native Android**
```bash
./gradlew :app:assembleDebug              # app/build/outputs/apk/debug/app-debug.apk
./gradlew :app:installDebug               # build and install in one step
```

**Capacitor**
```bash
npm run build && npx cap sync             # copies the web build into the native projects (changes tracked files)
npx cap run ios --target <UDID>           # npx cap run ios --list shows targets
npx cap run android --target <serial>
```

**Cordova**
```bash
cordova build android --debug             # platforms/android/app/build/outputs/apk/debug/app-debug.apk
cordova emulate ios                        # or: ionic cordova run ios --emulator
```

## Finding the app id

| Stack | Where |
|---|---|
| Flutter | `applicationId` in `android/app/build.gradle(.kts)`; `PRODUCT_BUNDLE_IDENTIFIER` in `ios/Runner.xcodeproj/project.pbxproj` |
| React Native | same files under `android/` and `ios/`; Expo: `android.package` and `ios.bundleIdentifier` in `app.json` / `app.config.*` |
| Native iOS | `PRODUCT_BUNDLE_IDENTIFIER` in the project, or `xcodebuild -showBuildSettings` |
| Native Android | `applicationId` in the app module; flavors and build types can add suffixes (`.debug`) |
| Capacitor | `appId` in `capacitor.config.*` |
| Cordova | the `id` attribute of `<widget>` in `config.xml` |

Debug builds often carry a suffix. `adb shell pm list packages | grep <name>` and `xcrun simctl listapps booted` show what is really installed.

## Logs and crashes

```bash
# iOS
xcrun simctl spawn booted log stream --level error --predicate 'process == "AppName"'
ls ~/Library/Logs/DiagnosticReports/ | grep -i appname          # crash reports

# Android
adb logcat --pid=$(adb shell pidof -s com.example.app) '*:W'    # warnings and worse from the app
adb logcat -b crash -d                                          # recent crashes
adb shell dumpsys activity activities | grep -E "mResumedActivity|topResumedActivity"   # current screen
```

Flutter: `flutter logs`. React Native: the Metro terminal shows JavaScript errors and `console` output. Hybrid apps: WebView console messages appear in logcat under the `chromium` or `Capacitor/Console` tags.

Start the log stream before the action you are investigating and stop it afterwards; a stream left running fills the session with noise.

## Changing device settings, and putting them back

Settings survive the test run. Anything you change, restore at the end, and say so in the report if you could not.

```bash
# Android
adb shell cmd uimode night yes | no
adb shell settings put system font_scale 1.3                    # restore: 1.0
adb shell settings put global window_animation_scale 0          # also transition_animation_scale, animator_duration_scale; restore: 1
adb shell cmd connectivity airplane-mode enable | disable
adb shell svc wifi disable | enable
adb shell settings put system accelerometer_rotation 0 && adb shell settings put system user_rotation 1   # landscape; 0 = portrait
```

iOS equivalents are the `simctl ui`, `simctl privacy` and `simctl status_bar` commands above (`xcrun simctl status_bar booted clear` restores the status bar).

## Which backend is this build talking to?

Look at the build configuration before running anything that creates, changes or deletes data: flavors and schemes, `--dart-define` values, `.env` files, `environment.*.ts`, `BuildConfig` fields, `xcconfig` files. If you cannot tell, ask. Do not run sign-up, purchase, messaging or deletion flows against production.
