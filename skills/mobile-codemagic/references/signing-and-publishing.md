# Signing, build numbers and publishing on Codemagic

Most red release builds are signing or store problems, and most of the fixes are not in the repository: they are in the Codemagic UI, the Apple Developer portal or the Play Console. You cannot perform those steps. Your job is to identify exactly which one is missing and tell the user where to click.

## Contents

- iOS signing
- Android signing
- Build numbers
- TestFlight and the App Store
- Google Play
- Firebase App Distribution
- What each setting does to real people

## iOS signing

The recommended setup uses Codemagic's code signing identities.

One-time, in the UI:
1. Apple Developer Program membership and an app identifier (bundle id) with the capabilities the app uses.
2. An App Store Connect API key with the App Manager role. Add it under Team integrations > Developer Portal > Manage keys, with a name. That name is what `integrations.app_store_connect` refers to.
3. Team settings > codemagic.yaml settings > Code signing identities: upload or generate the distribution certificate and the provisioning profile for the bundle id, plus one profile per app extension.

In the file:

```yaml
integrations:
  app_store_connect: My key name
environment:
  ios_signing:
    distribution_type: app_store      # app_store | ad_hoc | development | enterprise
    bundle_identifier: com.example.app
scripts:
  - name: Set up code signing
    script: xcode-project use-profiles
```

- `distribution_type: app_store` for TestFlight and the App Store; `ad_hoc` for Firebase App Distribution and similar.
- `bundle_identifier` also fetches profiles for extensions that start with it (`com.example.app.NotificationService`).
- Alternatively list exact files: `ios_signing: { provisioning_profiles: [ref], certificates: [ref] }`. The two styles cannot be mixed.
- `xcode-project use-profiles` writes the signing settings into the Xcode project and creates `~/export_options.plist`. It must run after dependencies that generate project files (`pod install`, `flutter pub get`, `npx cap sync`, `expo prebuild`) are in place.
- For builds that should only ever reach internal TestFlight testers, without beta review: `xcode-project use-profiles --custom-export-options='{"testFlightInternalTestingOnly": true}'`. Such a build can never be promoted to external testers or the store.

Building the IPA:
- Flutter: `flutter build ipa --release --export-options-plist=/Users/builder/export_options.plist`
- Everything else: `xcode-project build-ipa --workspace "ios/App.xcworkspace" --scheme "App"` (or `--project`). Output lands in `build/ios/ipa/`.

## Android signing

One-time: upload the keystore under Code signing identities > Android keystores with a reference name, alias and passwords. Codemagic cannot give the file back, so the team must keep its own copy; losing an upload key means going through Google's reset process.

```yaml
environment:
  android_signing:
    - keystore_reference
```

This sets `CM_KEYSTORE_PATH`, `CM_KEYSTORE_PASSWORD`, `CM_KEY_ALIAS`, `CM_KEY_PASSWORD`. The Gradle file has to use them. For `android/app/build.gradle` (Groovy):

```groovy
signingConfigs {
    release {
        if (System.getenv()["CI"]) {
            storeFile file(System.getenv()["CM_KEYSTORE_PATH"])
            storePassword System.getenv()["CM_KEYSTORE_PASSWORD"]
            keyAlias System.getenv()["CM_KEY_ALIAS"]
            keyPassword System.getenv()["CM_KEY_PASSWORD"]
        } else {
            // the project's existing local signing (key.properties)
        }
    }
}
buildTypes { release { signingConfig signingConfigs.release } }
```

Kotlin DSL uses `System.getenv("CM_KEYSTORE_PATH")` and `signingConfigs.create("release") { ... }`. This is a change to the app's build file: propose it and wait. Cordova passes the same variables through `build.json` (see the Cordova template).

A release build signed with the debug key builds fine and is rejected by Google Play, so check that `buildTypes.release.signingConfig` really points at the release config.

## Build numbers

Stores reject a build number they have seen before, and they never forget one, including numbers of builds that were deleted or rejected.

- iOS (`CFBundleVersion`): must increase within a version. Ask the store:
  - for TestFlight uploads: `app-store-connect get-latest-testflight-build-number "$APP_STORE_APPLE_ID"`
  - for App Store submissions: `app-store-connect get-latest-app-store-build-number "$APP_STORE_APPLE_ID"`

  then `agvtool new-version -all $(( LATEST + 1 ))` in the folder with the Xcode project, or `--build-number` for Flutter. `APP_STORE_APPLE_ID` is the numeric Apple ID under App Information, and these commands need the App Store Connect integration or key.
- Android (`versionCode`): must increase across all tracks. `google-play get-latest-build-number --package-name "$PACKAGE_NAME"` (needs `GOOGLE_PLAY_SERVICE_ACCOUNT_CREDENTIALS`), then pass it to Gradle as `-PversionCode=N`, or `--build-number` for Flutter. Gradle has to read the property:

  ```groovy
  versionCode((project.findProperty('versionCode') ?: '1').toInteger())
  ```
- The marketing version (`1.4.0`) stays under the team's control in the repository. Do not invent or bump it; ask.
- When the lookup returns nothing (a new app), fall back deliberately, for example to `$BUILD_NUMBER`, or fail the build. A silent fallback to 1 on an existing app produces a duplicate-number rejection.

## TestFlight and the App Store

```yaml
publishing:
  app_store_connect:
    auth: integration                 # uses integrations.app_store_connect
    submit_to_testflight: false
    # expire_build_submitted_for_review: false
    # beta_groups: [External testers]
    submit_to_app_store: false
    # cancel_previous_submissions: false
    # release_type: MANUAL            # MANUAL | AFTER_APPROVAL | SCHEDULED
    # earliest_release_date: 2027-01-31T14:00:00+00:00
    # phased_release: true
```

Without the integration, use `api_key: $APP_STORE_CONNECT_PRIVATE_KEY`, `key_id: $APP_STORE_CONNECT_KEY_IDENTIFIER`, `issuer_id: $APP_STORE_CONNECT_ISSUER_ID` from a variable group. Publishing with an app-specific password is deprecated.

- The app record must already exist in App Store Connect. The first version usually needs manual work there (screenshots, privacy details) that no build can do.
- Uploading alone makes the build available to internal testers once Apple has processed it.
- `submit_to_testflight: true` sends the build to beta review so external groups in `beta_groups` can get it.
- `submit_to_app_store: true` sends it to App Store review. With `release_type: AFTER_APPROVAL` it goes live by itself when approved.
- Submission steps run after the build in post-processing, which does not use build minutes and does not report back in real time. The build has to appear in App Store Connect within 15 minutes and post-processing gives up after 120 minutes. Check the build's App Store Connect status (`codemagic.py status`) or the emails from Apple.
- Export compliance: set `ITSAppUsesNonExemptEncryption` in `Info.plist` (false for apps that only use standard HTTPS), or every build waits for someone to answer the question in App Store Connect. That is an app change: propose it.

## Google Play

```yaml
publishing:
  google_play:
    credentials: $GOOGLE_PLAY_SERVICE_ACCOUNT_CREDENTIALS
    track: internal                   # internal | alpha | beta | production | a custom closed track
    submit_as_draft: true
    # rollout_fraction: 0.1           # staged rollout; cannot be combined with submit_as_draft
    # in_app_update_priority: 0
    # changes_not_sent_for_review: false
    # release_promotion: { track: alpha, promote_as_draft: true }
```

One-time: a Google Cloud service account with access to the app in Play Console (Users and permissions), its JSON key stored as the secret `GOOGLE_PLAY_SERVICE_ACCOUNT_CREDENTIALS` in a variable group, and the Google Play Android Developer API enabled. New service account permissions can take hours to become effective.

- The very first build of an app has to be uploaded to Play Console by hand. Until then the API answers "Package not found".
- New apps must be uploaded as App Bundles (`.aab`), and Play App Signing must be enabled.
- While the app itself is still in draft state in Play Console, only `submit_as_draft: true` works.
- `track: production` without `submit_as_draft` and without `rollout_fraction` releases to everyone as soon as Google approves.
- The `GOOGLE_PLAY_TRACK` environment variable overrides `track` for one build. Treat a build started with it as publishing to that track.
- Two publishing builds for the same app at the same time collide ("This Edit has been deleted"). Run them one after another.

## Firebase App Distribution

```yaml
publishing:
  firebase:
    firebase_service_account: $FIREBASE_SERVICE_ACCOUNT
    android:
      app_id: 1:1234567890:android:abcdef
      groups: [testers]
      artifact_type: apk
    ios:
      app_id: 1:1234567890:ios:abcdef
      groups: [testers]
```

iOS builds for Firebase need `distribution_type: ad_hoc` and the testers' devices in the profile. Testers are notified by email when a build arrives, so this is an outward action like any other.

## What each setting does to real people

| Setting | Who is affected | Can it be undone? |
|---|---|---|
| Upload to App Store Connect, no submission | Internal TestFlight testers, after processing | The build number is spent; the build can be expired |
| `submit_to_testflight: true` + `beta_groups` | External testers, after beta review | Testers have already been notified |
| `submit_to_app_store: true`, `release_type: MANUAL` | Apple's reviewers; users only after someone releases | The submission can be withdrawn before release |
| `release_type: AFTER_APPROVAL` | All users on approval | No; only a new version fixes it |
| Play `internal` + draft | Nobody until a person releases the draft | Yes, discard the draft |
| Play `internal` / `alpha` / `beta` without draft | Testers on that track | A new build with a higher version code |
| Play `production` with `rollout_fraction` | That share of users | Rollout can be halted; installed updates stay |
| Play `production` without draft or fraction | All users | No |

Use this table when writing the confirmation question for a release.
