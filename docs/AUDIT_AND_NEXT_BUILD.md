# Audit and next build plan

Written on 2026-11-16 for the AI session that will build it. Read this whole file, then `CLAUDE.md`, `docs/PLAN.md`, `docs/DESIGN.md`, and `docs/TRUST_AND_SAFETY.md`. Those stay binding. This file is a proposal on top of them: where it changes PLAN.md, it says so, and the owner must agree before that part is built (§7 lists the decisions).

It has three inputs: a read-through of the code on `main` plus PR #23, the unchecked boxes in PLAN.md and TRUST_AND_SAFETY.md, and web research on what tutors, parents, and school program coordinators ask for.

## 1. Where the project stands

**Built and tested:** accounts, tutor setup, invite links, search, open times, booking, sessions, reschedule, messages, manual payments, earnings, data rights, admin, legal pages, the design system, and makeover stage A.

**Not built, and why:**

| Piece | PLAN.md | Waiting on |
|---|---|---|
| Staging | 3.5 | Operator's Render account |
| Autopay | 4h | Operator's Stripe account, D12 |
| Programs and hours | 4i | The teacher's answers. `docs/PILOT.md` is still blank. |
| Recurring, statements, calendar feed, QR, home screen app | 4j | Nothing. Deferred by choice. |
| Reminders, notifications, email preferences | 5 | Email provider account, but see §5 stage 4: most of it needs no account. |
| Photo storage in R2 | 4a note | Operator's Cloudflare account |
| Launch, README | 8, 9 | All of the above |
| Makeover stages B, C, D | MAKEOVER_PLAN.md | Nothing |

**The honest summary:** the product cannot be piloted yet. No real email is ever sent (the mailer only prints to the terminal), there is no server, and the pilot's reason for existing (service hours for peer tutors) is not built. The fastest path to real users is: fix the pilot blockers in §2, build email with reminders, build hours once the teacher answers, then staging.

**People tasks coming due (remind the owner):**
- Fill in `docs/PILOT.md` with the Latin teacher. Stage 6 cannot start without it.
- Operator: Render, Cloudflare, and an email provider account. Present prices first (D7).
- Line up the three hallway testers. `docs/FRICTION_LOG.md` and the hallway rows in `docs/UX_TESTS.md` are empty.

## 2. Code audit findings

Each was checked in the code, not guessed. Severity: **High** would hurt the pilot, **Medium** is a real bug with low odds, **Low** is polish.

### High

**H1. Rate limits are per IP address, and a school is one IP address.** `app/extensions.py` uses `get_remote_address` for every limit. On school Wi-Fi every student shares one address, so:
- `messages.poll` allows 60 a minute and each open thread polls every 3 seconds (20 a minute). Four people messaging at lunch get "too many requests".
- `auth.signup_details` allows 10 an hour. Onboarding a room of tutors in person (PLAN.md §7 step 1) fails at the eleventh.
- `auth.login` allows 30 per 15 minutes for the whole building.

Fix: one key function that returns `user:<id>` when signed in and the IP otherwise. Keep the per-email login and forgot-password limits as they are. Raise the signed-out signup limits (suggest 60 an hour per IP) and keep abuse in check with the existing per-email paths. Add a test that two signed-in users on one IP have separate budgets.

**H2. Requests nobody answers hold the tutor's time forever.** `booking.busy_times` treats `requested` as busy. Nothing ever expires a request: once its start time passes it stays `requested` in the database and the client is never told. Worse, a request from a client with an unconfirmed email is invisible to the tutor (`visible_to_tutor`) but still blocks the slot, so an unconfirmed account can quietly empty a tutor's week (30 requests a day per IP).

Fix:
- A scheduled job, `expire_requests`: a `requested` session whose start is under 2 hours away (or past) becomes `declined` with a system reason, and the client gets the "couldn't take your request" email. Safe to run twice.
- Held requests (client email unconfirmed) do not count as busy.
- At most 3 open requests per client per tutor. A fourth gets a plain error.

**H3. A tutor cannot put a session on their own calendar.** `booking.request_session` is the only way a session is created and only clients can call it, only inside open times, only 14 days ahead. Real tutors set most sessions themselves ("same time next week?"). Peer tutors need to log a drop-in session after it happened to get hours. See stage 2.

**H4. Sending an email can break the action that triggered it.** `notify()` and `send_email()` run inside the web request after the database commit. With a real provider, a provider outage turns "Confirm" into an error page even though the session was confirmed. Also, `app/config.py` lets production start with `MAIL_BACKEND=console`, which would print password-reset links into the server logs and send nothing. See stage 4 (outbox).

**H5. Profile photos would disappear on the server.** `app/services/photos.py` writes to `instance/uploads/`. Render's disk is wiped on every deploy. R2 is planned; until then staging must either use a persistent disk or the R2 backend must be written. Do not launch staging without one of them.

### Medium

**M1. Two people can book the same slot at the same instant.** `request_session`, `confirm`, and `answer_proposal` check then write with no lock. Fix: lock the tutor's user row first (`db.session.get(User, tutor.id, with_for_update=True)`; SQLite ignores it, PostgreSQL honors it) and re-check inside the lock. Add a test that runs the check twice around one write.

**M2. Error pages are missing for common cases.** Only 404, 429, and 500 exist. An expired form (CSRF error, a 400) shows the bare framework page; so do 403, 405, and 413 (photo too large for the 6 MB request cap). Add handlers and one shared template. The CSRF one should say the page sat open too long and offer a way back.

**M3. Lists stop at 100 with no way to see more.** `sessions.index` (and then filters in Python, so it can show fewer), `messaging.recent_messages` (100), search (50). A tutor with two years of sessions cannot reach the old ones. Add "Show earlier" paging by id or date.

**M4. A no-show tells nobody.** `booking.no_show` changes the status and sends nothing. The client should get a plain email, and the session page should say who marked it. Completing a session also sends nothing (PLAN.md Phase 5 has the summary email).

**M5. Wrong taps cannot be undone.** Complete and no-show are final. A tutor who taps the wrong one has no fix, and a completed session's length or price cannot be corrected ("we ran 30 minutes over"). See stage 2.

**M6. Search lists tutors nobody can book.** `TutorProfile.is_searchable` only checks the listing switch and age. A tutor who never finished setup, has no subjects, or has no open times still appears. Require `setup_completed_at`, a confirmed email, and at least one subject. Show "No open times yet" on the profile when that is the case.

**M7. Signing up twice at once crashes.** Two requests with the same new email both pass `find_by_email`, and the second hits the unique constraint as a 500. Catch `IntegrityError` and return the same "check your email" response.

### Low

- **L1.** No favicon or touch icon anywhere (`app/static/img` holds only landing screenshots). Browser tabs show a blank page icon. Draw one from the wordmark's "T" and highlighter stroke.
- **L2.** htmx (about 50 KB) loads on every page and is used once. Either use it where it earns its place or load it only on that page.
- **L3.** `search_tutors` does not escape `%` and `_` in the subject, so "100%" matches everything. Escape them.
- **L4.** `/healthz` does not exist (PLAN.md 3.5). It is five lines; add it now with a database ping.
- **L5.** The session email footer says "Email settings arrive soon." Remove with stage 4.
- **L6.** `README.md` is still the CS50 text with typos. Phase 9 rewrites it; do not touch before then except to add a one-line pointer to `docs/PLAN.md`.
- **L7.** Empty `payments` and `programs` blueprints are registered. Fine; they fill in with 4h and 4i.
- **L8.** The `events` table grows forever. Add a cleanup job that deletes events older than 13 months once weekly snapshots exist for them.
- **L9.** The booking window is a constant (`BOOKING_DAYS = 14`). Make it a tutor setting (14, 30, or 60 days) when stage 3 lands.

### Checked and found sound

Authorization (every record route goes through `get_or_404` and returns 404 for other people's records), CSRF on every POST, the Content Security Policy, token handling, password reset, photo re-encoding, the safe-redirect check, deletion and export, price consistency, time zones, and the test suite (754 tests, both databases, axe on every page). Still owed from Phase 7: a `/security-review` run on the whole app, and a VoiceOver pass by a person.

## 3. What tutors, parents, and coordinators ask for

Be honest about the evidence. The strongest source is the owner's own interviews (PLAN.md §0): **finding a time** and **getting paid**. Web research found no independent survey of tutors, mostly vendor pages and review sites, so treat the items below as patterns that repeat across sources, not proof. The friction log from real pilot users should overrule all of it.

| What people ask for | Evidence | In Tutivo today | Proposal |
|---|---|---|---|
| A weekly slot that repeats | Every tutoring tool leads with it; one guide calls tutoring "built on recurring sessions" | Planned in 4j, unbuilt | Stage 3. Move ahead of autopay. |
| Reminders before sessions | The standard fix for no-shows in every source; text has the best evidence, email some | Planned in Phase 5, unbuilt | Stage 4. Email only (see below). |
| The tutor adds and edits sessions quickly | TutorBird reviewers complain that one-off meetings are hard to add and agenda items cannot be edited from home | Missing (H3) | Stage 2 |
| It shows up in my real calendar | Most common TutorBird complaint in reviews: Google Calendar sync | One-off .ics file only | Stage 5: subscribable feed (already 4j) |
| A cancellation policy that is actually charged | Guides advise 24-hour notice, a late fee, and the fee as its own invoice line | Policy is shown and late cancels are recorded, but a tutor cannot bill one | Stage 5 |
| A short written recap for parents | Parents want: what was covered, what is improving, what needs work, what is next. They distrust generic or machine-written comments | Free-text summary, not emailed | Stage 4 (email) and stage 5 (prompts, progress page) |
| Statements and totals | Invoicing guides; tax time | Earnings page only | Stage 5 (4j statements and CSV) |
| Verified service hours | School honor societies require a teacher sign-off, a date range, and a monthly or semester deadline; rejected hours usually failed verification | Planned in 4i, unbuilt | Stage 6, after `docs/PILOT.md` |
| Prepaid packages | Common vendor feature | PLAN.md §8, after launch | Leave there |

**Deliberately not proposed:**
- **Text message reminders.** They cost money per message, need a phone number from minors, and fall under US texting consent law. PLAN.md already rules SMS out. A calendar feed puts the session on the phone's own calendar, which reminds for free.
- **Two-way Google Calendar sync.** It needs Google's review, a new third party holding user data, and a consent screen. The feed covers the need.
- **AI-written summaries.** Out of scope in PLAN.md, and parents distrust them.
- **Reviews, group sessions, video.** Already listed as not in the launch version.

## 4. Rules for every stage

Everything in `CLAUDE.md` and MAKEOVER_PLAN.md §3 applies. In addition:

- **Order with the makeover.** Stage 1 touches almost no templates and can go any time. Stages 2 to 6 add screens, so build them after makeover stage C, and use its agenda and ledger components. Do not restyle anything the makeover owns.
- **Migrations.** Every new table or column is an Alembic migration (`flask --app app db migrate -m "..."`, then read the file). Test on PostgreSQL (`TEST_DATABASE_URL`).
- **The data inventory test.** `tests/test_data_inventory.py` fails when a stored column is not tied to a row of the Privacy Policy. Each new column needs its row there, in TRUST_AND_SAFETY.md §1, and in `content/legal/privacy.md`. Use the `us-legal-pages` skill for wording. A changed Privacy Policy is a material change: tell the owner, because the operator approved version 1.
- **Jobs.** Each new job goes in `app/jobs.py`, is safe to run twice, and has a test that runs it twice.
- **Flows first.** Before each stage with screens, write the flow and count taps against DESIGN.md §11.1. One-tap Confirm and Mark completed, and three-tap booking, must not get slower (`tests/browser/test_ux_targets.py`).
- **No new services or dependencies** without asking. Nothing in stages 1 to 5 needs one.
- **PLAN.md.** Tick boxes this work completes (4j, Phase 5, 3.5's `/healthz`). Where a stage adds something PLAN.md does not have, add it to PLAN.md in the same PR and name it in the PR text.

## 5. Stages

One branch and one pull request each, targeting `main`.

### Stage 1: pilot blockers (`audit-1-blockers`)

No new screens. Fixes H1, H2, M1, M2, M3, M6, M7, L1, L3, L4.

1. Rate-limit key by user (H1), with the new limits and test.
2. `expire_requests` job, held requests not busy, cap of 3 open requests (H2). New session status is not needed: use `declined` with `cancel_reason` set to a fixed system sentence, and show it on the session page.
3. Row lock around booking, confirming, and accepting a new time (M1).
4. Error pages for 400 (with the CSRF case), 403, 405, 413 (M2). Copy follows DESIGN.md §9. Makeover stage D restyles error pages later; keep these plain.
5. "Show earlier" paging on Sessions (past view) and in a message thread (M3).
6. Search only lists bookable tutors (M6). Update the search tests.
7. Signup race (M7), LIKE escaping (L3), `/healthz` (L4), favicon and touch icon (L1; an SVG and a 180px PNG made from the wordmark, noted in the PR).

Done when: every item has a test, and the full suite passes on both databases.

### Stage 2: sessions the tutor controls (`audit-2-tutor-sessions`)

Fixes H3 and M5. Needs owner decision Q1 (§7).

1. **Add a session (tutor).** From a client's page and from Sessions: pick the client (and learner), date, start time, length, subject, online or in person. Any future time is allowed, not only open times; warn (do not block) when it overlaps another session. Price comes from `booking.quote`, shown before saving. The session is `confirmed` at once, `requested_by` is the tutor, the client gets the "booked" email and can cancel as usual. Three taps or fewer after choosing the client, with last time's choices prefilled (`booking.defaults_for`).
2. **Log a past session (tutor).** The same form with a past date, limited to the last 30 days. It is saved as `completed`. In paid modes it creates the payment due, with the price shown first. The client gets an email saying it was logged, with a "This didn't happen" link that opens a report (reuse the report flow). For program hours (stage 6) a logged session still needs the student's one-tap confirmation to count.
3. **Fix a mistake.** For 24 hours after tapping, "Mark completed" and "No-show" show "Undo". Undo is refused once a payment for the session is no longer `unpaid`.
4. **Correct a completed session.** The tutor can change the length (and so the price) of a completed session while its payment is `unpaid`. The client is emailed the old and new amount. The price shown must still equal the price recorded (PLAN.md §2.1); extend that test.
5. No-show email to the client (M4).

Done when: a tutor can add next week's session for a client in under 20 seconds on a phone (hallway test), and the price-consistency test covers the new paths.

### Stage 3: weekly sessions (`audit-3-recurring`)

PLAN.md 4j "Recurring weekly series". Model `session_series` is already specified in PLAN.md §4.

1. When a tutor adds a session, or a client books one, offer "Repeat weekly" with an end: 4, 8, or 12 weeks, or a date. No endless series.
2. Create the sessions up front as normal rows with `series_id`. Weeks that hit a day off or another session are skipped and listed plainly before saving ("Nov 26 is a day off, so that week is skipped").
3. Client-booked series: the tutor confirms the whole series in one tap or each week singly. Tutor-added series are confirmed at once.
4. Cancel "this one" or "this and all later ones". Reschedule moves one session only.
5. The agenda shows a small "Weekly" label on series sessions.
6. Booking window becomes a tutor setting (L9).

Done when: a series across a daylight saving change keeps its wall-clock time (tested), and cancelling later ones leaves past sessions and their payments untouched.

### Stage 4: email that can be trusted, and reminders (`audit-4-email`)

PLAN.md Phase 5, built so that only the last step needs the provider account. Fixes H4, L5.

1. **Outbox.** `send_email` writes a row (to, subject, text, html, kind, status, attempts) instead of sending. A `send_outbox` job sends pending rows, retries failures up to 5 times with growing gaps, and never sends a row twice. The console and memory backends keep working through the same path, so tests still read the memory outbox. Security emails (verification, reset) are sent right away in the request, inside a try, and fall back to the outbox if that fails.
2. **Provider adapter.** One function per provider behind `MAIL_BACKEND`. Write the Resend or Postmark adapter only after the operator picks one and the owner approves (CLAUDE.md "ask before"). Until then, production refuses to start with the console or memory backend.
3. **Reminders job.** One email about 24 hours before a confirmed session, to both people, with the time in their zone, the meeting link or place, and Add to Calendar. A `reminded_at` column makes it send once. Sessions booked under 24 hours ahead get none.
4. **Nudges to the tutor, never automatic to clients about money:** "Mark yesterday's session completed" once, the morning after, if it is still `confirmed`.
5. **Summary email** to the client when the tutor saves a summary (once per session; later edits do not resend).
6. **New-message email**, at most one per conversation per hour, never containing the message text of a minor's conversation beyond the first 140 characters. Check TRUST_AND_SAFETY.md §10 and follow whichever is stricter.
7. **Preferences and unsubscribe** exactly as TRUST_AND_SAFETY.md §10: each non-security type can be turned off, one-click unsubscribe headers, a token per user.
8. **In-app notifications list** (PLAN.md Phase 5). Keep it small: a list page reached from the Home "Needs you" area. Do not add a sixth tab.
9. Designed HTML templates with plain-text twins, using `layouts/email.html`.

Done when: every email type is rendered in a test in both forms, a failing backend never fails a booking action (tested), and running every job twice sends nothing twice.

### Stage 5: money and progress (`audit-5-ledger`)

1. **Bill a late cancel or no-show (manual mode).** On such a session the tutor sees "Charge for this session" with full or half price, only if their policy text is set. It creates a normal payment due, labeled "Late cancellation" or "No-show", and emails the client. Never automatic. PLAN.md §2.3 already allows this for autopay; this extends it to manual mode, so add it to §2.2.
2. **Statements** (4j): a monthly page per client and for the tutor overall, printable, plus CSV export of sessions and payments for a date range. Add "paid on" to what is shown (`confirmed_at` already holds it).
3. **Year total** on Earnings for tax time, with a plain note that Tutivo does not give tax advice.
4. **Summary prompts.** The summary box gets three optional prompts as helper text, not three fields: what we covered, what to practice, what is next. Stored as one text as now.
5. **Progress page.** For a client and their tutor: every summary for that pairing, newest first, grouped by month, printable. A parent sees their learner's. No scores, charts, or generated text.
6. **Calendar feed** (4j): a private, revocable link (`secrets.token_urlsafe(32)`, stored hashed, TRUST_AND_SAFETY.md §2) that calendar apps subscribe to. Contains times, subject, and first name with last initial only. No notes, summaries, prices, or links to private pages.

Done when: the feed opens in Apple Calendar and Google Calendar by hand (record it in `docs/UX_TESTS.md`), and free-mode tutors see no currency anywhere new (extend the existing test).

### Stage 6: programs and hours (`audit-6-programs`)

PLAN.md 4i as written. **Do not start until `docs/PILOT.md` is filled in.** Research suggests asking the teacher these, and building to the answers:

- Is a teacher sign-off needed per session, per month, or only on the final report?
- What date ranges and deadlines matter (monthly, quarter, semester)?
- Must tutoring happen at school or under supervision to count?
- What must the printed report show (student name, dates, minutes, who confirmed)?

Defaults if the teacher has no preference: the student's one-tap confirmation counts the session, the sponsor page shows confirmed and unconfirmed hours separately per tutor for any date range, and the report prints with a signature line.

### After these

Staging (3.5), R2 photos (H5), autopay (4h), launch (8), README (9), as PLAN.md has them. Before staging goes up: run `/security-review` on the whole app (Phase 7, still open).

## 6. Smaller ideas, only if the pilot asks for them

Write each into `docs/FRICTION_LOG.md` when a real user raises it. Do not build ahead.

- QR code for the invite link (4j), for a poster in a classroom.
- A waitlist ("tell me when this tutor has an open time").
- Tutor vacation mode in one tap (today: add days off).
- Copy last week's open times to a new term.
- A parent linked to a teen student's sessions without paying (today that link only exists through autopay's "Ask a parent to pay").
- Installable home screen app (4j).

## 7. Decisions the owner must make

Ask these before the stage that needs them. Each has a default so work is not blocked for long.

| # | Question | Default | Needed by |
|---|---|---|---|
| Q1 | When a tutor adds a session, is it confirmed at once, or must the client accept? | Confirmed at once; the client is emailed and can cancel. It matches how tutors work and keeps it one step. | Stage 2 |
| Q2 | May a tutor log a past session? It helps hours and payment, but a client could be billed for something that did not happen. | Yes, last 30 days only, with the client emailed and a "This didn't happen" link. | Stage 2 |
| Q3 | Build recurring sessions and email before autopay? This changes the order in PLAN.md §6. | Yes. Both need no accounts, and the research and interviews point at scheduling first. | Stage 3 |
| Q4 | May tutors bill late cancels and no-shows in manual mode? | Yes, tutor-tapped only, half or full. | Stage 5 |
| Q5 | Which email provider (operator's account, prices shown first)? | Compare Resend and Postmark free tiers when stage 4 reaches step 2. | Stage 4 |
| Q6 | The Privacy Policy changes when stages 3 to 5 add stored data. The operator approved version 1. Re-approve once, at the end of stage 5? | Yes, one re-approval covering all of it, before any real user signs up. | Stage 3 |

## 8. Sources

Code: the repository at `main` plus PR #23, read on 2026-11-16.

Research (vendor pages are marked; none is an independent survey of tutors):
- Capterra, TutorBird reviews (user reviews): https://www.capterra.com/p/181623/TutorBird/reviews/
- Capterra, TutorBird vs Acuity Scheduling (user reviews): https://www.capterra.com/compare/181623-191978/TutorBird-vs-Acuity-Scheduling
- Systhoughts, tutoring software comparison (blog): https://systhoughts.com/posts/best-software-for-tutors-running-their-own-business
- Classcard, tutoring scheduling guide (vendor): https://www.classcardapp.com/blog/online-tutoring-scheduling-software-the-complete-guide
- Tuton, handling no-shows (vendor): https://tuton.io/blog/handle-student-no-shows-tutoring
- TutorOwl, no-show messages (vendor): https://tutorowl.io/en/blog/tutor-no-show-handling
- Toolnimbly, tutoring invoices (blog): https://www.toolnimbly.com/blog/tutoring-invoice-template-sessions-and-packages
- Tutopiya, what parents want in a progress update (vendor): https://www.tutopiya.com/blog/what-parents-actually-want-to-see-in-a-progress-update/
- The 74, Learning Heroes parent survey: https://www.the74million.org/article/survey-for-most-parents-grades-have-lost-ground-as-measure-of-student-progress/
- SchedulingKit, reminder statistics, citing the 2013 Cochrane review (vendor): https://www.schedulingkit.com/statistics/appointment-reminder-statistics
- Track It Forward, honor society hour tracking (vendor): https://www.trackitforward.com/content/national-honor-society-software-tool-nhs-volunteer-requirements
- UPchieve, honor society partnership: https://upchieve.org/nhs-partnership
