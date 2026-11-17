# Learning log

The key ideas from each phase, written so the owner can explain the project without help. Newest phase at the bottom.

## Phase 0: Setup and guardrails

- **Python and the virtual environment.** Python 3.13 is installed with Homebrew. `.venv/` is a private folder of packages just for this project, so Tutivo's packages never clash with anything else on the computer. It is gitignored and rebuilt by `scripts/dev.sh`.
- **Pinned dependencies.** `requirements.txt` lists every package the app needs with an exact version (`Flask==3.1.3`). Pinning means every computer, CI, and the server run the same code. `requirements-dev.txt` adds the tools only developers need (pytest, ruff, pip-audit).
- **Settings live outside the code.** `.env.example` lists every setting with a placeholder. Each machine copies it to `.env` and fills in real values. `.env` holds secrets, so Git ignores it.
- **One command to run.** `scripts/dev.sh` sets up everything and starts the app at http://localhost:8000. (Port 5000 is used by AirPlay on Macs.) It uses a fresh database in `instance/dev.db` and never touches the old `tutorhub.db`.
- **Lint, format, test.** `ruff check .` finds likely mistakes. `ruff format .` makes the code layout consistent. `pytest` runs the tests in `tests/`, which check the app starts and its public pages load.
- **Branch, commit, pull request.** A commit is a saved snapshot with a message. A branch is a separate line of commits, so work can happen without changing `main`. A pull request asks to merge a branch into `main` and is where the changes get reviewed.
- **Continuous integration (CI).** GitHub Actions reruns lint, tests, and `pip-audit` (a check for packages with known security problems) on every pull request. Dependabot opens pull requests when a pinned package has an update.

## Phase 1: Foundation

- **App factory.** `app/__init__.py` has `create_app()`, a function that builds the app with its settings. Tests call it with test settings; the real server calls it with real ones. Settings come from `app/config.py`, which refuses unsafe combinations (debug on in production, no secret key on a real server).
- **Blueprints.** Each area of the app (auth, tutor, sessions, messages, payments, and so on) is a folder in `app/blueprints/`, so related pages stay together. Most are empty until their phase.
- **Models and SQLAlchemy.** Each table is a Python class in `app/models/` (`User`, `TutorProfile`, `Subject`, `TutorSubject`, `Event`, `AuditLog`). SQLAlchemy turns Python into safe SQL, so there is no hand-built SQL to get wrong. This replaces the CS50 `SQL` helper.
- **Migrations.** A migration (in `migrations/versions/`) is a saved, numbered step that changes the database's shape. `flask db upgrade` applies any new ones. A test checks that running every migration produces exactly what the models describe.
- **UTC everywhere.** Every moment is stored in UTC (world time) and converted to the viewer's time zone only for display. `app/utils/timeutil.py` handles daylight saving: on the night clocks spring forward, 2:30 AM doesn't exist, and the code says so instead of guessing.
- **Money in cents.** `4500` means $45.00. Whole numbers avoid floating-point errors (in Python, `0.1 + 0.2` is `0.30000000000000004`). `price_for_minutes()` is the one place a session price is calculated.
- **Age from month and year.** Only birth month and year are stored. During the birth month we assume the birthday hasn't happened yet, so protections for teens lift a little late rather than early.
- **Console mailer and track().** `send_email()` prints emails in the terminal for now. `track()` records events like "signup.completed" for the metrics page, with no personal content.
- **`flask run-jobs`.** One command the server will run every 10 to 15 minutes for scheduled work. Every job must be safe to run twice.
- **PostgreSQL in CI.** Tests run twice in CI: once on SQLite (what your laptop uses) and once on PostgreSQL (what the real server will use).
- **The original is saved.** The CS50 version is tagged `cs50-original` in Git, so it can always be viewed with `git checkout cs50-original`.

## Phase 2: Accounts and security

- **Two-step signup.** Step 1 asks the account type and birth month and year (the neutral age screen: blank dropdowns, no hints). Under 13 sees a plain message, nothing is saved, and that browser can't retry. Step 2 asks name, email, password, and the unchecked consent box. Parent accounts need 18 or older.
- **Not revealing who has an account.** Signup always ends on "Check your email", whether or not the email was already used. If it was, the owner of that email gets a notice instead. "Forgot password" works the same way. Wrong email and wrong password give the same message, and both take the same time to check.
- **Hashing.** Passwords are never stored. A hash is a one-way scramble: the app can check a password against it but can't turn it back into the password.
- **Signed tokens.** Links in emails (confirm email, reset password, change email) carry a token signed with `SECRET_KEY`, so they can't be forged or edited. A reset token includes a fingerprint of the current password, so it stops working the moment the password changes. That makes it single-use without storing anything.
- **Session version.** The sign-in cookie stores the user id plus a version number. "Sign out everywhere", a password change, and an email change raise the number, so every older cookie stops working.
- **CSRF.** Every form includes a hidden random token. Another website can't make your browser submit a form to Tutivo, because it can't know the token. Sign out is a form (POST) for the same reason.
- **Rate limits.** Five wrong passwords for one account in 15 minutes locks that account's sign-in for a while (successful sign-ins don't count). There are also limits per device on signup, reset, and email changes.
- **Security headers.** Instructions sent with every page. The Content Security Policy tells the browser to load only Tutivo's own files and never to run inline scripts. Others block framing and turn off the camera, microphone, and location.
- **404, not 403.** Asking for someone else's record gives "not found", the same as a record that doesn't exist, so nobody can learn which ids exist.

## Phase 3: Design system and app shell

- **Design tokens.** Every color is a named variable (`--surface`, `--text-secondary`) defined once in `app/static/src/app.css`, with a light and a dark value. Components use the names, never raw colors, so dark mode is just a second set of values.
- **Tailwind.** Small utility classes (`p-6`, `rounded-2xl`, `text-secondary`) written in the HTML. `scripts/build_css.sh` scans the templates and builds one small CSS file with only the classes actually used. The Tailwind program is downloaded at a pinned version and its fingerprint (SHA-256) is checked, so a tampered download is refused.
- **No theme flash.** `theme.js` runs before the page is drawn and applies Light, Dark, or System. Signed-in pages also get the choice from the server, so it follows you between devices.
- **Content Security Policy in practice.** The policy blocks inline scripts and inline `style=` attributes. That's why every script is a separate file and the segmented control slides using CSS alone (`:has(input:checked)`), with no JavaScript.
- **Components as macros.** `button()`, `card()`, `status()`, `avatar()`, `segmented()`, `toggle()`, `dialog()`, and the rest live in `app/templates/components/`. Every page uses them, so the same action always looks the same. `/dev/components` shows them all (local only).
- **App shell.** Desktop has a frosted 240px sidebar, tablets a 72px icon strip that widens on hover or focus, and phones a top bar plus a bottom tab bar. Navigation only lists pages that exist.
- **Accessibility testing.** `tests/browser/` opens every page in a real headless Chrome, in light and dark, and runs axe-core. It fails on any WCAG 2.2 AA violation, any browser error (including a blocked script), or sideways scrolling at phone width. On its first run it found real problems: low-contrast gray-on-gray text and links that relied on color alone.

## Phase 4a: Tutor setup and profile

- **Flow first.** Before building, the setup flow was written down with a tap count (`docs/UX_TESTS.md`): 4 short screens, 5 taps plus one word typed. Every step can be skipped, and setup resumes where the tutor stopped, because finished steps are saved on their profile (`setup_steps`).
- **Public profile at `/t/<slug>`.** The slug is the first name plus last initial ("avery-d"), never the full last name. Tutors under 18 appear as "Avery D." and their page tells search engines not to list it. The ZIP code is stored for search but never shown. Free-mode tutors show no prices anywhere.
- **Safe photos.** An uploaded file is never trusted or stored as it came. Pillow opens it and draws a brand-new WebP image at most 800px wide, which drops hidden data like GPS location and breaks any file pretending to be a picture. It gets a random name and is stored outside `static/`. A student's photo is only shown to them (and later to their tutors). A tutor's photo is public, like their profile.
- **No pre-picked choices.** Setup doesn't choose a payment mode for the tutor. Showing the hourly rate box only when "I collect payment myself" is chosen is done in CSS (`:has(...)`), so it works without JavaScript.
- **Migrations by hand when needed.** Adding a required column to a table that already has rows needs a temporary default value, and Alembic doesn't notice check constraints, so those lines were written by hand and tested on a database with old rows.

## Phase 4b: Finding and connecting

- **Connections are the gate.** A `Connection` row links one tutor and one client (student or parent). Booking and messaging will only work between connected people, so every safety rule about who can reach whom lives in one file: `app/services/connections.py`.
- **Three ways to connect.** An invite link connects at once. A request from search waits for the tutor to accept or decline, and the person who asked can never accept their own request. Program rosters arrive in 4i.
- **Invite links.** The link holds a long random token (`secrets.token_urlsafe(32)`). The database looks it up by its SHA-256 hash. "Make a new link" switches the old one off. If you open the link before signing up, the token is remembered in your session and used the moment your account exists, so you're connected without any extra step.
- **Search rules.** Only adult tutors who chose to be listed appear. Results are alphabetical, with no paid boosting. Teen tutors are never listed and can't be requested; families reach them through their invite link. D11 is one setting, `TEEN_SEARCH_ENABLED`: on (the owner's choice) lets 13 to 17 year olds request adult tutors after a safety note.
- **Learners.** A parent adds each child with only a first name and grade. Connected tutors see the names ("Parent of Sam"), and nobody else does.
- **404 for other people's things.** Another tutor's client page, another parent's learner, and a stranger's photo all answer "not found".
- **A migration lesson.** Always run `flask db upgrade` before `flask db migrate`. My local database was one change behind, so the new migration tried to add a column twice. The migration test in CI would have caught it.

## Phase 4c: Open times

- **Wall-clock hours, UTC moments.** Weekly hours are saved as clock times in the tutor's time zone ("Monday 4:00 to 6:00 PM") because that's what stays the same every week. Each actual slot is turned into a UTC moment only for a specific date, so 4 PM stays 4 PM after the clocks change, even though the UTC time moves by an hour.
- **Daylight saving edge cases are tested.** On the night clocks spring forward, 2:00 to 2:59 AM doesn't exist, so no slot starts then. A session also can't run past the end of the hours on that night. Tests cover spring forward, fall back, and another country's time zone.
- **One function decides what's bookable.** `open_slots()` checks weekly hours, minimum notice, days off, and busy times plus the tutor's break. Booking (4d) will call it again on the server before saving, so the screen and the server can never disagree.
- **Overlapping hours merge.** Adding 4 to 5 PM and then 4:30 to 6 PM on the same day leaves one 4 to 6 PM block.
- **A bug the browser test caught.** WTForms draws a multi-choice field as a dropdown list by default, so the day buttons didn't work in a real browser, even though the unit test (which sends form data directly) passed. A custom checkbox field fixed it. That's why both kinds of tests matter.

## Phase 4d: Booking and sessions

- **Three taps to book.** Your tutors, then **Book**, then a time, then **Request session**. The review screen is prefilled from last time (subject, length, learner, online or in person), and the full price and cancellation policy are shown before anything is requested.
- **The server re-checks everything.** The screen only offers open times, but the server checks again when you press the button: connected, in the future, inside open times with enough notice, no overlap including the tutor's break. Someone who edits the page or books a time that was just taken gets "That time was just booked. Pick another time."
- **The price you see is the price saved.** The review page carries the price it showed. If the tutor changed their rate in between, the request stops and shows the new price. A test checks that the price shown equals the price recorded. The rate is also copied onto the session, so a later change never affects it (this was in the original CS50 app too).
- **A status machine.** A session moves through fixed statuses: requested, then confirmed or declined, then completed, no-show, or cancelled. Each move is one function in `app/services/booking.py` that checks who is allowed (only the tutor confirms, completes, and writes the summary; only the client writes topics; either can cancel before the start).
- **Late cancels and reschedules.** Cancelling inside the tutor's window is recorded as a late cancellation, and both sides see it. Moving a session is a proposal the other person accepts or declines, and accepting runs the overlap check again.
- **Held requests.** Someone who hasn't confirmed their email can still request a session, but the tutor doesn't see it until the email is confirmed. Then it's sent automatically.
- **Links that can't run code.** Meeting links must start with `https://`. A link like `javascript:...` could run code when clicked, so it's refused.
- **Emails from scheduled jobs.** `external_url()` builds full links even outside a web request, which the Phase 5 reminders will need.

## Phase 4e: Dashboards and calendar

- **Home puts the next step first.** A tutor's home starts with "Needs you": session requests with **Confirm** right on the row, connection requests, sessions to mark completed, and new times to answer. Each is one tap, and the button sends you back to Home (a hidden `next=home` field), so you can work down the list.
- **Five tabs on phones.** DESIGN.md allows 4 or 5 tab bar items. Each navigation item now says whether it belongs in the tab bar. Profile (tutors) and Learners (parents) stay in the desktop sidebar and are linked from Settings and Home on phones.
- **A calendar without inline styles.** The security policy blocks `style="..."`, so the week grid places each session with CSS classes generated once into `calendar.css`. The grid has one row per 15 minutes, so a 4:30 to 5:30 PM session is "start at row X, span 4 rows". On phones the week shows as a list by day, because seven columns don't fit at 390px.
- **Jinja macros and context.** A macro imported from another template can't see `current_user` or `csrf_token()` unless the import says `with context`. A test caught this right away.
- **What the accessibility checks caught.** The week grid claimed to be a data table without the parts a table needs, days from the next month were too faint, and the month cells' screen-reader labels didn't match their visible text. All three are fixed.

## Phase 4f: Messages

- **Polling by id, not time.** The page asks "anything after message #41?" every 3 seconds, and only while the tab is visible. The original app asked "anything since 4:03:12?", which skips messages sent in the same second. A test sends eight messages in a burst and checks that none are missed, in two real browsers.
- **Text is never treated as code.** The server escapes message text, and the browser inserts new messages with `textContent`, never as HTML, so a message like `<script>` shows up as plain text.
- **Who can message whom.** Only connected people, the sender must have confirmed their email, and blocks work both ways. The answer is always "This conversation is unavailable", so a blocked person can't tell they were blocked.
- **Block.** It ends the connection quietly and stops messages, requests, invites, booking, and search results between the two people. It can be undone in Settings.
- **Report.** Available on any message, session, or profile, with a reason. Serious reasons (sexual content, threats, self-harm, an adult acting inappropriately with a minor), and any report between an adult and a teen, are emailed straight to the operator (the owner's parent) with ids only, never the content. The admin queue comes in Phase 6.
- **Accessibility caught a design color.** The primary button's hover blue was 4.3:1 against white text, just under the 4.5:1 rule. It's now slightly darker, and DESIGN.md records why.

## Phase 4g: Getting paid (manual mode) and earnings

- **No money moves through Tutivo here.** A `Payment` row only remembers what's owed and whether it was paid. It's created when a paid session is marked completed, for exactly the price shown at booking.
- **Three small steps.** The client can tap **I've paid**, the tutor taps **Received**, and the tutor can undo **Received** if they tapped it by mistake. The tutor can also **Waive** a payment or **Send reminder**, which is never automatic and limited to once a day per payment.
- **Pay links.** Venmo, PayPal.me, and Cash App links are built with the amount already filled in, so the client doesn't retype it. Zelle accepts an email only, because Tutivo never collects phone numbers. Payment details are shown only to connected clients, never on the public profile.
- **Earnings and hours.** Collected and still-due totals for this week, month, year, and all time, counted by the date of each session in the tutor's time zone. Volunteer tutors see hours instead, and a test checks that their pages show no `$` anywhere.
- **A CSS gotcha.** Adding the class `flex` to the rate box made it always visible, because a layout rule set its display back on, overriding the rule that hides it. The browser test caught it.

## Phase 6a: Download my data, delete my account, feedback

- **Phases out of order, on purpose.** Autopay, programs, and real email each wait on an account or a conversation, so Phase 6 was moved up and split into 6a, 6b, and 6c. The plan says so explicitly, so nothing changes silently.
- **Download my data.** One tap downloads a JSON file with everything stored about you: account, profile, learners, connections, sessions, payments, and messages. It never includes your password hash, or a tutor's private notes about you.
- **Delete my account, safely.** You enter your password, and you're signed out everywhere and hidden from everyone. For 14 days, signing in shows only "Keep my account". After that, the scheduled job (`flask run-jobs`) erases your data: profile, photo, learners, open times, and invites. Messages you sent become "Message deleted", and upcoming sessions are cancelled with an email to the other person.
- **Why a placeholder row stays.** The other person still needs their record of past sessions and payments. So your row stays, but empty: no email, name, birth date, photo, or working password. It reads as "Former client" or "Former tutor". An audit-log entry records only the internal id.
- **Jobs must be safe to run twice.** The deletion job skips accounts already erased, and a test runs it twice to prove it.
- **Feedback and cookies.** Every page has a "Send feedback" link, which records the page path but not the query string. The cookie notice is just a notice, not a consent banner, because Tutivo stores nothing optional. The browser tests now start as visitors who already dismissed it, so it never covers a button mid-test.

## Phase 6b: Admin

- **Admins are made only from the command line** (`flask create-admin`), never through the website, so nobody can sign themselves up as an admin.
- **The reports queue.** Each report shows just enough to decide: the reported message with a few around it, the session, or the account. There are four actions: dismiss, warn by email, deactivate the account, or remove the message. Opening reported messages, and every action, writes a row to the audit log, so there's a record of who looked at what.
- **Urgent reports are the operator's job.** Reports about sexual content, threats, self-harm, minor safety, or between an adult and a teen can only be opened by the admin account whose email is `OPERATOR_EMAIL` (your parent). Any other admin sees "Sent to the operator". The code enforces the rule that the owner never reviews that content alone.
- **Metrics without trackers.** The numbers come from Tutivo's own tables and the `events` it already records: counts, sessions, hours, weekly active people, 4-week retention, and where people stop in each flow. No analytics company is involved. A scheduled job saves one snapshot row per week, and the admin page downloads them all as a CSV file.
- **A Jinja name clash.** The reports page used `status` both as a variable and as the name of a component, and Jinja quietly used the wrong one. Renaming the variable fixed it.

## Phase 6c: Legal pages and the data inventory

- **Pages as Markdown files.** Each legal page is a plain text file in `content/legal/`, with a small header (title, version, effective date, draft or not). The app turns it into a web page. Words in braces, like `{operator_name}`, are filled in from settings, so your parent's name and the support address live in one place.
- **Drafts, honestly labelled.** An AI wrote these pages from what the app really does. They aren't legal advice. Each page says "This is a draft" until the operator reads and approves it, and production refuses to start without the operator's name, state, and support email.
- **Every sentence has to be true.** Writing the policies meant checking the code behind each promise. That turned up two gaps, both now fixed: deleting a client didn't clear the tutor's private notes about them, and deleting an account didn't delete that person's feedback.
- **A test that guards the Privacy Policy.** `tests/test_data_inventory.py` lists every column the database stores and which row of the Privacy Policy covers it. If someone adds a column and forgets the policy, the tests fail.
- **Tables on phones.** Wide tables turn into one small card per row on narrow screens, and each table gets a different name for screen readers.

## Phase 7: Quality pass

- **Tests that measure, not just check.** `tests/browser/test_ux_targets.py` does the core tasks with real clicks and counts the taps: booking from home is 3 taps, confirming and completing are 1 tap each. If a change adds a tap, CI fails. Another test books a session using only the keyboard.
- **Every page, every width.** The accessibility checks (axe) now visit every page in light and dark, and another test loads 14 main pages at 360, 390, 768, 1024, and 1440 pixels wide to make sure nothing scrolls sideways.
- **Speed without guessing.** `scripts/perf_check.py` loads pages like a mid-range phone on a slow connection (CPU slowed 4x, about 1.6 Mbit/s) and reports the numbers Lighthouse uses. Every page shows content in about one second, and the server answers in a few milliseconds.
- **Two real security bugs.** Browsers delete tab characters from web addresses, so a sign-in link ending in `?next=/<tab>/evil.com` would have sent people to another site after signing in. The check now refuses spaces and control characters. And a line break typed into a meeting place could add fake lines to the calendar file. Both have tests.
- **Fields that should be one line stay one line.** Names, cities, and links now have line breaks and invisible characters squashed into single spaces, because they end up in email subject lines and calendar files.
- **The landing page.** The design audit (DESIGN.md §10) flagged the placeholder home page, so it was rebuilt: a plain headline, real screenshots from demo data in light and dark, an honest price line, and who builds Tutivo. A CSS lesson came with it: in Tailwind's layers, an `!important` rule *inside* a layer beats one outside it, which hid the dark screenshots until the rules moved.
- **Deleting unused code.** Two helper functions nothing called were removed. Less code means fewer places for bugs.


## Design refresh: motion and color

- **View transitions.** One CSS line (`@view-transition { navigation: auto; }`) lets the browser animate between two whole pages. Elements with a `view-transition-name` (the sidebar, the tab bar) are matched across pages. The browser keeps them still, or slides them if they moved, which is how the "you are here" marker glides.
- **Transitions versus keyframes.** A transition animates between two states and can turn around halfway (press and release quickly). A keyframe animation always plays from the start. Hover and press use transitions; one-time entrances use keyframes.
- **Easing curves.** `cubic-bezier(0.23, 1, 0.32, 1)` starts fast and settles slowly, so things feel quick. `ease-in` starts slowly, which feels laggy, so it's never used.
- **`@starting-style`.** Tells the browser what an element looks like the moment it appears, so dialogs and toasts can animate in with no JavaScript.
- **Reduced motion.** Some people get dizzy from movement. Their device setting turns every slide and scale off, and colors still change.


## An identity of its own

- **Why it looked like a template.** The first design borrowed Apple's blue, Apple's font, and iOS Settings tiles all at once. Each is fine alone. Together they say "Apple copy". An identity needs things only this product has.
- **Three levers carry an identity:** a typeface, a small palette, and one signature. Tutivo's are Bricolage Grotesque, ink plus cobalt plus highlighter yellow, and the highlighter stroke. The signature is used in only four places, because a mark used everywhere stops meaning anything.
- **Self-hosting a font.** A font file is served from Tutivo's own `static/fonts/` folder. Loading it from Google Fonts would tell Google about every visitor, and the Content Security Policy (the rule list saying where the page may load things from) would block it anyway. The license file sits next to the font.
- **Variable fonts.** One file holds every weight from 200 to 800, so heavy headings and normal text cost one download.
- **CSS variables resolve where they are declared.** `--color-text: var(--text)` on the page root is worked out once, at the root. Changing `--text` on a card deeper down doesn't change `--color-text` there. The cobalt card overrides `--color-text` itself.
- **Contrast is arithmetic.** Every text and background pair was computed (4.5 to 1 or better for normal text) before any color went in, and the automated accessibility test caught the one pair the arithmetic missed (initials inside the cobalt card).


## Makeover A: the frame

- **Counting in the database, not in Python.** The numbers in the sidebar run on every page, so each one is a single `COUNT` query: the database counts the rows and sends back one number, instead of sending every message to Python to count. `messaging.unread_count` and `home.requests_waiting_count` are the two.
- **Context processors.** A Flask function that hands values to every template. `nav_counts` is one, so the layout can show counts without each page passing them in.
- **`<details>` and `<summary>`.** A built-in HTML open-and-close box. "Legal and policies" uses it, so it works with the keyboard and screen readers with no JavaScript, and every link stays in the page (which a test and a promise in TRUST_AND_SAFETY.md §5 rely on).
- **`:has()` in CSS.** Lets a style depend on what else is on the page. The cookie notice uses `body:has(.vt-tabbar)` to sit on the tab bar only where there is one.
- **Contrast depends on the background.** A yellow count on the yellow "you are here" stroke disappeared, so on the current item it flips to ink with yellow numbers.


## Audit stage 1: pilot blockers

- **Rate limit keys.** A rate limit counts requests per "key". Counting by IP address treats a whole school as one person, because everyone on the school Wi-Fi shares one public address. Signed-in requests now count per account.
- **Race conditions.** Two requests that both check "is this time free?" before either saves can both see "yes". A row lock (`SELECT ... FOR UPDATE`) makes the second one wait until the first finishes, then check again. The test for it only runs on PostgreSQL, because SQLite allows one writer at a time anyway.
- **Scheduled jobs must be safe to run twice.** `expire_requests` only touches sessions still marked "requested", so a second run finds nothing to do.
- **Paging.** Lists showed the first 100 rows and stopped. "Show earlier" asks for more rows each time, with a cap so one page can't ask for everything.
- **LIKE wildcards.** In SQL, `%` and `_` in a search pattern mean "anything". User input has them escaped so they only match themselves.
- **Health checks.** `/healthz` lets an uptime service ask "are you alive, and can you reach the database?" every minute.


## Makeover B: the planner

- **Group in Python, show in the template.** `group_by_local_day` sorts sessions into days in the viewer's own time zone. A session at 11:30 PM in New York is 4:30 AM the next day in UTC, so grouping by the stored UTC date would put it on the wrong day. The tests check exactly that case.
- **Template macros and context.** A Jinja macro imported from another file can't see `current_user` unless it's imported `with context`. The agenda macro needs it to know who "the other person" is.
- **`<progress>`.** A built-in HTML element for "how far along". Using it instead of a styled `<div>` means screen readers announce it, and no inline style is needed (the Content Security Policy forbids those).
- **Design for the longest text.** "1:30 AM" fit in the time column but "11:00 PM" didn't. Screenshots with real data caught it.


## Makeover C: the ledger

- **One grouped query instead of many.** "When do I next see each client?" is one `GROUP BY` query that returns the earliest upcoming session per person, instead of one query per row in the list (the "N+1 queries" problem).
- **Show one thing, copy another.** The invite chip shows the address without "https://" so it fits, and the Copy button copies the full address from a `data-copy-value` attribute. The field stays a real input, so it can still be selected with the keyboard.
- **A rule for the highlighter.** Yellow now means "this is waiting on you". If it marked everything, it would mean nothing, so DESIGN.md limits it to counts and amounts.

