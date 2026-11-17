# In-app makeover plan

Written on 2026-11-16 for the AI session that will build it. Read this whole file, then `CLAUDE.md`, `docs/DESIGN.md`, and `docs/TRUST_AND_SAFETY.md` §5 and §6 before touching code. Those three are binding. This plan tells you where it changes them and where it must not.

## 1. Why this exists

PR #22 (branch `identity`) gave Tutivo its own look: the Bricolage Grotesque typeface, an ink, paper, cobalt, and highlighter-yellow palette, and a highlighter stroke as the signature. It only reached the frame (wordmark, sidebar, tab bar, landing page). The owner's feedback on the result: "the menus and screens within the app are still very bland."

The cause is structural, not cosmetic. Every signed-in page is the same recipe: a big title, then a stack of identical white rounded boxes on gray paper. Nothing on a page reflects the shape of its own content.

Specific problems seen in screenshots:

| Problem | Where |
|---|---|
| Greeting "Hi, Avery" carries no information | `app/templates/home/tutor.html`, `home/client.html` (`page_title` block) |
| Four identical stat boxes, each repeating "Collected · $45.00 still due" | `app/templates/tutor/earnings.html` |
| Sessions is a flat list with two stacked switches (List/Week/Month, then Upcoming/Past) | `app/templates/sessions/index.html`, `sessions/_views.html` |
| Empty states are one gray sentence in a large empty white box | `empty_state` macro in `components/ui.html`, used on most pages |
| Nine footer links under every app screen | `layouts/app.html` includes `components/footer.html` |
| Cookie notice floats over content and buttons | `components/cookie_notice.html` |
| On phones the page title appears twice (top bar and `<h1>`) | `layouts/app.html` |
| Small uppercase labels ("THIS MONTH", "YOUR TUTORS", "STILL DUE") | `.list-caption` in `app.css`, `stat` macro, home earnings link |
| Eight sidebar items with equal weight and no grouping | `layouts/app.html`, `app/navigation.py` |
| Checklist ticks are bright green, outside the palette | `home/tutor.html` |
| Invite link is a raw URL in a text box | `home/tutor.html`, `tutor/clients.html` |

## 2. The idea

The identity comes from a student's desk. Extend that inside the app: each screen takes the shape of the paper object it replaces.

- **Home** is today's planner page.
- **Sessions** is a timetable: dates as headings, times in a left column.
- **Earnings and Payments** are a ledger: one total, then lines with amounts in a right-hand column.
- **The highlighter** is used the way a student uses one: on the few numbers that need attention.

Keep the rest quiet. Do not add decoration, illustrations, gradients, shadows, or new colors.

## 3. Hard constraints

These apply to every PR. Breaking one fails review.

**Process (from `CLAUDE.md`)**
- One branch and one pull request per stage in §6, targeting `main`. Never commit to `main`. The owner merges. If PR #22 is still open, branch from `identity` and say so in the PR.
- Run `.venv/bin/ruff check . && .venv/bin/ruff format .`, `scripts/build_css.sh`, and `.venv/bin/pytest` before every commit. CI must pass before asking for a merge.
- Keep the co-author lines on commits. Add a `CHANGELOG.md` entry and a short `docs/LEARNING_LOG.md` section per PR.
- Show the owner screenshots of every changed screen: 390px and 1440px, light and dark. `scripts/screenshots.py` takes them.
- The owner is 15 and new to programming. Explain in plain language, define technical terms, and keep it short. Lessons and quizzes are deferred to the end of the build.
- No new dependency, font, script, CDN, or service. Everything here is done with Jinja, CSS, and small additions to the existing plain JavaScript in `app/static/js/app.js`.

**Technical**
- The Content Security Policy forbids inline styles and inline scripts. No `style=""` attributes, ever. For anything sized by data (a bar, a meter), use the native `<progress>` element and style it in CSS. `app/static/src/calendar.css` shows the other allowed pattern (generated classes).
- Dark colors live in two blocks in `app/static/src/app.css` that must match (`:root[data-theme="dark"]` and the `prefers-color-scheme` block for `[data-theme="system"]`). `tests/test_design_tokens.py` checks this.
- Tailwind v4 resolves `--color-text: var(--text)` at `:root`. To change a color locally, override the `--color-*` variable itself. `.card-accent` in `app.css` is the working example.
- Highlighter yellow (`--highlight`, `#ffe45c`) always carries ink text (`--on-highlight`, `#14172b`), in both themes. Reuse the `.marker` class. Never put secondary or white text on yellow.
- Every text and background pair must reach 4.5:1. The axe check runs on every page in both themes (`tests/browser/test_pages.py`), so a miss fails CI.
- Spacing only from the scale in DESIGN.md §5 (4, 8, 12, 16, 24, 32, 48, 64, 96). Touch targets at least 44 × 44px. One primary (cobalt) button per screen. At most one cobalt card per screen.
- Motion follows DESIGN.md §6: transform and opacity only, the existing easing tokens, nothing looping, nothing on scroll, and everything switched off inside the existing `prefers-reduced-motion` block.
- Copy follows DESIGN.md §9: sentence case, no em dashes, no emojis, no banned words. `tests/test_copy.py` checks templates.
- Design each screen at 390px first, then widen (DESIGN.md §11.1 rule 9).

**Selectors and text that tests depend on. Keep them working.**
- `a[aria-label^='Book a session']` on the client home, and `section a.btn >> nth=0` on the booking page (`tests/browser/test_ux_targets.py`).
- `button:has-text('Confirm')` and `button:has-text('Mark completed')` on the tutor home, one tap each.
- `.sidebar a.nav-item:has-text('Sessions')`, `.nav-item:has(.nav-indicator)`, and `aside .nav-item[aria-current=page]` (`tests/browser/test_motion.py`, `test_pages.py`).
- `#cookie-notice` and `[data-dismiss-cookie-notice]`.
- The text "Needs you" and "Next session" on `/home` (`tests/test_home.py`), and "This month" on the tutor `/home` (`tests/test_payments.py`).
- On `/home`: a link to every legal page (`href="/<slug>"` for each slug in `legal.PAGES`), the words "is run by", and "Send feedback" (`tests/test_legal.py`, `tests/test_data_rights.py`). These back a promise in TRUST_AND_SAFETY.md §5 ("the footer of every page shows the operator name and a link to Contact"). Do not weaken it.
- `tests/browser/test_pages.py::test_no_sideways_scrolling_at_any_width` runs on every page.

If a change truly needs a test to change, change the test in the same PR and explain why in the PR text. Never delete a test to get green.

## 4. Changes to DESIGN.md (make them in the PR that needs them)

The owner asked for this makeover, so these rule changes are expected, but list each one plainly in the PR description so the owner can say no.

1. **§1 principle 2, the highlighter.** Today: "exactly four things ... Nowhere else." New rule: the highlighter marks two kinds of things.
   - *Who and where:* the wordmark, the current sidebar item and tab, one line of the landing headline, and selected text (unchanged).
   - *What needs you:* a count or an amount that is waiting on the person looking at it (requests waiting, unread messages, money still due).
   - Limits: only on a number or a short count label, never on a sentence, a button, a whole row, or a card. Never inside the cobalt card. If nothing is waiting, there is no yellow in the content area.
2. **§1 principle 3.** Add: each screen takes the shape of its content (planner, timetable, ledger) instead of a stack of cards.
3. **§5 app shell.** Sidebar items are in three groups separated by space. The phone top bar shows the wordmark, not the page title.
4. **§5 grouped lists and §7.** Add the agenda and ledger components. Section headings above lists are sentence case, never uppercase. Segmented control on Sessions is "Upcoming, Past, Week, Month".
5. **§7 Stat.** One lead figure per screen, with the others as rows. No grid of equal stat boxes.
6. **§7 Empty state.** One sentence and one action, and where the app already knows something real (the tutor's open times, the client's tutors), show that as a quiet preview. Still no illustrations.
7. **§10 audit.** Add two tells: small uppercase labels above sections, and grids of identical stat cards.

Status labels (§2.2: a colored dot plus words in a tinted capsule) stay exactly as they are. They are a different system from the highlighter and tests rely on the wording.

## 5. Shared building blocks

Build these once in `app/static/src/app.css` (components layer) and `app/templates/components/ui.html`, add each to the component gallery at `app/templates/dev/components.html`, and reuse them. Names are suggestions; keep them if nothing clashes.

**`.section-title`** replaces the look of `.list-caption`: sentence case, `text-headline`, bold, `--text`, 12px below, aligned with the list's left text edge. Keep the `list-caption` class name working (many templates use it) by restyling it, or rename everywhere in one commit.

**`.count`** is a small ink-on-highlight number for "needs you" counts: `.marker` styling at `text-footnote`, bold, tabular numbers, min-width 24px, centered. Always followed by screen-reader text, for example `<span class="count">2</span><span class="sr-only"> waiting</span>`.

**Agenda** (Home and Sessions):

```
Today  Tue, Nov 17                      <- h2.agenda-date ("Today" bold, date secondary)
 4:00 PM  |  Latin with Sam D.          <- a.agenda-row
 60 min   |  Confirmed (status label)
 6:30 PM  |  Algebra with Pat R. for Jo
 45 min   |  Pending
Thu, Nov 19
 ...
```

- Markup: one `<section>` per day with an `<h2>`, then a `<ul>` of rows. Each row is one link to the session.
- Time column: fixed width (72px on phones, 96px from `md`), `tabular-nums`, start time in `text-headline` bold, length below in `text-footnote` secondary.
- A 1px `--border` rule between the time column and the body, running the full height of the day's list (the planner's margin line). One pixel, border color. It is not a colored stripe.
- Body: title, optional "for {learner}", then the existing `session_status` macro.
- Rows sit on `--surface` inside one rounded-2xl block per day, with the existing hairline separators. Press and hover behavior copies `a.list-row`.
- Group by the viewer's local day. Day labels: "Today", "Tomorrow", otherwise the existing `day_label_local` filter. Do the grouping in Python (the route or a small helper in `app/utils/timeutil.py`), not in the template, and unit test it across a time zone boundary.

**Ledger row** (Earnings, client Payments, Clients): title and subtitle on the left, amount on the right in `text-headline` bold `tabular-nums`, actions on a second line on phones. An amount that is waiting on the viewer is wrapped in `.marker`.

**`.meter`** is a styled native `<progress value max>`: 8px tall, fully round, `--fill` track, `--text` (ink) value bar. Style `::-webkit-progress-bar`, `::-webkit-progress-value`, and `::-moz-progress-bar`. Always pair it with a visible text version of the same numbers and an `aria-label`.

**Demo data for screenshots.** The current screenshot server (`scripts/screenshots.py`, `start_server`) seeds almost nothing, so every shot is an empty state. In stage A, extend that seed (not `tutorhub.db`, not production code) so the tutor has: two confirmed sessions today, two later in the week, one request waiting, one completed session with payment due, one paid session, and one unread message. Also fix the file name clash there: `/` and `/home` both save as "home"; name `/` "landing". Take one set of empty-state shots too, from a fresh tutor.

## 6. Stages

Four pull requests, in this order. Each one must leave the app fully working and green.

### Stage A: frame and clutter (`makeover-a-frame`)

1. **App footer, slim.** In `layouts/app.html` only (public, auth, and setup pages keep the full footer). One quiet line under the content: "{app_name} is run by {operator_name}." then links "Contact" and "Send feedback", then a native `<details>` whose `<summary>` reads "Legal and policies" and which holds the remaining links (About, Terms, Privacy, Refunds, Community Guidelines, Accessibility, Cookies). Every link stays in the HTML, so the tests and the §5 promise hold with no test changes. Style the summary as a plain secondary link with a 44px tap height. Implement as a `compact` variant inside `components/footer.html`, not a second file.
2. **Cookie notice, out of the way.** Keep the approved wording, ids, and data attributes. Phones: a full-width strip that sits directly on top of the tab bar (no floating card, no gap), `text-footnote`, text left and a compact "OK" right. From `md`: a small card in the bottom-right corner, max width 360px. It must never cover the page's primary button at 390 × 844. Check with a screenshot.
3. **Phone top bar.** Replace the repeated page title with the wordmark (same `.wordmark` markup as the sidebar, linking to `home.index`). The `<h1>` stays as the only visible title. Keep `aria-hidden` off the wordmark link and give it an accessible name.
4. **Sidebar groups.** Add `group: str` to `NavItem` in `app/navigation.py` with three values: `day` (Home, Sessions, Messages), `work` (Clients, Open times, Earnings for tutors; Tutors, Find, Payments, Learners for clients; all admin items), and `you` (Profile, Settings). Render the groups in `layouts/app.html` with 16px of extra space between them. No group captions. The tab bar is unchanged.
5. **Counts in navigation.** Add a context function next to `nav_items` in `app/__init__.py` that returns counts by endpoint: unread messages for everyone (reuse the unread query in the messages service), and for tutors the number of session requests waiting. Each must be a single cheap COUNT query; do not call `home.build` here. Show a `.count` at the right end of the sidebar item (hidden in the 72px rail, where a 8px highlight dot on the icon is used instead) and the same dot on the tab icon. Add a test that the count appears and that a page with nothing waiting renders none.
6. **Section headings.** Restyle `.list-caption` as `.section-title` (§5). Remove `uppercase` from the `stat` macro and from the two earnings links in `home/tutor.html`.
7. **Checklist ticks.** In `home/tutor.html`, done items use an ink circle with a paper-colored check (`bg-text text-surface`), not green.
8. **Screenshot seed** (§5).
9. DESIGN.md edits 3, 4 (headings only), and 7.

Done when: all tests pass unchanged except additions; at 390px no app screen has the title twice; the footer is one line; screenshots of Home, Sessions, Earnings, Messages, and Settings in both sizes and themes are shown to the owner.

### Stage B: Home and Sessions (`makeover-b-planner`)

Write the flow and count taps first (DESIGN.md §11.2). Confirm, Mark completed, and Book must stay one tap from Home.

1. **Home headline.** Replace "Hi, {first_name}" for all roles.
   - Above the `<h1>`: the date in the viewer's time zone, "Tuesday, Nov 17", `text-callout` secondary. This is real information, not a decorative label, so keep it sentence case and plain.
   - The `<h1>` is one of: "{n} sessions today", "1 session today", or "Nothing today". Count confirmed sessions that start today (local).
   - Build both strings in `app/services/home.py` (new fields on `Home`), with unit tests for zero, one, many, and a session just after local midnight.
   - `<title>` stays "Home · {app_name}".
2. **Tutor home order.**
   1. "Needs you" (unchanged rows and buttons), with a `.count` of the total beside the heading.
   2. The cobalt "Next session" card, as now.
   3. "Coming up": an agenda (§5) of the next five upcoming sessions after the next one, with "See all {n} upcoming" under it. Add an `upcoming` list to `Home`; the query already exists in `build`. Omit the section when empty.
   4. Money: one ledger-style row linking to Earnings, not a card. "This month" on the left, the collected amount on the right, and below it "{amount} still due" with the amount in `.marker` when it is above zero. Keep the words "This month". Free tutors see hours, as now.
   5. "Finish your profile": add "{done} of {total} done" and a `.meter`. It still disappears when complete.
   6. Invite link (restyled in stage C; leave as is here).
3. **Client home order.** Held-request notice, "Needs you", payment due (the amount in `.marker`, replacing the orange capsule on this one card only), cobalt "Next session", "Your tutors" (keep the Book buttons and their `aria-label`), "Coming up" agenda when there is more than one upcoming session, recent summaries.
4. **Sessions list.** Replace the flat list in `sessions/index.html` with the agenda grouped by day. Upcoming is ascending, Past is descending. Group in `app/blueprints/sessions/routes.py`.
5. **One switch.** Merge the two segmented controls into one in `sessions/_views.html`: Upcoming, Past, Week, Month. "Upcoming" is the old "List". Check the `.segmented` CSS supports four segments (`data-count="4"`, `seg-3`) and add what is missing. It must fit at 390px with 44px tall segments. The calendar templates include the same partial, so they get it too. Keep existing URLs working.
6. **Empty states with a real preview.**
   - Tutor, no upcoming sessions, has open times: the sentence and the action, then the next seven days of their open times drawn as agenda rows with a dashed 1px outline and secondary text ("Open, 4:00 to 6:00 PM"). Not links. Find the open-times service used by the booking page and reuse it.
   - Tutor with no open times: the sentence and "Set your open times" only.
   - Client: the sentence, then their tutors with Book buttons (reuse the Home list). No tutors: "Find a tutor".
   - Drop the big padded white box around empty states (`.empty` has `py-8` inside a card). The sentence sits directly on the paper in `text-title-3`, with the action under it.
7. DESIGN.md edits 2, 4 (agenda, segmented), and 6.

Done when: tap-count tests pass untouched; the agenda grouping has unit tests; new and busy versions of Home and Sessions are shown for tutor, student, and parent.

### Stage C: money, messages, people (`makeover-c-ledger`)

1. **Earnings (`tutor/earnings.html`).**
   - Lead block, directly on the paper, no card: the label "Collected this month", the amount at about 3.5rem extrabold with tabular numbers (keep the existing count-up behavior), then a `.meter` of collected against collected plus still due, then the text "{collected} collected, {due} still due" with the due amount in `.marker` when above zero.
   - Below: one list group with three rows, "This week", "This year", "All time", each with collected on the right and "still due" as a subtitle when above zero.
   - The line about hours stays.
   - "Still due" becomes ledger rows in one list group. Keep `payment_card`'s forms, button labels, and `next` values exactly; change only the layout around them. `tests/test_payments.py` and the paid-session browser test must pass untouched.
   - Free tutors: the same shape with hours and no meter.
2. **Client payments (`client/payments.html`).** The same ledger rows.
3. **DESIGN.md edit 5**, and remove the `stat` grid from the component gallery if nothing else uses it.
4. **Messages list.** 48px avatars. For unread threads: the name in bold and a `.count` on the right in place of the cobalt dot and "N new" (keep "new" as screen-reader text). Read threads lose nothing.
5. **Clients (`tutor/clients.html`) and Tutors (`client/tutors.html`).** 48px avatars. "Owes {amount}" has the amount in `.marker`. If it can be done with one grouped query, add each person's next session as the subtitle ("Next: Thu 4:00 PM"); if not, skip it and say so.
6. **Invite link.** Wherever it appears (Home, Clients): show it as a chip, a `--fill` pill with the address minus "https://", truncated in the middle of the token if needed, and the Copy button beside it. Read how copying works in `app.js` (`data-copy`) first; the full URL must still be what is copied, and the field must stay selectable by keyboard. On success the button shows a check icon and "Copied" (the label swap already exists).
7. DESIGN.md edit 1 and the ledger part of 4. Edit 1 lands here because this stage uses the highlighter the most; stages A and B use `.count` and `.marker` under the same rule, so if the owner rejects edit 1, replace those with bold ink.

Done when: Earnings shows one lead figure; nothing is a grid of equal boxes; the screens are shown with data and without.

### Stage D: feel and small character (`makeover-d-feel`)

Keep this small. Two or three touches done well.

1. **Marker draw-in.** The Home "Needs you" count and the Earnings still-due amount draw their highlight from left to right once when the page opens (reuse the `marker-draw` keyframes from the landing page, about 300ms, `--ease-out`). Nowhere else. Off under reduced motion.
2. **Meter fill.** The `.meter` bars grow from zero once on load (scaleX on the value bar where the browser allows it; otherwise leave them static). Off under reduced motion.
3. **Error pages (`errors/404.html`, `429.html`, `500.html`).** The number very large with the highlighter stroke, one plain sentence, one button back. Follow §9 for the wording.
4. Re-run the DESIGN.md §10 audit on every signed-in page and fix any hit.

## 7. Out of scope

- The landing page, auth pages, setup steps, legal pages, and admin pages, except where they inherit a shared component.
- New features, new pages, new routes (other than data the screens above need), database changes, or migrations.
- The cleanup items from the earlier code audit (unused form, empty blueprints, duplicated dark tokens). Those are a separate PR.
- The stageshow skill and any mock product screens. DESIGN.md §8 allows real screenshots only.
- Stripe, email, and anything in PLAN.md that is still unchecked.

## 8. Checklist before asking the owner to merge each PR

- [ ] `ruff`, CSS build, and the full `pytest` run are clean locally, and CI is green.
- [ ] axe passes on every changed page in light and dark.
- [ ] No inline styles; no new dependency; spacing on the scale; one primary button and at most one cobalt card per screen.
- [ ] Yellow appears in the content area only on counts and amounts that are waiting on the viewer.
- [ ] Checked at 390, 768, 1024, and 1440px, with keyboard only, and with reduced motion on.
- [ ] DESIGN.md, CHANGELOG.md, and LEARNING_LOG.md updated in the same PR; rule changes listed in the PR text.
- [ ] Screenshots (phone and desktop, light and dark, with data and empty) shown to the owner, with a short plain-language summary of what changed and why.
