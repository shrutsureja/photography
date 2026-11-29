# Events, sharing and sign-in

## Photographer
Accounts are created with `photo user create` (password of at least 10 characters, prompted or piped, never an
argument). Login sets an HTTP-only, SameSite=Lax session cookie that lasts 14 days. Passwords are hashed with
argon2. Ten failed logins per email per 15 minutes, then 429; successful logins do not count.

A photographer sees only their own events; anything else is 404.

## Event
`draft` or `published`. A draft is invisible to guests: every guest path answers 404. The link is `/e/{slug}`; the
slug is a readable prefix plus 8 random characters so it cannot be guessed. The QR encodes the same link.
New events have `browse_public` on. Each event has a theme, one of `EventTheme` in `settings.py` (default
`classic`); the web app defines the looks.

## Folders
Every photo is in exactly one folder. A folder is `public` or `private`, and changing it takes effect on the
next request. New folders are private, so nothing leaks by accident. Only an empty folder can be deleted.

## Guest entry
Name and phone, unverified. Same phone in the same event reuses the guest row, but never grants more than
a new session would: an unverified phone must not expose someone else's matches, consent or unlocked state.
Consent, unlock and the name shown are stored on the session. Spaces and punctuation in the phone number are
ignored and ten-digit Indian mobiles get `+91`.

Consent to face matching is separate, unticked, and records the wording version and time. Without it a guest can
enter but cannot search. Changing `CONSENT_VERSION` in `features/guests/service.py` asks every guest again.
A guest session lasts 90 days.

## What a guest sees
| | Public folders | Private folders |
|---|---|---|
| Not entered | Event name | Nothing |
| Entered, `browse_public` on | All photos and own matches | Nothing |
| Entered, `browse_public` off | Own matches | Nothing |
| Unlocked with the code | All | All, and included in matches |

With browsing off, a photo is viewable only if it is in this session's own search results.
Unlock: 8-character code per event, stored hashed, five tries per session per 15 minutes and 100 wrong tries per
event per 15 minutes. Rotating the code ends existing unlocks.

## Cover photo
Not built (a "should have"). The public event answers `cover_url: null`.

## Code
API: `features/auth`, `features/events`, `features/guests`. Web: `features/events`.
