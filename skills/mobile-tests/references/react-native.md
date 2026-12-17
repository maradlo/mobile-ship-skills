# React Native and Expo: unit, component and visual tests

## Discover first

- Package manager: `package-lock.json` (npm), `yarn.lock`, `pnpm-lock.yaml`, `bun.lock(b)`. Use the one the lockfile belongs to for every command.
- `package.json` scripts: `test`, `lint`, `typecheck`, `test:ci`. Run what the team runs.
- Jest configuration (`jest.config.*` or the `jest` key): preset `react-native` (bare) or `jest-expo` (Expo), `setupFiles` / `setupFilesAfterEnv`, `transformIgnorePatterns`.
- `@testing-library/react-native` (RNTL) is the standard for components and hooks. Older projects use `react-test-renderer` directly or Enzyme; follow what is there and suggest RNTL only as a separate proposal.
- TypeScript (`tsconfig.json`), ESLint configuration, and for Expo `app.json` / `app.config.*`.

## Commands

```bash
npm ci                                  # or: yarn install --frozen-lockfile / pnpm install --frozen-lockfile
npx tsc --noEmit
npx eslint .
npx jest --ci                           # everything, once, no watch mode
npx jest src/features/cart --ci
npx jest -t "applies the discount"
npx jest --coverage --ci
npx jest --runInBand                    # serial: helps separate flaky from order-dependent
npx jest --detectOpenHandles            # finds timers and handles that keep Jest alive
npx expo-doctor                         # Expo only: reports dependency and config problems
```

Always pass `--ci` or `--watchAll=false`; a watch-mode run never returns.

## Unit tests

Reducers, selectors, formatters, validators, API mappers and custom hooks carry most of the logic and are cheap to test.

```ts
import { renderHook, act } from '@testing-library/react-native';

test('useCounter increments', () => {
  const { result } = renderHook(() => useCounter());
  act(() => result.current.increment());
  expect(result.current.count).toBe(1);
});
```

- Module mocks: `jest.mock('../api')`. Shared mocks of native modules live in the Jest setup file; look there before adding another.
- Libraries that ship Jest setup: Reanimated (`require('react-native-reanimated').setUpTests()`), Gesture Handler (`react-native-gesture-handler/jestSetup`), AsyncStorage (`@react-native-async-storage/async-storage/jest/async-storage-mock`). Check the docs of the installed version.
- Time: `jest.useFakeTimers()` and `jest.advanceTimersByTime(ms)`; restore with `jest.useRealTimers()`.
- Network: mock at the boundary. MSW (`msw/node`) exercises the real fetch code; a mocked API client is simpler. Never let unit tests reach a real backend.
- React Query: a fresh `QueryClient` per test with `retry: false`, provided through a wrapper.
- Redux or Zustand: test reducers and stores directly; render components with a real store built for the test.

## Component tests

```tsx
import { render, screen, userEvent } from '@testing-library/react-native';

test('shows an error when the email is empty', async () => {
  const user = userEvent.setup();
  render(<LoginScreen />);

  await user.press(screen.getByRole('button', { name: 'Sign in' }));

  expect(await screen.findByText('Enter your email')).toBeOnTheScreen();
});
```

- Query the way a user finds things, in this order: `getByRole` with a name, `getByLabelText`, `getByPlaceholderText`, `getByText`, and `getByTestId` last. Queries by role only work if the component sets accessibility props, which is worth pointing out when it does not.
- `getBy*` throws when missing, `queryBy*` returns null (for asserting absence), `findBy*` waits (for async UI).
- Prefer `userEvent` over `fireEvent` where the installed RNTL version has it; it simulates the full event sequence.
- Matchers such as `toBeOnTheScreen()` and `toBeDisabled()` are built into RNTL 12.4 and later; older projects import them from `@testing-library/jest-native`.
- An "update was not wrapped in act(...)" warning means something updated after the test finished looking. Await the UI (`findBy*`, `waitFor`) instead of silencing the warning.
- Render with the providers the component needs (navigation, theme, store, query client, i18n). Most projects have a `renderWithProviders` helper; use or propose one.
- Navigation: render the real navigator for flows, or mock `useNavigation` for a single screen.
- `SyntaxError: Cannot use import statement outside a module` from `node_modules` means a dependency ships untranspiled code. Add it to the allow-list in `transformIgnorePatterns`; with `jest-expo`, extend the preset's pattern rather than replacing it.

## Snapshot tests

`toMatchSnapshot()` stores a serialized component tree, not pixels. Large snapshots fail on every refactor and get updated without being read, so they stop protecting anything. Prefer explicit assertions; keep snapshots small and for stable output only. `jest -u` rewrites snapshots, which is a baseline update: explain what changed and wait for a yes.

## Visual tests

Jest does not render pixels. Real visual regression needs the app on a simulator:

- Maestro `takeScreenshot` and `assertScreenshot` in a flow (see the mobile-e2e skill). This is the lightest setup and works for bare and Expo apps.
- Storybook with a screenshot service if the project already has Storybook. Web-rendered stories are not the same pixels as native.

Whatever is used, fix the device model, OS version, appearance, font scale and data, and record baselines in the same environment as CI.

## Traps

- Debug builds load JavaScript from Metro; tests in Jest never touch native code. A passing Jest suite says nothing about native modules, navigation transitions or layout on real screen sizes.
- New Architecture, Hermes and Expo SDK upgrades change what must be mocked. When many tests break after an upgrade, fix the shared Jest setup once instead of patching tests one by one.
- Tests that depend on the device locale or time zone: set `TZ=UTC` in the test script and format with explicit locales.
- `console.error` from React (missing keys, invalid props) is a finding even when the test passes.
- `patch-package` patches and custom Babel plugins affect tests too; check `babel.config.js` when a transform behaves strangely.
