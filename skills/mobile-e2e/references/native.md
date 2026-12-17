# Native iOS and Android end-to-end tests

Native projects usually test the UI with the platform's own framework, in the app's language, run from the IDE and CI. Maestro is the alternative when one set of flows should cover both platforms. Use what the project has.

## Identifiers

**iOS**

```swift
Button("Sign in", action: signIn)
    .accessibilityIdentifier("login_submit")        // SwiftUI

signInButton.accessibilityIdentifier = "login_submit"  // UIKit
```

`accessibilityIdentifier` is invisible to users and to VoiceOver, so it is safe to add everywhere. `accessibilityLabel` is what VoiceOver reads; do not misuse it as a test id.

**Android**

- Views: the resource id (`android:id="@+id/login_submit"`).
- Compose: `Modifier.testTag("login_submit")`. External tools (Maestro, UI Automator, Appium) only see test tags when the root of the UI sets `Modifier.semantics { testTagsAsResourceId = true }`.

Adding identifiers is an app change: propose them together.

## XCUITest (iOS)

UI tests live in a separate target (commonly `<App>UITests`) and run the app in another process.

```swift
import XCTest

final class LoginUITests: XCTestCase {
    private var app: XCUIApplication!

    override func setUp() {
        continueAfterFailure = false
        app = XCUIApplication()
        app.launchArguments += ["-uiTesting"]
        app.launchEnvironment["API_BASE_URL"] = "https://staging.example.com"
        app.launch()
    }

    func testSignInShowsHome() {
        let email = app.textFields["login_email"]
        XCTAssertTrue(email.waitForExistence(timeout: 5))
        email.tap()
        email.typeText("qa@example.com")

        app.secureTextFields["login_password"].tap()
        app.secureTextFields["login_password"].typeText(ProcessInfo.processInfo.environment["E2E_PASSWORD"] ?? "")
        app.buttons["login_submit"].tap()

        XCTAssertTrue(app.otherElements["home_screen"].waitForExistence(timeout: 10))
    }
}
```

```bash
set -o pipefail
xcodebuild test -workspace App.xcworkspace -scheme App \
  -destination "platform=iOS Simulator,id=<UDID>" \
  -only-testing:AppUITests \
  -resultBundlePath .mobile-ship/reports/ui-tests.xcresult \
  CODE_SIGNING_ALLOWED=NO
```

- Wait with `waitForExistence(timeout:)` or an `XCTNSPredicateExpectation`; never `sleep`.
- The app has to read launch arguments and environment to switch backend, skip onboarding or disable animations. Adding that support is an app change.
- System alerts (permissions, tracking) belong to another process. Handle them with `addUIInterruptionMonitor`, or address SpringBoard directly: `XCUIApplication(bundleIdentifier: "com.apple.springboard").buttons["Allow"]`. Granting permissions before launch with `xcrun simctl privacy` is simpler when possible.
- Environment values for the test runner are set in the scheme or test plan. A shell variable is passed through only when it is named with the `TEST_RUNNER_` prefix (`TEST_RUNNER_E2E_PASSWORD=... xcodebuild test` arrives as `E2E_PASSWORD`).
- Failures attach a screenshot and the UI hierarchy to the result bundle. `xcrun xcresulttool export attachments --path <bundle> --output-path <dir>` (Xcode 16+) extracts them.
- A new UI test target changes the Xcode project: propose it.

## Espresso and Compose UI tests (Android)

Instrumented tests live in `src/androidTest` and run on an emulator or device.

```kotlin
@RunWith(AndroidJUnit4::class)
class LoginTest {
    @get:Rule val composeRule = createAndroidComposeRule<MainActivity>()

    @Test
    fun signInShowsHome() {
        composeRule.onNodeWithTag("login_email").performTextInput("qa@example.com")
        composeRule.onNodeWithTag("login_password")
            .performTextInput(InstrumentationRegistry.getArguments().getString("e2ePassword") ?: "")
        composeRule.onNodeWithTag("login_submit").performClick()

        composeRule.waitUntil(timeoutMillis = 10_000) {
            composeRule.onAllNodesWithTag("home_screen").fetchSemanticsNodes().isNotEmpty()
        }
    }
}
```

View-based screens use Espresso: `onView(withId(R.id.login_submit)).perform(click())` and `onView(withText("Welcome")).check(matches(isDisplayed()))`.

```bash
./gradlew connectedDebugAndroidTest
./gradlew connectedDebugAndroidTest \
  -Pandroid.testInstrumentationRunnerArguments.class=com.example.LoginTest \
  -Pandroid.testInstrumentationRunnerArguments.e2ePassword="$E2E_PASSWORD"
```

Results: `app/build/outputs/androidTest-results/connected/` (XML) and `app/build/reports/androidTests/connected/` (HTML).

- Espresso and Compose wait for the main thread and registered idling resources. Work that happens elsewhere (custom thread pools, some networking) needs an `IdlingResource`, or the test asserts too early. That is where most flakiness comes from.
- Turn off system animations on the emulator for stable runs (see `devices.md`), and put them back afterwards.
- Android Test Orchestrator with `clearPackageData` gives every test a clean app state, at the cost of speed. Check `testOptions` in the module's Gradle file to see whether the project uses it.
- System UI (permission dialogs, notifications, other apps) is outside Espresso's reach. Use UI Automator for those steps, or grant permissions up front with `GrantPermissionRule` or `adb shell pm grant`.
- Hilt projects swap dependencies with `@HiltAndroidTest` and test modules; a custom test runner is declared in `defaultConfig.testInstrumentationRunner`.
- Gradle Managed Devices define emulators in the build file and run with a task such as `pixel6api34DebugAndroidTest`. Use them if they exist; they make runs reproducible.

## Maestro with native apps

Flows select `id: login_submit` on both platforms when the identifiers above match, so one flow can cover iOS and Android. Differences (back navigation, permission dialogs, pickers, the keyboard) go into `when: platform:` blocks. See `maestro.md`.

## Traps

- UI tests run against whatever backend the build is configured for. Check before running flows that write data.
- The first run compiles the app and the test bundle and can take many minutes.
- A simulator or emulator left in a strange state (a stuck dialog, a full disk, an old build) causes failures that look like app bugs. When results make no sense, reinstall the app, then reboot the device, before debugging the test.
- Screenshots and recordings in reports can contain personal data when test accounts are real people's accounts. Use synthetic accounts.
