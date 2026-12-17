# Native Android review checklist (Kotlin, Compose, Views)

Static checks first, through the Gradle wrapper:

```bash
./gradlew lintDebug                    # report: <module>/build/reports/lint-results-debug.html
./gradlew detekt ktlintCheck           # only if the project has them
./gradlew testDebugUnitTest
./gradlew :app:dependencies --configuration releaseRuntimeClasspath   # when dependencies changed
```

Read new Lint findings in the changed files. Check `lint.xml`, the lint baseline file and `@Suppress` / `@SuppressLint` annotations in the diff: each one is a decision someone made to stop looking.

## Contents

- Correctness
- Lifecycle and memory
- Coroutines and Flow
- Compose
- Views and Fragments
- Data and background work
- Architecture and conventions
- Performance
- Manifest, build and release
- Security pointers

## Correctness

- **Null handling:** `!!`, `lateinit` read before initialization, platform types from Java APIs treated as non-null, `first()` and `single()` on collections that can be empty, `requireNotNull` on data from outside.
- **Process death and configuration changes:** state held only in an Activity, Fragment or plain `remember` is lost on rotation or when the system kills the app in the background. Look for `rememberSaveable`, `SavedStateHandle`, or a deliberate decision not to restore. Navigation arguments read with `!!` on a path that restoration can take.
- **Serialization:** kotlinx.serialization or Moshi models with non-null fields the API can omit; missing default values; enums without a fallback for new values; Gson creating objects with nulls in non-null Kotlin fields.
- **Equality and immutability:** UI state classes with `var` or mutable collections, mutated in place, so `StateFlow` sees no change and the UI does not update.
- **Money and time:** `Double` or `Float` for currency; `java.util.Date` and manual offsets instead of `java.time`; time zone assumptions.
- **Resources:** hard-coded user-facing strings; plurals built by hand; string formatting with the wrong locale.
- **Error handling:** `catch (e: Exception)` that also swallows `CancellationException` (breaks coroutine cancellation); `runCatching` used the same way; errors logged and forgotten.

## Lifecycle and memory

- **Leaks:** an Activity, Fragment, View or its `Context` stored in a ViewModel, a singleton, a companion object or a long-lived callback. ViewModels must not hold views or activity contexts; use the application context when a context is needed.
- **Fragment view binding** kept after `onDestroyView` (the `_binding = null` pattern exists for this); observers bound to the fragment's lifecycle instead of `viewLifecycleOwner`.
- **Listeners, receivers and callbacks** registered without a matching unregister in the opposite lifecycle method.
- **Work that outlives its screen** by accident, or work that should outlive it but is tied to `viewModelScope` and gets cancelled (uploads, important writes belong to WorkManager or an application scope).
- **One-off events** (navigation, snackbars) modelled as state and replayed after rotation, or sent through channels that drop them when nobody collects.

## Coroutines and Flow

- **`GlobalScope`** and ad-hoc `CoroutineScope(...)` that nothing cancels.
- **Main-thread blocking:** disk, network or heavy computation without `withContext(Dispatchers.IO / Default)`; `runBlocking` anywhere near UI code.
- **Hard-coded dispatchers** inside classes, which also makes them untestable; the project may inject them.
- **Collecting flows in the UI** with `lifecycleScope.launch { flow.collect }` alone keeps collecting in the background. Expect `repeatOnLifecycle(Lifecycle.State.STARTED)` or, in Compose, `collectAsStateWithLifecycle()`.
- **`stateIn` / `shareIn`** with `SharingStarted.Eagerly` where `WhileSubscribed(5_000)` is intended, keeping upstream work (location, database, sockets) alive forever.
- **Races:** `launch` per keystroke or per refresh without cancelling the previous job; `flatMapLatest` or `collectLatest` is usually what is meant.
- **Shared mutable state** touched from several coroutines without a `Mutex`, an atomic or a single-threaded confinement.
- **Suspend functions that are not main-safe** called from the main dispatcher.

## Compose

- **State:** state created without `remember`; `remember` where `rememberSaveable` is needed; `remember(key)` with the wrong or missing key so stale values survive; state hoisted too high so that large parts of the screen recompose.
- **Side effects in composition:** launching coroutines, navigating or calling the ViewModel directly in a composable body instead of in `LaunchedEffect`, `DisposableEffect` or an event callback. `LaunchedEffect(Unit)` where a real key is needed, or with a key that changes every recomposition.
- **Stability:** unstable parameters (`List`, lambdas that capture changing values, classes from modules without the Compose compiler) on composables in hot paths. Check whether strong skipping mode is on before asking for `@Stable` or immutable collections.
- **Lazy lists:** missing `key`; heavy work in item content; nested scrolling containers with unbounded height; `items(list.size)` with index-based access where items move.
- **`derivedStateOf`** missing for values computed from fast-changing state (scroll position), or used where it adds nothing.
- **Reading state too early:** scroll or animation values read in composition instead of in layout or draw lambdas, which recomposes on every frame.
- **ViewModel passed down** into deep composables instead of state and callbacks, which blocks previews and tests.
- **Accessibility:** `Icon` and `Image` with `contentDescription = null` on meaningful content; clickable elements smaller than 48 dp; custom components without semantics.

## Views and Fragments

- `findViewById` or synthetic references that can be null; view binding not used consistently.
- RecyclerView: `notifyDataSetChanged()` instead of `ListAdapter` / DiffUtil; click listeners created in `onBindViewHolder`; images loaded without cancelling on recycle.
- Fragment transactions after `onSaveInstanceState` (`IllegalStateException`); fragments that require constructor arguments.
- Dialogs shown from callbacks after the activity is finishing.

## Data and background work

- **Room:** schema changes without a migration and with `fallbackToDestructiveMigration` (silently deletes user data); queries on the main thread; missing indices for filtered or joined columns; large transactions in loops.
- **DataStore / SharedPreferences:** `commit()` on the main thread; several DataStore instances for one file; sensitive values in plain preferences.
- **WorkManager:** unique work not used where duplicates are possible; missing constraints; work that assumes it runs once.
- **Networking:** missing timeouts; retries without backoff; responses not closed; a new `OkHttpClient` per request.
- **Caching** without size or age limits; cache keys that do not include the user.

## Architecture and conventions

- Follow the project's layering (UI, domain, data) and its unidirectional data flow if it has one. Flag repositories that expose DTOs to the UI, ViewModels that reach into Android framework classes, and UI that calls data sources directly.
- Dependency injection: objects constructed by hand in a Hilt or Koin project; wrong scopes (a singleton that holds per-user or per-screen state).
- Module boundaries: a feature module depending on another feature's implementation.
- Gradle: versions hard-coded in a project with a version catalog; dynamic versions (`1.+`); new repositories; plugins applied where convention plugins exist.

## Performance

- Main thread work at startup: SDK initializers, disk reads, dependency graph construction in `Application.onCreate`. Check for App Startup or lazy initialization.
- Overdraw and deep view hierarchies; nested weights; layouts inflated repeatedly.
- Bitmaps loaded at full size; no image library, or its caching disabled.
- Allocation in `onDraw`, in scroll listeners and in frequently recomposed composables.
- Missing baseline profiles in an app where startup and scroll performance matter; R8 full mode and resource shrinking not enabled for release.
- Wake locks, exact alarms, frequent location and background services that drain battery.

Suggest confirming with the profiler, Macrobenchmark or `StrictMode` before large refactors.

## Manifest, build and release

- **Exported components:** every `activity`, `service`, `receiver` and `provider` with an intent filter needs an explicit and intended `android:exported`. An exported component is an entry point for other apps.
- **Permissions:** new ones are justified, requested at runtime where required, and the denied and "don't ask again" paths work. Background location, exact alarms, notifications and media permissions have their own rules per Android version.
- **`PendingIntent`** without `FLAG_IMMUTABLE` unless mutability is needed.
- **Target SDK behaviour changes** when `targetSdk` moves: edge-to-edge enforcement, predictive back, foreground service types, broadcast receiver export flags.
- **Native libraries** must support 16 KB page sizes for current Google Play requirements; check new `.so` dependencies.
- **Release build type:** `isMinifyEnabled`, keep rules for reflection-based libraries and serialization, `debuggable` false, no test endpoints.
- **Backup:** `allowBackup` and data extraction rules, so tokens and private data are not copied to cloud backups or to a new device.
- **Version code and name** changes that do not belong in the change.

## Security pointers

Details in `security.md`. Android-specific places to look: secrets in `BuildConfig`, `strings.xml` or `gradle.properties` checked into git; tokens in plain `SharedPreferences`; `WebView` with JavaScript enabled, `addJavascriptInterface`, file access or mixed content; `network_security_config` that allows cleartext or user-installed certificate authorities in release; custom `TrustManager` or `HostnameVerifier` that accepts everything; intents and deep links whose extras are used without validation (including intents forwarded to other components); content providers and file providers with broad path grants; logging of tokens and personal data with `Log.d`, which ends up readable in bug reports; screens with sensitive data that should set `FLAG_SECURE`.
