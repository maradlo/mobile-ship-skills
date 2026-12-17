# What to probe

A tester's list of places where mobile apps break. It is not a script. Pick what fits the screen in front of you and the charter, and spend the time where a failure would cost the user most.

## Contents

- Every screen
- Forms and input
- Lists and content
- Navigation
- Sign-in and session
- Money
- Device conditions
- Interruptions and lifecycle
- Accessibility
- Platform conventions
- Hybrid apps
- What the logs tell you

## Every screen

- Does it show the right thing for the state it is in: loading, loaded, empty, error? Empty and error states are the least tested screens in any app.
- Is anything clipped, overlapping, truncated or hidden under the notch, the status bar, the home indicator or the keyboard?
- Does every visible control do something? Tap everything once.
- Does text make sense: no placeholder copy, no raw keys (`login.title`), no `null`, `undefined`, `NaN`, `[object Object]` or `Instance of 'X'`?
- Do numbers, dates and currency look right for the locale?
- Is there a way back out?

## Forms and input

- Submit empty. Submit with only spaces.
- Very long input (a 300-character name), and the longest realistic value (a long email, a long street name).
- Emoji, accented characters (`Ľubomír Šťastný`), right-to-left text, a newline pasted into a single-line field.
- Leading and trailing spaces in emails and codes; uppercase in emails.
- Numbers: zero, negative, decimals with comma and with point, a value that is too large.
- Paste instead of typing. Autofill and the keyboard's suggestions.
- Does the keyboard match the field (email, number, phone)? Does "Next" move to the next field and "Done" submit?
- Is the focused field visible above the keyboard, including the last field and the submit button?
- Tap the submit button twice quickly. Does it submit twice?
- Is the error message next to the field it belongs to, and does it say what to do?
- Leave the form half filled and come back: is the input kept, or lost without warning?

## Lists and content

- Empty list, one item, many items. Scroll to the end: does pagination load more, once, without duplicates?
- Pull to refresh. Refresh while a load is already running.
- Very long item titles and missing optional fields (no image, no description).
- Does the scroll position survive opening an item and going back?
- Search and filters: no results, special characters, clearing the search.
- Images: slow to load, failing to load, wrong aspect ratio.
- Delete or edit an item, then check the list and any counters that depend on it.

## Navigation

- Every tab and every drawer entry.
- Back from each screen: the system back gesture or button, and the in-app back control. Do they agree?
- Back from the first screen after sign-in must not return to the sign-in screen.
- Deep links to inner screens, both with the app closed and with it open, signed in and signed out.
- Open the same screen twice in a row; tap a navigation control twice quickly. Is the screen pushed twice?
- Modals and bottom sheets: dismiss by swipe, by tapping outside, by the back button.

## Sign-in and session

- Wrong password, unknown account, empty fields: are the messages correct, and do they avoid revealing which accounts exist?
- Password visibility toggle, password managers, "forgot password" up to the point where an email would be sent.
- Sign out, then press back. Is any signed-in content still visible?
- Sign out and sign in as a different user: does data from the first user show anywhere?
- Kill the app and reopen it: still signed in, and on a sensible screen?
- Expired session, if you can provoke it (a long pause, clearing a token through a debug menu): does the app recover or leave a broken screen?

## Money

Do not complete real payments. Go as far as the final confirmation.

- Are prices, quantities, discounts, tax and totals consistent on every screen they appear on?
- Change the quantity or remove an item: do totals update everywhere?
- Is the currency right, and are amounts rounded consistently?
- Is it clear what will be charged and when, before the last step?
- Go back from the payment step and forward again: is the cart intact, and is nothing charged or created twice?

## Device conditions

Change one thing at a time, and restore it afterwards (see `devices.md`).

- Dark mode: unreadable text, invisible icons, hard-coded white or black backgrounds.
- Largest font size: clipped or overlapping text, buttons pushed off screen.
- Small screen and large screen; a tablet if the app claims to support one.
- Rotation, if the app allows it: is state kept, and is the layout usable?
- Offline: start the app offline, and go offline in the middle of a task. Is there a message, is input kept, does it recover when the network returns? (Android emulators can do this; on iOS simulators true offline cannot be simulated from the command line, so say what you could test.)
- Another language, especially a long one such as German and a right-to-left one such as Arabic, if the app is translated.
- A different time zone or a date across midnight, for anything with schedules or deadlines.
- Permissions: deny each one the app asks for. Does the feature explain what is missing and offer a way to grant it later?

## Interruptions and lifecycle

- Send the app to the background in the middle of a task and bring it back. After a minute; after opening several other apps.
- Kill the app in the middle of a task and reopen it.
- A notification, a call or the control centre over the app.
- Lock the screen and unlock it.
- On Android, test with "Don't keep activities" if you can reach developer options: it exposes state that is lost when the system destroys a screen.

## Accessibility

- Does every control have a name in the UI hierarchy? Icon-only buttons without a label are invisible to screen readers, and to test automation.
- Are touch targets large enough to hit (roughly 44 pt on iOS, 48 dp on Android)?
- Is information carried by colour alone (red and green status without text or icon)?
- Low contrast text, especially grey on white and text over images.
- Does the order of elements in the hierarchy match the visual order?

You are judging from the hierarchy and screenshots, not from a real screen reader session. Say so.

## Platform conventions

- iOS: swipe from the left edge goes back; the keyboard has a way to be dismissed; content respects safe areas; system share and photo pickers work.
- Android: the system back button and gesture work on every screen and close dialogs first; the app draws correctly behind system bars; the back button on the root screen leaves the app instead of doing something surprising.
- Does the app look like it belongs on the platform, or does an iOS-style control appear on Android (and the reverse) where it confuses?

## Hybrid apps

- A white screen at start or after resume: the web view failed to load or lost its content.
- The Android back button exits the app from a nested page.
- Double-tap zoom, text selection or a long-press menu appearing where a native app would have none.
- A visible delay between tap and response.
- Content under the status bar or the notch.
- Links that open inside the app when they should open the browser, and the other way round.

## What the logs tell you

Look at the log after every action that changes something.

- Uncaught exceptions and stack traces, even when the screen looks fine.
- HTTP errors (4xx, 5xx), timeouts and requests fired twice.
- Framework warnings that point at real bugs: Flutter overflow and "setState() called after dispose()", React "Can't perform a React state update on an unmounted component" and missing key warnings, Android `StrictMode` violations and ANR messages, iOS main-thread checker and Auto Layout conflict messages.
- Personal data, tokens or passwords written to the log. That is a privacy finding even in a debug build, because the same code usually ships.
