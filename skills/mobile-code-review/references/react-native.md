# React Native and Expo review checklist

Static checks first, with the project's package manager:

```bash
npx tsc --noEmit
npx eslint .
npx jest --ci
npx expo-doctor          # Expo projects: version and config mismatches
npm audit --omit=dev     # informational; see security.md for how to read it
```

Check that `eslint-plugin-react-hooks` is active. Disabled `exhaustive-deps` rules and scattered `// eslint-disable` or `@ts-ignore` comments are where the bugs hide; read each one in the diff.

## Contents

- Correctness
- Hooks, lifecycle and async
- State and data
- Architecture and conventions
- Performance
- Native side, Expo and release
- Security pointers

## Correctness

- **Types that lie:** `any`, `as SomeType` on API responses, non-null `!` on optional data. The compiler is satisfied and the app crashes on the first response that differs.
- **Conditional rendering with `&&`:** `{count && <Badge />}` renders `0` as text, which crashes outside a `<Text>`. Use a boolean or a ternary.
- **Text outside `<Text>`:** strings rendered directly in a `View`.
- **Keys:** missing keys, or the array index as key in lists that reorder, insert or delete; state then attaches to the wrong row.
- **Platform differences:** code under `Platform.OS === 'ios'` without an Android counterpart, `.ios.tsx` without `.android.tsx`, shadows, fonts, status bar and back handling that only one platform was checked on.
- **Error handling:** promises without `catch`, `async` handlers whose errors vanish, no error boundary around screens, errors shown as raw messages.
- **Dates, numbers, money:** `new Date(string)` on non-ISO strings behaves differently per engine; `toLocaleString` support differs on Hermes; floating point for money.
- **Navigation params:** non-serializable values (functions, class instances) in params; params assumed present on a screen that a deep link can open without them.
- **Internationalization:** hard-coded strings in a project that uses an i18n library; concatenated sentences; text that does not fit when translated.

## Hooks, lifecycle and async

- **Missing effect cleanup:** subscriptions, event listeners (`AppState`, `Keyboard`, `Linking`, `BackHandler`), timers and intervals without a returned cleanup function.
- **Stale closures:** an effect or callback uses state or props that are missing from its dependency array, so it keeps working with old values. Common in intervals, event handlers registered once, and debounced functions.
- **Effects that should not be effects:** state derived from props or other state through `useEffect` plus `setState` (an extra render and a moment of wrong UI); compute it during render or with `useMemo`.
- **Async races:** a request started in an effect resolves after a newer one, or after unmount, and sets state. Look for an abort signal, an "ignore" flag in the cleanup, or a data library that handles it.
- **Double invocation:** buttons that fire a mutation on every tap; effects that are not safe to run twice (development mode runs them twice on purpose to expose this).
- **Refs used as state** (UI does not update) and state used where a ref is needed (extra renders, stale reads).
- **App state:** polling and listeners that continue in the background; data not refreshed on return to the foreground.

## State and data

Judge by what the project uses.

- **Server state kept in client stores:** API data copied into Redux or Zustand and then going stale, in a project that has React Query, SWR or RTK Query for exactly that.
- **React Query:** unstable or incomplete query keys (missing a parameter means showing another item's data); mutations without invalidation; `enabled` conditions that never become true.
- **Redux:** state mutated outside Immer-backed reducers; non-serializable values in the store; selectors that return new objects each time and cause rerenders.
- **Context** holding fast-changing values at the top of the tree, which rerenders everything below on every change.
- **Persistence:** stored state without a version or migration, so an app update reads an old shape and crashes at startup. That one only shows up for real users who upgrade.
- **User switch:** caches and stores not cleared on sign-out.

## Architecture and conventions

- Follow the project's structure (feature folders, hooks for logic, a service layer). Flag screens that fetch, transform and render in one 500-line component in a project that separates these.
- Business logic inside components that cannot be tested without rendering.
- Duplicate libraries for one job (two navigation, date or state libraries).
- New dependencies: is it maintained, does it support the New Architecture and the project's React Native or Expo SDK version, does it need native setup that the diff does not include?
- `patch-package` patches added without a note on why and when they can be removed.

## Performance

Flag on hot paths: lists, animations, typing, navigation transitions. Suggest measuring in a release build, since development mode is much slower.

- **Lists:** `ScrollView` with `.map()` for long lists instead of `FlatList` or FlashList; inline `renderItem` and inline item components; missing `keyExtractor`; heavy rows without memoization; no `getItemLayout` for fixed heights where jumping to an index matters.
- **Rerenders:** new object, array or function props created on every render and passed to memoized children; context value objects rebuilt each render; a parent that holds state for a small child.
- **Memoization theatre:** `useMemo` and `useCallback` everywhere without a memoized consumer adds cost and noise. With the React Compiler enabled, hand-written memoization is mostly unnecessary; check the project's setup before asking for either.
- **Animations** driven by `setState` or by `Animated` without `useNativeDriver: true`; Reanimated worklets that capture large objects or call back to JS every frame.
- **Images:** large remote images displayed small without resizing; no caching strategy; many images mounted at once.
- **JS thread blocking:** large JSON parsing, sorting or crypto during interaction or at startup.
- **Startup:** heavy imports and synchronous storage reads at module load; everything registered up front instead of lazily.
- **`console.log` in production** builds: slow on its own and a data leak. Check for a Babel transform that strips it.

## Native side, Expo and release

- A dependency with native code needs `pod install` and a rebuild; with Expo it needs a config plugin and a new development build. JavaScript-only review misses this; check that `ios/Podfile.lock` or `app.json` plugins changed accordingly.
- Permissions: `Info.plist` usage strings, `AndroidManifest.xml` entries (or the `expo` config equivalents), runtime requests and the denied path.
- Over-the-air updates (EAS Update, CodePush): an update must not ship JavaScript that needs native code the installed binary lacks. Check runtime version handling when a change adds native modules.
- Hermes and New Architecture flags changed in the diff affect the whole app; that deserves its own test pass.
- Android back button behaviour on new screens and modals; keyboard handling (`KeyboardAvoidingView` behaves differently per platform); safe area insets on new screens.
- Accessibility props on new touchables (`accessibilityRole`, `accessibilityLabel`), which also make tests possible.

## Security pointers

Details in `security.md`. React Native-specific places to look: tokens in `AsyncStorage` instead of the Keychain and Keystore (`react-native-keychain`, `expo-secure-store`); secrets in JavaScript, `.env` files read by `react-native-config`, or `app.config` `extra` (all of it is readable in the shipped bundle); `WebView` with `originWhitelist={['*']}`, `injectedJavaScript` built from user data, or `onMessage` handlers that trust the page; `Linking.openURL` on unvalidated input; deep link handlers that navigate or act without checking parameters; logging of tokens and personal data.
