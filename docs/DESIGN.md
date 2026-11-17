# Tutivo Design System

Tutivo should look like Tutivo and nothing else. Its look comes from a student's desk: dark ink, clean paper, a cobalt pen, and one yellow highlighter. Content (sessions, people, times, money) comes first, set in one typeface with a strong voice. There's no cartoonish ed-tech clutter, loud gradients, or heavy shadows.

**History (owner's decisions).** The first version followed Apple's look closely (system font, Apple's blue, iOS Settings icon tiles). In November 2026 the owner asked for motion and color, inspired by [apple.com](https://www.apple.com/) and [a24films.com](https://a24films.com/), and then for an identity of its own, because the result still read as an Apple template. What stays from Apple and A24: pill buttons, frosted navigation, very large type, and pages that slide into each other. What is Tutivo's own: the typeface (§4), the ink, cobalt, and highlighter palette (§2), and the highlighter stroke (§1).

This document is binding for all UI work. If something here seems wrong for a specific screen, raise it rather than deviating silently.

---

## 1. Principles

1. **Content first, three colors.** Ink for words, cobalt for the one action that matters, and the highlighter for "this is the thing". Content sits on white blocks on pale blue-gray paper. No gradients.
2. **The highlighter is the signature.** A slightly uneven yellow stroke, always with ink text on top, in both themes. It marks two kinds of things, the way a student uses one:
   - *Who and where:* the name (a stroke under the wordmark), where you are (the current sidebar item and tab), one line of the landing headline, and selected text.
   - *What needs you:* a count or an amount that is waiting on the person looking at it (requests waiting, unread messages, money still due).

   Limits: only on a number or a short count label, never on a sentence, a button, a whole row, or a card. Never inside the cobalt card. If nothing is waiting, there is no yellow in the content area.
3. **Quiet depth.** Blocks are separated from the paper by their color, not by outlines or shadows. On each home screen, the next session is the one cobalt block. Each screen takes the shape of the paper object it replaces, not a stack of cards: Home is today's planner page, Sessions is a timetable, and Earnings and Payments are a ledger.
4. **Generous, consistent space.** One spacing scale is used everywhere (§5). When in doubt, add space instead of a divider.
5. **Precise type.** One typeface, heavy and tight in headings, and tabular numbers for anything that lines up (times, prices, totals).
6. **Alive, not flashy.** Everything you touch answers: buttons press in and spring back, toggles stretch, markers slide to where you went, and pages glide into each other. Motion always explains something (what you pressed, where you went, what changed). Nothing loops or follows the cursor.
7. **Accessible by default.** Every color pair meets WCAG 2.2 AA (§2.3). Every interaction works by keyboard. Motion respects reduced-motion settings.

---

## 2. Color

### 2.1 Tokens

Define these as CSS variables in `static/src/app.css` and expose them to Tailwind through `@theme`. Components use the tokens, never raw hex values.

| Token | Light | Dark | Use |
|---|---|---|---|
| `--canvas` | `#EEF0F8` | `#0B0D17` | Page background (the paper) |
| `--surface` | `#FFFFFF` | `#161927` | Cards, sheets, dialogs, list groups, inputs |
| `--surface-2` | `#F6F7FC` | `#1F2335` | Nested surfaces, table header, hover row |
| `--fill` | `#E2E5F2` | `#252A42` | Secondary button, segmented control track |
| `--fill-hover` | `#D5D9EA` | `#30365A` | Hover state for `--fill` |
| `--text` | `#14172B` | `#EEF0FA` | Primary text (the ink) |
| `--text-secondary` | `#585C75` | `#A0A5C2` | Secondary and muted text |
| `--text-tertiary` | `#7C8098` | `#6F7494` | **Large text (18px and up) and disabled states only** |
| `--border` | `#CDD1E2` | `#2E3350` | Hairlines: inputs, dividers, chrome edges |
| `--accent` | `#2540E6` | `#8C9CFF` | Focus ring, selected state |
| `--accent-fill` | `#2540E6` | `#3048E8` | Primary button, the cobalt card, the cobalt band |
| `--accent-fill-hover` | `#1B32C2` | `#2A40D4` | Primary button hover |
| `--accent-text` | `#2038D4` | `#9AA8FF` | Text links |
| `--on-accent` | `#FFFFFF` | `#FFFFFF` | Text on the accent fill |
| `--highlight` | `#FFE45C` | `#FFE45C` | The highlighter (§1). Same in both themes. |
| `--on-highlight` | `#14172B` | `#14172B` | Text on the highlighter: always ink |
| `--green` | `#34C759` | `#30D158` | Status dot: confirmed / online |
| `--orange` | `#FF9F0A` | `#FF9F0A` | Status dot: pending / upcoming / payment due |
| `--red` | `#FF3B30` | `#FF453A` | Status dot: live now / alert. Error borders. |
| `--red-text` | `#B8000F` | `#FF8A80` | Destructive button text and error messages |
| `--glass` | `rgb(255 255 255 / 0.78)` | `rgb(22 25 39 / 0.78)` | Sticky header, sidebar, and tab bar only |
| `--band-tint`, `--band-ink` | `#FFFFFF`, `#14172B` | `#161927`, `#1F2335` | Landing page bands only (with the cobalt and highlighter bands) |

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

### 2.3 Contrast

WCAG 2.2 AA requires 4.5:1 for normal text and 3:1 for large text. Measured for the current palette (light / dark):

| Pair | Ratio |
|---|---|
| `--text` on canvas, surface, fill | 15.5, 17.7, 14.1 / 17.0, 15.4, 12.4 |
| `--text-secondary` on canvas, surface, fill | 5.8, 6.6, 5.2 / 8.0, 7.2, 5.8 |
| `--accent-text` on canvas, surface, fill-hover | 7.2, 8.2, 5.8 / 8.7, 7.8, 5.2 |
| White on `--accent-fill` and its hover | 7.1, 9.2 / 6.5, 7.6 |
| White at 82% on the cobalt card (secondary text there) | 5.3 / 4.9 |
| Ink on the highlighter | 13.9 (both) |
| `--red-text` on fill, fill-hover | 5.5, 4.9 / 6.2, 5.1 |

Rules that came from earlier accessibility checks and still hold: status is never color alone (the dots are under 3:1 on white); avatar initials use `--text`; `--text-tertiary` is for large text and disabled states only; text on the highlighter is always ink, in dark mode too. The automated check (axe) runs on every page in light and dark in CI.

---

## 3. Materials and depth

- **Frosted glass is for chrome only:** the sticky top header, the desktop sidebar, and the mobile tab bar. Use `background: var(--glass)` with `backdrop-filter: saturate(180%) blur(20px)`, plus a 1px `--border` hairline on the edge that touches content.
- **Cards are never glass.** Cards are solid `--surface` blocks with no outline; the paper color around them does the separating. Translucent cards are one of the AI-generated tells (§10).
- Fallbacks: when `backdrop-filter` isn't supported, or the user has `prefers-reduced-transparency: reduce`, chrome uses a solid `--surface`.
- Shadows: none on cards. Dialogs, popovers, and menus get exactly one soft shadow (`0 8px 30px rgb(0 0 0 / 0.12)` in light mode, none in dark, where the border does the work).
- Elevation in dark mode comes from surface color (`#0B0D17` to `#161927` to `#1F2335`), not shadows.

---

## 4. Typography

### 4.1 Typeface

```css
font-family: "Bricolage Grotesque", system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
```

- **Bricolage Grotesque** (by Mathieu Triay, SIL Open Font License 1.1) is the only typeface. It is a variable font: one file covers weights 200 to 800, and its shapes get more characterful as the size grows, so headings have a voice while small text stays plain and readable.
- It is **served from this site** (`app/static/fonts/`, about 77 KB, with its license in `OFL.txt`), never from Google Fonts or any other server, so no visitor's address is shared with a third party. It is preloaded and uses `font-display: swap`: the system font shows until it arrives, and if it can't load.
- Never bundle SF Pro (Apple's license forbids it).
- Numbers: use `font-variant-numeric: tabular-nums` (Tailwind's `tabular-nums`) for times, dates in lists, prices, totals, counts in tables, and timers.

### 4.2 Type scale

| Name | Size / line height | Weight | Tracking | Use |
|---|---|---|---|---|
| Display | up to 88 / 0.98 | 800 | -0.03em | Landing page headline only |
| Title 1 | 40 / 44 | 800 | -0.035em | Page titles |
| Title 2 | 24 / 30 | 700 | -0.025em | Section titles |
| Title 3 | 20 / 26 | 700 | -0.02em | Card titles |
| Headline | 17 / 24 | 600 | -0.01em | List row titles, emphasized body |
| Body | 16 / 24 | 400 | 0 | Default text |
| Callout | 15 / 22 | 400 | 0 | Secondary blocks |
| Footnote | 13 / 18 | 400 | 0 | Metadata, helper text |
| Caption | 12 / 16 | 500 | 0.01em | Labels, tab bar labels. Nothing smaller than 12px. |

Weights in use: 400, 500, 600 (buttons, labels), 700 (section and card titles), 800 (page titles, the wordmark, the large number on a stat card, landing headlines). Body text is never set in all caps, and neither are labels or section headings. Section headings above lists are sentence case Headline text, bold, in `--text` (`.section-title`, §5).

---

## 5. Spacing, radii, and layout

- **Spacing scale (px):** 4, 8, 12, 16, 24, 32, 48, 64, 96. Nothing else.
  - Inside cards: `p-6` (24px). Between cards: `gap-6`. Between page sections: 48px. Landing page bands: 80px on phones, 112px on wide screens.
  - Form fields: label to input 8px, field to field 24px. Group related fields in a card.
- **Radii:** cards, sheets, and list groups `rounded-2xl` (20px). Buttons are pills (fully round, like Apple's). Inputs and segmented controls `rounded-lg` (8px). Avatars, status dots, status capsules, and toasts fully round. Still no "pill badge" above a headline (§10).
- **Layout widths:** the app content area is max 1120px, reading text max 680px, and auth cards 400px.
- **App shell:**
  - Desktop (1024px and up): a 240px frosted sidebar on the left (app name, nav items, and the account menu at the bottom), with the content on the canvas. The nav items sit in three groups separated by 16px of extra space and no captions: your day (Home, Sessions, Messages), your work (the role's own pages), and you (Profile, Settings). Something waiting on you (unread messages, session requests) shows as a small count at the right end of the item; in the icon rail it becomes a dot on the icon.
  - Tablet (768 to 1023px): a 72px icon rail, which expands on hover or focus.
  - Mobile (under 768px): a frosted top bar with the wordmark (the page's `<h1>` is the only title, so it never shows twice), and a frosted bottom tab bar (a dot on a tab's icon when something there is waiting) with 4 or 5 items (icon plus caption) that respects `env(safe-area-inset-bottom)`.
- **Touch targets:** at least 44 × 44px for anything tappable (Apple HIG).
- **Grouped lists** (iOS Settings style) are the main pattern for settings, client lists, and session lists: rows inside a rounded `--surface` container, with hairline separators inset to the text start. The heading above a list is `.section-title`: sentence case, Headline size, bold, `--text`, 12px above the list, lined up with the rows' text. Never small uppercase captions.
- **Agenda** (Home "Coming up" and Sessions): one section per day of the viewer's own calendar, headed "Today Tue, Nov 17" ("Today" or "Tomorrow" bold, the date secondary; other days just the date, bold). Under it, one rounded `--surface` block of rows. Each row is one link: a time column (100px on phones, 112px from 768px, so "11:00 PM" stays on one line) with the start time in bold Headline and the length in Footnote, a 1px `--border` margin line running the full height of the block, then the title, "for {learner}", and the status label. Grouping happens in Python (`timeutil.group_by_local_day`), never in the template. Open times shown as a preview use the same rows with a dashed 1px outline, secondary text, and no links.
- **Ledger row:** what it is on the left (title and an optional subtitle), the amount on the right in bold Headline `tabular-nums`. An amount waiting on the viewer is on the highlighter.
- **App footer:** inside the app, one quiet line under the content: who runs Tutivo, Contact, Send feedback, and a "Legal and policies" disclosure holding the other legal links. Public, sign-in, and setup pages keep the full footer.

---

## 6. Motion

Motion explains what happened. Values come from Emil Kowalski's animation standards (`.claude/skills/review-animations/STANDARDS.md`) and what apple.com and a24films.com actually do (measured in November 2026).

**Curves (tokens in `app.css`):** `--ease-out` `cubic-bezier(0.23, 1, 0.32, 1)` for anything entering or responding; `--ease-in-out` `cubic-bezier(0.77, 0, 0.175, 1)` for moving on screen; `--ease-drawer` `cubic-bezier(0.32, 0.72, 0, 1)` for toasts; `--ease-bounce` `cubic-bezier(0.34, 1.56, 0.64, 1)` for small overshoots (toggle thumb, icon tiles). Color changes use plain `ease`. Never `ease-in` and never `linear` on UI (only the spinner).

**Durations:** press feedback 160ms, hover and color 200ms, controls 240 to 320ms, dialogs 280ms, toasts and page changes about 400ms. One-time landing entrances can run to 900ms.

**Every button and tappable thing:**
- Press: scales to 0.96 (rows 0.98, tabs 0.92) and springs back. Transitions, not keyframes, so a quick tap reverses smoothly.
- Hover (pointer devices only, `@media (hover: hover)`): the fill changes color, never opacity. Plain buttons draw an underline in from the left. Icons inside buttons nudge: a plus turns 90°, a chevron moves 2px, a calendar tilts. List-row chevrons slide 3px. Sidebar icons grow 10% and tilt.
- Focus: the ring settles in from 6px out, so the eye finds where focus went.
- Submitting: the label is replaced by a spinner that fades in, at the same width.

**Moving between pages:** cross-document view transitions (CSS only). The menus and tab bar stay still. The old page fades out drifting 24px left while the new one glides in from 40px right, and Back reverses the direction. The highlighter stroke on the current sidebar item and behind the current tab slides to the new item. The sign-in card and setup card reshape to the next step's size, and the newly reached segment of the setup progress bar fills in.

**Things that appear:** dialogs rise 8px and scale from 0.96 as the backdrop fades in, and sink away when closed. Toasts slide up from the bottom edge and slip back down when they go. Content that htmx swaps in rises 6px into place. Money totals count up once when a page opens. On the landing page, the headline's lines rise once when the page opens, then the highlighter is drawn across the last line from left to right.

**Never:** fade-in or slide-up on scroll, parallax, cursor-following effects, looping or attention-seeking animation, animated gradients, confetti, or `scale(0)`.

**Reduced motion** (`prefers-reduced-motion: reduce`): page transitions are off, and nothing slides, scales, rises, or counts. Colors still change, so every state stays clear.

---

## 7. Components

Each component is a Jinja macro in `app/templates/components/`. Every component has visible default, hover, active, focus-visible, disabled, and (where relevant) error and loading states.

- **Button:** a pill. `primary` (cobalt fill, white text), `secondary` (`--fill`, `--text`), `plain` (text only, `--accent-text`), and `destructive` (`--fill` with `--red` text). Height 36px (44px on touch layouts), horizontal padding 20px, 15px text at weight 600. Loading replaces the label with a small spinner and keeps the same width. Motion in §6.
- **Focus ring:** `outline: 2px solid var(--accent); outline-offset: 2px` on `:focus-visible`, the same on every focusable element.
- **Text field:** 1px `--border`, `--surface` background, `rounded-lg`, 40px tall, and a label above it (never placeholder-only). Helper or error text below it, linked with `aria-describedby`. Errors show a red text message and a red border, with an explanation of how to fix it.
- **Segmented control:** a `--fill` track with a `--surface` sliding selection. Sessions has one, "Upcoming, Past, Week, Month" (44px tall on phones, fits at 390px). Also used for Light / Dark / System.
- **Meter:** a native `<progress>` 8px tall and fully round, an ink bar on a `--fill` track. Always next to the same numbers in words ("2 of 5 done") and labelled for screen readers.
- **Toggle:** iOS-style switch with a green on-state (`--green`) and an accessible `role="switch"`.
- **Card:** `--surface`, no outline, `rounded-2xl`, `p-6`. An optional header row holds a title and one plain action. `accent=True` makes it the cobalt card: at most one per screen, used for the next session, with the time as its largest text.
- **List row:** a leading avatar or icon (optional), title and subtitle, and trailing metadata (time or price in `tabular-nums`, or a status label), plus a chevron if it navigates.
- **Status label:** an 8px dot and a 13px label (§2.2).
- **Avatar:** a circle with the user's photo, or initials when there is none (the first letter of the first and last name), using `--fill` with `--text` initials (§2.3). No random colors per user.
- **Lead figure:** one per screen at most (Earnings: "Collected this month"). A Headline label, the number at 3.5rem extra bold `tabular-nums` directly on the paper, then a meter and one line of text when they help. Other figures are ledger rows, never a grid of equal stat boxes. (The admin metrics page keeps its stat boxes; it is an internal tool.) Never a fake trend.
- **Empty state:** one short sentence in Title 3 directly on the paper (no box around it), and one action under it. Where the app already knows something real, show it as a quiet preview under the sentence: a tutor's open times this week, or a client's tutors with Book buttons. No illustrations, mascots, or emojis.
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
- Logo: the wordmark. The name in weight 800 with a highlighter stroke under it (`.wordmark`). Don't invent a mascot or a gradient mark.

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

The list targets lazy defaults. Frosted glass on navigation chrome stays (§3). Added in November 2026: looking like a copy of another company's product (Apple's blue, system font, and iOS Settings tiles together) is also a tell.

- [ ] Purple-to-blue (or any) gradient backgrounds
- [ ] Gradient text in a hero or heading
- [ ] Emojis in headings, buttons, or emails
- [ ] Inter (or another default font) everywhere, or the plain system font with nothing of its own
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
- [ ] Small uppercase labels above sections ("THIS MONTH", "YOUR TUTORS")
- [ ] Grids of identical stat cards
- [ ] Also check: centered everything, oversized hero with no product shown, testimonial carousel, "Get started for free" plus "Book a demo" double CTAs, footer with dead links, lorem ipsum, and placeholder images

### Landing page structure (to avoid the template look)

1. Frosted top nav: wordmark, "For tutors", "Sign in", and the primary button "Get started".
2. Hero, left-aligned on desktop: a very large headline (up to 88px, weight 800) whose last line gets the highlighter, one sentence of explanation, one primary button, and a real product screenshot beside it. Nothing else in the hero.
3. Four **full-width bands**, one per real workflow, each in one of the four brand surfaces: white (invite clients), cobalt (booking), highlighter yellow (session summaries), and ink (payment tracking). Booking's band opens with an oversized true statement across the full width ("Three taps to book.", measured in `tests/browser/test_ux_targets.py`). The others alternate text and screenshot. No icon grid, no gradients.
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
