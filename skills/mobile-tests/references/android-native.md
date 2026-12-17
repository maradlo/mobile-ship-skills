# Native Android (Kotlin): unit and screenshot tests

## Discover first

```bash
./gradlew projects                                   # modules
./gradlew :app:tasks --group verification            # the test, lint and check tasks that exist
```

- Modules and variants: tasks are named after build type and flavors (`testDebugUnitTest`, `testFreeDebugUnitTest`). Use the names Gradle lists, not guessed ones.
- `gradle/libs.versions.toml` or the module's `build.gradle(.kts)` show the test libraries: JUnit 4 or 5, MockK or Mockito, Turbine, Truth or Kotest assertions, Robolectric, `kotlinx-coroutines-test`, Compose UI test, Hilt testing.
- Style and static analysis: Android Lint (always there), `detekt`, `ktlint` or `spotless` if configured.
- Two test source sets: `src/test` runs on the JVM and is fast; `src/androidTest` runs on a device or emulator and is slow.
- Use the Gradle wrapper (`./gradlew`), never a globally installed Gradle.

## Commands

```bash
./gradlew testDebugUnitTest
./gradlew :feature:cart:testDebugUnitTest --tests "com.example.cart.CartViewModelTest"
./gradlew :app:testDebugUnitTest --tests "*CartViewModelTest.applies discount*"
./gradlew lintDebug
./gradlew detekt ktlintCheck            # only if the project has them
./gradlew testDebugUnitTest --continue  # keep going after the first failing module
./gradlew cleanTestDebugUnitTest testDebugUnitTest   # force a rerun; Gradle skips up-to-date tests
```

Results:
- HTML: `<module>/build/reports/tests/testDebugUnitTest/index.html`
- JUnit XML: `<module>/build/test-results/testDebugUnitTest/*.xml`
- Lint: `<module>/build/reports/lint-results-debug.html` (and `.xml`)

Coverage depends on the setup: Kover (`./gradlew koverHtmlReport`) or JaCoCo (`./gradlew createDebugUnitTestCoverageReport` when `enableUnitTestCoverage` is on). Use what the project has.

Instrumented tests need a running emulator or device: `./gradlew connectedDebugAndroidTest`, with results in `<module>/build/outputs/androidTest-results/connected/`. Projects with Gradle Managed Devices have tasks such as `pixel6api34DebugAndroidTest`. Journeys through the whole app belong to the mobile-e2e skill.

## Writing tests

```kotlin
class CartViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    @Test
    fun `total includes the discount`() = runTest {
        val viewModel = CartViewModel(FakeCartRepository(items = listOf(Item(price = 100))))

        viewModel.applyDiscount(percent = 10)

        assertEquals(90, viewModel.state.value.total)
    }
}
```

- Coroutines: `runTest` from `kotlinx-coroutines-test`. Code that uses `Dispatchers.Main` (every `viewModelScope`) needs the main dispatcher replaced with a test dispatcher in a rule (`Dispatchers.setMain` / `resetMain`). Most projects already have a `MainDispatcherRule`; reuse it.
- Injected dispatchers make code testable. Hard-coded `Dispatchers.IO` inside a class is a testability finding.
- Flows: Turbine (`flow.test { assertEquals(x, awaitItem()); cancelAndIgnoreRemainingEvents() }`), or collect into a list inside `backgroundScope`.
- Prefer fakes for repositories and data sources; use MockK (`every { }`, `coEvery { }`, `verify { }`) for simple collaborators. Do not mock data classes or types you do not own.
- Android framework classes on the JVM: Robolectric (`@RunWith(RobolectricTestRunner::class)`), if the project uses it. Without it, `android.*` calls return defaults or throw.
- Room: `Room.inMemoryDatabaseBuilder(...)` in a Robolectric or instrumented test.
- `SavedStateHandle` can be constructed directly with a map.
- Hilt: `@HiltAndroidTest`, `HiltAndroidRule`, and test modules that replace bindings.
- Time: inject a `Clock`; never call `System.currentTimeMillis()` in code you want to test.

Compose UI tests (run with Robolectric on the JVM or as instrumented tests):

```kotlin
@get:Rule val composeRule = createComposeRule()

@Test
fun showsErrorWhenEmailIsEmpty() {
    composeRule.setContent { AppTheme { LoginScreen(onLogin = {}) } }

    composeRule.onNodeWithText("Sign in").performClick()

    composeRule.onNodeWithText("Enter your email").assertIsDisplayed()
}
```

Find nodes by text or content description first, by `testTag` when there is nothing user-visible. Adding a `testTag` to app code is an app change: propose it.

## Screenshot tests

Use the tool the project already has:

| Tool | Runs on | Record | Verify |
|---|---|---|---|
| Paparazzi | JVM, no device | `./gradlew recordPaparazziDebug` | `./gradlew verifyPaparazziDebug` |
| Roborazzi | JVM with Robolectric | `./gradlew recordRoborazziDebug` | `./gradlew verifyRoborazziDebug` |
| Compose Preview Screenshot Testing | JVM, from `@Preview` functions | `./gradlew updateDebugScreenshotTest` | `./gradlew validateDebugScreenshotTest` |

- Recording over existing references is a baseline update: show the diff images (each tool writes them under `build/`), explain the change and wait for a yes.
- JVM renderers are more stable across machines than emulator screenshots, but fonts and library versions still matter. Record in the same environment as CI.
- Fix device configuration, theme, locale and font scale in the test, and cover the variants that matter (dark theme, large font, right-to-left).
- If the project has no screenshot tooling, adding one changes build files and dependencies: propose it, with the reason for the tool you recommend.

## Traps

- Gradle caches test results. A green "BUILD SUCCESSFUL" right after a change may mean the tests did not run; check for `UP-TO-DATE` and force a rerun when in doubt.
- The first build downloads dependencies and can take several minutes.
- `Method ... not mocked` in a JVM test: Android framework code was called without Robolectric. Wrap the dependency or move the test.
- Tests that pass alone and fail together share state through `object` singletons, static fields or a real `Dispatchers.Main`.
- `android.testOptions.unitTests.isReturnDefaultValues = true` hides real problems by making framework calls return zero or null. Note it if you see it.
- Never commit `local.properties`; it holds a machine-specific SDK path.
