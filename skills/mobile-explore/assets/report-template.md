# Exploratory test report: <app name>

- **Date:** <YYYY-MM-DD>
- **Build:** <debug | release>, commit `<sha>`, version <x.y.z (build)>
- **Device:** <model>, <OS and version>, <simulator | emulator>
- **Backend:** <staging | development | production (read-only)>
- **Account:** <test account label, never a password>
- **Driver:** <Maestro MCP | Maestro CLI | adb/simctl | ...>
- **Charter:** <what was to be explored, and the limits agreed>
- **Time spent:** <minutes of interaction>, <number> screens

## Summary

<Two or three sentences: the overall state, the most serious finding, and how much of the app this pass covered.>

| Severity | Count |
|---|---|
| Blocker | 0 |
| High | 0 |
| Medium | 0 |
| Low | 0 |

## Findings

### F1. <Short title that names the screen and the symptom>

- **Severity:** <Blocker | High | Medium | Low>
- **Reproduced:** <3 of 3 | 1 of 4 | once, could not repeat>
- **Platform:** <iOS | Android | both | not checked on the other>

**Steps**
1. Launch the app with a fresh install and sign in as the test account.
2. <step>
3. <step>

**Expected:** <what should happen, and why you expect it: the code, the design, a platform convention>

**Actual:** <what happened>

**Evidence**
- Screenshot: `screenshots/f1-<name>.png`
- Log:
  ```
  <the relevant lines only>
  ```

**Suspected cause:** <observation vs hypothesis, with `path/to/file:line` where found>

**Proposed fix:** <a diff, or a precise description of the change>

### F2. <...>

## Coverage

| Area or journey | Exercised | Notes |
|---|---|---|
| First launch and onboarding | yes / partly / no | |
| Sign-in and sign-out | | |
| <core journey> | | |
| <feature> | | |

**Conditions tried:** <dark mode, large font, offline, rotation, background and resume, permission denied, ...>

**Not covered, and why:** <screens that could not be reached, journeys that were off limits, the other platform, real devices, real payments>

## Left behind

- **Test data created:** <orders, posts, uploads, with identifiers so they can be removed; or "none">
- **Device settings changed and restored:** <list; mark anything that could not be restored>

## Suggested next steps

- <Which findings deserve a regression test, and at which level: unit, widget, E2E>
- <What a follow-up pass should look at>
