# Tutivo Design System

The goal is for opening Tutivo to feel as refined and focused as opening a MacBook Pro. It follows the spirit of macOS Sonoma and Sequoia and Apple's Human Interface Guidelines: calm, precise, and built around the content (sessions, people, times, money). There's no cartoonish ed-tech clutter, loud gradients, or heavy shadows.

**Inspiration (owner's decision, November 2026):** [apple.com](https://www.apple.com/) and [a24films.com](https://a24films.com/). From Apple: pill buttons, colored product panels, eased menus. From A24: very large type and pages that slide into each other. The owner asked for more life than the first version had: every button responds, moving between screens has motion so you never get lost, and color is used with confidence. The AI-look list in §10 still applies.

This document is binding for all UI work. If something here seems wrong for a specific screen, raise it rather than deviating silently.

---

## 1. Principles

1. **Content first, with confident color.** Content sits on calm, neutral surfaces. Color marks meaning: the primary action, where you are (colored icon tiles in the sidebar, like iOS Settings), status capsules, and the landing page's colored bands. No gradients.
2. **Quiet depth.** Surfaces are separated by 1px hairline borders and a slight change in surface color, never by heavy shadows.
3. **Generous, consistent space.** One spacing scale is used everywhere (§5). When in doubt, add space instead of a divider.
4. **Precise type.** System fonts, tight tracking on headings, and tabular numbers for anything that lines up (times, prices, totals).
5. **Alive, not flashy.** Everything you touch answers: buttons press in and spring back, toggles stretch, markers slide to where you went, and pages glide into each other. Motion always explains something (what you pressed, where you went, what changed). Nothing loops or follows the cursor.
6. **Accessible by default.** Every color pair meets WCAG 2.2 AA (§2.3). Every interaction works by keyboard. Motion respects reduced-motion settings.

---

## 2. Color

### 2.1 Tokens

Define these as CSS variables in `static/src/app.css` and expose them to Tailwind through `@theme`. Components use the tokens, never raw hex values.

| Token | Light | Dark ("Space Black") | Use |
|---|---|---|---|
| `--canvas` | `#F5F5F7` | `#000000` | Page background |
| `--surface` | `#FFFFFF` | `#1C1C1E` | Cards, sheets, dialogs, list groups |
| `--surface-2` | `#FAFAFC` | `#2C2C2E` | Nested surfaces, table header, hover row |
| `--fill` | `#E8E8ED` | `#2C2C2E` | Secondary button, segmented control track, inputs on canvas |
| `--fill-hover` | `#DCDCE1` | `#3A3A3C` | Hover state for `--fill` |
| `--text` | `#1D1D1F` | `#F5F5F7` | Primary text |
| `--text-secondary` | `#6E6E73` | `#8E8E93` | Secondary and muted text (**see §2.3** for why light mode isn't `#86868B`) |
| `--text-tertiary` | `#86868B` | `#636366` | **Large text (18px and up) and disabled states only** |
| `--border` | `#D2D2D7` | `#38383A` | Hairline borders (1px) |
| `--accent` | `#0071E3` | `#0A84FF` | Active tab indicator, focus ring, selected state |
| `--accent-fill` | `#0071E3` | `#0071E3` | Primary button background (**see §2.3**) |
| `--accent-fill-hover` | `#0068D6` | `#0068D6` | Primary button hover (**see §2.3**) |
| `--accent-text` | `#0066CC` | `#0A84FF` | Text links |
| `--on-accent` | `#FFFFFF` | `#FFFFFF` | Text on the accent fill |
| `--green` | `#34C759` | `#30D158` | Status dot: confirmed / online |
| `--orange` | `#FF9F0A` | `#FF9F0A` | Status dot: pending / upcoming / payment due |
| `--red` | `#FF3B30` | `#FF453A` | Status dot: live now / alert. Error borders. |
| `--red-text` | `#B8000F` | `#FF8A80` | Destructive button text and error messages (**see §2.3**) |
| `--glass` | `rgb(255 255 255 / 0.75)` | `rgb(28 28 30 / 0.75)` | Sticky header, sidebar, and tab bar only |
| `--tint-*` | Apple system colors (blue `#007AFF`, red, green, teal, indigo, orange, purple, pink, gray) | Their dark-mode versions | Sidebar icon tiles only. White glyphs, always beside a text label. |
| `--band-*` | Soft washes (`#EAF3FF` blue, `#E8F7ED` green, `#FFF1E0` orange, `#F3EBFB` purple) | Deep versions (`#0B1A2C` and so on) | Landing page bands only |

**Default theme: light.** New accounts and visitors see light. Settings offers Light, Dark, and System (System follows the device). Both ways of getting dark must set every token; `tests/test_design_tokens.py` checks this.

### 2.2 How color is used

- One primary (accent) button per view, at most. Everything else is a secondary (gray fill) or plain (text) button.
- Status always uses a **dot plus a text label**, never color alone, inside a capsule tinted with 14% of the status color. The label text is `--text`.
- Session status mapping:

  | Status | Dot | Label |
  |---|---|---|
  | requested | orange | Pending |
  | confirmed (future) | green | Confirmed |
  | in progress (now is between start and end) | red | Live now |
  | completed | none | Completed |
  | cancelled / declined / no-show | none | Cancelled / Declined / No-show |
  | payment unpaid (past session) | orange | Payment due |
  | payment client_reported | orange | Marked paid by client |
  | payment paid | none | Paid |

- Red is for "live" and real alerts. Destructive actions use `--red-text` on a secondary button, plus a confirmation dialog. There are no red filled buttons.
- Links inside sentences are underlined, so color isn't the only clue (WCAG 1.4.1). Navigation links and buttons aren't.
- No gradients anywhere, including buttons, backgrounds, text, and borders.

### 2.3 Contrast decisions (deviations from the original spec, and why)

The original palette was checked against WCAG 2.2 AA, which requires 4.5:1 for normal text and 3:1 for large text and UI elements. Three pairs failed, so they were adjusted:

| Pair | Ratio | Result | Decision |
|---|---|---|---|
| `#86868B` text on `#F5F5F7` | about 3.3:1 | Fails | Secondary text in light mode is `#6E6E73` instead (about 4.7:1 on canvas, about 5.1:1 on white). This is the gray Apple itself uses for secondary text on apple.com. `#86868B` is kept only for large text and disabled states. |
| `#0071E3` link text on `#F5F5F7` | about 4.3:1 | Fails (just under) | Text links use `#0066CC` (about 5.1:1 on canvas). `#0071E3` is still used for button fills, where white-on-blue is about 4.7:1. |
| White text on `#0A84FF` | about 3.6:1 | Fails | In dark mode, primary buttons use the `#0071E3` fill (white text about 4.7:1). `#0A84FF` stays for links, focus rings, and active indicators, where it is about 5.8:1 on black and about 4.7:1 on `#1C1C1E`. |

Pairs that pass and are used as specified: `#1D1D1F` on light surfaces, `#F5F5F7` on dark surfaces, `#8E8E93` on black (about 6.4:1) and on `#1C1C1E` (about 5.2:1).

The status dots (orange about 2.1:1 and green about 2.2:1 on white) don't reach 3:1. That's why status is never conveyed by color alone.

Found by the automated accessibility check in Phase 3 and fixed (approved by the owner):

| Pair | Ratio | Decision |
|---|---|---|
| `#FF3B30` text on `--fill` | about 3.0:1 | Destructive text uses `--red-text`: `#B8000F` in light (about 5.1:1 on `--fill-hover`), `#FF8A80` in dark (about 5.0:1 on `#3A3A3C`). |
| `--text-secondary` initials on `--fill` | 4.15:1 light, 4.27:1 dark | Avatar initials use `--text`. |
| White text on `#0077ED` (primary hover) | 4.32:1 | Found in Phase 4f. The hover fill is a slightly darker `#0068D6` (5.31:1), so a button stays readable while the pointer rests on it. |
| `#0A84FF` text on `#2C2C2E` | 3.82:1 | The current nav item keeps `--text` for its label; only its icon is accent. |

Phase 7 re-verifies every pair with an automated contrast check.

---

## 3. Materials and depth

- **Frosted glass is for chrome only:** the sticky top header, the desktop sidebar, and the mobile tab bar. Use `background: var(--glass)` with `backdrop-filter: saturate(180%) blur(20px)`, plus a 1px `--border` hairline on the edge that touches content.
- **Cards are never glass.** Cards are solid `--surface` with a 1px `--border`. Translucent cards are one of the AI-generated tells (§10).
- Fallbacks: when `backdrop-filter` isn't supported, or the user has `prefers-reduced-transparency: reduce`, chrome uses a solid `--surface`.
- Shadows: none on cards. Dialogs, popovers, and menus get exactly one soft shadow (`0 8px 30px rgb(0 0 0 / 0.12)` in light mode, none in dark, where the border does the work).
- Elevation in dark mode comes from surface color (`#000` to `#1C1C1E` to `#2C2C2E`), not shadows.

---

## 4. Typography

### 4.1 Font stack

```css
font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display",
             system-ui, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif;
```

- On Apple devices this renders San Francisco, the real macOS and iOS font.
- **SF Pro is referenced, never bundled.** Apple's license doesn't allow serving SF font files from a website. Never download SF Pro and put it in `static/`.
- On Windows and Android it falls back to each system's own UI font (Segoe UI, Roboto). This was chosen deliberately over Inter. Inter everywhere is a common AI-generated tell, and system fonts need no downloads and no third-party font requests. If Inter is ever added, it must be **self-hosted** (its SIL Open Font License allows that), with the license file kept in the repo.
- Numbers: use `font-variant-numeric: tabular-nums` (Tailwind's `tabular-nums`) for times, dates in lists, prices, totals, counts in tables, and timers.

### 4.2 Type scale

| Name | Size / line height | Weight | Tracking | Use |
|---|---|---|---|---|
| Display | 56 / 60 (40 / 44 on mobile) | 600 | -0.025em | Landing page headline only |
| Title 1 | 32 / 38 | 600 | -0.02em | Page titles |
| Title 2 | 24 / 30 | 600 | -0.015em | Section titles |
| Title 3 | 20 / 26 | 600 | -0.01em | Card titles |
| Headline | 17 / 24 | 600 | -0.01em | List row titles, emphasized body |
| Body | 16 / 24 | 400 | 0 | Default text |
| Callout | 15 / 22 | 400 | 0 | Secondary blocks |
| Footnote | 13 / 18 | 400 | 0 | Metadata, helper text |
| Caption | 12 / 16 | 500 | 0.01em | Labels, tab bar labels. Nothing smaller than 12px. |

Weights in use: 400, 500, 600. Use 700 only for the large number on a stat card. Body text is never set in all caps. Captions can be uppercase sparingly, as section headers in grouped lists (like iOS Settings).

---

## 5. Spacing, radii, and layout

- **Spacing scale (px):** 4, 8, 12, 16, 24, 32, 48, 64, 96. Nothing else.
  - Inside cards: `p-6` (24px). Between cards: `gap-6`. Between page sections: 48px. Landing page bands: 80px on phones, 112px on wide screens.
  - Form fields: label to input 8px, field to field 24px. Group related fields in a card.
- **Radii:** cards and sheets `rounded-2xl` (16px). List groups `rounded-xl` (12px). Buttons are pills (fully round, like Apple's). Inputs and segmented controls `rounded-lg` (8px). Avatars, status dots, status capsules, and toasts fully round. Still no "pill badge" above a headline (§10).
- **Layout widths:** the app content area is max 1120px, reading text max 680px, and auth cards 400px.
- **App shell:**
  - Desktop (1024px and up): a 240px frosted sidebar on the left (app name, nav items, a "New session" primary button, and the account menu at the bottom), with the content on the canvas.
  - Tablet (768 to 1023px): a 72px icon rail, which expands on hover or focus.
  - Mobile (under 768px): a frosted top bar with the page title, and a frosted bottom tab bar with 4 or 5 items (icon plus caption) that respects `env(safe-area-inset-bottom)`.
- **Touch targets:** at least 44 × 44px for anything tappable (Apple HIG).
- **Grouped lists** (iOS Settings style) are the main pattern for settings, client lists, and session lists: rows inside a rounded `--surface` container, with hairline separators inset to the text start.

---

## 6. Motion

Motion explains what happened. Values come from Emil Kowalski's animation standards (`.claude/skills/review-animations/STANDARDS.md`) and what apple.com and a24films.com actually do (measured in November 2026).

**Curves (tokens in `app.css`):** `--ease-out` `cubic-bezier(0.23, 1, 0.32, 1)` for anything entering or responding; `--ease-in-out` `cubic-bezier(0.77, 0, 0.175, 1)` for moving on screen; `--ease-drawer` `cubic-bezier(0.32, 0.72, 0, 1)` for toasts; `--ease-bounce` `cubic-bezier(0.34, 1.56, 0.64, 1)` for small overshoots (toggle thumb, icon tiles). Color changes use plain `ease`. Never `ease-in` and never `linear` on UI (only the spinner).

**Durations:** press feedback 160ms, hover and color 200ms, controls 240 to 320ms, dialogs 280ms, toasts and page changes about 400ms. One-time landing entrances can run to 900ms.

**Every button and tappable thing:**
- Press: scales to 0.96 (rows 0.98, tabs 0.92) and springs back. Transitions, not keyframes, so a quick tap reverses smoothly.
- Hover (pointer devices only, `@media (hover: hover)`): the fill changes color, never opacity. Plain buttons draw an underline in from the left. Icons inside buttons nudge: a plus turns 90°, a chevron moves 2px, a calendar tilts. List-row chevrons slide 3px. Sidebar tiles grow 8%.
- Focus: the ring settles in from 6px out, so the eye finds where focus went.
- Submitting: the label is replaced by a spinner that fades in, at the same width.

**Moving between pages:** cross-document view transitions (CSS only). The menus and tab bar stay still. The old page fades out drifting 24px left while the new one glides in from 40px right, and Back reverses the direction. The gray "you are here" marker in the sidebar and the capsule behind the current tab slide to the new item. The sign-in card and setup card reshape to the next step's size, and the newly reached segment of the setup progress bar fills in.

**Things that appear:** dialogs rise 8px and scale from 0.96 as the backdrop fades in, and sink away when closed. Toasts slide up from the bottom edge and slip back down when they go. Content that htmx swaps in rises 6px into place. Money totals count up once when a page opens. On the landing page, the headline's lines rise once when the page opens.

**Never:** fade-in or slide-up on scroll, parallax, cursor-following effects, looping or attention-seeking animation, animated gradients, confetti, or `scale(0)`.

**Reduced motion** (`prefers-reduced-motion: reduce`): page transitions are off, and nothing slides, scales, rises, or counts. Colors still change, so every state stays clear.

---

## 7. Components

Each component is a Jinja macro in `app/templates/components/`. Every component has visible default, hover, active, focus-visible, disabled, and (where relevant) error and loading states.

- **Button:** a pill. `primary` (accent fill, white text), `secondary` (`--fill`, `--text`), `plain` (text only, `--accent-text`), and `destructive` (`--fill` with `--red` text). Height 36px (44px on touch layouts), horizontal padding 20px, 15px text at weight 500. Loading replaces the label with a small spinner and keeps the same width. Motion in §6.
- **Focus ring:** `outline: 2px solid var(--accent); outline-offset: 2px` on `:focus-visible`, the same on every focusable element.
- **Text field:** 1px `--border`, `--surface` background, `rounded-lg`, 40px tall, and a label above it (never placeholder-only). Helper or error text below it, linked with `aria-describedby`. Errors show a red text message and a red border, with an explanation of how to fix it.
- **Segmented control:** a `--fill` track with a `--surface` sliding selection. Used for Upcoming / Past, Week / Month, and Light / Dark / System.
- **Toggle:** iOS-style switch with a green on-state (`--green`) and an accessible `role="switch"`.
- **Card:** `--surface`, a 1px `--border`, `rounded-2xl`, `p-6`. An optional header row holds a title and one plain action.
- **List row:** a leading avatar or icon (optional), title and subtitle, and trailing metadata (time or price in `tabular-nums`, or a status label), plus a chevron if it navigates.
- **Status label:** an 8px dot and a 13px label (§2.2).
- **Avatar:** a circle with the user's photo, or initials when there is none (the first letter of the first and last name), using `--fill` with `--text` initials (§2.3). No random colors per user.
- **Stat:** a caption label, a large `tabular-nums` number, and an optional footnote comparison ("+2 vs last week"). Never a fake trend.
- **Empty state:** one short sentence saying what will appear here, and one action. No illustrations, mascots, or emojis.
- **Dialog:** native `<dialog>` with focus trapping, Escape to close, and focus returned to the trigger. Destructive confirmations name the exact thing being deleted.
- **Toast:** bottom center, auto-dismisses after 4 seconds, uses `role="status"`, and includes an undo when possible.
- **Calendar:** the week view is a time grid with sessions as `--surface` blocks with a left status dot, plus a "now" line in `--red`. The month view is a grid with up to 3 sessions per day, then "+N more".

---

## 8. Icons and imagery

- **Few icons.** Labels do most of the work. Icons appear in navigation (sidebar and tab bar), on a few inline actions (calendar, message, add), and in status. Target a total set of about 15 icons.
- **SF Symbols can't be used.** Apple's license limits them to apps on Apple platforms. Draw a small custom set as inline SVG (24px grid, 1.5px stroke, rounded caps and joins) so the icons look consistent and owned, not like a default icon library. If an existing set is used as a starting point, it must have a permissive license (for example MIT), and the license must be kept in `static/icons/LICENSE`.
- Icons are `aria-hidden="true"` when next to a text label. Icon-only buttons have an `aria-label`.
- **No stock photos** (especially no smiling-student-with-laptop photos) and no AI-generated illustrations. The landing page shows **real screenshots of the product** taken from demo data, in a device-free frame (rounded corners plus a hairline border).
- Every `<img>` has meaningful `alt` text, or `alt=""` if it's decorative.
- Logo: a simple wordmark in the system font at weight 600. Don't invent a mascot or a gradient mark.

---

## 9. Copy rules

Tutivo sounds like a calm, competent assistant.

- **Sentence case** everywhere ("Book a session", not "Book A Session").
- **No em dashes.** Use a period, comma, colon, or parentheses. Time ranges use "to" or an en dash: "4:00 to 5:00 PM".
- **No emojis** in the UI, emails, headings, or README.
- **Be concrete.** "Sessions, scheduling, and payment tracking for independent tutors" works. "Empower your learning journey" doesn't.
- **Banned words:** seamless, seamlessly, empower, unlock, elevate, supercharge, revolutionize, game-changer, next-level, cutting-edge, effortless, magic, journey (for anything but travel), leverage, robust, delightful, world-class, all-in-one.
- **No unsupported claims:** no "trusted by thousands", "loved by tutors", "#1", "verified tutors", or "safe and secure" unless it's true and specifically backed up. Tutivo doesn't verify tutors or run background checks, and the copy never implies it does.
- **No fake social proof:** no placeholder testimonials, invented ratings, made-up usage numbers, or logos of schools that don't use it.
- **Buttons say what happens:** "Request session", "Confirm", "Send invite". Not "Submit" or "Continue" when something specific happens.
- **Errors say what went wrong and how to fix it:** "That time was just booked. Pick another time." Not "Something went wrong."
- **No confirmshaming:** declining or cancelling is never phrased to make the user feel bad ("No thanks, I don't care about my students").
- **Dates and times:** "Tue, Nov 18 · 4:00 to 5:00 PM", always in the viewer's time zone, with the zone shown when the two people are in different zones.
- **Money:** "$45.00" in lists and totals, "$45" in prose.

---

## 10. "AI-generated look" audit

Run this on every page in Phase 3 and Phase 7. Any hit gets fixed unless the owner explicitly asked for it.

**Apple's design language wins.** If something on this list is also what Apple's Human Interface Guidelines call for (frosted glass on navigation chrome, for example), keep the Apple pattern. The list targets lazy defaults, not Apple conventions.

- [ ] Purple-to-blue (or any) gradient backgrounds
- [ ] Gradient text in a hero or heading
- [ ] Emojis in headings, buttons, or emails
- [ ] Inter (or any single trendy font) everywhere
- [ ] Cards with colored borders or a colored left stripe
- [ ] Glassmorphism on cards (glass is for chrome only)
- [ ] Low-contrast dark mode (gray text on dark gray failing 4.5:1)
- [ ] Three icon boxes in a row ("Fast · Secure · Simple" feature grid)
- [ ] Small pill badge above the headline ("New", "Now in beta")
- [ ] Lucide or another default icon library sprinkled everywhere
- [ ] Unmodified component-library look (default shadcn or Bootstrap styling)
- [ ] Fade-in or slide-up on scroll
- [ ] Cursor-following glow, beam, or spotlight
- [ ] Buttons that fade (opacity) on hover
- [ ] Inconsistent spacing (any value off the §5 scale)
- [ ] Em dashes in copy
- [ ] Generic buzzword copy (§9 banned words)
- [ ] Serif italic accent words in headlines
- [ ] Space Grotesk, Instrument Serif, or similar trend pairings
- [ ] Grain or noise texture over a gradient
- [ ] Also check: centered everything, oversized hero with no product shown, testimonial carousel, "Get started for free" plus "Book a demo" double CTAs, footer with dead links, lorem ipsum, and placeholder images

### Landing page structure (to avoid the template look)

1. Frosted top nav: wordmark, "For tutors", "Sign in", and the primary button "Get started".
2. Hero, left-aligned on desktop: a very large headline (up to 88px, tight tracking, like A24), one sentence of explanation, one primary button, and a real product screenshot beside it.
3. Four **full-width colored bands with alternating text and screenshots**, one per real workflow (invite clients, booking, session summaries, payment tracking), like Apple's product panels. Booking's band is solid accent blue with an oversized true statement ("Three taps to book.", measured in `tests/browser/test_ux_targets.py`). No icon grid, no gradients.
4. An honest pricing line: "Free for tutors, students, and families. Tutivo takes no cut. With autopay, the card processor's fee applies and is shown up front."
5. A short "Who builds this" paragraph (business details, see TRUST_AND_SAFETY.md §5).
6. Footer: About, Contact, Privacy, Terms, Refunds and cancellations, Cookies, Accessibility, and Community guidelines. Every link works.

---

## 11. User experience standards

The interface looking good is half the job. The other half is that nobody ever has to stop and think. This section is binding, and it is checked with real people, not opinions.

### 11.1 Rules

1. **One obvious next step.** Every screen has a single primary action, and it is clear what it does before it is pressed.
2. **Fewest steps wins.** Count the taps for every core task and remove any that can go. Targets:
   - Sign up through a tutor's invite link and reach the booking screen: under 60 seconds.
   - Book a session with a connected tutor: 4 taps or fewer from the home screen.
   - Tutor sets weekly availability for the first time: under 2 minutes.
   - Tutor confirms a request: 1 tap from the dashboard.
   - Tutor marks a session completed: 1 tap.
   - Client turns on autopay: one screen plus Stripe's card page.
3. **Good defaults, few questions.** Never ask for something the app can work out or that can wait. Detect the time zone. Prefill the last-used subject, length, and learner. Ask for profile details when they are first needed, not at signup.
4. **Show, don't make people guess.** Open times are shown as tappable slots, never typed. Prices appear before commitment. Statuses use words.
5. **Prevent mistakes instead of reporting them.** Times that are taken or too soon can't be selected. Buttons are disabled with a visible reason, never silently.
6. **Undo beats "Are you sure?"** Reversible actions happen instantly with an Undo toast. Confirmation dialogs are only for things that can't be undone (delete account, refund, cancel a confirmed session).
7. **Instant response.** Every tap shows a visible reaction within 100 milliseconds. Pages feel loaded within 1 second on a phone connection. Use htmx partial updates so the page doesn't reload for small actions.
8. **No dead ends.** Empty states say what belongs there and offer the action that fills them. Error pages offer a way back. A new tutor's dashboard is a short checklist that disappears when done.
9. **Phone first.** Design each screen at 390px wide first, then widen. Most clients will open links on a phone.
10. **Forgiving inputs.** Accept "4pm", "4:00 PM", and "16:00". Trim spaces. Never clear a form because one field was wrong.
11. **Plain words.** Use the words tutors and families use ("session", "open times", "payment"), not system words ("connection", "status", "record").
12. **Consistency.** The same action looks and sits in the same place everywhere.
13. **No instructions needed.** If a screen needs a paragraph to explain it, redesign the screen. No tutorials, tooltip tours, or onboarding carousels.

### 11.2 Process (how these rules are enforced)

- **Flow first.** Before building any screen group in Phase 4, write the flow as a numbered list of steps and screens, count the taps against 11.1, and show it to the owner.
- **Hallway tests.** For each core flow, the owner watches 2 or 3 real people (a tutor, a student, a parent) try it on their own phone with no help. The owner says only "try to book a session" and writes down every pause, wrong tap, and question. Results go in `docs/UX_TESTS.md`. Any step where 2 people hesitated gets redesigned.
- **Five-second test.** Show someone a screen for five seconds, hide it, and ask what it was for and what they would tap. If they can't say, fix it.
- **Friction log.** Every confusion reported by a pilot user is logged with a date and what was changed in response. This log is also evidence of iteration for the owner's applications.
- **Measured in the app.** The admin metrics page tracks completion rates for signup, availability setup, first booking, and autopay setup, so drop-off points are visible.
- **Phase gate.** A Phase 4 screen group is not done until its flow meets the 11.1 targets and has passed a hallway test.
