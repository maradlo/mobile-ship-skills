# Flutter: unit, widget and golden tests

## Discover first

- `pubspec.yaml` dev dependencies tell you the toolkit: `flutter_test` (always), `mocktail` or `mockito`, `bloc_test`, `alchemist` or `golden_toolkit` for goldens, `patrol` / `integration_test` for device tests.
- `.fvmrc` or `.fvm/fvm_config.json`: the project pins its Flutter version with FVM. Prefix every command with `fvm` (`fvm flutter test`).
- `melos.yaml` or a `workspace:` key in the root `pubspec.yaml`: a monorepo. Tests run per package; look for `melos run test` or similar scripts.
- `build_runner`, `freezed`, `json_serializable`, `flutter gen-l10n`: generated code. If generated files are not committed, generate them before analysing or testing: `dart run build_runner build --delete-conflicting-outputs`.
- `analysis_options.yaml`: the lint set the team agreed on.
- `dart_test.yaml`: tags, timeouts, presets.

## Commands

```bash
flutter pub get
dart format --output=none --set-exit-if-changed .   # formatting check, changes nothing
flutter analyze
flutter test                                        # everything under test/
flutter test test/features/cart/cart_bloc_test.dart
flutter test --plain-name "applies the discount"
flutter test --coverage                             # writes coverage/lcov.info
flutter test --tags golden        |  --exclude-tags golden
flutter test --test-randomize-ordering-seed random  # exposes order dependence
flutter test --reporter expanded
flutter test --file-reporter json:.mobile-ship/reports/flutter-tests.json
```

Coverage summary: `lcov --summary coverage/lcov.info` if `lcov` is installed. Generated files (`*.g.dart`, `*.freezed.dart`) inflate or distort the number; `lcov --remove coverage/lcov.info '*.g.dart' '*.freezed.dart' -o coverage/lcov.info` filters them.

## Unit tests

Plain Dart logic uses `test()` and needs no Flutter binding.

```dart
import 'package:flutter_test/flutter_test.dart';
import 'package:mocktail/mocktail.dart';

class MockCartRepository extends Mock implements CartRepository {}

void main() {
  late MockCartRepository repository;
  late CartService service;

  setUp(() {
    repository = MockCartRepository();
    service = CartService(repository);
  });

  test('total includes the discount', () async {
    when(() => repository.items()).thenAnswer((_) async => [item(price: 100)]);

    expect(await service.total(discountPercent: 10), 90);
    verify(() => repository.items()).called(1);
  });
}
```

- `mocktail` needs `registerFallbackValue(...)` in `setUpAll` for custom types matched with `any()`.
- Prefer hand-written fakes for repositories with behaviour; mocks for simple collaborators.
- Time: inject a clock (`package:clock`) or use `fakeAsync` and `async.elapse(...)`. Tests that call `DateTime.now()` or really wait are the main source of flakiness.
- Streams: `expectLater(stream, emitsInOrder([...]))`.
- Bloc: `blocTest<CartBloc, CartState>('...', build: ..., act: (bloc) => bloc.add(...), expect: () => [...])`.
- Riverpod: create a `ProviderContainer(overrides: [...])`, `addTearDown(container.dispose)`, read providers from it.
- Platform channels and plugins have no native side in tests. Mock at the plugin's own seam when it offers one (`SharedPreferences.setMockInitialValues({})`), otherwise wrap the plugin behind an interface the app owns and fake that.

## Widget tests

```dart
testWidgets('shows an error when the email is empty', (tester) async {
  await tester.pumpWidget(const MaterialApp(home: LoginScreen()));

  await tester.tap(find.byKey(const Key('login_submit')));
  await tester.pump();

  expect(find.text('Enter your email'), findsOneWidget);
});
```

- Give the widget the ancestors it needs: `MaterialApp` (or the app's own wrapper), localization delegates, theme, providers or blocs, a router. Most "No MediaQuery / No Material / No Directionality found" failures are a missing ancestor. Many projects have a `pumpApp` helper; use it.
- `pump()` advances one frame; `pump(duration)` advances time; `pumpAndSettle()` waits until no frames are scheduled and **times out on infinite animations** (progress indicators, shimmer, Lottie). With those on screen, pump for a fixed duration instead.
- Finders, from most to least robust: `find.byKey`, `find.bySemanticsLabel`, `find.text`, `find.byType`. Adding keys to app widgets is an app change: propose it.
- Screen size: `tester.view.physicalSize = const Size(1080, 2400); tester.view.devicePixelRatio = 3; addTearDown(tester.view.reset);`. The default test surface is 800x600 logical pixels, which hides overflow that happens on phones.
- Text scale and accessibility: wrap in `MediaQuery(data: MediaQueryData(textScaler: TextScaler.linear(2.0)), child: ...)` and assert there is no overflow (`tester.takeException()` is null).
- Scrolling lists build lazily: `await tester.scrollUntilVisible(finder, 200)` before asserting on items further down.
- `Image.network` fails in tests because HTTP is blocked. Inject an image provider, or use a package such as `network_image_mock`.
- Navigation: assert on what the next screen shows, or use a mock observer; with `go_router`, pump the real router with a test configuration.

## Golden tests

```dart
testWidgets('PrimaryButton golden', (tester) async {
  await tester.pumpWidget(wrap(const PrimaryButton(label: 'Pay')));
  await expectLater(find.byType(PrimaryButton), matchesGoldenFile('goldens/primary_button.png'));
}, tags: ['golden']);
```

- Create or update baselines: `flutter test --update-goldens` (add a path or `--tags golden` to limit it). Updating existing baselines needs the user's yes.
- On a mismatch Flutter writes `failures/<name>_masterImage.png`, `_testImage.png`, `_isolatedDiff.png` and `_maskedDiff.png` next to the test. Point the user to these files.
- Fonts: by default tests render text with a placeholder font (solid blocks). Real text needs the fonts loaded in the test setup (`FontLoader`), or a helper package. `alchemist` handles this and separates CI goldens (blocked-out text, stable across machines) from platform goldens. `golden_toolkit` is discontinued; do not add it to new projects.
- Pixels differ between macOS, Linux and Windows. Record and verify on the same OS as CI. If developers use macOS and CI uses Linux, either run golden tests only in CI or use a setup built for that (alchemist's CI mode).
- Fix everything that can vary: size, pixel ratio, theme, locale, text scale, the clock, random data. Pump to a settled frame; freeze animations.
- Tag golden tests so they can be run or skipped on their own.

## Traps

- `flutter test` runs tests of one file in one isolate, in order. State left in singletons, `GetIt`, static fields or `SharedPreferences` leaks between tests; reset it in `setUp` / `tearDown`.
- Pending timers at the end of a widget test fail it ("A Timer is still pending"). Pump past the timer, or dispose the widget by pumping an empty container.
- An exception thrown inside the framework is reported by the test binding; `tester.takeException()` retrieves it when the exception is the expected behaviour.
- `integration_test/` and `patrol_test/` are device tests. They need a simulator and belong to the mobile-e2e skill.
- Do not edit generated files to make a test pass; change the source and regenerate.
