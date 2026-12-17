# Failure signatures

How to use this file: find the failing step (`codemagic.py steps`), read the end of its log (`codemagic.py logs`), then match the message below. Treat the match as a hypothesis and confirm it against the project before proposing a fix. The first error in a log is usually the cause; the last one is often a consequence.

For Xcode failures the step log is a summary. The real compiler output is in `/tmp/xcodebuild_logs/*.log`, which is only available if the workflow lists it under `artifacts`. If it does not, suggest adding it.

## Contents

- Before the build starts
- Configuration
- iOS signing
- iOS build
- Android build
- JavaScript and hybrid stacks
- Flutter
- Tests
- App Store Connect
- Google Play
- Infrastructure
- "Works on my machine"

## Before the build starts

| Evidence | Usual cause | Fix |
|---|---|---|
| Repository cannot be cloned, 401 or "access denied" | Revoked integration, expired deploy key, private submodule | Reconnect the repository in app settings; add an SSH key for submodules |
| Build stays `queued` | All of the team's concurrent builds are in use | Wait, or cancel builds nobody needs |
| Build stays `initializing` or `waiting` for a long time | Machine shortage or an incident | Check status.codemagic.io before changing anything |
| Status `skipped` | A `when:` condition was false | Intended, or fix the condition (variables need the `env.` prefix) |
| Status `timeout` | The build exceeded `max_build_duration` | Find the step that hung before raising the limit |

## Configuration

| Evidence | Usual cause | Fix |
|---|---|---|
| YAML or schema error shown before any step | Indentation, a tab character, an unknown key | Validate locally (`check-yaml`, the JSON schema) |
| "workflow not found" from the API | Workflow id is not in the file on that branch | Push the file, or use the right branch |
| A variable is empty in a script | Its group is not listed under `environment.groups`, or the name differs | Add the group; compare names exactly |
| Publishing step reports no artifacts | The `artifacts` glob does not match the output path | Fix the glob against the real path in the build log |
| `command not found` | Tool missing on that image or instance type | Install it in a script step, or pick the right machine |
| Change to the file has no effect | The build used the file from another branch or an older commit | Check which commit the build ran (`status`) |

## iOS signing

| Evidence | Usual cause | Fix |
|---|---|---|
| `No matching profiles found for bundle identifier "X" and distribution type "app_store"` | No uploaded profile for that bundle id and type, or the id in the file is wrong | Upload or fetch the profile in Code signing identities; fix `bundle_identifier` |
| `No signing certificate "iOS Distribution" found` / certificate and profile do not match | The profile was created with a different certificate | Recreate the profile with the uploaded certificate |
| `Provisioning profile "X" doesn't include the ... entitlement` / missing capability | A capability was enabled in Xcode but not on the App ID, or the profile is older than the change | Enable it in the Developer portal, regenerate the profile, upload it again |
| `requires a provisioning profile` for an extension target | No profile for the extension's bundle id | Add a profile for each extension |
| `Signing for "X" requires a development team` on a dependency target | A pod or package target is being signed | Disable signing for pod targets in a Podfile `post_install` hook |
| `Failed to set code signing settings for **/*.xcodeproj` | `xcode-project use-profiles` ran before the project existed, or the project format is unsupported | Run it after `pod install` / `cap sync` / `prebuild`; pass `--project` |
| `Did not find xcodeproj from /Users/builder/clone/ios` | Wrong path, or the iOS project is generated and was never generated | Set `working_directory` or the right path; run the generating step first |
| `Scheme "X" not found` | The scheme is not shared | In Xcode: Manage Schemes > Shared, commit `xcshareddata/xcschemes` |
| `A required agreement is missing or has expired` | Apple needs the account holder to accept new terms | The account holder signs in to the Developer portal and App Store Connect |
| Certificate is expired or revoked | It expired, or someone revoked it | New certificate and new profiles; upload both |
| Authentication errors against App Store Connect | Wrong or revoked API key, wrong issuer or key id, key without the App Manager role | Re-add the key; check the role |

## iOS build

| Evidence | Usual cause | Fix |
|---|---|---|
| `CocoaPods could not find compatible versions` / sandbox not in sync with `Podfile.lock` | Lockfile drift or an outdated spec repo | `pod install --repo-update` locally and commit `Podfile.lock`; do not delete the lockfile in CI |
| `The iOS deployment target ... is set to X, but the range of supported versions is ...` or a pod needs a higher minimum | Deployment target mismatch | Raise the target in the Podfile and the project together |
| `Module 'X' not found`, `No such module` | Pods not installed, building the `.xcodeproj` instead of the `.xcworkspace`, or a wrong scheme | Run `pod install`; build the workspace |
| Compiles locally, fails in CI with new Swift errors | A different Xcode version | Pin `environment.xcode` to the version used locally |
| Build "hangs at Xcode build done" or archive never finishes | Export step waiting on signing, or a script phase waiting for input | Read the xcodebuild log artifact; make script phases non-interactive |
| `Command PhaseScriptExecution failed` | A build phase script failed (bundling React Native, Crashlytics, SwiftLint) | The real error is a few lines above in the xcodebuild log |

## Android build

| Evidence | Usual cause | Fix |
|---|---|---|
| Vague `Gradle task bundleRelease failed with exit code 1`, works locally | Different Gradle or plugin versions; the wrapper is not committed | Commit `gradlew` and `gradle/wrapper/*` (check `.gitignore`) |
| `Unsupported class file major version` / `requires Java N` | JDK mismatch with the Android Gradle Plugin | Set `environment.java` to what the plugin needs |
| `Could not resolve` a dependency or plugin | A removed repository (jcenter), a private repository without credentials, or a network blip | Use `mavenCentral()` and `google()`; add credentials as variables; retry once for network errors |
| `Java heap space` / `GC overhead limit exceeded` / daemon disappeared | Not enough memory for Gradle | Set `org.gradle.jvmargs=-Xmx4g` in `gradle.properties`; consider a larger machine |
| `SDK location not found` | No `local.properties` on the machine | `echo "sdk.dir=$ANDROID_SDK_ROOT" > local.properties` in a script |
| `Keystore file ... not found` / `Keystore was tampered with, or password was incorrect` | Signing config does not read the `CM_KEYSTORE_*` variables, or wrong alias or password was saved | Fix the Gradle signing config; re-enter the keystore details in the UI |
| `Execution failed for task ':app:minifyReleaseWithR8'` / missing classes | Missing keep rules | Add the rules the error message lists |
| `Manifest merger failed` | Conflicting attributes between the app and a library | Follow the suggestion in the message (`tools:replace`) |
| `AAPT: error: resource ... not found` | A missing resource or a compileSdk mismatch | Fix the resource; align `compileSdk` with the libraries |

## JavaScript and hybrid stacks

| Evidence | Usual cause | Fix |
|---|---|---|
| `npm ci` fails: lockfile out of sync with `package.json` | The lockfile was not updated and committed | Run the install locally and commit the lockfile |
| `The engine "node" is incompatible` | Node version mismatch | Set `environment.node` |
| Metro: `Unable to resolve module` | Missing dependency, a case-sensitive path (macOS vs Linux), or stale cache | Fix the import; clear the build cache |
| Expo: native folders missing | `expo prebuild` did not run and `ios/` or `android/` are not committed | Add the prebuild step |
| Capacitor: the app shows old web content or a blank screen | The web build or `npx cap sync` did not run before the native build | Order the steps: install, build web, sync, native build |
| Capacitor: build fails after an upgrade | Node, Java or Xcode below what the Capacitor version requires | Raise the versions in `environment` |
| Cordova: `Could not find plugin` / platform errors | Platforms and plugins are not restored on a clean machine | Add the platform in a script step; keep `package.json` and `config.xml` in sync |

## Flutter

| Evidence | Usual cause | Fix |
|---|---|---|
| `version solving failed` | The SDK on the machine does not satisfy `pubspec.yaml` | Pin `environment.flutter` to the project's version, or use `fvm` |
| `Target of URI doesn't exist` for `*.g.dart` or localization files | Generated code is not committed and not generated in CI | Add `dart run build_runner build --delete-conflicting-outputs` or `flutter gen-l10n` |
| `flutter analyze` fails only in CI | A newer SDK with new lints | Pin the Flutter version |
| iOS fails right after `flutter build ipa` starts | Pods not installed, signing step missing | `pod install`, then `xcode-project use-profiles` before the build |
| App stuck on the splash screen in the release build only | An exception at startup in release mode, often a missing asset, a missing keep rule or a missing permission | Run a release build locally with logs attached |

## Tests

A failing test step means the workflow worked. Report the failing test names and assertion messages, then treat it as a testing problem: is the test wrong, is the code wrong, or is the test flaky? Do not suggest `ignore_failure: true` as a fix.

Tests that pass locally and fail in CI usually depend on time zone, locale, screen size, execution order, network access or leftover state.

## App Store Connect

| Evidence | Usual cause | Fix |
|---|---|---|
| `The bundle version must be higher than the previously uploaded version` / duplicate build number | The build number was not increased | Take it from the store (see `signing-and-publishing.md`) |
| `Invalid Pre-Release Train. The train version 'X' is closed for new build submissions` | That marketing version has already been released | Raise the marketing version (ask the user) |
| `Missing Purpose String` / `NSxxxUsageDescription` | A permission is used without a description in `Info.plist` | Add the description (app change) |
| `Missing Compliance` blocks testing | The export compliance question is unanswered | Set `ITSAppUsesNonExemptEncryption` in `Info.plist` |
| `Missing privacy manifest` / required reason API warnings | The app or an SDK lacks `PrivacyInfo.xcprivacy` entries | Add the manifest; update the SDK |
| Upload succeeded, nothing in TestFlight | Processing takes time, or Apple emailed about a problem | Wait, then check the account's email |
| Build must use a newer Xcode or SDK | Apple raised the minimum SDK | Raise `environment.xcode` |

## Google Play

| Evidence | Usual cause | Fix |
|---|---|---|
| `403 ... The caller does not have permission` | The service account lacks access to the app, or its permission is very new | Grant access in Play Console; new grants can take hours |
| `Package not found: com.example.app` | The first build was never uploaded by hand, or the package name differs | Upload the first build manually; check `applicationId` |
| `Version code N has already been used` / `Cannot update a published APK` | Duplicate `versionCode` | Take the number from the store |
| `Only releases with status draft may be created on draft app` | The app is still a draft in Play Console | `submit_as_draft: true` until the first release is published |
| `APK has not been signed with the upload certificate` / signed in debug mode | Wrong keystore, or the release build type uses the debug config | Fix the signing config; use the registered upload key |
| `For uploading an AppBundle you must be enrolled in Play Signing` | Play App Signing is off | Enable it in Play Console |
| `This Edit has been deleted` | Two builds published at the same time | Run them one after another |
| `changesNotSentForReview` errors | The app needs changes sent for review by hand | Set `changes_not_sent_for_review: true`, then send them in Play Console |
| Target API level too low | Google raised the required `targetSdk` | Raise `targetSdk` (app change, may need code changes) |
| 5xx from Google | Google's servers | Retry later |

## Infrastructure

Timeouts while downloading, connection resets, `Failed to pack new cache`, a machine that never starts: these are not caused by the project. Retry once. If it repeats, check status.codemagic.io and tell the user; changing the configuration to chase an outage wastes their time.

## "Works on my machine"

When a build fails in CI and passes locally, compare in this order: the commit that was built; tool versions (Xcode, Flutter, Node, Java, CocoaPods, Gradle); committed lockfiles and wrappers; generated files that exist locally and are ignored by git; environment variables and secrets; file name case (macOS is case-insensitive, Linux is not); cache. One of these explains almost every case.
