# codemagic.yaml reference

The file must be named `codemagic.yaml` and sit in the repository root. Codemagic reads it from the branch being built, so a change only takes effect once it is pushed to that branch.

Codemagic changes over time. When a key here disagrees with the official documentation (docs.codemagic.io) or with the JSON schema at `https://codemagic.io/codemagic-schema.json`, they win.

## Contents

- Skeleton
- Workflow keys
- Environment
- Triggering
- Scripts and test reports
- Artifacts and cache
- Publishing (overview)
- Built-in variables
- Reuse with anchors
- Monorepos
- Running tests in CI
- Habits that keep CI trustworthy

## Skeleton

```yaml
workflows:
  my-workflow:                  # workflow id: this is what the API calls workflow_id
    name: My workflow           # shown in the UI
    instance_type: mac_mini_m2
    max_build_duration: 60      # minutes, 1-120
    working_directory: apps/mobile   # optional, for monorepos
    integrations:
      app_store_connect: My key name
    environment: {}
    cache: {}
    triggering: {}
    scripts: []
    artifacts: []
    publishing: {}
```

## Workflow keys

- `instance_type`: `mac_mini_m2`, `mac_mini_m4`, `linux_x2`, `linux_x4`, `windows_x2`. Everything except `mac_mini_m2` needs billing enabled. iOS builds need a mac. Linux is the cheaper choice for Android-only work and checks.
- `max_build_duration`: a build that runs longer ends with status `timeout`. Set it near what a healthy build takes plus a margin, so a hung build does not burn the full 120 minutes.
- `inputs`: values asked for when a build is started; referenced as `${{ inputs.name }}`. The API passes them in `inputs`.
- `labels`: free-form tags on the build.

## Environment

```yaml
environment:
  groups:                 # variable groups defined in the Codemagic UI (team or app level)
    - google_play
  vars:                   # public, non-secret values only
    PACKAGE_NAME: "com.example.app"
  ios_signing:            # see signing-and-publishing.md
    distribution_type: app_store
    bundle_identifier: com.example.app
  android_signing:
    - keystore_reference
  flutter: stable         # channel, version, or "fvm"
  xcode: latest           # latest, edge, or a version; also selects the macOS image
  cocoapods: default
  node: lts
  npm: default
  java: 17
  ndk: r27
  ruby: default
  ubuntu: 24.04
```

- Secrets go in variable groups marked **Secret** in the UI, never in `vars`. Variables defined in the UI must belong to a group, and the group must be listed under `groups` to be visible.
- Binary secrets (keystores, `.p8`, `.p12`) are stored base64-encoded and decoded in a script, unless you use Codemagic's code signing identities, which is simpler.
- Pin tool versions for release workflows. `latest` moves, and a release should not change behaviour because an image was updated.

## Triggering

```yaml
triggering:
  events:                 # push, pull_request, pull_request_labeled (GitHub), tag
    - pull_request
  branch_patterns:
    - pattern: main
      include: true
      source: false       # for pull requests: false = target branch, true = source branch
  tag_patterns:
    - pattern: 'v*'
      include: true
  cancel_previous_builds: true
```

- Without `events`, a workflow only runs when started by hand or through the API. That is the right default for anything that publishes.
- Automatic triggers need the repository webhook to exist (app settings > Webhooks).
- Builds started through the API ignore `triggering` entirely.
- `when:` skips a whole workflow or a single step: `when: { condition: "env.CM_BRANCH == 'main'" }` (variables need the `env.` prefix), or `when: { changeset: { includes: ['apps/mobile/'] } }` to build only when relevant files changed. A skipped build ends with status `skipped`.

## Scripts and test reports

```yaml
scripts:
  - echo "one-liner"
  - name: Unit tests
    script: |
      mkdir -p test-results
      flutter test --machine > test-results/flutter.json
    test_report: test-results/flutter.json   # JUnit XML or Flutter --machine JSON
    ignore_failure: false
```

- Each script is a step; a non-zero exit fails the build unless `ignore_failure: true`.
- Do not put `ignore_failure: true` on test or analysis steps of a release workflow. It turns a failing check into a green build, which defeats the purpose of running it.
- `test_report` takes a glob and shows results in the build page.
- Scripts run in the repository root (`$CM_BUILD_DIR`) unless `working_directory` is set.

## Artifacts and cache

```yaml
artifacts:
  - build/**/outputs/**/*.aab
  - build/ios/ipa/*.ipa
  - /tmp/xcodebuild_logs/*.log     # the first place to look when an Xcode build fails
cache:
  cache_paths:
    - $FLUTTER_ROOT/.pub-cache
    - $HOME/.gradle/caches          # not $HOME/.gradle as a whole
    - $HOME/Library/Caches/CocoaPods
    - $CM_BUILD_DIR/node_modules
```

Publishing only uploads files matched by `artifacts`. A release build with a wrong glob finishes green and publishes nothing, so check the pattern against the real output path. Caching Xcode DerivedData does not speed up iOS builds. A stale cache is a common cause of "works locally, fails in CI"; clearing it in the UI is a cheap experiment.

## Publishing (overview)

```yaml
publishing:
  email:
    recipients: [team@example.com]
    notify: { success: true, failure: true }
  slack:
    channel: '#builds'
  app_store_connect: { ... }   # TestFlight and App Store
  google_play: { ... }         # Google Play tracks
  firebase: { ... }            # Firebase App Distribution
  scripts:                     # run after publishing
    - echo "done"
```

Details and the consequences of each setting are in `signing-and-publishing.md`. Build scripts can also publish on their own (`fastlane`, `app-store-connect publish`, `firebase appdistribution:distribute`); `codemagic.py check-yaml` flags those.

## Built-in variables

`CI=true`, `CM_BUILD_DIR` (repository root on the machine), `CM_BUILD_ID`, `CM_PROJECT_ID` (the app id), `CM_BRANCH`, `CM_TAG`, `CM_COMMIT`, `CM_PULL_REQUEST`, `CM_PULL_REQUEST_NUMBER`, `CM_WORKFLOW_NAME`, `BUILD_NUMBER` (how many times this workflow has been built), `PROJECT_BUILD_NUMBER` (builds of the whole app), `CM_KEYSTORE_PATH`, `CM_KEYSTORE_PASSWORD`, `CM_KEY_ALIAS`, `CM_KEY_PASSWORD` (set when `android_signing` is used).

## Reuse with anchors

```yaml
definitions:
  scripts:
    - &get_packages
      name: Get packages
      script: flutter pub get
workflows:
  checks:
    scripts:
      - *get_packages
```

`<<: *name` merges a mapping. Anchors keep a long file consistent, but a merged `publishing` block is easy to overlook; when reviewing, expand what each workflow really contains (`check-yaml` does this when PyYAML is installed).

## Monorepos

One `codemagic.yaml` in the repository root, one workflow per app, each with its own `working_directory`. Combine with `when: changeset:` so a change in one app does not build the others.

## Running tests in CI

- Unit and widget tests run anywhere.
- iOS simulators are available on macOS machines: `xcrun simctl list devices available` shows them, and the list depends on the Xcode version.
- Android emulators do **not** work on Codemagic's macOS machines, because Apple silicon virtual machines cannot nest virtualization. Use `linux_x2` or `linux_x4` for emulator tests, or a device farm such as Firebase Test Lab, emulator.wtf or Maestro Cloud.
- Detox on iOS needs `applesimutils` (`brew tap wix/brew && brew install applesimutils`) before `detox build` and `detox test`.

## Habits that keep CI trustworthy

- One workflow that only checks and runs on every pull request; separate workflows that release.
- Release workflows run the same checks before building, so a release cannot skip them.
- The mildest publishing destination by default; wider audiences are a deliberate change.
- Build numbers come from the store (see `signing-and-publishing.md`), not from a counter that resets.
- No secret ever appears in the file or in a script's output (`set -x` and `env` dumps leak them into logs).
