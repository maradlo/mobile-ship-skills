# Flutter end-to-end tests

Three drivers are common. Use the one the project has; `pubspec.yaml` and the folders tell you.

| Driver | Tests live in | Strength | Limit |
|---|---|---|---|
| Maestro | `.maestro/*.yaml` | Black-box, tests the built app like a user, handles system UI | Sees only what Flutter exposes through semantics |
| Patrol | `patrol_test/` (Patrol 4; older projects use `integration_test/`) | Dart tests with full access to app code, plus native automation | Needs native setup in the Android and iOS projects |
| `integration_test` | `integration_test/` | First-party, no extra tooling | Cannot touch anything outside Flutter: permission dialogs, notifications, WebViews |

## Maestro with Flutter

Maestro reads Flutter's semantics tree. It does not see `Key`s.

- Text widgets and labelled buttons are visible by their text.
- Icons and custom-painted widgets need a label: `Icon(Icons.add, semanticLabel: 'Add item')`.
- For selectors that survive translation, give widgets a semantics identifier (Flutter 3.19 or newer):

  ```dart
  Semantics(
    identifier: 'login_submit',
    child: ElevatedButton(onPressed: _login, child: const Text('Sign in')),
  )
  ```
  ```yaml
  - tapOn:
      id: login_submit
  ```

- If `inspect_screen` (or a failing selector) shows one big node instead of separate widgets, semantics are being merged or excluded (`MergeSemantics`, `ExcludeSemantics`, a custom painter without semantics). That is also an accessibility problem for real users, so report it as a finding.
- Build once (`flutter build apk --debug`, `flutter build ios --simulator --debug`), install, then run flows. See `devices.md`.

Adding `Semantics` identifiers or labels is an app change: collect them and propose one diff.

## Patrol

Patrol tests are Dart. They can pump the app with test dependencies, use Flutter finders, and also drive native UI.

```dart
// patrol_test/login_test.dart
import 'package:flutter_test/flutter_test.dart';
import 'package:patrol/patrol.dart';
import 'package:my_app/main.dart';

void main() {
  patrolTest('signs in and lands on home', ($) async {
    await $.pumpWidgetAndSettle(const MyApp());

    await $(#emailField).enterText('qa@example.com');
    await $(#passwordField).enterText(const String.fromEnvironment('E2E_PASSWORD'));
    await $('Sign in').tap();

    if (await $.platform.mobile.isPermissionDialogVisible()) {
      await $.platform.mobile.grantPermissionWhenInUse();
    }

    await $(#homeScreen).waitUntilVisible();
  });
}
```

- `$(#key)` finds by `Key`, `$('text')` by text, `$(WidgetType)` by type; `.tap()`, `.enterText()`, `.scrollTo()`, `.waitUntilVisible()` wait for the widget on their own.
- Native automation lives under `$.platform.mobile` (shared), `$.platform.android` and `$.platform.ios`. Projects on Patrol 3 use `$.native` instead; follow the version in `pubspec.yaml`.
- Commands:

  ```bash
  patrol doctor                                   # checks the toolchain
  patrol test                                     # all tests in the test directory, on the connected device
  patrol test --target patrol_test/login_test.dart
  patrol test --flavor staging --dart-define E2E_PASSWORD="$E2E_PASSWORD"
  patrol develop --target patrol_test/login_test.dart   # hot restart while writing a test
  ```

- The test directory is `patrol_test` by default in Patrol 4 and can be changed with `test_directory` under the `patrol:` key in `pubspec.yaml`. Files must end in `_test.dart`.
- Setting Patrol up in a project that does not have it touches `pubspec.yaml`, the Android test runner and the iOS project (a UI test target). That is a substantial change: propose it, and point to Patrol's setup guide rather than improvising.
- Patrol publishes its own agent skills and an MCP server (`patrol_mcp`). If the project uses Patrol, suggest installing them; they track the installed version more closely than this file can.

## integration_test

```dart
// integration_test/app_test.dart
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:my_app/main.dart' as app;

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('signs in', (tester) async {
    app.main();
    await tester.pumpAndSettle();
    await tester.enterText(find.byKey(const Key('emailField')), 'qa@example.com');
    await tester.tap(find.text('Sign in'));
    await tester.pumpAndSettle();
    expect(find.byKey(const Key('homeScreen')), findsOneWidget);
  });
}
```

```bash
flutter devices
flutter test integration_test -d <device-id>
flutter test integration_test/app_test.dart -d <device-id> --dart-define E2E_PASSWORD="$E2E_PASSWORD"
```

The first system permission dialog stops these tests, because they cannot tap it. Grant permissions beforehand (`adb shell pm grant`, `xcrun simctl privacy`), or use Patrol or Maestro for those journeys.

## Flutter-specific reliability

- `pumpAndSettle()` never returns while an animation loops (progress indicators, shimmer, Lottie, video). Use `pump(const Duration(...))` or wait for a specific widget instead.
- Give the app a test entry point or `--dart-define` switches for the backend URL, feature flags and disabled animations, instead of patching code for tests. Proposing such a switch is an app change.
- Lists are lazy: scroll until the item exists before asserting on it.
- The keyboard covers the lower part of the screen on small devices. A tap on a hidden button fails in ways that look like a missing widget; scroll or hide the keyboard first.
- Web views inside the app (`webview_flutter`, in-app browsers, OAuth pages) are native UI: only Maestro or Patrol's native automation can drive them.
- Debug builds are slow and print jank warnings. Do not report performance from them.
