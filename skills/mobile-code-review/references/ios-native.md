# Native iOS review checklist (Swift, SwiftUI, UIKit)

Static checks first (macOS with Xcode):

```bash
swiftlint lint --quiet                 # if .swiftlint.yml exists
swiftformat --lint .                   # if configured
set -o pipefail
xcodebuild build -workspace App.xcworkspace -scheme App \
  -destination "generic/platform=iOS Simulator" CODE_SIGNING_ALLOWED=NO   # compiler warnings are review input
```

Read new compiler warnings in the changed files, in particular concurrency warnings. Check which Swift language mode and concurrency checking level the target uses (`SWIFT_VERSION`, `SWIFT_STRICT_CONCURRENCY`); it decides how much the compiler already proves.

## Contents

- Correctness
- Memory and lifecycle
- Concurrency
- SwiftUI
- UIKit
- Data and persistence
- Architecture and conventions
- Performance
- Release
- Security pointers

## Correctness

- **Force operations:** `!`, `try!`, `as!`, implicitly unwrapped optionals, `fatalError` on paths that data from outside can reach, array subscripts without a bounds check, `first!`.
- **`Codable`:** a non-optional property for a field the API sometimes omits fails the whole decode. Check date and key decoding strategies, and enums without an unknown case that break when the backend adds a value.
- **Optional chaining that hides failure:** `try?` and `guard ... else { return }` that silently drop an error the user needed to hear about.
- **Value and reference semantics:** a class shared and mutated where a copy was intended; a struct copied where shared state was intended.
- **Numbers and money:** `Double` for currency (use `Decimal`); integer overflow traps; division by zero.
- **Dates:** `DateFormatter` without a fixed locale (`en_US_POSIX`) for parsing API dates fails on devices with 12-hour or non-Gregorian settings; calendar arithmetic done by adding seconds; time zones.
- **Localization:** user-facing literals outside String Catalogs or `.strings`; string interpolation that breaks word order; missing plural rules.
- **Error handling:** errors caught and only printed; raw `error.localizedDescription` shown to the user.

## Memory and lifecycle

- **Retain cycles:** closures stored on `self` that capture `self` strongly (completion handlers kept as properties, `Timer` blocks, `NotificationCenter` observers, Combine `sink` stored in `self`'s own cancellables). Not every closure needs `[weak self]`; the stored and long-lived ones do.
- **Delegates** declared strong.
- **`Task { }` in a view model or view controller** that captures `self` and runs a long loop or `for await` sequence keeps the object alive and keeps working after the screen is gone. Look for cancellation in `deinit`, or SwiftUI's `.task`, which cancels on disappear.
- **Observers and timers** never removed or invalidated.
- **View controller lifecycle:** one-time setup in `viewWillAppear` (runs repeatedly), frame-dependent layout in `viewDidLoad` (too early).
- **Scene and app lifecycle:** state not saved before backgrounding, work not finished within background time, UI not refreshed on return.

## Concurrency

- **UI off the main thread:** UIKit or `@Published` and observable state touched from a background context. Types that drive UI should be `@MainActor`.
- **Data races:** shared mutable state reached from several tasks or queues without an actor, a lock or a serial queue. `@unchecked Sendable` and `nonisolated(unsafe)` are claims to verify, not fixes.
- **Actor reentrancy:** state read before an `await` inside an actor method and assumed unchanged after it.
- **Cancellation ignored:** long loops without `Task.checkCancellation()`; cancellation errors reported to the user as failures.
- **Blocking:** `DispatchSemaphore.wait`, `sleep` or synchronous I/O on the main thread or inside async code (blocks a cooperative thread).
- **Continuations** (`withCheckedContinuation`) that can be resumed twice or never.
- **Races between requests:** an older response overwriting a newer one (search, pagination, pull to refresh during a load).

## SwiftUI

- **State ownership:** `@ObservedObject` for an object the view creates (it is recreated on every parent update; use `@StateObject`, or `@State` with `@Observable` types). `@State` initialized from a parameter and expected to follow later changes.
- **Identity:** `ForEach` with `id: \.self` on values that are not unique, or with indices as ids over a collection that changes; state then jumps between rows and animations misbehave.
- **Work in `body`:** formatting, sorting, filtering, object creation, or side effects. `body` runs often.
- **`.onAppear` for async loading** without cancellation, or loading again on every appearance when once was intended; `.task(id:)` usually fits better.
- **Navigation:** state for programmatic navigation that can disagree with what is on screen; deep links not handled in `NavigationStack` paths.
- **Environment objects** assumed present in previews, sheets and new windows, where they are not inherited automatically.
- **Layout assumptions:** fixed frames and font sizes that break with Dynamic Type, long translations or small devices.

## UIKit

- Cells that are not reset in `prepareForReuse`, or async image loads that land in a reused cell.
- Auto Layout: ambiguous or conflicting constraints (they log at runtime), constraints added repeatedly.
- Table and collection view updates that do not match the data source change, causing "invalid number of items" crashes; diffable data sources avoid the class of bug.
- Keyboard handling and safe areas on new screens.
- Storyboard or XIB outlets that are force unwrapped and not connected.

## Data and persistence

- Core Data or SwiftData objects used across threads or actors; saving on the wrong context; fetches on the main thread in large stores.
- Model changes without a migration path: crashes at launch for upgrading users only.
- `UserDefaults` for anything large, structured or sensitive.
- Files written to a location that is backed up or purged unexpectedly (Documents vs Caches vs Application Support).
- Caches without a size or age limit.

## Architecture and conventions

- Follow the project's pattern (MVVM, TCA, VIPER, coordinators). Flag view controllers or views that grow networking and persistence code in a project that separates them.
- Dependencies reached through singletons where the project injects them; that also blocks testing.
- Access control: everything `public` or internal by default in modules with a deliberate API.
- New dependencies: Swift Package pinned to a branch instead of a version; a package added for something small; licence and maintenance.
- `project.pbxproj` changes that do not belong to the change (stray build settings, a personal team id, a deployment target bump).

## Performance

- Main thread: synchronous networking, file or database access, image decoding, JSON parsing of large payloads.
- Images larger than their display size kept in memory; missing downsampling for lists of photos.
- Collection and table views: expensive cell configuration, no prefetching for remote images, self-sizing cells with complex layouts.
- SwiftUI: large views invalidated by a single observable object that publishes too broadly; `AnyView` and conditional modifiers that destroy identity; `GeometryReader` wrapped around big hierarchies.
- Launch time: work in `application(_:didFinishLaunchingWithOptions:)` or app `init` that could wait.
- Energy: continuous location, timers and background refresh that the feature does not need.

Suggest Instruments (Time Profiler, Allocations, Leaks) to confirm before large refactors.

## Release

- New capability or API use: `Info.plist` usage descriptions (a missing one is a rejection or a crash), entitlements, background modes.
- `PrivacyInfo.xcprivacy`: required-reason APIs (`UserDefaults`, file timestamps, system boot time, disk space) and data collection by the app and its SDKs.
- App Transport Security exceptions added (`NSAllowsArbitraryLoads`).
- Deployment target and availability checks (`if #available`) for new APIs.
- Debug-only code, test endpoints or feature flags left on in the release configuration.
- Export compliance key (`ITSAppUsesNonExemptEncryption`) if the change adds cryptography.

## Security pointers

Details in `security.md`. iOS-specific places to look: tokens and secrets in `UserDefaults` or plist files instead of the Keychain; Keychain items with an accessibility level that is looser than needed (`kSecAttrAccessibleAlways...`); `URLSessionDelegate` that accepts any server trust; `WKWebView` loading remote content with a JavaScript bridge (`WKScriptMessageHandler`) that trusts its messages; universal link and URL scheme handlers that act on parameters without validation; `os_log` and `print` with personal data (use privacy annotations); pasteboard use for sensitive values; `LocalAuthentication` used as a simple boolean gate rather than protecting a Keychain item.
