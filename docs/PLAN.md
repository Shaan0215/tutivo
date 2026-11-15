# TutorHub Rebuild Plan

This is the master plan for turning the TutorHub CS50 final project into a real product that independent tutors and their clients use every week.

Companion documents:

- [`DESIGN.md`](DESIGN.md): the visual design system, copy rules, and the "does this look AI-generated" checklist.
- [`TRUST_AND_SAFETY.md`](TRUST_AND_SAFETY.md): security, privacy, legal pages, minors, and accessibility requirements.
- [`../CLAUDE.md`](../CLAUDE.md): standing rules for any AI coding session in this repo.

## How to use this plan

1. Work through the phases **in order**, one phase per branch and one pull request (PR) per phase.
2. At the end of each phase, stop, summarize what changed in plain language, show screenshots where there is UI, and wait for the owner to review and merge.
3. Tick the checkboxes in this file as tasks are completed, in the same PR.
4. If a task turns out to be wrong or much bigger than expected, say so and propose a change to this plan instead of quietly doing something different.

---

## 0. Strategy (read this first; it overrides the phase order in §6)

**Why this project exists.** The owner is a 15-year-old student at TJHSST who wants this to be a meaningful part of a selective college application. A five-advisor review reached one conclusion: the code and the polish count for almost nothing with admissions readers. Two things count: real people depending on the product over time, vouched for by an adult, and the owner's own understanding of how it works.

**What that means for the build:**

1. **Users before features.** Ship the smallest version that solves the top problem, put it in front of real tutors, then build what they ask for.
2. **The problems are already known.** The owner interviewed tutors. Their top two problems:
   - **Availability.** Clients keep asking for times the tutor isn't free, and finding a time takes too many messages.
   - **Getting paid.** Tutors dislike asking for money. They want clients to set up automatic payment that pays out after a session is completed.
3. **Pilot group.** Latin tutors at TJHSST, with the Latin teacher as adult sponsor. Then the owner's friends who tutor.
4. **The owner must learn it.** Every phase ends with a short lesson and a few questions the owner answers in their own words (see CLAUDE.md). The owner is open about using AI tools and never hides it when asked.
5. **School comes first.** The owner has a few hours a week. Phases must be small enough to finish in one or two sittings.

### Milestones

**Owner's rule: nothing from the original CS50 app is removed.** Every feature below exists in the original and must exist, improved, in the launch version:

| Original feature | In the rebuild |
|---|---|
| Student and tutor accounts, chosen at signup | Kept (email login replaces usernames) |
| Find tutors by subject, city, or ZIP code | Kept. Tutors give city and ZIP (never a street address). |
| Connection requests, accept or decline, can't accept your own | Kept, plus invite links that connect instantly |
| My tutors / My students lists, private tutor notes | Kept |
| Book a session with the three checks (connected, valid time, no overlap) | Kept, now booked from the tutor's open times |
| Session page: topics to cover, topics covered, confirm, decline, cancel, complete | Kept (topics covered becomes the tutor's summary) |
| Rate snapshot at booking | Kept |
| Tutor dashboard: pending requests, revenue by week, month, and total | Kept |
| Paid / unpaid tracking | Kept, plus autopay |
| Calendar of confirmed and completed sessions | Kept, with week and month views |
| Messaging between connected users, live updates, read tracking | Kept (id-based polling fixes the skipped-message bug) |
| Account settings: profile, password, bio, rate, subjects | Kept |
| Profile picture upload | Kept, with safe handling (TRUST_AND_SAFETY.md §3.1) |

**Milestone A: launch version.** All of Phases 0 to 8 in §6, in order, with these notes:

- Phase 4 includes **availability** and **autopay** (§2 Stage 2), the two problems tutors named. Autopay is built and tested in Stripe's test mode. It switches to live mode once the parent's Stripe account is set up.
- These Phase 4 and 5 items are the only ones that may wait until after launch if time runs short, and only with the owner's agreement: recurring series, email invites to a list, QR codes, monthly statements, CSV export, the ICS calendar feed, and PWA install.
- **Show tutors early.** From the end of Phase 4's first screens onward, the owner shows the work to two or three tutors and writes down where they hesitate (DESIGN.md §11). Their feedback changes the build before launch.

**Milestone B: pilot (8 weeks of real use).** Onboard the TJ Latin tutors with the teacher sponsor, then friends who tutor. Fix what breaks. Record weekly numbers from the metrics page. Collect feedback every week.

**Checkpoint (3 months after launch).** If at least 5 tutors use it in a typical week with real students, keep investing. If not, find out why before building anything new.

**Backlog (build when users ask):** everything in §8.

---

## 1. Owner decisions

These need the owner's input. Each has a recommended default so work can continue; the default applies until the owner says otherwise.

| # | Decision | Recommended default | Needed by |
|---|----------|--------------------|-----------|
| D1 | **Product name.** | **Decided: Tutivo.** The name lives in one config value (`APP_NAME`). The repo and folder keep the name `tutorhub` for now. `tutivo.com` is taken, so check `tutivo.app` and similar, and run a USPTO trademark search before buying. | Phase 8 |
| D2 | **Operator of record.** Legal pages, the domain, hosting billing, and the Stripe account need a responsible adult. | **Decided: the owner is 15, so a parent or guardian is the operator** and owns the billing accounts. The owner is credited as the builder. The parent must agree before Phase 8. | Phase 8 |
| D3 | **Who logs in.** | **Decided: anyone 13 or older can create an account and use the app on their own, as a tutor or a student.** For children under 13, a parent creates the account and adds the child as a learner. See TRUST_AND_SAFETY.md §4. | Phase 1 |
| D4 | **Tutor search at launch.** | **Decided: kept, as in the original app** (search by subject, city, or ZIP). Adult tutors are listed by default and can turn it off. Tutors aged 13 to 17 are not listed and connect by invite link. | Phase 4 |
| D5 | **Payments.** | **Decided: autopay through Stripe is in the launch version**, alongside manual tracking for tutors who don't want it (see §2). The owner's parents have agreed to own the accounts. | Phase 4 |
| D6 | **Domain.** | Buy one once D1's checks pass (roughly $10 to $20 a year). | Phase 8 |
| D7 | **Hosting budget.** | **Decided: the owner is willing to pay once it's complete.** Still present current prices and wait for approval before any sign-up. | Phase 8 |
| D8 | **Code license.** | "All rights reserved" for now. Going open source later is easy, but it can't be undone. | Phase 9 |
| D9 | **Repo visibility.** | Private until Phase 9, then public. | Phase 9 |
| D10 | **Support email.** | `support@<domain>` forwarded to the owner's inbox (Cloudflare Email Routing is free). The owner's personal email never appears in the app. | Phase 8 |

---

## 2. Payments strategy

Tutors told the owner they dislike asking clients for money and want automatic payment after each session. Both of the following ship in the launch version. Each tutor chooses: manual tracking (Stage 1), autopay (Stage 2), or no payments at all (many school peer tutors are unpaid).

### Stage 1: manual payment tracking

For tutors who don't turn on autopay, money does **not** move through the app. Tutors keep getting paid the way they already are (Venmo, Zelle, PayPal, Cash App, cash, check). TutorHub makes the amount owed clear and the record keeping effortless.

Why:

- **No liability for money.** Moving money means refunds, chargebacks, fraud, and disputes. Holding money and paying it out yourself can count as money transmission, which is regulated.
- **No age problem.** Payment processors require an adult account owner. The track-only model works no matter who runs the app.
- **No fees.** "Free for tutors, no fees" is a real selling point and is honest.
- **Faster launch.** The tutors joining first already have payment habits with their clients. Changing how they get paid would be friction on day one.

v1 payment features:

- [ ] Tutor sets an hourly rate (and optional fixed prices for common lengths, such as 30, 45, or 60 minutes).
- [ ] **The full price shows before a client requests a session**, again on the confirmation, and on the session page. It's rate × duration, with no other charges.
- [ ] The price is snapshotted onto the session when it's booked (the current app already does this; keep it).
- [ ] The tutor lists the payment methods they accept, with handles or links. **These are visible only to connected clients**, never publicly.
- [ ] A "Pay" button opens the tutor's payment link, with the amount prefilled where the service supports it (PayPal.me and Cash App links can include an amount).
- [ ] Two-step payment status: the client taps "I've paid" (optional), then the tutor confirms "Received". States: `unpaid`, `client_reported`, `paid`, `waived`.
- [ ] Balance per client: total unpaid, oldest unpaid session.
- [ ] Monthly statement per client, printable and saveable as a PDF through the browser's print dialog using a print stylesheet.
- [ ] Earnings dashboard: this week, this month, this year, all time, collected vs outstanding (`tabular-nums`).
- [ ] CSV export of earnings for taxes.
- [ ] Tutor-triggered payment reminder email (never automatic nagging).
- [ ] Each tutor's cancellation policy (free text plus a "late cancellation window" in hours) shows on their profile and before booking. TutorHub doesn't enforce charges. It records late cancellations so the tutor can decide.

Data model: keep a separate `payments` table (amount in cents, method, status, timestamps, nullable `external_id`), even though v1 only records manual payments. Phase 2 can then plug in without a migration headache.

### Stage 2: autopay with Stripe Connect

**Before going live:** the parent (D2) creates and owns the Stripe platform account and reads the Terms and Refund Policy. Development uses Stripe's test mode, which needs no real money. Before building, check Stripe's current age rules for connected accounts: tutors under 18 will probably need a parent to own their payout account.

How it works:

- [ ] Tutors turn on payouts through Stripe Connect **Express**. Stripe hosts the onboarding, verifies identity, and pays the tutor's bank account directly. Money never sits in an account the owner controls.
- [ ] A client saves a card once on a **Stripe-hosted page**. Card numbers never touch the app's servers. The payer must be 18 or older, so students under 18 have a parent add the card.
- [ ] Autopay is a clear opt-in per tutor: "Pay {tutor} automatically after each completed session." It can be turned off in one click at any time.
- [ ] When the tutor marks a session completed, the client gets an email with the amount. The card is charged **24 hours later** unless the client flags a problem. Flagging pauses the charge and notifies the tutor.
- [ ] The amount charged is always the price shown at booking. A test asserts it.
- [ ] Stripe's processing fee (roughly 2.9% plus 30 cents per charge in the U.S.; confirm the current rate) is shown to the tutor before they turn payouts on. The platform takes 0%.
- [ ] Failed charges: notify both sides, retry once, then fall back to manual "Payment due".
- [ ] Refunds: the tutor can refund a charge in full or in part from the session page. The Refund Policy page is updated before launch.
- [ ] Webhooks with signature verification and idempotency keys. Every charge and payout is recorded in the `payments` table.
- [ ] Receipts by email for every charge.
- [ ] A separate security review of all payment code before it goes live.

**Never:** store card numbers, build a custom card form, or collect money into a personal account and pay tutors manually.

---

## 3. Product scope for v1

### Who it's for

Independent tutors (including high school and college students who tutor) and the families or adult learners they already work with. The launch strategy is **tutor-led**: the owner recruits tutors they know, and those tutors bring their existing clients. Every v1 feature should serve that path first.

### The core loop

1. A tutor signs up and completes a short setup: profile, subjects, rate, weekly availability, cancellation policy, and payment methods.
2. The tutor shares an invite link (or QR code, or sends email invites) with existing clients.
3. A client signs up through the link and is **automatically connected** to that tutor (no separate request step).
4. The client adds learner profiles if booking for a child.
5. The client books from the tutor's open times. The tutor confirms, or turns on auto-confirm.
6. Both sides get confirmation and reminder emails, and the session appears in their own calendar app through a calendar feed.
7. After the session, the tutor writes a short summary (topics covered, homework). The client gets it by email.
8. Payment is tracked (§2), and the tutor's earnings dashboard updates.

### Features by role

**Tutor**
- [ ] Guided setup with progress, skippable steps, and the ability to come back later.
- [ ] Public profile page at `/t/<slug>` (name, headline, bio, subjects with levels, online/in-person, general area at city level only, rate, cancellation policy). It's only reachable by link unless the tutor opts into the directory.
- [ ] Invite link, a QR code of that link (for flyers), and email invites to a list of addresses.
- [ ] Weekly availability (recurring hours per weekday), one-off blocked dates, a minimum notice period, and buffer time between sessions.
- [ ] Booking requests inbox, plus an optional auto-confirm for connected clients.
- [ ] **Recurring weekly sessions** (a "series"): most tutoring is the same slot every week. Cancelling one occurrence doesn't cancel the series.
- [ ] Sessions: upcoming and past (segmented control), detail page, mark completed, mark no-show, write the summary.
- [ ] Clients list: learner names, private tutor notes, balance, next session.
- [ ] Calendar: week and month views, and a subscribable ICS feed URL (secret, revocable token).
- [ ] Earnings dashboard and CSV export (§2).
- [ ] Messages.

**Client (parent/guardian or adult learner)**
- [ ] Join through a tutor's invite link, or find a tutor in the directory (tutors who opted in).
- [ ] Manage learners (first name, grade level, optional notes on subjects or goals). An adult learner books for "Myself".
- [ ] Book from open times, with the price and cancellation policy shown before confirming. Request a reschedule or cancel.
- [ ] Home: next session, recent session summaries, balance owed per tutor.
- [ ] Session history and statements.
- [ ] Messages.

**Everyone**
- [ ] In-app notifications plus email, with per-type email preferences.
- [ ] Settings: name, email, password, time zone, appearance (System, Light, Dark).
- [ ] Download my data (JSON). Delete my account (TRUST_AND_SAFETY.md §6).
- [ ] Report a user or message, and block a user.
- [ ] Installable as a home screen app (PWA manifest, icons, theme colors). No offline mode in v1.

**Admin (the owner)**
- [ ] Admin area behind an `admin` role: reports queue, user lookup, deactivate or reactivate an account, deletion log.
- [ ] A metrics page computed from the app's own database (no third-party analytics): tutors, clients, active connections, sessions booked, sessions completed, weekly active users, retention by week. These numbers are the college application story.

### Out of scope for v1 (do not build yet)

Processing payments, video calls (tutors paste their own Zoom or Meet link per session or as a default), group sessions, reviews and ratings, teen logins, native mobile apps, AI features, file sharing in messages, SMS.

---

## 4. Technical architecture

### Stack

| Concern | Choice | Notes |
|---|---|---|
| Language | Python 3.12+ | Install via Homebrew. The system Python 3.9 is past end of life. |
| Web framework | Flask 3 with an app factory and blueprints | Stays close to the original code, so the owner can follow it. |
| Database access | SQLAlchemy 2 (Flask-SQLAlchemy) | Replaces `cs50.SQL`. |
| Migrations | Flask-Migrate (Alembic) | Every schema change is a migration. `schema.sql` is retired. |
| Database | SQLite for local development, PostgreSQL in production | CI runs the tests against PostgreSQL too. |
| Auth | Flask-Login, werkzeug password hashing | Log in with email. Usernames go away. |
| Forms and CSRF | Flask-WTF | CSRF protection on every POST. |
| Rate limiting | Flask-Limiter | Login, signup, password reset, invites, messages. |
| Styling | Tailwind CSS v4 via the **standalone CLI** (no Node.js needed) | Built to `static/dist/app.css`. No CDN in production. |
| Interactivity | Small vanilla JS modules plus htmx (self-hosted, pinned version) | Partial page updates without a single-page-app rewrite. |
| Email | One transactional email provider (Resend or Postmark) | Domain set up with SPF, DKIM, and DMARC. |
| Background jobs | A scheduled job (cron on the host) for reminders and cleanup | Keep it simple. No task queue in v1. |
| Images | None in v1 (initials avatars). Tutor photos come later through object storage (see TRUST_AND_SAFETY.md §3). | |
| Hosting | Render (web service + managed Postgres + cron job) | Gunicorn as the server. Prices are confirmed with the owner first (D7). |
| Tests | pytest, plus Playwright with axe-core for page and accessibility checks | |
| CI | GitHub Actions: lint (ruff), tests, Tailwind build, accessibility checks | |
| Dependency safety | Dependabot plus `pip-audit` in CI | |

### Project structure (target)

```
tutorhub/
  app/
    __init__.py          # create_app(), extensions, security headers
    config.py            # settings loaded from environment variables
    models/              # SQLAlchemy models, one file per area
    services/            # business logic: booking, availability, payments, notifications
    blueprints/
      public/            # landing, legal pages, tutor public profiles, directory
      auth/              # signup, login, verification, password reset, age and consent
      tutor/             # setup, dashboard, clients, availability, earnings
      client/            # home, learners, booking
      sessions/          # session detail and lifecycle
      messages/
      account/           # settings, data export, deletion
      admin/
    templates/
      layouts/           # marketing.html, app.html, auth.html, email/
      components/        # Jinja macros: button, field, card, list_row, status, avatar, dialog...
    static/
      src/app.css        # Tailwind entry and design tokens
      dist/              # built CSS (gitignored, built in CI and on deploy)
      js/
      icons/             # inline SVG icon set (see DESIGN.md §8)
  migrations/
  tests/
  scripts/               # dev setup, tailwind build, seed demo data
  docs/
  .env.example
  requirements.txt       # pinned versions
  README.md
```

### Data model (target)

All timestamps are stored in **UTC**. All money is stored as **integer cents**. Every table has `created_at`, and tables users edit also have `updated_at`.

- **users**: id, email (unique, case-insensitive), password_hash, email_verified_at, role (`tutor` | `client` | `admin`), first_name, last_name, timezone (IANA name, detected from the browser at signup), age_bracket (`18_plus` | `13_17`), guardian_email and guardian_confirmed_at (13 to 17 only), accepted_terms_version and accepted_terms_at, theme_preference, deactivated_at, deleted_at.
- **tutor_profiles**: user_id, slug (unique), headline, bio, rate_cents, currency, offers_online, offers_in_person, city, region, country, cancellation_policy_text, late_cancel_hours, payment_methods (structured list), default_meeting_link, listed_in_directory (default **false**), auto_confirm (default false), min_notice_hours, buffer_minutes.
- **subjects** and **tutor_subjects**: subject name plus level (such as "Algebra II, High school").
- **learners**: id, client_id, first_name, grade_level, notes, is_self.
- **connections**: tutor_id, client_id, status (`pending` | `accepted` | `declined` | `ended`), requested_by, source (`invite` | `directory`), tutor_notes (private to the tutor).
- **invites**: token (random, unguessable), tutor_id, email (nullable for link invites), expires_at, accepted_by, accepted_at.
- **availability_rules**: tutor_id, weekday, start_minute, end_minute (in the tutor's time zone).
- **availability_blocks**: tutor_id, starts_at, ends_at, reason (private).
- **session_series**: tutor_id, client_id, learner_id, weekday, start time, duration, starts_on, ends_on.
- **sessions**: tutor_id, client_id, learner_id, series_id, subject, starts_at, ends_at, status (`requested` | `confirmed` | `completed` | `declined` | `cancelled` | `no_show`), requested_by, mode (`online` | `in_person`), meeting_link, location_note (visible only to the two parties), rate_cents_snapshot, price_cents, topics_requested (client-editable), summary (**tutor-only**), cancelled_by, cancelled_at, cancel_reason, is_late_cancel.
- **payments**: session_id (nullable), tutor_id, client_id, amount_cents, method, status, reported_at, confirmed_at, external_id (nullable, for later).
- **conversations** and **messages**: conversation between exactly two users. Message: sender_id, body (max 4,000 characters), created_at, read_at. **Poll with message id, not timestamp** (see §5).
- **notifications**: user_id, type, payload, read_at.
- **email_preferences**: user_id, notification type, enabled. Plus a per-user unsubscribe token.
- **calendar_feeds**: user_id, token (revocable).
- **reports** and **blocks**.
- **audit_log**: admin actions and account deletions (no message contents).

The existing `tutorhub.db` contains CS50 test accounts. **Do not migrate it.** Start a fresh database and leave the old file untouched on disk.

---

## 5. Issues found in the current code

Fix all of these during the rebuild. Line numbers refer to the original `app.py` in the first commit.

| Where | Problem | Fix |
|---|---|---|
| Every form | No CSRF protection, so another site could submit forms as a logged-in user. | Flask-WTF CSRF on all POST routes. |
| `app.py:12-16` | No `SECRET_KEY`. Sessions are stored as files on disk. | Signed cookie sessions with `SECRET_KEY` from the environment, plus `Secure`, `HttpOnly`, and `SameSite=Lax` cookie flags. |
| `app.py:32`, `app.py:792` | `SELECT *` on users loads the password hash into every page template. | Select only the needed columns. Never pass the hash to templates. |
| `app.py:74-76` | Signup says "username already taken" or "email already registered", which lets anyone check whether an email has an account. | Generic responses. The verification email handles the "already registered" case. |
| `/login` | No rate limit, so passwords can be guessed indefinitely. | Rate limits, and a short lockout after repeated failures. |
| `app.py:776-777` | The password can be changed without entering the current password. | Require the current password. Sign out other sessions when it changes. Send a "your password changed" email. |
| `app.py:787` | Uploads check only the file extension, have no size limit, keep EXIF metadata (which can include GPS location), and are served from `static/`. | Remove uploads in v1. Later: re-encode with Pillow, size limits, random filenames, and object storage. |
| `app.py:585` | The student can edit `topics_covered`. | Split into `topics_requested` (client) and `summary` (tutor only). |
| `app.py:604` | Either party can cancel at any time, including after the session happened, and there's no record of who cancelled. | Cancel only future sessions. Record `cancelled_by`, the reason, and the late-cancel flag. Notify the other party. |
| `app.py:593` and all booking logic | Dates and times have no time zone and are compared against the server's local clock. | UTC storage plus per-user time zones (§4). |
| `app.py:733`, `static/script.js:58` | Message polling compares against a second-precision timestamp. Two messages in the same second can be skipped. | Poll by the last message id. Poll only while the tab is visible, and back off when idle. |
| `app.py:23-28` | `no-store` cache headers on every response, including CSS and JS. | Apply them only to authenticated HTML. Static files get long cache lifetimes with hashed filenames. |
| `app.py:829` | `debug=True` in the main block. | Debug only through the local config. Never in production. |
| `app.py:260` | Builds the SQL `WHERE` clause with an f-string. Safe today, but fragile. | SQLAlchemy queries. |
| `templates/layout.html:5` | `maximum-scale=1, user-scalable=no` blocks pinch-zoom, which fails accessibility rules. | Remove both. |
| `templates/layout.html:7-12, 66` | Loads Bootstrap from jsDelivr and fonts from Google Fonts. These are third-party requests that share visitors' IP addresses. | Remove them. Tailwind is built locally and system fonts are used. |
| `helpers.py` `apology()` | CS50's meme-style error page. | Proper 400, 403, 404, 429, and 500 pages in the design system. |
| Registration | Requires a full street address. | Removed. Tutors give city and region only. Clients give no location. |

What the original code does well, which should be kept: authorization checks that the user is a party to a session or conversation, the rule that you can't accept your own request, the overlap check for double booking, the rate snapshot, and `textContent` for message bodies (no XSS).

---

## 6. Phases

Each phase lists tasks and a **Done when** check. Do not start a phase until the previous PR is merged.

### Phase 0: Local setup and guardrails

- [ ] Install Python 3.12+ via Homebrew (ask the owner first, and explain what it is).
- [ ] Create a virtual environment (`.venv`), pinned `requirements.txt`, and `requirements-dev.txt`.
- [ ] Add `.env.example` with every setting documented. Keep the real `.env` gitignored.
- [ ] Add `scripts/dev.sh`: one command that installs dependencies, builds CSS, runs migrations, and starts the server.
- [ ] Add ruff (linting and formatting) and pytest. Write a first smoke test.
- [ ] GitHub Actions CI on every PR: lint and tests.
- [ ] Enable Dependabot.
- [ ] Turn on branch protection for `main` (PRs only) using `gh`.

**Done when:** the owner can run one command and see the current app working locally, and CI passes on a PR.

### Phase 1: Foundation and data model

- [ ] Restructure into the app factory and blueprints (§4).
- [ ] Replace `cs50.SQL` with SQLAlchemy models for the full v1 data model (§4).
- [ ] Generate the initial Alembic migration. Delete `schema.sql`.
- [ ] Add a time zone utility (convert to and from UTC with `zoneinfo`) and a money utility (cents to display), both unit tested.
- [ ] Booking service: availability calculation, overlap detection including buffers, minimum notice, series expansion. Thoroughly unit tested, including daylight saving time changes.
- [ ] `scripts/seed_demo.py`: realistic **clearly fake** demo data for development and screenshots. Never run in production.
- [ ] Remove the `cs50` dependency entirely.

**Done when:** all models and services have tests, `cs50` is gone from the code and requirements, and the test suite passes on SQLite and PostgreSQL in CI.

### Phase 2: Accounts, authentication, and safety core

- [ ] Signup with email, password (minimum 10 characters, no other composition rules), first name, and last name.
- [ ] Neutral age screen and guardian confirmation flow (TRUST_AND_SAFETY.md §4).
- [ ] Consent checkboxes for Terms and Privacy, unchecked by default (TRUST_AND_SAFETY.md §5).
- [ ] Email verification, and resend with a rate limit.
- [ ] Login, logout, "remember me", session rotation on login.
- [ ] Forgot password: single-use, expiring token, with the same response whether or not the email exists.
- [ ] Change password (requires the current password), change email (verify the new address, notify the old one).
- [ ] Rate limits on all auth routes.
- [ ] Security headers: Content Security Policy, HSTS (production), `X-Content-Type-Options`, `Referrer-Policy`, `frame-ancestors 'none'`.
- [ ] Authorization helpers (`require_party(session)`, `require_role()`) used on every route, with tests asserting that a different user gets a 403 or 404.

**Done when:** every item in TRUST_AND_SAFETY.md §2 is checked off and tested.

### Phase 3: Design system and app shell

Follow DESIGN.md exactly.

- [ ] Tailwind v4 standalone build, design tokens as CSS variables, light, dark, and system themes, and a theme toggle with no flash of the wrong theme.
- [ ] Jinja component macros: button (primary, secondary, plain, destructive), text field, textarea, select, checkbox, toggle, segmented control, card, grouped list and list row, status label, avatar (initials), empty state, dialog (native `<dialog>`), toast, table, page header, stat, and tabs.
- [ ] Layouts: marketing (frosted top nav), auth (centered card), app (frosted sidebar on desktop, frosted bottom tab bar on mobile), and email.
- [ ] A `/dev/components` page (local development only) that shows every component in every state, in both themes.
- [ ] Error pages: 400, 403, 404, 429, 500.
- [ ] PWA manifest, icons, `theme-color` for both themes.

**Done when:** the components page has been screenshotted at 390px and 1440px wide in light and dark mode, the screenshots are shown to the owner, and the DESIGN.md checklist (§10) passes.

### Phase 4: Core product

Build each screen with the new components. After each group, screenshot it and show the owner.

- [ ] Tutor setup flow.
- [ ] Tutor public profile `/t/<slug>`, opt-in directory, and search by subject, level, online/in-person, and city.
- [ ] Invites: link, QR code (generated server-side), email invites. Accepting an invite connects the client automatically.
- [ ] Client learner management.
- [ ] Availability editor (weekly grid, blocked dates, notice period, buffer).
- [ ] Booking flow: pick learner, subject, length, and an open time, then review the price and policy, then request. Auto-confirm when enabled.
- [ ] Recurring series.
- [ ] Session detail and lifecycle: confirm, decline, cancel (with late-cancel detection), reschedule request, complete, no-show, summary.
- [ ] Payment tracking, balances, statements, earnings dashboard, CSV export (§2).
- [ ] Tutor dashboard ("Today"): next session, items needing action, this week's earnings, outstanding balance.
- [ ] Client home: next session, latest summaries, balances.
- [ ] Clients list (tutor) and tutors list (client).
- [ ] Calendar week and month views.
- [ ] Messages: conversation list with unread counts, thread view, id-based polling, max length, report message.

**Done when:** the full core loop in §3 can be clicked through end to end with demo data, covered by a Playwright test.

### Phase 5: Notifications and email

- [ ] Email provider integration with a development mode that prints emails to the console instead of sending.
- [ ] Email templates in the design system (plain, readable, no images required, with a plain-text alternative).
- [ ] Emails: verify email, password reset, password or email changed, invite, guardian confirmation, session requested, confirmed, declined, cancelled, rescheduled, reminder 24 hours before (scheduled job), session summary, payment reminder (tutor-triggered), new message (batched, at most one email per conversation per hour).
- [ ] Email preferences page. Every non-essential email includes a working one-click unsubscribe (`List-Unsubscribe` and `List-Unsubscribe-Post` headers) and a "manage preferences" link. Security emails can't be turned off, and they say so.
- [ ] In-app notifications list.
- [ ] ICS calendar feed per user with a revocable token. "Add to Calendar" `.ics` download per session.

**Done when:** every email has been sent to a test inbox, checked on a phone in light and dark mode, and unsubscribe has been verified to work.

### Phase 6: Trust, legal, and data rights

Follow TRUST_AND_SAFETY.md.

- [ ] Pages: Privacy Policy, Terms of Service, Refund and Cancellation Policy, Cookie Policy, Community Guidelines, About and Contact (business details), Accessibility Statement.
- [ ] Cookie notice, built accurately for the cookies actually used (TRUST_AND_SAFETY.md §5).
- [ ] Download my data (JSON). Delete my account, with a 14-day grace period and then permanent deletion by the scheduled job.
- [ ] Report and block, plus the admin reports queue.
- [ ] Admin area and metrics page.
- [ ] Data inventory table in TRUST_AND_SAFETY.md, verified against the actual models.

**Done when:** every checkbox in TRUST_AND_SAFETY.md is ticked, and the legal pages have been read and approved by the owner (and by the D2 operator if that's a different person).

### Phase 7: Quality pass

- [ ] Accessibility: automated axe checks on every page in CI (zero violations), a manual keyboard-only run through the core loop, a VoiceOver run through signup and booking, and the contrast table in DESIGN.md verified.
- [ ] Performance: Lighthouse 95+ on Performance, Accessibility, Best Practices, and SEO for the landing page and dashboard on mobile.
- [ ] Responsive check at 360, 390, 768, 1024, and 1440px widths, in both themes.
- [ ] Run the DESIGN.md §10 "AI-generated look" audit on every page and fix every hit.
- [ ] Copy pass: every visible string checked against the DESIGN.md §9 copy rules.
- [ ] Code pass: no dead code, no leftover debugging, no commented-out blocks, no "TODO" without an issue, consistent naming, and comments only where the reason isn't obvious.
- [ ] Security pass: run the `/security-review` skill and fix the findings.

**Done when:** all checks pass and the results are summarized in the PR.

### Phase 8: Deployment

Ask the owner before every sign-up or payment.

- [ ] Confirm D1 (name) and D6 (domain). The owner buys the domain.
- [ ] Render: web service (gunicorn), managed PostgreSQL with daily backups, and a cron job for reminders and cleanup. Environment variables set in the dashboard, never in the repo.
- [ ] Custom domain plus HTTPS. Redirect `www` to the bare domain (or the reverse).
- [ ] Email domain set up (SPF, DKIM, DMARC). Test that emails don't land in spam.
- [ ] Support email forwarding (D10).
- [ ] Error monitoring: start with Render logs. If Sentry is added, PII scrubbing is on and it's listed in the Privacy Policy.
- [ ] A free uptime check pinging a `/healthz` endpoint.
- [ ] Production smoke test: sign up as a tutor and as a client, book, confirm, message, delete account.
- [ ] A short `docs/OPERATIONS.md`: how to deploy, roll back, restore a backup, and handle a deletion request or a report.

**Done when:** the app is live on the real domain and the smoke test passes in production.

### Phase 9: Launch and portfolio

- [ ] README rewrite (portfolio quality): what it is and who it's for, live link, real screenshots in light and dark mode, the feature list, tech stack, an architecture overview, how to run it locally, and an "Origin" section linking the CS50 video and the original README (moved to `docs/cs50-original.md`).
- [ ] Before making the repo public: scan the full git history for secrets, confirm no real user data is committed, and add the copyright notice (D8).
- [ ] Make the repo public (D9).
- [ ] Onboarding kit for the first tutors: a one-page "how to get started" guide, a flyer template with their QR code, and a message they can send their clients.

**Done when:** the first real tutor has invited a real client and a real session has been booked.

---

## 7. Launch plan (non-code)

1. **Recruit 3 to 5 tutors first.** Sit with each one (in person or on a call) while they set up. Watch where they hesitate, and write it down.
2. **Help each tutor invite their clients.** Tutors bringing clients is the growth engine. Make it a 2-minute task.
3. **Weekly check-ins** for the first month. Ask: "What did you do outside TutorHub this week that you wish you could do in it?"
4. **Keep a public changelog** (`CHANGELOG.md` or a page on the site) of improvements made from user feedback. It proves iteration.
5. **Track these numbers from week one** (admin metrics page): active tutors, active clients, sessions booked per week, sessions completed, the percentage of invited clients who join, and 4-week retention.
6. **Write down stories.** A tutor who stopped using a spreadsheet, a parent who liked the session summaries. Concrete stories are more convincing than numbers in essays and interviews.

---

## 8. After v1 (ideas, in rough priority order)

1. Stripe Connect payments (§2), only if tutors ask.
2. Teen learner logins with guardian oversight (the guardian can see messages and sessions).
3. Session packages (buy 10 sessions) and sibling or multi-learner discounts set by the tutor.
4. Reviews, only from clients with a completed session, with no incentives and no editing by the tutor.
5. Tutor photos (TRUST_AND_SAFETY.md §3).
6. Shared resources per learner (files or links the tutor attaches to sessions).
7. Group sessions.
8. Web push notifications.
