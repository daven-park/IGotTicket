# UIR-CLOCK-05 Chromium layout evidence

Verified commit `094b702` for PR #220 on the home page (`/`) served by local Vite. Playwright 1.62.1 used headless Chromium 151.0.7922.34 in light mode at device scale factor 1. Playwright intercepted the API requests, returned a fixed server time of 12:34:56.789 KST, and seeded the synthetic member through the `ticketvault-auth` localStorage entry used by the booking E2E fixture. The guest ran in a fresh browser context.

| Viewport | Session | Screenshot | `document.documentElement.scrollWidth` | `innerWidth` |
| --- | --- | --- | ---: | ---: |
| 1280×800 | Guest | [guest-1280x800.png](guest-1280x800.png) | 1280 | 1280 |
| 1280×800 | Member | [member-1280x800.png](member-1280x800.png) | 1280 | 1280 |
| 375×800 | Guest | [guest-375x800.png](guest-375x800.png) | 375 | 375 |
| 375×800 | Member | [member-375x800.png](member-375x800.png) | 375 | 375 |

- At 1280px, the primary navigation midpoint was 639.99px in both sessions, within 0.01px of the 640px viewport midpoint. The right-hand group contained the clock, guest login and sign-up links or the member account button, and the theme toggle.
- At 375px, the clock, theme toggle, and menu toggle shared the right side of the top row. The screenshots show the menu open to reveal guest login and sign-up links or member links and logout. Both sessions measured 375 / 375 with the menu closed and open, so neither state overflowed horizontally.
