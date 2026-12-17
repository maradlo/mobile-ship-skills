# React Native and Expo end-to-end tests

| Driver | Tests live in | Strength | Limit |
|---|---|---|---|
| Maestro | `.maestro/*.yaml` | Black-box, no changes to the app's build, same flows for bare and Expo | Does not know when the JS thread is busy; relies on waiting for elements |
| Detox | `e2e/*.test.js`, `.detoxrc.js` | Gray-box: waits until the app is idle, so fewer timing problems | Native build integration; more setup and maintenance |
| Appium / WebdriverIO | `wdio.conf.*` | Existing suites, device clouds | Slower and more brittle than the two above |

Use what the project has.

## Identifiers

`testID` is the stable handle. It becomes the accessibility identifier on iOS and the resource id on Android, and Maestro and Detox both select by it.

```tsx
<Pressable testID="login_submit" accessibilityRole="button" onPress={submit}>
  <Text>Sign in</Text>
</Pressable>
```

- On iOS, a parent with `accessible={true}` (the default for `Pressable` and `Touchable*`) hides its children from the accessibility tree. If a child cannot be found, put the `testID` on the touchable itself, or set `accessible={false}` on a wrapping container.
- Lists: give rows ids that contain the item key (`order_row_42`), not the index.
- Third-party components sometimes drop `testID`. Wrap them in a `View` with the id.

Adding `testID`s is an app change: propose them together.

## Maestro with React Native

```yaml
appId: com.example.app
---
- launchApp:
    clearState: true
- tapOn:
    id: login_email
- inputText: ${EMAIL}
- tapOn:
    id: login_submit
- assertVisible:
    id: home_screen
```

- A debug build needs Metro running, and the first screen appears only after the bundle has loaded. Either keep `npx react-native start` (or `npx expo start --dev-client`) running in the background, or test a release build, which has the bundle inside. Release builds are closer to what users get and are the better target for CI.
- The red error screen and the yellow warning box are part of a debug build. A flow that fails because a LogBox warning covers a button has found a real warning; report it.
- Expo: build a development or release build (`npx expo run:ios --configuration Release`, `npx expo run:android --variant release`). Expo Go cannot load custom native code and uses a different app id.
- Deep links (`openLink: myapp://orders/42`) jump straight to a screen and keep flows short, provided linking is configured.

See `maestro.md` for the flow format.

## Detox

```js
// e2e/login.test.js
describe('Login', () => {
  beforeEach(async () => {
    await device.launchApp({ newInstance: true, delete: true, permissions: { notifications: 'YES' } });
  });

  it('signs in and lands on home', async () => {
    await element(by.id('login_email')).typeText('qa@example.com');
    await element(by.id('login_password')).typeText(process.env.E2E_PASSWORD);
    await element(by.id('login_submit')).tap();
    await waitFor(element(by.id('home_screen'))).toBeVisible().withTimeout(10000);
  });
});
```

```bash
npx detox build --configuration ios.sim.debug
npx detox test  --configuration ios.sim.debug
npx detox test  --configuration android.emu.release e2e/login.test.js
npx detox test  --configuration ios.sim.debug --record-logs failing --take-screenshots failing
```

- Configurations are defined in `.detoxrc.js` (apps, devices, and the pairs of both). Use the names defined there; `detox build` runs the build command stored in the configuration.
- iOS needs `applesimutils` (`brew tap wix/brew && brew install applesimutils`). Android needs the emulator named in the configuration to exist.
- Detox waits for the app to become idle. Endless animations, polling timers and open network streams keep it busy forever, and the test times out with "the app is busy". Find the source in the Detox log; the app often needs a way to turn the animation or polling off under test. Wrapping a step in `device.disableSynchronization()` is a narrow workaround, not a default.
- Artifacts (screenshots, logs, videos) land in `artifacts/` when enabled by the flags above or in the configuration.
- Expo projects need a development build and the Detox config plugin; follow the Detox and Expo documentation for the installed versions.

## Test data and the backend

- Point the build at a staging backend with dedicated test accounts, or at a local mock server. Environment switching usually lives in `.env` files, `app.config.*` `extra`, or build flavors and schemes.
- Reset state between flows: a fresh install or cleared app data on the device, and where needed a reset endpoint or fresh account on the backend.
- Values that end up in the JavaScript bundle are readable by anyone with the app. Test credentials passed at build time must be throwaway accounts.

## Traps

- Keyboard: the software keyboard covers inputs and buttons. Detox scrolls to elements on request (`.scrollTo`, `waitFor(...).whileElement(...).scroll(...)`); in Maestro use `hideKeyboard` or `scrollUntilVisible`.
- Navigation keeps previous screens mounted. An element with the same `testID` on a screen underneath can match first; make ids unique per screen.
- Android back button and iOS swipe-back behave differently; test both where navigation matters.
- Hermes, the New Architecture and Expo SDK upgrades can break native test integration. After an upgrade, rebuild the test app before assuming the tests are wrong.
- Animations make screenshots unstable. Wait for a stable element before `takeScreenshot` or any visual comparison.
