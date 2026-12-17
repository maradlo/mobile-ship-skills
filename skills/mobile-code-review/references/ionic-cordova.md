# Ionic, Capacitor and Cordova review checklist

A hybrid app is a web application with access to native APIs. That has one consequence that shapes the whole review: **a script injection is not a web bug here, it is native access**. Whatever runs in the WebView can call every installed plugin: files, camera, contacts, location, stored tokens.

Static checks first:

```bash
npx tsc --noEmit
npx eslint .                 # or: npm run lint / ng lint
npm test -- --watch=false    # use the run-once form for the project's runner
npm run build                # a production build catches template and type errors
npx cap doctor               # Capacitor: versions of core, CLI and platforms
npm audit --omit=dev         # informational; see security.md
```

## Contents

- Security of the WebView (review this first)
- Correctness
- Framework-specific problems
- Plugins and the native layer
- Performance
- Configuration and release

## Security of the WebView (review this first)

- **HTML injection:** `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`; Angular `[innerHTML]` with `bypassSecurityTrustHtml` (and the other `bypassSecurityTrust*` calls); React `dangerouslySetInnerHTML`; Vue `v-html`. Any of these with data from an API, a deep link, a QR code, a push payload or user input is a finding. Rendering Markdown or rich text needs a sanitizer.
- **Dynamic code:** `eval`, `new Function`, `setTimeout` with a string, scripts loaded from remote URLs at runtime.
- **Content Security Policy:** is there one (a `<meta http-equiv="Content-Security-Policy">` in `index.html`), and does it avoid `unsafe-inline`, `unsafe-eval` and wildcard sources? A missing or wide-open policy removes the last line of defence against injection.
- **Navigation allow-lists:** Cordova `config.xml` with `<access origin="*">` or `<allow-navigation href="*">`; Capacitor `server.allowNavigation` with broad patterns. They decide which remote pages may load inside the WebView with full plugin access.
- **Remote content with plugin access:** `server.url` in `capacitor.config` pointing at a remote or development server in a committed configuration means the shipped app loads its code from there. Cleartext (`server.cleartext`, `android:usesCleartextTraffic`) makes that interceptable.
- **External links:** user-supplied URLs opened inside the app's own WebView instead of the system browser or an in-app browser tab.
- **Debuggable WebView in release:** `webContentsDebuggingEnabled: true` in the Capacitor config for production builds lets anyone with a cable inspect and script the app.
- **Tokens in `localStorage` or cookies readable by JavaScript:** readable by any injected script and stored unencrypted. Session tokens belong in native secure storage through a plugin (Keychain and Keystore backed).
- **Secrets in the bundle:** API keys and credentials in `environment.ts`, `.env` files or JavaScript are in plain text inside the app package.
- **Post-message and custom URL scheme handlers** that act on data without checking where it came from.

## Correctness

- **Platform checks:** plugin calls without a guard on platforms where they do not exist (`Capacitor.isNativePlatform()`, `Capacitor.isPluginAvailable(...)`), or web fallbacks that silently do nothing.
- **Readiness:** Cordova plugin use before `deviceready`; Ionic `Platform.ready()` not awaited where plugins are used at startup.
- **Async plugin calls** without error handling. Permission denial, a cancelled picker and a missing capability all reject.
- **Permissions:** requesting at startup instead of at the point of use; no handling of denial and of "never ask again".
- **App lifecycle:** listeners for pause, resume, back button, network and keyboard registered and never removed; state not refreshed on resume; timers and polling that continue in the background.
- **Hardware back button (Android):** new modals, popovers and nested routes need explicit handling, or back exits the app or leaves an overlay open.
- **Deep links and push payloads** used for navigation without validating parameters.
- **Types:** `any` on API data and plugin results; non-null assertions on optional values.
- **Dates and numbers:** WebView engines differ between Android versions; `Intl` support and date parsing of non-ISO strings are not uniform.

## Framework-specific problems

**Angular**
- Subscriptions without teardown (`takeUntilDestroyed`, `async` pipe, or `unsubscribe` in `ngOnDestroy`).
- Ionic keeps pages alive in the navigation stack: `ngOnInit` runs once, so data that must refresh on return belongs in `ionViewWillEnter`. `ngOnDestroy` does not run when a page is merely covered.
- Plugin callbacks that run outside Angular's zone and do not update the view (missing `NgZone.run` or signals).
- Change detection: heavy getters and function calls in templates; missing `trackBy` (or `track` in the new control flow) on lists.
- Guards and resolvers that do not handle failure and leave navigation hanging.

**React**
- Effects without cleanup, stale closures, state updates after unmount (the same list as in any React code).
- `useIonViewWillEnter` and related hooks are needed for per-visit logic, because Ionic keeps previous pages mounted.
- New objects and functions passed as props to large lists on every render.

**Vue**
- `v-html` (see security), watchers without cleanup, reactivity lost by destructuring reactive objects.
- Ionic lifecycle hooks (`onIonViewWillEnter`) for per-visit logic.

**Ionic in general**
- Mixing the router's navigation with `NavController` or manual history manipulation, leading to a broken back stack.
- Overlays (`modal`, `alert`, `loading`) created and never dismissed on error paths; a loading spinner that stays forever after a failed request is a classic.
- Styling that assumes one mode (`ios` or `md`) and breaks on the other platform.

## Plugins and the native layer

- **Plugin health:** unmaintained Cordova plugins, forks pinned to a git commit, several plugins for one job. Each plugin is native code with the app's full permissions.
- **Cordova and Capacitor mixed:** Cordova plugins inside Capacitor work through a compatibility layer, with known exceptions. New code in a Capacitor project should use Capacitor plugins.
- **Native projects in sync:** in Capacitor, `android/` and `ios/` are source and are committed. A plugin added in `package.json` without the matching `npx cap sync` changes (Podfile or Package.swift, Gradle settings) breaks the next build. In Cordova, `platforms/` and `plugins/` are generated and should not be edited or committed; `config.xml` and `package.json` must agree.
- **Permissions and usage descriptions** added for new plugins: `Info.plist` strings, `AndroidManifest.xml` entries. Plugins sometimes add permissions the app does not need; check the merged manifest.
- **Native edits in a Capacitor project** (custom plugin code, `MainActivity`, `AppDelegate`): review with the native checklists.
- **Live updates** (Appflow, Capgo and similar): the update channel can replace the app's JavaScript. Check signing or integrity settings, and that an update cannot require native code that installed binaries lack.

## Performance

WebViews are slower than native UI and much slower on low-end Android devices. Flag on the paths users feel.

- Long lists rendered in full instead of virtual scrolling; `ion-infinite-scroll` without a limit on what stays in the DOM.
- Large DOM and deep nesting; heavy components kept alive on many stacked pages.
- Large images scaled down by CSS; no lazy loading; unoptimized assets shipped in the bundle.
- Bundle size: whole libraries imported for one function; no lazy-loaded routes; development builds or source maps shipped.
- Layout thrashing: reading layout and writing styles in a loop; animating properties other than `transform` and `opacity`.
- Synchronous work on the single JavaScript thread during interaction: large JSON, sorting, crypto.
- Chatty plugin calls in loops; each call crosses the bridge to native code.
- Startup: work before the first screen, a splash screen hidden only after everything has loaded, or hidden too early and showing a white screen.

## Configuration and release

- `capacitor.config.*`: `appId`, `webDir`, no `server.url`, no debugging flags for production; separate configuration per environment handled deliberately.
- `config.xml`: version numbers, preferences, allow-lists, platform-specific settings.
- Environment files: production builds use the production file (`fileReplacements` in `angular.json`, Vite modes), and no development endpoint leaks into release.
- Version numbers consistent between the web app, `config.xml` or the native projects.
- Icons, splash screens and status bar configuration for both platforms.
- Minimum OS versions and the Node, Java and Xcode versions required by the Capacitor or cordova-android / cordova-ios major in use. An upgrade of the native platform packages needs its migration guide followed, not only a version bump.
