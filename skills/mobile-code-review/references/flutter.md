# Flutter and Dart review checklist

Static checks first:

```bash
dart format --output=none --set-exit-if-changed .
flutter analyze
flutter test
flutter pub outdated            # informational: how far behind the dependencies are
```

Check `analysis_options.yaml`: a project without `flutter_lints` (or a stricter set) and with many `ignore:` comments has switched off its cheapest reviewer. That is worth one finding, not fifty.

## Contents

- Correctness
- Lifecycle and async
- State management
- Architecture and conventions
- Performance
- Platform and release
- Security pointers

## Correctness

- **`BuildContext` after `await`.** Using `context` (navigation, `ScaffoldMessenger`, `Theme.of`) after an async gap without `if (!context.mounted) return;` (or `mounted` inside a `State`) crashes or acts on the wrong screen when the user has left.
- **Null assertions.** Every `!` and `late` is a claim that can fail at runtime. Check the ones on data from the network, platform channels, route arguments and `firstWhere` without `orElse`.
- **JSON parsing.** `as String` and `as int` on decoded JSON throw on a missing or differently typed field; integers that arrive as doubles; dates parsed without a time zone. Look at what the API can really return.
- **Equality.** State and model classes compared without `==` and `hashCode` (or `Equatable`, `freezed`) make blocs emit duplicates or skip emissions, and break `Set` and `Map` lookups.
- **Collections mutated in place** and then emitted as "new" state: listeners see the same instance and do not rebuild.
- **Error handling.** `catch (e)` that swallows everything, `Future`s that are neither awaited nor handled (`unawaited_futures`), errors shown to the user as raw exception text.
- **Money and decimals** in `double`. Use integer minor units or a decimal type.
- **Dates and time zones.** `DateTime.now()` compared with server UTC times; date-only values that shift by a day.
- **Localization.** Hard-coded user-facing strings in a project that uses `intl` or ARB files; string concatenation where a placeholder is needed; plural forms.

## Lifecycle and async

- **Not disposed:** `AnimationController`, `TextEditingController`, `FocusNode`, `ScrollController`, `StreamSubscription`, `Timer`, listeners added with `addListener`. Each needs a matching `dispose`, `cancel` or `removeListener` in `dispose()`.
- **`setState()` after `dispose()`:** an async callback completes after the widget is gone. Guard with `mounted`.
- **Futures created in `build`:** `FutureBuilder(future: fetch())` restarts the request on every rebuild. The future belongs in `initState` or in the state layer.
- **Work started in `build`** at all: network calls, navigation, subscriptions.
- **Races:** two requests in flight where the slower, older one overwrites the newer result (search-as-you-type, quick tab switches). Look for cancellation or a "latest wins" check.
- **Double submission:** a button without a loading or disabled state that starts the same request on every tap.
- **App lifecycle:** timers, streams, location and camera that keep running in the background; state that is not refreshed on resume.

## State management

Judge by the pattern the project uses, not by preference.

- **Bloc / Cubit:** `emit` after `close`; mutable state objects; business logic in widgets instead of in the bloc; events added from `build`; one bloc that knows about another's internals; `BlocProvider` creating a bloc above where it is needed, so it lives for the whole app.
- **Riverpod:** `ref.read` in `build` where `ref.watch` is needed (stale UI), `ref.watch` inside callbacks (use `read`); providers that should be `autoDispose` and keep data from a previous user or screen; side effects in provider bodies.
- **Provider / ChangeNotifier:** `notifyListeners()` after dispose; `context.watch` in callbacks; a notifier that rebuilds the whole tree because it is consumed too high up.
- **`setState`** for anything shared between screens, or holding large state in a widget that is rebuilt from above and loses it.
- **Global singletons** (`GetIt` and friends) that hold user data and are not reset on sign-out.

## Architecture and conventions

- Does the change follow the project's layering (for example presentation, domain, data)? Widgets that call HTTP clients or databases directly in a project that has repositories.
- Feature code that imports another feature's internals.
- Dependencies reached through globals where the project injects them.
- Generated files edited by hand (`*.g.dart`, `*.freezed.dart`), or generated files out of date with their source.
- New dependencies: is the package maintained, does it duplicate one the project already has, is the version constraint sane (no `any`, no unpinned git refs)?
- Very large `build` methods and widgets built by helper functions instead of widget classes: harder to read and worse for rebuild performance.

## Performance

Flag these only on paths that matter (lists, animations, frequently rebuilt screens), and suggest measuring in profile mode on a real device.

- `ListView(children: [...])` or `Column` inside `SingleChildScrollView` for long or unbounded lists; use `ListView.builder` or slivers.
- `shrinkWrap: true` with `NeverScrollableScrollPhysics` on long lists nested in scroll views: every item is built and laid out.
- Missing `const` constructors where they are free; rebuilding large subtrees because state sits too high. `setState` at the top of a screen for a change in one small part.
- Expensive work in `build`: sorting, filtering, parsing, regular expressions, `MediaQuery.of(context)` for a single value in a widget that then rebuilds on every metrics change.
- `Opacity`, `ClipRRect` and `BackdropFilter` around large or animated areas; they force offscreen layers.
- Images decoded at full resolution for small display sizes (no `cacheWidth` / `cacheHeight`, no resized variants from the server); unbounded image caches.
- Heavy synchronous work (large JSON, crypto, image processing) on the UI isolate; move it to `compute` or an isolate.
- Animations driven by `setState` on a large widget instead of `AnimatedBuilder` or similar with a child.
- Lists without stable `Key`s where items reorder or keep local state.

## Platform and release

- New plugin or permission: `Info.plist` usage descriptions, `AndroidManifest.xml` permissions, runtime permission handling and the denied path.
- Platform channel calls without `try`/`catch` for `PlatformException` and `MissingPluginException`.
- Platform-specific code paths (`Platform.isIOS`) that were only tested on one platform.
- `kDebugMode` or `assert`-only code that the release build depends on.
- Minimum iOS and Android versions raised by a new dependency.
- Flavors: a value added for one flavor and forgotten for the others.

## Security pointers

Covered in detail in `security.md`. Flutter-specific places to look: tokens in `SharedPreferences` instead of `flutter_secure_storage`; secrets in Dart source, `--dart-define` values or bundled `.env` assets (all of them ship inside the app and can be extracted); `print` and `debugPrint` of tokens or personal data; `WebView` with unrestricted JavaScript and navigation; `badCertificateCallback` returning `true`; deep link parameters used without validation.
