# Maestro

Maestro drives the installed app from outside, through the accessibility layer, so one flow format covers Flutter, React Native, native and hybrid apps on iOS and Android. Flows are YAML.

Maestro moves fast. For exact syntax prefer, in this order: the MCP `cheat_sheet` tool, `maestro <command> --help`, docs.maestro.dev. Treat this file as orientation.

## Contents

- Setup and the MCP server
- Flow anatomy
- Selectors
- Common commands
- Reusable subflows and conditions
- Parameters and secrets
- Running and reports
- Visual checks
- Making flows reliable

## Setup and the MCP server

Installation is the user's decision (it needs Java 17 or newer): `brew tap mobile-dev-inc/tap && brew install maestro`, or the installer script from the Maestro documentation. Check with `maestro --version`.

The MCP server ships inside the CLI and lets an agent look at the screen and run commands directly. Adding it changes the user's agent configuration, so suggest it rather than doing it silently:

```bash
claude mcp add maestro -- maestro mcp      # Claude Code
codex mcp add maestro -- maestro mcp       # Codex CLI
```

MCP tools worth knowing: `list_devices`, `inspect_screen` (view hierarchy as compact JSON; call it before targeting elements and again after the UI changes), `take_screenshot`, `run` (inline YAML, specific files, or a directory with tags), `cheat_sheet`. Cloud tools (`run_on_cloud` and friends) upload the app to Maestro Cloud and cost money: ask first.

Without the MCP server everything still works through the CLI: write a flow file, run `maestro test`, read the output and the screenshots it saves on failure.

## Flow anatomy

```yaml
# .maestro/login.yaml
appId: com.example.app
name: Login with valid credentials
tags:
  - smoke
env:
  EMAIL: ${EMAIL}            # passed in from outside, see "Parameters and secrets"
---
- launchApp:
    clearState: true
- tapOn:
    id: login_email
- inputText: ${EMAIL}
- tapOn:
    id: login_password
- inputText: ${PASSWORD}
- tapOn:
    id: login_submit
- assertVisible:
    id: home_screen
```

A flow is a header (at least `appId`), three dashes, then a list of commands. Keep flows in one folder, usually `.maestro/` at the repository root.

## Selectors

```yaml
- tapOn: "Sign in"                 # exact visible text (it is a regular expression matched against the whole text)
- tapOn:
    text: ".*Continue.*"           # partial match
- tapOn:
    id: login_submit               # testID / accessibilityIdentifier / resource id / Flutter Semantics identifier
- tapOn:
    id: add_to_cart
    index: 2                       # third match
- tapOn:
    below: "Email"                 # also: above, leftOf, rightOf, containsChild, childOf
- assertVisible:
    id: login_submit
    enabled: false                 # also: checked, focused, selected
- tapOn:
    point: "50%, 90%"              # last resort; breaks on other screen sizes
```

Prefer `id`. Text selectors break with copy changes and translations. Coordinates break with screen sizes.

## Common commands

| Purpose | Commands |
|---|---|
| App lifecycle | `launchApp` (`clearState`, `clearKeychain`, `stopApp: false`, `permissions: { all: allow }`), `stopApp`, `killApp`, `clearState` |
| Interaction | `tapOn`, `doubleTapOn`, `longPressOn`, `inputText`, `eraseText`, `pressKey: Enter`, `hideKeyboard`, `back` (Android), `swipe`, `scroll`, `scrollUntilVisible` |
| Assertions | `assertVisible`, `assertNotVisible`, `assertTrue`, `copyTextFrom` followed by `assertTrue` |
| Waiting | `extendedWaitUntil` (`visible` / `notVisible` with `timeout` in ms), `waitForAnimationToEnd` |
| Device | `openLink` (deep links), `setLocation`, `setOrientation`, `setDarkMode` / `toggleDarkMode`, `setAirplaneMode` (Android only), `setPermissions`, `addMedia` |
| Evidence | `takeScreenshot`, `startRecording` / `stopRecording` |
| Structure | `runFlow`, `repeat`, `retry`, `runScript`, `evalScript` |

Commands wait and retry on their own until the element appears or a timeout passes, so plain flows rarely need explicit waits. Use `extendedWaitUntil` for slow operations such as a first sync.

```yaml
- scrollUntilVisible:
    element:
      id: order_42
    direction: DOWN
- extendedWaitUntil:
    visible:
      id: sync_done
    timeout: 30000
```

## Reusable subflows and conditions

```yaml
# .maestro/checkout.yaml
appId: com.example.app
---
- runFlow: subflows/login.yaml
- runFlow:
    when:
      visible: "Allow notifications?"
    commands:
      - tapOn: "Not now"
- runFlow:
    when:
      platform: Android
    file: subflows/android-only.yaml
```

Put shared steps (login, onboarding, dismissing a known dialog) in subflows. Conditions are for genuinely optional UI such as system prompts; a flow full of conditions no longer tests one defined path.

## Parameters and secrets

```bash
maestro test -e EMAIL="$E2E_EMAIL" -e PASSWORD="$E2E_PASSWORD" .maestro/login.yaml
```

Values arrive as `${EMAIL}` in the flow. Shell variables that start with `MAESTRO_` are passed in automatically. Test credentials come from the environment or a git-ignored file. Never write a real password into a flow, and never use a real person's account.

## Running and reports

```bash
maestro test .maestro/login.yaml
maestro test .maestro/                                   # all flows in the folder
maestro test --include-tags smoke .maestro/
maestro --device <UDID-or-serial> test .maestro/
maestro test --format junit --output .mobile-ship/reports/maestro.xml \
             --test-output-dir .mobile-ship/reports/maestro .maestro/
maestro list-devices
maestro start-device --platform=ios                      # or android
```

- The app must already be installed on the device; Maestro launches it by `appId` and does not build it.
- `config.yaml` in the flows folder controls which files are flows (`flows:` globs, so subflows are not run on their own), tag filters and `executionOrder`.
- On failure Maestro saves a screenshot and debug output; with `--test-output-dir` they land where you can find them. Read them before changing the flow.
- Exit code 0 means every flow passed.

## Visual checks

```yaml
- takeScreenshot: screens/cart          # saves an image
- assertScreenshot:
    path: baselines/cart.png            # compares with a stored baseline
    thresholdPercentage: 98             # default 95
    cropOn:
      id: cart_summary
```

`assertScreenshot` fails when the baseline is missing or too different. Create baselines on the same device model and OS version that will verify them, with a fixed status bar, appearance and font scale. Replacing an existing baseline accepts a visual change: show the old and new image and wait for a yes.

## Making flows reliable

- Start every flow from a known state: `launchApp` with `clearState: true`, then log in through a subflow.
- Target ids, assert on ids or stable text.
- Do not add sleeps. If a command times out, find out what the app is waiting for.
- Handle system dialogs explicitly: `permissions` on `launchApp`, or a conditional `tapOn`.
- One journey per flow. Long flows fail for unrelated reasons and are slow to rerun.
- Animations that never end (loaders, carousels, video) can keep `waitForAnimationToEnd` busy; assert on the element you need instead.
- iOS and Android differ in back navigation, keyboards and permission dialogs. Share steps where the UI is the same and use `when: platform:` for the rest.
