# Native iOS (Swift): unit and snapshot tests

Requires macOS with Xcode. If you are not on a Mac, say so; nothing here can run.

## Discover first

```bash
xcodebuild -list -json                         # schemes, targets, configurations
ls *.xcworkspace *.xcodeproj Package.swift 2>/dev/null
xcrun simctl list devices available            # simulators that exist on this machine
```

- Workspace or project: if there is an `.xcworkspace` (CocoaPods, or several projects), always build the workspace.
- Project generators: `project.yml` (XcodeGen) or `Project.swift` (Tuist) mean the `.xcodeproj` is generated; run the generator instead of editing the project file.
- Test framework: XCTest (`import XCTest`, `XCTestCase`) and Swift Testing (`import Testing`, `@Test`, `#expect`) can live side by side. Write new tests in the style the target already uses.
- Test plans (`*.xctestplan`) define which tests and configurations run.
- `.swiftlint.yml`, `.swiftformat`: the team's style tools.
- A `fastlane/Fastfile` often has a `test` or `scan` lane that already encodes the right scheme and device.

## Commands

Pick a simulator that exists and address it by id; names differ between Xcode versions.

```bash
UDID=$(xcrun simctl list devices available -j | python3 -c "
import json,sys
devs=[d for r,l in json.load(sys.stdin)['devices'].items() if 'iOS' in r for d in l if 'iPhone' in d['name']]
print(devs[-1]['udid'] if devs else '')")

set -o pipefail
xcodebuild test \
  -workspace App.xcworkspace -scheme App \
  -destination "platform=iOS Simulator,id=$UDID" \
  -resultBundlePath .mobile-ship/reports/ios-tests.xcresult \
  CODE_SIGNING_ALLOWED=NO
```

Useful additions:

- `-only-testing:AppTests/CartTests/testDiscount` and `-skip-testing:AppUITests` to narrow the run.
- `-testPlan Name`, `-enableCodeCoverage YES`.
- `build-for-testing` once, then `test-without-building` repeatedly, to rerun quickly.
- `-parallel-testing-enabled NO` and `-test-iterations 5 -run-tests-until-failure` to investigate flaky tests.
- Pipe through `xcbeautify` when it is installed; raw xcodebuild output is very long. Keep `set -o pipefail` so a failure is not hidden by the pipe.
- A result bundle path must not exist yet; remove the old one first.

Reading results:

```bash
xcrun xcresulttool get test-results summary --path .mobile-ship/reports/ios-tests.xcresult   # Xcode 16+
xcrun xccov view --report --only-targets .mobile-ship/reports/ios-tests.xcresult            # coverage
```

Swift packages without an app host: `swift test` (add `--filter CartTests`). Packages that import UIKit need `xcodebuild test -scheme <Package> -destination ...` instead.

Static checks: `swiftlint lint --quiet`, `swiftformat --lint .` when configured. Compiler warnings from the build are worth reading too.

## Writing tests

```swift
import XCTest
@testable import App

final class CartServiceTests: XCTestCase {
    func testTotalIncludesDiscount() async throws {
        let service = CartService(repository: FakeCartRepository(items: [.init(price: 100)]))

        let total = try await service.total(discountPercent: 10)

        XCTAssertEqual(total, 90)
    }
}
```

Swift Testing equivalent:

```swift
import Testing
@testable import App

@Test func totalIncludesDiscount() async throws {
    let service = CartService(repository: FakeCartRepository(items: [.init(price: 100)]))
    #expect(try await service.total(discountPercent: 10) == 90)
}
```

- Test view models, reducers, services, formatters and mappers. They hold the logic and need no simulator UI.
- Dependencies come in through initializers as protocols, so tests can pass fakes. Where the code reaches for singletons (`URLSession.shared`, `UserDefaults.standard`, `Date()`), note that as a testability finding instead of working around it with swizzling.
- Networking: a custom `URLProtocol` registered on a test `URLSessionConfiguration` stubs responses without changing production code.
- Async code: `async` test functions; `await fulfillment(of: [expectation], timeout: 2)` for callback APIs. Never `sleep`.
- Main-actor code: mark the test or the test class `@MainActor`.
- Combine: collect values with a sink into an array, then assert; cancel in `tearDown`.
- Persistence: an in-memory Core Data or SwiftData container per test; a unique `UserDefaults(suiteName:)` that is removed afterwards.
- SwiftUI views: test the state and logic behind them. Rendering checks belong to snapshot tests or UI tests.

## Snapshot tests

The common library is `swift-snapshot-testing` (Point-Free).

```swift
import SnapshotTesting

func testPrimaryButton() {
    let view = PrimaryButton(title: "Pay").frame(width: 320)
    assertSnapshot(of: view, as: .image(layout: .sizeThatFits))
}
```

- The first run records a reference image under `__Snapshots__/` next to the test and fails on purpose; the second run compares.
- Re-recording existing references is a baseline update: explain the visual change and wait for a yes. How to switch on record mode depends on the library version (a `record:` argument, `withSnapshotTesting(record:)`, or an environment variable); read the installed version's documentation instead of guessing.
- References depend on the simulator model, the iOS version and the scale. Fix the device configuration in the test and use the same simulator runtime as CI, or every run fails by a few pixels.
- Fix appearance (light or dark), Dynamic Type size and locale explicitly, and add separate snapshots for the variants that matter.

## Traps

- The first `xcodebuild test` after a clean checkout compiles everything and can take many minutes. Tell the user instead of assuming it hung.
- "Unable to find a destination matching the provided destination specifier": the simulator does not exist on this machine. List the available ones and pick again.
- Tests that pass alone and fail in the suite share state: singletons, the keychain, `UserDefaults`, files in the app container.
- UI test targets (`*UITests`) launch the app on a simulator and are slow; they belong to the mobile-e2e skill. Skip them here with `-skip-testing`.
- Do not edit `project.pbxproj` by hand to add a test file unless the project uses folder references that make it unnecessary. In Xcode 16 projects with synchronized folders, a new file in the test folder is picked up automatically; otherwise the file must be added to the target, which is a project change to propose.
