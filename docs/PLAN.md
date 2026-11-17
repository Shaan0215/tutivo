# Tutivo Build Plan

This is the master plan for turning the TutorHub CS50 final project into **Tutivo**, a real product that tutors, students, and families use every week.

Companion documents:

- [`DESIGN.md`](DESIGN.md): the visual design system, copy rules, and user experience standards. Binding for all UI.
- [`TRUST_AND_SAFETY.md`](TRUST_AND_SAFETY.md): security, privacy, minors, legal pages, and accessibility. Binding.
- [`../CLAUDE.md`](../CLAUDE.md): standing rules for any AI coding session in this repo.

## How to use this plan

1. Work through the phases in §6 **in order**. Each phase or sub-phase (4a, 4b, and so on) is one branch and one pull request (PR), sized to finish in one or two sittings.
2. At the end of each one, stop, summarize what changed in plain language, show screenshots where there is UI, teach the owner (see CLAUDE.md), and wait for the owner to review and merge.
3. Tick the checkboxes in this file as tasks are completed, in the same PR.
4. If a task turns out to be wrong or much bigger than expected, say so and propose a change to this plan instead of quietly doing something different.

## Glossary (these words mean exactly this everywhere)

| Term | Meaning |
|---|---|
| **Tutor** | An account (13 or older) that offers tutoring. |
| **Student** | An account (13 or older) that books tutoring for themselves. |
| **Parent** | An account (18 or older) that books tutoring for one or more learners and can pay for a student. |
| **Learner** | A child's profile inside a parent account (first name and grade). A learner has no login. Used for children under 13, and optionally for older children. |
| **Client** | The student or parent on the other side of a tutor. "Client" is used in the data model and in tutor-facing screens. |
| **Sponsor** | A teacher or coordinator account that runs a program and sees its hours. |
| **Program** | A tutoring group run by a sponsor (for example a school honor society's peer tutoring). |
| **Admin** | The operator's account for moderation and metrics. |
| **Launch version** | Everything in Phases 0 to 8. Also called Milestone A. |
| **The owner** | The 15-year-old student who makes the product decisions. |
| **The operator** | The owner's parent, who legally owns the accounts (D2). |

The product name is **Tutivo** in all user-facing text, read from the `APP_NAME` setting. The repo and folder are still named `tutorhub`.

---

## 0. Strategy

**Why this project exists.** The owner attends TJHSST and wants this to be a meaningful part of a selective college application. An outside review reached one conclusion: the code and the polish count for almost nothing with admissions readers. Two things count: real people depending on the product over time, vouched for by an adult, and the owner's own understanding of how it works.

**What that means for the build:**

1. **Real users are the goal.** Every decision favors getting tutors and students using it weekly and keeping them.
2. **The problems are known.** The owner interviewed tutors. Their top two problems:
   - **Availability.** Clients ask for times the tutor isn't free, and finding a time takes too many messages.
   - **Getting paid.** Tutors dislike asking for money. They want automatic payment after a completed session.
3. **Pilot group.** Latin peer tutors at TJHSST, with the Latin teacher as sponsor. Then the owner's friends who tutor.
4. **User experience is the top product priority.** DESIGN.md §11 sets hard targets and requires tests with real people.
5. **The owner must learn it.** Every phase ends with a lesson (CLAUDE.md). The owner is open about using AI tools.
6. **School comes first.** The owner has a few hours a week.

**Owner's rule: nothing from the original CS50 app is removed.**

| Original feature | In the launch version |
|---|---|
| Student and tutor accounts, chosen at signup | Kept. Email login replaces usernames. Parent and sponsor accounts are added. |
| Find tutors by subject, city, or ZIP code | Kept (Phase 4b). Tutors give city and ZIP, never a street address. |
| Connection requests, accept or decline, can't accept your own | Kept (4b), plus invite links that connect instantly. |
| My tutors / My students lists, private tutor notes | Kept (4b). |
| Book a session with the three checks (connected, valid time, no overlap) | Kept (4d), booked from the tutor's open times (4c). |
| Session page: topics to cover, topics covered, confirm, decline, cancel, complete | Kept (4d). "Topics covered" becomes the tutor's summary. |
| Rate snapshot at booking | Kept (4d). |
| Tutor dashboard: pending requests, revenue by week, month, and total | Kept (4e, 4g). |
| Paid / unpaid tracking | Kept (4g), plus autopay (4h). |
| Calendar of confirmed and completed sessions | Kept (4e), with week and month views. |
| Messaging between connected users, live updates, read tracking | Kept (4f). |
| Account settings: profile, password, bio, rate, subjects | Kept (2, 4a). |
| Profile picture upload | Kept (4a), with safe handling. |

**Milestones**

- **Milestone A, the launch version:** Phases 0 to 8.
- **Milestone B, the pilot:** 8 weeks of real use (§7).
- **Checkpoint, 3 months after launch:** if at least 5 tutors use it in a typical week with real students, keep investing. If not, find out why before building anything new.
- **Phase 9** (portfolio) runs alongside the pilot.

---

## 1. Decisions and people tasks

### Decisions

| # | Decision | Status |
|---|----------|--------|
| D1 | **Name: Tutivo.** `tutivo.com` is taken. Before buying a domain, check `tutivo.app` and similar and run a USPTO trademark search. | Decided. Checks due before Phase 8. |
| D2 | **Operator: the owner's parent.** The parent owns the domain, hosting, email, storage, and Stripe accounts, is named in the legal pages, and handles the most serious reports (TRUST_AND_SAFETY.md §8). The owner is credited as the builder. | Decided. Parents have agreed. |
| D3 | **Accounts: anyone 13 or older signs up and uses the app alone**, as a tutor or student. No parent confirmation. Children under 13 are learners inside a parent account. | Decided. |
| D4 | **Tutor search is kept.** Adult tutors are listed by default and can turn it off. Tutors aged 13 to 17 are never in the public search. They are found through invite links and program rosters. | Decided. |
| D5 | **Payments: autopay through Stripe ships in the launch version**, alongside manual tracking and a free (volunteer) mode. | Decided. |
| D6 | **Domain:** buy one once D1's checks pass. | Due before Phase 8. |
| D7 | **Budget:** the owner will pay once it's complete. Present current prices and wait for approval before any sign-up. | Decided. |
| D8 | **Code license:** "All rights reserved" for now. | Default. |
| D9 | **Repo visibility:** private until Phase 9. | Default. |
| D10 | **Support email:** `support@<domain>` forwarded to the owner and the operator. | Due in Phase 8. |
| D11 | **May students aged 13 to 17 search for and send requests to adult tutors they don't know?** Default: **yes**, because search is an original feature and D3 says teens use the app fully. The protections in TRUST_AND_SAFETY.md §4 apply. The safer alternative is invite and program roster only for under-18 students. | **Owner chose the default (yes) on 2026-11-14. Operator confirmation pending.** Built as the `TEEN_SEARCH_ENABLED` setting, so switching to invite and roster only is one setting. |
| D12 | **Tutors under 18 and autopay.** Payment companies generally require an adult account holder. Default: a tutor under 18 can use autopay only if their own parent completes the Stripe payout setup as the account holder. Otherwise they use manual tracking or free mode. | **Verify against Stripe's current rules before Phase 4h.** |
| D13 | **Programs and sponsor view** (Phase 4i) are new, added for the school pilot. | **Confirm the details with the teacher sponsor.** |

### People tasks (things only humans can do)

| When | Who | Task |
|---|---|---|
| Now | Owner | Ask the Latin teacher to sponsor the pilot. Ask what the tutors need (service hours? a roster?), and whether the school or district must approve a student-run tool before students use it for a school program. Write the answers in `docs/PILOT.md`. |
| Now | Owner | Line up 3 people (a tutor, a student, a parent) willing to try screens on their phone during Phase 4. |
| When staging is needed (Phase 3.5 is deferred) | Operator | Create the Render account (hosting). |
| Before Phase 4a | Operator | Create the Cloudflare account (image storage, and later the domain and email forwarding). |
| Before Phase 4h | Operator | Create the Stripe account. Test mode is enough to build with. |
| Before Phase 4h | Owner and operator | Settle D11 and D12. |
| Before Phase 5 | Operator | Create the email provider account. |
| Before Phase 8 | Operator | Read and approve the legal pages. Decide whether to pay for a short lawyer review before Stripe goes live (recommended). Buy the domain. |
| Every phase | Owner | Do the lesson, answer the questions, do the hands-on task. |
| Phase 4 onward | Owner | Run the hallway tests (DESIGN.md §11.2). Schedule testers a week ahead. |

---

## 2. Payments

Each tutor chooses one mode. It can be changed at any time.

| Mode | For | What the app does |
|---|---|---|
| **Free** | Volunteer and peer tutors | No prices, balances, or earnings appear anywhere. The dashboard shows hours instead. This is the default for program tutors. |
| **Manual** | Tutors paid by Venmo, Zelle, cash, and so on | Tracks what is owed and paid. Money does not move through the app. |
| **Autopay** | Tutors who want automatic payment | The client's saved card is charged after each completed session, through Stripe. |

### 2.1 Rules for all paid modes

- [x] The tutor sets an hourly rate, stored in cents. Optional fixed prices for 30, 45, and 60 minutes.
- [x] **The full price shows before a client requests a session**, on the confirmation, and on the session page. It is rate × duration with no other charges. A test asserts the price shown equals the price recorded and charged.
- [x] The price is snapshotted onto the session at booking.
- [x] The tutor's cancellation policy (free text plus a late-cancellation window in hours) shows on the profile and before booking.

### 2.2 Manual mode

- [x] The tutor lists accepted payment methods with handles or links, **visible only to connected clients**.
- [x] A "Pay" button opens the tutor's payment link, with the amount prefilled where the service supports it.
- [x] The client taps "I've paid" (optional). The tutor confirms "Received".
- [x] Balance per client. Earnings: this week, this month, this year, all time, collected vs outstanding.
- [x] Tutor-triggered payment reminder email (never automatic).

### 2.3 Autopay mode (Stripe Connect)

Built in Stripe **test mode** first. Everything about Stripe's behavior and fees in this section must be checked against Stripe's current documentation at the start of Phase 4h, and the plan corrected if it differs.

**Setup**
- [ ] Tutors turn on payouts through Stripe Connect **Express**. Stripe hosts the onboarding, verifies identity, and pays the tutor's bank directly. Money never sits in an account the owner or operator controls. Under-18 tutors: see D12.
- [ ] Before turning it on, the tutor sees Stripe's processing fee (roughly 2.9% plus 30 cents per charge in the U.S.; confirm), any payout or account fees, and that Tutivo takes 0%.
- [ ] A payer saves a card once on a **Stripe-hosted page** (a SetupIntent with permission for later charges). Card numbers never touch Tutivo's servers.
- [ ] **The payer must be 18 or older.** A student aged 13 to 17 taps "Ask a parent to pay", which emails a link. The parent creates a parent account (or signs in), is linked to that student as payer, and saves the card. This is a payment step chosen by the family, not an account approval.
- [ ] Autopay is a clear opt-in per tutor: "Pay {tutor} automatically after each completed session." The consent (who, when, which tutor) is recorded. It can be turned off in one tap at any time.

**Each charge**
- [ ] When the tutor marks a session completed, the payer gets an email with the amount, and the charge is scheduled for **24 hours later** (`charge_after`).
- [ ] The scheduled job (runs at least every 15 minutes) creates the charge. Idempotency keys make a double run harmless.
- [ ] **Flagging:** before the charge, the payer can tap "There's a problem" with a reason. The charge pauses and the tutor is notified. The tutor can change the amount, waive it, or reply. The payer approves the result, which charges it. A flag unresolved after 7 days converts the session to manual "Payment due" and both sides are told.
- [ ] Failed charge: notify both sides, retry once after 3 days, then convert to manual "Payment due".
- [ ] Late cancellations and no-shows are **not charged automatically**. The tutor may tap "Charge for this session" if their posted policy allows it. It follows the same 24-hour notice and flag steps.
- [ ] Refunds: the tutor can refund a charge in full or in part from the session page.
- [ ] Email receipt for every charge and refund.
- [ ] A per-charge limit (default $300) guards against mistakes.

**Engineering**
- [ ] Use destination charges, so the payment appears as going to the tutor. With this charge type the platform (the operator) is responsible for disputes. Disputed amounts are recovered from the tutor's future payouts where Stripe allows. **The operator must understand and accept this before live mode.**
- [ ] Webhooks with signature verification and idempotent handling, covering: charge succeeded and failed, refund, dispute opened and closed, payout account updated or disabled.
- [ ] Payment statuses: `unpaid`, `client_reported`, `scheduled`, `flagged`, `processing`, `paid`, `failed`, `refunded`, `partially_refunded`, `disputed`, `waived`.
- [ ] Use the Stripe CLI to test webhooks locally.

**Before live mode (all required)**
- [ ] The operator has created the live Stripe account and completed its verification.
- [ ] D12 is settled and implemented.
- [ ] The Terms and the Refund Policy describe autopay, flags, refunds, and disputes, and the operator has approved them. A short lawyer review is strongly recommended.
- [ ] The operator knows who is responsible for tax forms for tutors (Stripe can issue them for Express accounts; confirm the settings and any fees).
- [ ] The `/security-review` skill has been run on all payment code and the findings are fixed.
- [ ] A full test in live mode with a real card and a small amount, then a refund.

**Never:** store card numbers, build a custom card form, or collect money into a personal account and pay tutors by hand.

---

## 3. Product scope (launch version)

### The core loop

1. A tutor signs up and completes a short setup: profile, subjects, payment mode, and weekly open times.
2. The tutor shares an invite link, or a student finds them in search or in a program roster.
3. The student (or parent) signs up through the link and is connected automatically. From search, they send a request and the tutor accepts.
4. The client books from the tutor's open times. The tutor confirms, or has auto-confirm on.
5. Both get confirmation and reminder emails.
6. After the session, the tutor marks it completed and can write a summary, which the client can read.
7. Payment follows the tutor's mode (§2). Free-mode sessions count toward hours.

### Features by role

**Tutor**
- [x] Guided setup that can be skipped and resumed. The dashboard shows a short checklist until it's done.
- [x] Profile page at `/t/<slug>`: name, photo or initials, headline, bio, subjects with levels, online or in person, city, rate (hidden in free mode), cancellation policy.
- [x] Invite link.
- [x] Open times: weekly hours, blocked dates, minimum notice, buffer between sessions.
- [x] Requests inbox, optional auto-confirm.
- [x] Sessions: upcoming and past, detail, confirm, decline, cancel, complete, no-show, summary.
- [x] Clients list with private notes, balance or hours, and next session.
- [x] Calendar: week and month.
- [x] Earnings (paid modes) or hours (free mode).
- [x] Messages.

**Student (13 or older)**
- [ ] Join through an invite link, a program code, or search.
- [x] Book for themselves, see the price and policy first, cancel, ask to reschedule.
- [x] Home: next session, recent summaries, balance owed (paid modes).
- [ ] "Ask a parent to pay" for autopay.
- [x] Messages.

**Parent (18 or older)**
- [x] Everything a student can do, booking on behalf of learners.
- [x] Manage learners (first name, grade, optional notes).
- [ ] Be the payer for a linked student aged 13 to 17, and see that student's sessions and charges with the tutors they pay for. A parent does not see the student's messages.

**Sponsor (teacher)**
- [ ] Create a program and share its join code.
- [ ] Read-only program page: tutors, students, sessions completed, hours per tutor by date range. No messages, notes, or summaries.
- [ ] Printable hours report.

**Everyone**
- [ ] In-app notifications plus email, with per-type email preferences.
- [x] Settings: name, email, password, photo, time zone, appearance (System, Light, Dark).
- [x] Download my data. Delete my account.
- [x] Report and block.
- [x] "Send feedback" link on every page.

**Admin**
- [x] Reports queue, user lookup, deactivate or reactivate, deletion log.
- [x] Metrics page (§6 Phase 6).

### Session rules

- A session belongs to one tutor and one client. If the client is a parent, it also names a learner.
- **Reschedule** means: either side proposes a new time on the session page. The other side accepts (the session moves, after the same overlap checks) or declines (nothing changes). One open proposal at a time.
- **Late cancel** means cancelled inside the tutor's late-cancellation window. It is recorded, and both sides see it.
- The **summary** is written and edited only by the tutor and is readable by the client (and emailed to them). `topics_requested` is written by the client and readable by the tutor.

### Not in the launch version

Video calls (tutors paste their own meeting link), group sessions, reviews and ratings, native mobile apps, AI features, file sharing in messages, SMS. See §8.

---

## 4. Technical architecture

### Stack

| Concern | Choice | Notes |
|---|---|---|
| Language | Python 3.12+ | Installed via Homebrew. |
| Web framework | Flask 3, app factory, blueprints | |
| Database access | SQLAlchemy 2 (Flask-SQLAlchemy) | Replaces `cs50.SQL`. |
| Migrations | Flask-Migrate (Alembic) | Every schema change is a migration. Models are added in the phase that needs them. |
| Database | SQLite locally, PostgreSQL on staging and production | CI runs tests on PostgreSQL too. |
| Auth | Flask-Login, werkzeug password hashing | Server-side check of a `session_version` on the user row, so "sign out everywhere" works. |
| Forms and CSRF | Flask-WTF | htmx requests send the CSRF token through `hx-headers`. |
| Rate limiting | Flask-Limiter with **shared storage** on staging and production (a Redis-compatible store) | In-memory storage is per worker and doesn't limit correctly. |
| Styling | Tailwind CSS v4, standalone CLI, pinned version | Built to `static/dist/app.css` in CI and in the deploy build script. |
| Interactivity | Vanilla JS modules plus htmx (self-hosted, pinned) | Configure htmx with inline styles and `eval` off so it works under the Content Security Policy. No inline scripts. |
| Email | Resend or Postmark | A console mailer for local development from Phase 2. |
| Scheduled work | `flask run-jobs`, one idempotent command run by the host's cron every 10 to 15 minutes | Reminders, scheduled charges, deletions, cleanup. Each job is safe to run twice. |
| Payments | Stripe Connect Express, Stripe-hosted pages | §2.3. |
| Images | Profile photos re-encoded with Pillow and stored in Cloudflare R2 | TRUST_AND_SAFETY.md §3.1. A local folder in development. |
| Hosting | Render: web service, PostgreSQL, key-value store, cron job | Separate **staging** and **production**, each with its own database, secrets, Stripe keys, and webhook secrets. |
| Tests | pytest, Playwright with axe-core | |
| CI | GitHub Actions: ruff, tests, Tailwind build, accessibility checks | |
| Dependency safety | Dependabot, `pip-audit` | |

### Project structure (target)

```
tutorhub/
  app/
    __init__.py          # create_app(), extensions, security headers
    config.py            # settings from environment variables
    models/
    services/            # booking, availability, payments, notifications, metrics
    blueprints/
      public/            # landing, legal, tutor profiles, search
      auth/
      tutor/
      client/            # student and parent screens
      sessions/
      messages/
      payments/          # Stripe onboarding, cards, webhooks
      programs/          # programs and sponsor view
      account/
      admin/
    templates/
      layouts/
      components/
    static/
      src/app.css
      dist/              # built CSS (gitignored)
      js/
      icons/
  content/legal/         # versioned Markdown legal pages
  migrations/
  tests/
  scripts/
  docs/
  .env.example
  requirements.txt
  README.md
```

### Data model (target)

Timestamps are UTC. Money is integer cents. Every table has `created_at`. Editable tables have `updated_at`.

- **users**: id, email (unique, case-insensitive), password_hash, email_verified_at, role (`tutor` | `student` | `parent` | `sponsor` | `admin`), first_name, last_name, photo_key (nullable), timezone, birth_month, birth_year (used only to compute whether the user is under 13, 13 to 17, or 18 and older; never shown), accepted_terms_version, accepted_terms_at, theme_preference, session_version, stripe_customer_id (nullable), deactivated_at, deletion_requested_at.
- **tutor_profiles**: user_id, slug (unique), headline, bio, payment_mode (`free` | `manual` | `autopay`), rate_cents (nullable), fixed_prices (optional), currency, offers_online, offers_in_person, city, region, zip, cancellation_policy_text, late_cancel_hours, payment_methods (manual mode), default_meeting_link, listed_in_search (default **true** for 18 and older, always false under 18), auto_confirm, min_notice_hours, buffer_minutes, stripe_account_id (nullable), stripe_payouts_enabled.
- **subjects**, **tutor_subjects**: subject name plus level.
- **learners**: id, parent_id, first_name, grade_level, notes.
- **payer_links**: parent_id, student_id, created_at, ended_at. Created by "Ask a parent to pay".
- **connections**: tutor_id, client_id, status (`pending` | `accepted` | `declined` | `ended`), requested_by, source (`invite` | `search` | `program`), tutor_notes (private), autopay_enabled, autopay_consented_at, autopay_payer_id.
- **invites**: token, tutor_id, email (nullable), expires_at, accepted_by, accepted_at. **invite_suppressions**: email hash.
- **availability_rules**: tutor_id, weekday, start_minute, end_minute (tutor's time zone). **availability_blocks**: tutor_id, starts_at, ends_at.
- **sessions**: tutor_id, client_id, learner_id (nullable), series_id (nullable), subject, starts_at, ends_at, status (`requested` | `confirmed` | `completed` | `declined` | `cancelled` | `no_show`), requested_by, mode (`online` | `in_person`), meeting_link, location_note, rate_cents_snapshot, price_cents (0 in free mode), topics_requested, summary, attended_confirmed_at (client's one-tap confirmation, used for program hours), cancelled_by, cancelled_at, cancel_reason, is_late_cancel.
- **reschedule_proposals**: session_id, proposed_by, new_starts_at, new_ends_at, status (`open` | `accepted` | `declined` | `withdrawn`).
- **session_series** (Phase 4j): tutor_id, client_id, learner_id, weekday, start time, duration, starts_on, ends_on.
- **payments**: session_id, tutor_id, payer_id, amount_cents, method (`manual` | `stripe`), status (§2.3 list), charge_after, flag_reason, flagged_at, stripe_payment_intent_id, stripe_refund_id, refunded_cents, reported_at, confirmed_at.
- **stripe_events**: event id (unique), type, processed_at. Makes webhook handling idempotent.
- **conversations**, **messages**: two users per conversation. Message: sender_id, body (max 4,000 characters), read_at. Polled by message id.
- **programs**: name, join_code, sponsor_id. **program_members**: program_id, user_id, member_role (`tutor` | `student`).
- **notifications**, **email_preferences** (plus a per-user unsubscribe token).
- **calendar_feeds** (Phase 4j): user_id, token.
- **reports**, **blocks**, **feedback** (text from the "Send feedback" link).
- **events**: user_id, name, created_at, small payload. Feeds the metrics page and the funnels in DESIGN.md §11.2. No personal content.
- **audit_log**: admin actions and deletions.

The existing `tutorhub.db` holds CS50 test accounts. **Do not migrate it.** Start a fresh database and leave the file untouched.

---

## 5. Issues found in the original code

Fix all of these during the rebuild. Line numbers refer to `app.py` in the first commit.

| Where | Problem | Fix |
|---|---|---|
| Every form | No CSRF protection. | Flask-WTF CSRF on all POST routes. |
| `app.py:12-16` | No `SECRET_KEY`. Sessions stored as files. | Signed cookie sessions, `SECRET_KEY` from the environment, `Secure`, `HttpOnly`, `SameSite=Lax`. |
| `app.py:32`, `app.py:792` | `SELECT *` on users loads the password hash into every template. | Select only needed columns. |
| `app.py:74-76` | Signup reveals whether an email has an account. | Generic responses. |
| `/login` | No rate limit. | Rate limits and a short lockout. |
| `app.py:776-777` | Password can be changed without the current one. | Require it. Sign out other sessions. Send an email. |
| `app.py:787` | Uploads check only the extension, have no size limit, keep location metadata, and are served from `static/`. | Keep the feature with safe handling (TRUST_AND_SAFETY.md §3.1). |
| `app.py:585` | The student can edit `topics_covered`. | `topics_requested` (client) and `summary` (tutor). |
| `app.py:604` | Either party can cancel at any time, with no record of who. | Future sessions only. Record who, why, and late-cancel. Notify. |
| `app.py:593` and booking logic | No time zones. | UTC storage, per-user time zones. |
| `app.py:733`, `static/script.js:58` | Message polling by second-precision timestamp can skip messages. | Poll by message id, only while the tab is visible. |
| `app.py:23-28` | `no-store` on every response. | Only on authenticated HTML. |
| `app.py:829` | `debug=True`. | Debug only in local config. |
| `app.py:260` | f-string SQL `WHERE`. | SQLAlchemy queries. |
| `templates/layout.html:5` | Blocks pinch-zoom. | Remove. |
| `templates/layout.html:7-12, 66` | Bootstrap and Google Fonts loaded from other companies' servers. | Remove. Tailwind built locally, system fonts. |
| `helpers.py` `apology()` | Meme error page. | Proper error pages. |
| Registration | Requires a street address. | Removed. Tutors give city, region, and ZIP. Students and parents give no location. |

Keep what the original does well: party checks on sessions and conversations, the can't-accept-your-own-request rule, the overlap check, the rate snapshot, and `textContent` for message bodies.

---

## 6. Phases

Do not start a phase until the previous PR is merged. Every phase ends with the owner lesson (CLAUDE.md) and an entry in `docs/LEARNING_LOG.md`.

### Phase 0: Setup and guardrails

- [x] Install Python 3.12+ via Homebrew (ask first, explain what it is).
- [x] Virtual environment, pinned `requirements.txt` and `requirements-dev.txt`.
- [x] `.env.example` listing every setting the project will need, with a comment for each. `.env` stays gitignored.
- [x] `scripts/dev.sh`: one command to install, migrate, build CSS, and run.
- [x] ruff and pytest, with a first smoke test against the current app.
- [x] GitHub Actions CI on every PR. Dependabot. Branch protection on `main`. *(Branch protection needs a paid plan on private repos. The owner chose on 2026-11-14 to turn it on in Phase 9, when the repo goes public.)*
- [x] Create `docs/LEARNING_LOG.md`, `docs/UX_TESTS.md`, `docs/FRICTION_LOG.md`, `docs/PILOT.md`, and `CHANGELOG.md` with short headers.
- [ ] Owner lesson: what a branch, commit, and pull request are. The owner makes one small commit and merges the PR themselves.

**Done when:** one command runs the current app locally, CI passes, and the owner has merged their first PR.

### Phase 1: Foundation

- [x] App factory and blueprints (§4). `APP_NAME` setting.
- [x] SQLAlchemy models and first migration for: users, tutor_profiles, subjects, tutor_subjects, events, audit_log. Delete `schema.sql`.
- [x] Time zone and money utilities, unit tested.
- [x] `flask run-jobs` command with an empty job list and a test that running it twice is harmless.
- [x] Console mailer (prints emails locally) behind a small `send_email()` function.
- [x] `track(event)` helper writing to `events`.
- [x] `scripts/seed_demo.py`: clearly fake demo data. Refuses to run in production.
- [x] Remove the `cs50` dependency.

**Done when:** tests pass on SQLite and PostgreSQL in CI and `cs50` is gone.

### Phase 2: Accounts and security

- [x] Signup: choose a role (Tutor, Student, Parent; Sponsor accounts are created by invitation from the admin), then email, password (10 characters minimum), first and last name.
- [x] Neutral age screen (TRUST_AND_SAFETY.md §4). Parent and sponsor roles require 18 or older.
- [x] Terms and Privacy consent checkbox (TRUST_AND_SAFETY.md §5.1).
- [x] Email verification. Signing up through an emailed invite counts as verified. Unverified users can look around and start a booking request, which is held and sent to the tutor once the email is verified. Messaging and autopay require verification. *(Phase 2 built verification. The services check it directly: messaging, booking, connection requests, and invites. Phase 7 removed an unused `verified_required` helper. The invite shortcut is built with invites in 4b, and the held booking request with booking in 4d.)*
- [x] Login, logout, optional "remember me", session rotation.
- [x] Forgot password, change password, change email.
- [x] `session_version` check so "sign out everywhere" works.
- [x] Rate limits on all auth routes.
- [x] Security headers (TRUST_AND_SAFETY.md §2).
- [x] Authorization helpers used on every route. Another user's record returns **404**.
- [x] Basic account settings: name, email, password, time zone.

**Done when:** TRUST_AND_SAFETY.md §2 (accounts, requests, headers), §4 (age screen), and §5.1 (signup consent) are checked off and tested.

### Phase 3: Design system and app shell

Follow DESIGN.md.

- [x] Tailwind v4 standalone build with a pinned version. Design tokens. Light, dark, and system themes with no flash, using an external script (no inline JS).
- [x] htmx, self-hosted and configured for the Content Security Policy.
- [x] Component macros (DESIGN.md §7).
- [x] Layouts: marketing, auth, app (sidebar on desktop, tab bar on mobile), email.
- [x] `/dev/components` page (local only).
- [x] Error pages.
- [x] Restyle the Phase 2 screens with the components.
- [x] Install Playwright and axe-core. Add an accessibility test for every existing page to CI.

**Done when:** the components page is screenshotted at 390px and 1440px in both themes and shown to the owner, and the DESIGN.md §10 audit passes.

### Phase 3.5: Staging

> **Deferred (owner decision, 2026-11-14):** no paid hosting yet. Phase 4 is built and tested on the owner's laptop. Hallway tests use `scripts/dev.sh --lan`, which a phone on the same Wi-Fi can open. Staging is set up when testers outside the home are needed, or before Phase 8, whichever comes first. Render's free tier is checked first.

Ask before each sign-up. Present prices first (D7).

- [ ] Render staging: web service (gunicorn), PostgreSQL, key-value store, cron job running `flask run-jobs`.
- [ ] Build script: install dependencies, download the pinned Tailwind binary, build CSS, run `flask db upgrade`.
- [x] `/healthz` endpoint. *(Built early in audit stage 1, with a database check.)*
- [ ] Staging secrets set in the dashboard. Staging is password-protected or unlisted, and shows a "Test site" banner.
- [ ] Auto-deploy `main` to staging.

**Done when:** the owner can open the staging site on their phone and sign up.

### Phase 4: Core product

Before each sub-phase, write its flow as numbered steps and count the taps against DESIGN.md §11.1. A sub-phase is done when its tasks are tested, it is on staging (while Phase 3.5 is deferred: running locally with `scripts/dev.sh --lan`), and it has passed a hallway test (DESIGN.md §11.2) where one is listed.

**4a: Tutor setup and profile**
- [x] Models: add remaining tutor_profile fields.
- [x] Guided setup (headline, subjects, payment mode, city and ZIP, online or in person).
- [x] Profile page `/t/<slug>`.
- [x] Profile photo upload for any account, with safe handling (TRUST_AND_SAFETY.md §3.1) and R2 storage. Avatar component shows the photo or initials. *(Photos are stored in `instance/uploads/` for now. Switching to R2 changes only `app/services/photos.py` and waits for the operator's Cloudflare account.)*
- [x] Subjects management.

**Done when:** a new tutor finishes setup in under 3 minutes on a phone. *Hallway test.*

**4b: Finding and connecting**
- [x] Models: connections, invites, learners.
- [x] Invite link. Signing up through it connects automatically.
- [x] Search by subject, city, or ZIP (exact ZIP match), honoring `listed_in_search` and D11.
- [x] Connection requests from search: send, accept, decline. The requester can't accept their own request.
- [x] My tutors and My clients lists. Private tutor notes.
- [x] Parent: manage learners.
- [x] End a connection.

**Done when:** a student can go from an invite link to a connected tutor in under 60 seconds. *Hallway test.*

**4c: Open times**
- [x] Models: availability_rules, availability_blocks.
- [x] Weekly open-times editor, built phone first. School presets when the tutor is in a program (for example "Lunch", "After school"). *(General quick starts are built, including weekdays after school. Program-specific presets like "Lunch" need programs and come with 4i.)*
- [x] Blocked dates, minimum notice, buffer.
- [x] Availability service: open slots for a tutor and date range, tested across daylight saving changes.

**Done when:** a tutor sets a normal week in under 2 minutes. *Hallway test.*

**4d: Booking and sessions**
- [x] Models: sessions, reschedule_proposals.
- [x] Booking flow: tutor, then an open slot, then review (subject, length, learner, price, and policy prefilled from last time and editable), then request. Four taps or fewer from home.
- [x] The three original checks plus buffer and notice, enforced on the server.
- [x] Auto-confirm when enabled.
- [x] Session page and lifecycle: confirm, decline, cancel (with late-cancel), complete, no-show, summary, topics requested, meeting link or location.
- [x] Reschedule proposals.
- [x] "Add to Calendar" file per session.
- [x] Emails: requested, confirmed, declined, cancelled, rescheduled.

**Done when:** the booking flow passes a Playwright test and a *hallway test*.

**4e: Dashboards and calendar**
- [x] Tutor dashboard: next session, items needing action (one-tap confirm), setup checklist.
- [x] Student and parent home.
- [x] Calendar week and month views.
- [x] Sessions list, upcoming and past.

**Done when:** a tutor can confirm a request in one tap from the dashboard.

**4f: Messages**
- [x] Models: conversations, messages.
- [x] Conversation list with unread counts. Thread view. Send.
- [x] Polling by message id, only while visible. Read tracking.
- [x] Length limit, rate limit, report a message, block.

**Done when:** two browsers exchange messages without a refresh and none are skipped (test sends several in the same second).

**4g: Manual payments and earnings**
- [x] Models: payments.
- [x] Everything in §2.1 and §2.2.
- [x] Earnings dashboard: this week, this month, this year, all time, collected vs outstanding.
- [x] Free mode: hide every money surface and show hours.

**Done when:** the price-consistency test passes and free-mode pages show no currency symbols (tested).

**4h: Autopay**
- [ ] Re-check §2.3 against Stripe's current documentation and D12. Update this plan if anything differs.
- [ ] Models: payer_links, stripe_events, Stripe fields.
- [ ] Everything in §2.3 "Setup", "Each charge", and "Engineering", in test mode.
- [ ] Emails: charge scheduled, receipt, failed, flagged, refunded, ask a parent to pay.
- [ ] Run `/security-review` on the payment code.

**Done when:** on staging in test mode, a completed session is charged 24 hours later (time is simulated in tests), a flag pauses it, a refund works, and replaying a webhook changes nothing. *Hallway test of turning on autopay.*

**4i: Programs and hours**
- [ ] Confirm the details with the sponsor first (D13, `docs/PILOT.md`).
- [ ] Models: programs, program_members.
- [ ] Sponsor creates a program. Tutors and students join with a code.
- [ ] Program roster, visible only to members: tutors, subjects, and a "See open times" button.
- [ ] School presets for open times (for example "Lunch", "After school"), moved here from 4c.
- [ ] Students tap once to confirm a session happened (`attended_confirmed_at`). Only confirmed sessions count toward hours.
- [ ] Sponsor page and printable hours report.
- [ ] Tutor's own hours page and printable report.

**Done when:** the sponsor can open one page and see each tutor's confirmed hours for a date range.

**4j: Extras (may wait until after launch, with the owner's agreement)**
- [ ] Recurring weekly series.
- [ ] Email invites to a list, with the suppression list.
- [ ] QR code for the invite link.
- [ ] Monthly statements and CSV export.
- [ ] Subscribable calendar feed.
- [ ] Installable home screen app (manifest and icons).

### Phase 5: Notifications and email

- [ ] Real email provider on staging. Templates in the design system with plain-text versions.
- [ ] 24-hour session reminder (scheduled job).
- [ ] New-message email, at most one per conversation per hour.
- [ ] Summary email to the client.
- [ ] In-app notifications list.
- [ ] Email preferences page and one-click unsubscribe (TRUST_AND_SAFETY.md §10).

**Done when:** every email has been received in a test inbox, checked on a phone in both themes, and unsubscribe works.

### Phase 6: Trust, legal, and admin

Follow TRUST_AND_SAFETY.md.

> **Order change (owner decision, 2026-11-15):** 4h (autopay), 4i (programs), and Phase 5 (real email) are waiting on accounts and on the teacher sponsor, so Phase 6 is built now, split into three sub-phases: **6a** data rights (download, delete, cookie notice, feedback), **6b** admin (reports queue, admin area, metrics), and **6c** legal pages and the data-inventory check. 4h, 4i, 4j, and 5 follow once their accounts and answers exist. Phase 6's done-when still needs the operator's approval of the legal pages.

- [x] Legal and info pages (§5.3, §5.4). Cookie notice (§5.2). *(Approved by the operator on 2026-11-15, relayed by the owner.)*
- [x] Download my data. Delete my account (§6).
- [x] Report and block flows complete. Admin reports queue with the escalation rule (§8).
- [x] Admin area.
- [x] Metrics page from the `events` and core tables: tutors, students, parents, active connections, sessions booked and completed, hours, weekly active users, 4-week retention, and funnel completion for signup, open-times setup, first booking, and autopay setup. A "Save weekly snapshot" job writes dated numbers to a table and a downloadable file.
- [x] "Send feedback" link on every page, stored in `feedback` and shown in admin.
- [x] Data inventory (§1) verified against the models.

**Done when:** every applicable checkbox in TRUST_AND_SAFETY.md is ticked and the operator has approved the legal pages. *(Legal pages approved 2026-11-15. The boxes still open belong to later work: autopay (4h), real email (5), and OPERATIONS.md (8).)*

### Phase 7: Quality pass

- [ ] Accessibility: axe checks on every page with zero violations, keyboard-only run of the core loop, VoiceOver run of signup and booking, contrast verified. *(Phase 7: axe on every page in both themes (contrast included), and the keyboard-only booking test, are done. The VoiceOver run needs a person.)*
- [ ] Performance: Lighthouse 95+ on mobile for the landing page and dashboard. Every interaction responds within 100 ms. *(Phase 7: `scripts/perf_check.py` measures the same signals; every page is well inside Lighthouse's good lines and the server answers in under 5 ms. The Lighthouse score itself waits on the owner approving its download. See UX_TESTS.md.)*
- [x] Responsive check at 360, 390, 768, 1024, and 1440px in both themes.
- [x] DESIGN.md §10 audit and §9 copy pass on every page. *(The audit found the placeholder landing page, so Phase 7 built the §10 landing page with real screenshots from demo data. `tests/test_copy.py` checks the mechanical copy rules on every file.)*
- [x] DESIGN.md §11.1 targets re-measured and recorded in `docs/UX_TESTS.md`.
- [x] Code pass: no dead code, leftover debugging, or unexplained TODOs.
- [ ] Security pass: `/security-review` on the whole app.

**Done when:** all checks pass and results are in the PR.

### Phase 8: Production launch

- [ ] D1 checks done. The operator buys the domain.
- [ ] Render production environment, separate from staging, with daily database backups. **Restore drill:** restore a backup into a scratch database once and write down the steps.
- [ ] Custom domain and HTTPS.
- [ ] Email domain (SPF, DKIM, DMARC). Support forwarding (D10).
- [ ] Stripe "Before live mode" list in §2.3 completed. Live keys and webhook secret set.
- [ ] Uptime check on `/healthz`.
- [ ] Production smoke test: sign up as tutor, student, and parent; connect; set open times; book; confirm; message; complete; autopay with a real small charge and refund; delete an account.
- [ ] `docs/OPERATIONS.md`: deploy, roll back, restore, handle a report, a deletion request, a payment dispute.

**Done when:** the smoke test passes on the real domain.

### Phase 9: Portfolio (alongside the pilot)

- [ ] README: what it is, who uses it, live link, real screenshots, features, tech stack, architecture, how to run it, an honest "How this was built" section (the owner's product decisions and user research, built with AI coding tools), and an "Origin" section linking the CS50 video and the original README (moved to `docs/cs50-original.md`).
- [ ] Before making the repo public: scan the git history for secrets and confirm no real user data is committed.
- [ ] Make the repo public (D9). Then turn on branch protection for `main` (deferred from Phase 0).
- [ ] Onboarding kit for tutors: a one-page guide and a message to send their students.

---

## 7. Pilot plan (Milestone B)

0. **Before launch:** agree the pilot with the teacher sponsor in `docs/PILOT.md`: who takes part, dates, what data is collected, and any school approval needed. If the school can't approve it, run the pilot with the owner's friends who tutor outside school.
1. **Onboard each tutor in person.** Watch them set up. Write down every hesitation in `docs/FRICTION_LOG.md`.
2. **Weekly:** save the metrics snapshot, read the feedback, fix the top friction, and note the change in `CHANGELOG.md`.
3. **Every two weeks:** a five-minute check-in with the sponsor.
4. **End of pilot:** a two-question survey for tutors and students, a few quotes used with written permission, and a one-page summary the sponsor reviews. These are the evidence an adult can vouch for.
5. **Then:** bring in friends who tutor for pay, and test autopay with them.

---

## 8. After launch (ideas, in rough priority order)

1. Session packages and sibling discounts set by the tutor.
2. Reviews, only from clients with a completed session.
3. Shared resources per student (links or files attached to sessions).
4. Group sessions.
5. Web push notifications.
6. More programs at other schools.
