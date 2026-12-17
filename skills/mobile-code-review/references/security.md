# Security and privacy review for mobile apps

The starting assumption for every mobile review: **the attacker has the app.** Anyone can download the package, unpack it, read its strings and resources, watch its network traffic on their own device and run it on a rooted or jailbroken phone. Nothing shipped inside the app is secret, and no check performed only on the device can be trusted by the backend.

This file follows the areas of the OWASP Mobile Application Security Verification Standard (MASVS). It is a review aid, not a penetration test. Say so in the report, and recommend a dedicated assessment for apps that handle money, health data or identity.

Report security findings to the user only. Do not paste a discovered secret into the report; give its location and kind, and recommend rotating it.

## Contents

- Secrets in the repository and the app
- Storage
- Network
- Authentication and sessions
- Platform interaction
- WebViews
- Cryptography
- Logging and data leakage
- Privacy
- Dependencies and supply chain
- Resilience
- Quick searches

## Secrets in the repository and the app

- **Real secrets must not be in the client at all:** private API keys, payment provider secret keys, cloud credentials, signing keys, service account files, admin tokens. If the app needs to call such a service, a backend has to do it. Moving the string to an `.env` file, a build-time define or native code changes nothing; it still ships.
- **Public identifiers are fine but need restrictions:** Firebase configuration, maps keys, analytics ids and OAuth client ids are designed to be public. Check that they are restricted on the provider side (by bundle id, package and signing certificate, or referrer) and that backend rules, for example Firebase security rules, do not rely on the key being unknown.
- **In git:** keystores and their passwords, `.p8` and `.p12` files, `google-services` service account JSON (not the same as `google-services.json`), `.env` files with production values, `key.properties`. A secret that was ever committed is compromised even after deletion; it needs rotating.
- **CI configuration** (`codemagic.yaml`, workflow files) with inline secrets instead of variable groups.

## Storage

- Session tokens, refresh tokens, passwords, PINs and encryption keys belong in the platform's secure storage: Keychain on iOS, Keystore-backed storage on Android, through the stack's wrapper (`flutter_secure_storage`, `react-native-keychain`, `expo-secure-store`, a Capacitor or Cordova secure storage plugin).
- Not in: `SharedPreferences`, `UserDefaults`, `AsyncStorage`, `localStorage`, plain files, SQLite without encryption, plist or XML resources.
- Keychain accessibility should be as strict as the feature allows (`WhenUnlocked` or `AfterFirstUnlock`, `ThisDeviceOnly` for values that must not move to another device).
- Backups: Android `allowBackup` and data extraction rules, iOS files excluded from backup where needed, so private data is not copied to cloud backups unintentionally.
- Sensitive data in caches: HTTP caches, image caches, WebView caches, keyboard caches (mark password and card fields as secure text entry), screenshots in the app switcher (`FLAG_SECURE` on Android, an overlay on iOS for sensitive screens).
- Data of the previous user left behind after sign-out: databases, caches, secure storage entries, push tokens.

## Network

- HTTPS everywhere. Look for cleartext exceptions: iOS `NSAllowsArbitraryLoads` or per-domain exceptions; Android `usesCleartextTraffic` and `network_security_config`; `http://` URLs in code and configuration.
- **Certificate validation disabled** is a blocker wherever it can reach a release build: a trust manager or delegate that accepts everything, `badCertificateCallback => true`, `rejectUnauthorized: false`, a hostname verifier that returns true. It usually arrives as a "temporary" fix for a development server.
- Certificate pinning is a trade-off, not a default: it protects high-value apps against rogue certificates and can lock every user out when a certificate rotates without an app update. If the app pins, check for backup pins and a rotation plan. If it does not, that is not automatically a finding.
- Tokens and personal data in URLs (query strings end up in logs and analytics).
- Requests built by string concatenation with user input.
- Timeouts and behaviour on failure: does a failed security-relevant call fail closed?

## Authentication and sessions

- Authorization is enforced by the server. Client-side checks (hiding a button, a role stored locally, a "premium" flag in preferences) are user experience, not security. If the diff adds such a check, ask where the server enforces it.
- OAuth and OpenID Connect: authorization code flow with PKCE through the system browser or an authentication session, never an embedded WebView and never the implicit flow; no client secret in the app; redirect URIs that cannot be claimed by another app (universal links and app links over custom schemes where possible); `state` and nonce validated.
- Token lifetime and refresh: refresh tokens stored securely, rotated, and revoked on sign-out; no long-lived access tokens in memory dumps or logs.
- **Biometrics:** a local "is the fingerprint OK" boolean can be bypassed on a compromised device. For real protection the biometric check must unlock a key or item in the Keychain or Keystore that is needed to proceed.
- Password and PIN handling: no local storage of the password, no custom hashing invented in the client, rate limiting enforced by the server.
- Sign-out clears everything and cancels push registration.

## Platform interaction

- **Deep links, universal links, app links, custom URL schemes and intents are untrusted input.** Any app or web page can fire them. Parameters must be validated before they navigate, fill forms, trigger actions or load URLs. A link that performs an action without confirmation (pay, delete, change settings, sign in with a token from the URL) is a finding.
- Custom URL schemes can be registered by other apps; they must not carry secrets or OAuth codes without PKCE.
- Android: exported activities, services, receivers and providers; intent extras used without checks; implicit intents carrying sensitive data; mutable `PendingIntent`s; file providers with broad path grants; task hijacking through launch modes.
- iOS: app groups and shared containers, pasteboard use for sensitive values (other apps can read the general pasteboard), custom keyboards on sensitive fields, extension data sharing.
- Permissions: only what the feature needs, requested in context, with a working denied path. A new permission added by a dependency shows up in the merged manifest.
- Push notifications: no sensitive content in the payload (it shows on the lock screen and passes through third parties); the app must not trust a notification's content as proof of anything.

## WebViews

- JavaScript enabled only when needed; no access to local files; no mixed content.
- A JavaScript bridge (`addJavascriptInterface`, `WKScriptMessageHandler`, React Native `onMessage`, Flutter JavaScript channels) exposes native functions to whatever page is loaded. If the WebView can ever show third-party or user-influenced content, the bridge is reachable by it. Check origins and validate messages.
- Navigation restricted to expected hosts; other links go to the system browser.
- Loading user-supplied URLs or HTML strings.
- For hybrid apps the whole application is a WebView: see the WebView section of `ionic-cordova.md`.

## Cryptography

- No home-made algorithms or protocols. Platform or well-known library primitives only.
- Hard-coded keys, IVs or salts; keys derived from predictable values (device id, user id).
- Outdated choices: MD5 or SHA-1 for security purposes, DES, ECB mode, static IVs with CBC or GCM, `Random` instead of a secure random source for tokens and keys.
- Password-based keys without a proper KDF (PBKDF2, scrypt, Argon2) and enough iterations.
- Encryption that protects nothing because the key sits next to the data.

## Logging and data leakage

- Tokens, passwords, full request and response bodies, personal data and payment data in logs: `print`, `debugPrint`, `console.log`, `NSLog`, `os_log` without privacy annotations, `Log.d`. Debug logs frequently survive into release builds, and device logs are attached to bug reports.
- Crash reporting and analytics SDKs receiving personal data in event properties, breadcrumbs or user ids; network logging interceptors enabled in release.
- Error messages shown to users that expose internals (stack traces, SQL, server paths).
- Sensitive data copied to the clipboard automatically.

## Privacy

- Is every piece of personal data the change collects needed for the feature? Less data is less risk.
- Consent before tracking: iOS App Tracking Transparency for cross-app tracking, consent for analytics and advertising where the law requires it (GDPR and ePrivacy in the EU), and SDKs that must not start before consent.
- Store declarations have to match reality: Apple privacy nutrition labels and privacy manifests (including third-party SDKs), Google Play Data safety form. A new SDK or data type in the diff may require an update to these, which is a release task to flag.
- Account deletion: apps that allow account creation must offer deletion from within the app (an App Store and Google Play requirement).
- Children's data, health data, precise location and contacts carry extra legal and store rules. Flag them for a human decision instead of guessing.

## Dependencies and supply chain

```bash
npm audit --omit=dev                 # JavaScript stacks
flutter pub outdated                 # Flutter
./gradlew dependencyUpdates          # Android, if the versions plugin is applied
osv-scanner scan source -r .         # any stack, if osv-scanner is installed
```

- Read audit output critically: a vulnerability in a build tool or a code path the app never uses is not the same as one in a runtime dependency. Report what is reachable, with the advisory id.
- New dependencies in the diff: who maintains it, how widely is it used, does the name look like a typo of a popular package, does it bring native code and permissions, is it pinned by a lockfile?
- Lockfiles committed and in sync; no install steps in CI that ignore them.
- Git dependencies pinned to a commit, not a branch.
- Postinstall scripts and build-time plugins run with the developer's and the CI system's privileges.
- SDKs that collect data (advertising, analytics, session replay) are a privacy decision, not only a technical one.

## Resilience

Root or jailbreak detection, debugger detection, obfuscation and integrity checks raise the cost of attacks; they do not prevent them. Whether an app needs them depends on what it protects. Banking and payment apps usually do; most others do not.

- Release builds should not be debuggable and should strip debug symbols and development menus.
- Obfuscation or minification (R8 for Android, `--obfuscate --split-debug-info` for Flutter) is cheap and worth having; it is not a place to hide secrets.
- If the app relies on Play Integrity or App Attest, the verdict must be verified by the server.

## Quick searches

Starting points for finding candidates. Every hit needs reading in context; most will be harmless.

```bash
# Secrets and keys
git grep -nIE "(api[_-]?key|secret|password|passwd|token|private[_-]?key)\s*[:=]\s*['\"][^'\"]{8,}" -- . ':!*.lock'
git grep -nI -e "-----BEGIN" -e "AKIA[0-9A-Z]\{16\}" -e "AIza[0-9A-Za-z_-]\{35\}"
git ls-files | grep -iE "\.(jks|keystore|p12|p8|pem|mobileprovision)$|key\.properties|\.env(\.|$)"

# Certificate validation and cleartext
git grep -nIE "badCertificateCallback|rejectUnauthorized\s*:\s*false|NSAllowsArbitraryLoads|usesCleartextTraffic|ALLOW_ALL_HOSTNAME|TrustAll|checkServerTrusted"

# WebView and injection
git grep -nIE "innerHTML|dangerouslySetInnerHTML|v-html|bypassSecurityTrust|addJavascriptInterface|setJavaScriptEnabled|originWhitelist|evaluateJavascript|\beval\("

# Insecure storage of tokens
git grep -nIiE "(SharedPreferences|UserDefaults|AsyncStorage|localStorage).{0,80}(token|password|secret)"

# Logging
git grep -nIiE "(print|debugPrint|console\.log|NSLog|Log\.[dviwe])\(.{0,80}(token|password|authorization|secret)"
```

Secrets may also sit in git history. `git log -p -S'<string>'` finds when one was added; dedicated scanners such as gitleaks or trufflehog cover history systematically if the user wants that.
