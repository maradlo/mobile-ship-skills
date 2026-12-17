# Ionic, Capacitor and Cordova end-to-end tests

A hybrid app is a web app inside a native shell. Test it in two layers, because each layer catches different bugs and they differ a lot in speed.

| Layer | Tool | Covers | Misses |
|---|---|---|---|
| Web layer in a browser | Playwright or Cypress against the dev server or the production web build | Routing, forms, validation, API handling, layout at phone sizes | Native plugins, permissions, the real WebView, safe areas, the keyboard, deep links, the back button |
| Whole app on a device | Maestro; Appium with WebdriverIO where DOM-level control inside the WebView is needed | Plugins, permissions, startup, deep links, push, the installed build | Slower; selectors inside the WebView are coarser |

A sensible split: many fast browser tests for the journeys, and a handful of device flows for startup, sign-in and every feature that uses a plugin (camera, files, push, biometrics, payments).

## Browser layer with Playwright

```ts
// e2e/login.spec.ts
import { test, expect, devices } from '@playwright/test';

test.use({ ...devices['iPhone 14'] });

test('signs in and lands on home', async ({ page }) => {
  await page.goto('/');
  await page.getByLabel('Email').fill('qa@example.com');
  await page.getByLabel('Password').fill(process.env.E2E_PASSWORD ?? '');
  await page.getByRole('button', { name: 'Sign in' }).click();
  await expect(page.getByRole('heading', { name: 'Home' })).toBeVisible();
});
```

```bash
npx playwright test
npx playwright test e2e/login.spec.ts --project=chromium
npx playwright show-report
```

- `webServer` in `playwright.config.ts` starts the app (`ionic serve`, `ng serve`, `vite`). Without it, start the server yourself and stop it afterwards.
- Ionic keeps the previous page in the DOM during and after navigation. A locator can match an element on a hidden page; scope to the active page (`.ion-page:not(.ion-page-hidden)`) or use roles and names that are unique.
- Ionic components render inside shadow DOM. Playwright locators pierce open shadow roots; Cypress needs `includeShadowDom: true`.
- Wait for the app to be ready (`ion-app.hydrated`, or a known element), not for a fixed time.
- Plugin calls fail or fall back to web implementations in a browser. Either mock at the network and plugin boundary, or leave those journeys to the device layer, and say which you did.
- Mock the backend with route interception for deterministic tests, or run against staging with test accounts.

## Device layer with Maestro

Maestro sees the WebView's content through the platform accessibility tree. What it exposes differs between Android and iOS and between WebView versions, so look before you write selectors: use `inspect_screen` (MCP) or run a one-step flow and read the hierarchy in the debug output.

- Visible text and `aria-label` are the dependable selectors. HTML `id` attributes are not reliably exposed as `id`.
- Elements need real semantics to show up: a `<button>` or `role="button"`, labelled inputs. A clickable `<div>` without a role is often invisible to automation, and to screen readers, which makes it an accessibility finding as well.
- Native parts (permission dialogs, the camera, file pickers, in-app browser tabs, the status bar) are ordinary native UI and work as in any app.

```yaml
appId: com.example.app
---
- launchApp:
    clearState: true
- tapOn: "Email"
- inputText: ${EMAIL}
- tapOn: "Password"
- inputText: ${PASSWORD}
- tapOn: "Sign in"
- assertVisible: "Home"
```

Build and install first (`devices.md`): the web build has to be copied into the native project (`npm run build && npx cap sync`, or `cordova prepare`) before the native build, otherwise the device shows an old version of the app. That mistake is common enough to check first when a flow fails on an element that "should be there".

## Appium and WebdriverIO

When a device test needs CSS selectors or JavaScript inside the WebView, Appium can switch from the native context to the WebView context (`WEBVIEW_<package>`), after which normal web selectors work.

- The WebView must be debuggable. Android: `WebView.setWebContentsDebuggingEnabled(true)`, which Capacitor controls with `android.webContentsDebuggingEnabled` in `capacitor.config`. iOS 16.4 and later: the web view's `isInspectable`, which Capacitor controls with `ios.webContentsDebuggingEnabled`. Debuggable WebViews must never ship in a release build; that is a security finding if you see it enabled for production.
- Appium needs drivers (`uiautomator2`, `xcuitest`) and a matching Chromedriver for the device's WebView version. Version mismatches are the usual reason context switching fails.
- This is the heaviest setup of the three. Propose it only when the project already uses it or the lighter layers cannot cover a requirement.

## Capacitor and Cordova specifics

- Live reload (`npx cap run android -l --external`, or `server.url` in `capacitor.config`) loads the app from a development server. It is convenient while writing flows, but the build under test should load its bundled files. A `server.url` left in a committed config means production builds load remote code; report it.
- Cordova: `deviceready` fires after the WebView loads; flows that tap immediately after launch can race it. Wait for the first real element.
- Hardware back button on Android is handled in JavaScript in hybrid apps. Test it explicitly (`back` in Maestro); it is a frequent source of bugs such as exiting the app from a nested page.
- Keyboard: inputs near the bottom get covered, and the WebView may or may not resize depending on the keyboard plugin configuration. Cover at least one form at the bottom of a screen on a small device.
- Safe areas and the status bar only exist on the device. A screenshot comparison in the browser will not catch content under the notch.
- iOS and Android use different Ionic styles (`ios` and `md` modes). A selector tied to mode-specific markup works on one platform only.

## Traps

- Two apps installed with the same name (a store build and a debug build) can lead to launching the wrong one. Check the app id.
- WebView versions differ between emulator images and real devices, especially on older Android versions where the WebView is updated through the Play Store.
- Service workers and cached assets survive between runs in the browser layer. Use a fresh context per test.
- Do not run sign-up, payment or deletion journeys against production. Check `environment.*.ts` and the Capacitor or Cordova config for the API base URL first.
