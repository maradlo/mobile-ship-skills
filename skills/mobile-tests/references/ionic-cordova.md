# Ionic, Capacitor and Cordova: unit, component and visual tests

These apps are web applications inside a native WebView. Almost all logic is TypeScript or JavaScript and is tested with web tooling; the native shell and plugins are only reachable on a device.

## Discover first

- Framework: `angular.json` (Angular), a Vite or webpack config with React or Vue, or plain JavaScript in older Cordova apps.
- Test runner, from `package.json` scripts and dev dependencies: Karma with Jasmine (older Angular), Jest, or Vitest (current Vite-based and newer Angular projects). Do not assume; read the scripts.
- Native layer: `capacitor.config.ts|json` with `android/` and `ios/` folders (Capacitor), or `config.xml` with `platforms/` and `plugins/` (Cordova). Some projects are in the middle of a migration and have both.
- Package manager from the lockfile. `ionic.config.json` shows the Ionic project type.

## Commands

```bash
npm ci
npx tsc --noEmit
npx eslint .                     # or: npm run lint / ng lint
npm test -- --watch=false        # the form depends on the runner, see below
npm run build                    # a production build catches template and type errors tests miss
```

Running once and exiting, per runner:

| Runner | Command |
|---|---|
| Angular + Karma | `npx ng test --watch=false --browsers=ChromeHeadless` |
| Jest | `npx jest --ci` |
| Vitest | `npx vitest run` |

Coverage: `--code-coverage` (Angular), `--coverage` (Jest and Vitest).

`npx cap sync` and `npx cap copy` write into the native projects, and `cordova prepare` rewrites `platforms/`. They are not needed for unit tests; when you do run them, report the resulting git changes.

## Unit tests

Services, stores, guards, pipes, validators and API mappers hold the logic. Test them without the DOM where possible.

Native plugins do not exist in a test environment:

- Capacitor: mock the plugin module, for example `vi.mock('@capacitor/preferences', () => ({ Preferences: { get: vi.fn(), set: vi.fn() } }))` or the Jest equivalent. Code that branches on `Capacitor.isNativePlatform()` needs both branches tested.
- Cordova: `window.cordova` and the plugin globals are undefined and `deviceready` never fires. Code that touches them directly at import time cannot be tested; wrapping plugin access in a service is a testability improvement to propose.
- Wrapper libraries (`@awesome-cordova-plugins/*`) are injectable classes in Angular; provide a fake in the test module.

Angular:

```ts
beforeEach(() => {
  TestBed.configureTestingModule({
    providers: [CartService, { provide: CartApi, useValue: fakeApi }],
  });
  service = TestBed.inject(CartService);
});
```

Use `fakeAsync` and `tick()` for timers, `HttpTestingController` (or the functional `provideHttpClientTesting()`) for HTTP, and `firstValueFrom` for observables.

## Component tests

Ionic components (`ion-button`, `ion-input`, ...) are custom elements. In jsdom they are not upgraded unless the test loads Ionic, so they render as unknown tags and their events differ from native inputs.

- Angular: import `IonicModule.forRoot()` (or the standalone components the screen uses) in the test module. `CUSTOM_ELEMENTS_SCHEMA` only silences the unknown-element errors; it does not make the components work.
- React and Vue: Testing Library works, but interact through the events Ionic emits (`ionChange`, `ionInput`). Check whether the project already has helpers for this, such as `@ionic/react-test-utils`.
- Query by role, label and text. `ion-` elements keep their content in shadow DOM, so some queries need the inner native element.

When jsdom gets in the way, a real browser is the better tool: Playwright or Cypress component tests, or page-level tests against the dev server with a phone-sized viewport:

```bash
npx playwright test                     # starts the dev server if playwright.config has webServer
```

These run fast and cover routing, forms and layout. They do not cover native plugins or the real WebView.

## Visual tests

Playwright is the practical choice:

```ts
await expect(page).toHaveScreenshot('cart.png', { animations: 'disabled', mask: [page.locator('.timestamp')] });
```

- First run records, later runs compare. `npx playwright test --update-snapshots` rewrites baselines: that is a baseline update, so show the diff from the HTML report and wait for a yes.
- Baseline files carry the platform in their name (`-chromium-darwin`, `-chromium-linux`); pixels differ between operating systems. Record in the environment CI uses, typically the official Playwright Docker image.
- Use a fixed viewport and device scale, disable animations, mask dynamic regions, mock network responses and wait for fonts and the Ionic app to hydrate (`ion-app.hydrated`).
- A browser screenshot is not the device: safe areas, the status bar, the keyboard and platform styles (`mode: 'ios' | 'md'`) differ. Test both Ionic modes if both platforms ship. Screenshots on a real simulator belong to the mobile-e2e skill.

## Traps

- Watch mode is the default for `ng test`, `jest --watch` scripts and `vitest`. Always use the run-once form.
- Karma needs a Chrome binary. `ChromeHeadless` fails in sandboxes without `--no-sandbox`; a custom launcher in `karma.conf.js` is the usual fix and a configuration change to propose.
- Angular change detection: after changing inputs or resolving promises, call `fixture.detectChanges()` and `await fixture.whenStable()`.
- Unsubscribed observables and listeners leak between tests and cause "test passed alone, fails in the suite".
- Environment files (`environment.ts`) can point tests at a real backend. Check before running.
- A green web test suite says nothing about plugins, permissions, deep links, the hardware back button or the keyboard. Say so in the "Not covered" part of the report.
