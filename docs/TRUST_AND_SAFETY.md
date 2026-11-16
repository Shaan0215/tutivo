# Tutivo Trust, Safety, Privacy, and Accessibility

Tutivo handles information about families, children, schedules, and money. People will trust it because it is careful, not because it says "secure" on the landing page. This document lists every requirement. Each checkbox is ticked in the PR that implements it.

> **About the legal pages:** an AI drafts the policies described here from the actual behavior of the app. They're written in plain English, but they are **not legal advice**. The operator of record (PLAN.md decision D2) must read and approve them before launch, and a lawyer should review them before Tutivo processes payments or grows beyond the first few hundred users.

---

## 1. Data inventory and minimization

**Rule:** if a field isn't needed for a feature in PLAN.md §3, it isn't collected. This table must match the models exactly. Phase 6 verifies it.

| Data | Why it's needed | Who can see it | Kept until |
|---|---|---|---|
| Email address | Login, notifications | The user, admin | Account deletion |
| First and last name | Identifying people to each other | Connected users. Tutors under 18 are shown publicly as first name plus last initial. | Account deletion |
| Password hash (never the password) | Login | Nobody (not even admin) | Account deletion |
| Time zone | Showing times correctly | The user | Account deletion |
| Birth month and year (never the day) | Working out the age group (under 13, 13 to 17, 18 and older), which changes when a user turns 18 | Nobody (used by the system only) | Account deletion |
| Tutor profile: headline, bio, subjects, rate, city, region, ZIP code, policies | The public profile, search, and booking | Anyone with the link, and search for listed tutors. The ZIP code is used for search and not displayed. | Account deletion |
| Profile photo (optional) | Recognizing people | Connected users, and the public profile for tutors | Removed by the user or at deletion |
| Stripe account and customer IDs (autopay users only) | Linking to Stripe. Card and bank details are held by Stripe, never by the app. | Nobody (system only) | Account deletion, subject to Stripe's own record keeping |
| Program membership and the program's name | School and group tutoring programs, hours reports | Program members and the sponsor | Leaving the program or deletion |
| Tutor payment handles (for example a Venmo username) | The "Pay" button | **Connected clients only** | Account deletion |
| Learner first name, grade level, notes | Booking for a child | The parent and their connected tutors | Removed by the parent or at deletion |
| A tutor's private notes about a client | Lesson planning | That tutor only | Cleared when either person's account is deleted |
| Sessions, topics, summaries | Core feature | The two parties | Anonymized at deletion (§6) |
| Payment records (amount, method name, status) | Payment tracking | The two parties | Anonymized at deletion (§6) |
| Messages | Messaging | The two parties. Admin only for reported messages. | Deleted at the sender's account deletion (§6) |
| Reports and blocks | Safety | Reports: admin. Blocks: nobody else. | Blocks: deleted at deletion. Reports: kept, attached to the anonymized placeholder |
| Feedback | Improving the app | Admin | Deleted at the sender's account deletion |
| Events ("booked a session", no content) | Metrics (Phase 6) | Admin, as totals | Kept, attached to the anonymized placeholder |
| IP address and user agent in server logs | Security and rate limiting | Admin | 30 days |

*(Phase 6c: `tests/test_data_inventory.py` lists every stored column and the Privacy Policy row that covers it. A new column without an entry fails CI. The check added the four rows above, and erasing a client now also clears the tutor's notes about them and deletes the person's feedback.)*

**Explicitly not collected:** street address, phone number, day of birth, gender, card or bank numbers (Stripe holds those), precise location, contacts or address book, any learner's last name or photo, and any data from analytics or advertising tools. Students and parents give no location at all.

- [x] Registration and settings forms only contain fields listed above.
- [x] Removed from the original app: `street_address`, `username`, and all location fields for students and parents.

---

## 2. Security checklist

**Accounts and sessions**
- [x] Passwords are hashed with werkzeug's default (scrypt) or argon2. They're never logged and never emailed.
- [x] Minimum password length is 10, with no forced complexity rules. Passwords up to 128 characters are allowed, and pasting is allowed.
- [x] Email verification is required before booking, messaging, or sending invites.
- [x] Login rate limit (per IP and per account), with a short lockout after repeated failures and a generic "Email or password is incorrect" message.
- [x] Password reset tokens are single-use, expire after 30 minutes, and are invalidated by a password change. The response is the same whether or not the email exists.
- [x] Changing the password or email requires the current password, notifies the old email, and signs out other sessions.
- [x] The session ID rotates on login. Cookies are `Secure` (in production), `HttpOnly`, and `SameSite=Lax`.
- [x] "Remember me" is optional and unchecked by default.
- [x] Admin accounts can only be created from the command line, never through the web.

**Requests and data**
- [x] CSRF protection on every state-changing request (Flask-WTF).
- [x] Every route that loads a record checks ownership or party membership, with tests showing that another user gets a 404 (prefer 404 over 403 so record IDs don't leak).
- [x] All database access goes through SQLAlchemy. There is no string-built SQL.
- [x] Jinja autoescaping stays on. `|safe` is never used on user content. JS inserts user text with `textContent` only.
- [x] Server-side length limits on every text field (for example bio 1,000, message 4,000, summary 4,000).
- [x] `MAX_CONTENT_LENGTH` is set on the app.
- [x] Rate limits on signup, password reset, invites (for example 50 a day per tutor), messages (for example 30 a minute), and reports.
- [ ] Invite, calendar feed, and unsubscribe tokens are random (`secrets.token_urlsafe(32)`), stored hashed where possible, and revocable.

**Headers and configuration**
- [x] Content Security Policy: `default-src 'self'`, no inline scripts (use nonces if unavoidable), `img-src 'self'` plus the image storage host, `frame-ancestors 'none'`, `form-action 'self'`, and `base-uri 'self'`. Send users to Stripe's hosted pages with a normal link or redirect, and add only the Stripe hosts that this needs.
- [x] HSTS in production. Also `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and a `Permissions-Policy` that disables the camera, microphone, and geolocation.
- [x] `SECRET_KEY` and all credentials come from environment variables. `.env` is gitignored, and `.env.example` has placeholders only.
- [x] Debug mode is impossible in production (config refuses to start with `DEBUG` on when `ENV=production`).
- [x] Error pages never show stack traces. Logs never contain passwords, tokens, or message bodies.

**Supply chain**
- [x] Every dependency is pinned. Dependabot is on. `pip-audit` runs in CI.
- [ ] Before any new dependency is added, the PR notes what it is, why it's needed, its license, and whether it talks to the network.

---

## 3. Files, images, and third-party services

### 3.1 Images

Profile pictures are kept from the original app. Initials are the default avatar until a user uploads a photo.

- [x] Account holders only (no photos on under-13 learner profiles, ever).
- [x] Re-encode every upload with Pillow to JPEG or WebP. This strips EXIF data (including GPS location) and neutralizes disguised files.
- [x] Maximum 5 MB in, resized to a maximum of 800px.
- [ ] Random filenames, stored in object storage (for example Cloudflare R2), never in `static/`.
- [x] Alt text "Photo of {first name}".

### 3.2 Third-party audit

The only services that touch user data are listed here and in the Privacy Policy. The CSP blocks everything else from loading in the browser.

| Service | Purpose | User data it receives |
|---|---|---|
| Render | Hosting and database | All app data (encrypted at rest by the provider) |
| Resend or Postmark | Sending email | Recipient email, email contents |
| Cloudflare | Domain, DNS, email forwarding, image storage (R2) | Visitor IP addresses (DNS and proxy); support emails; profile photos |
| Stripe | Autopay: saved cards, charges, tutor payouts, identity checks for tutors | Payer and tutor names and emails, payment details entered on Stripe's own pages, charge amounts |
| GitHub | Source code | **None.** No user data is ever committed. |
| Uptime monitor | Pings `/healthz` | None |
| Sentry (optional, only if added) | Error reports | Scrubbed error context (PII scrubbing on, no request bodies) |

- [x] No analytics scripts, ad pixels, social media embeds, chat widgets, Google Fonts, or runtime CDNs.
- [ ] Email open tracking and click tracking are **turned off** in the email provider.
- [ ] Every new third party requires updating this table and the Privacy Policy in the same PR.

### 3.3 Licenses for assets and code

- [x] Fonts: one open-licensed typeface (Bricolage Grotesque, SIL OFL 1.1) served from Tutivo's own server, with its license in `app/static/fonts/OFL.txt`. No font is ever loaded from another company's server. SF Pro is never shipped (Apple's license forbids it).
- [x] Icons: custom SVGs, or a permissively licensed set with the license kept in `static/icons/LICENSE`. No SF Symbols.
- [x] Images: only screenshots of Tutivo itself. No stock or AI-generated images. *(Phase 7: the landing page's screenshots come from demo data via `scripts/landing_shots.py`.)*
- [ ] Python and JS dependencies: run `pip-licenses` and confirm every license is permissive (MIT, BSD, Apache 2.0, or similar). Record the result in `docs/THIRD_PARTY_LICENSES.md`.

---

## 4. Minors and age

Teenagers aged 13 to 17 use the app on their own as tutors and students, and younger children appear as learners inside a parent's account. Children under 13 never interact with the site directly.

**Account rules (PLAN.md decision D3, decided by the owner)**
- **Under 13:** cannot create an account. A parent or guardian creates a parent account and adds the child as a learner (first name and grade only). This means the app never collects personal information directly from a child under 13, which is the situation the U.S. COPPA law regulates.
- **13 and older:** can create a tutor or student account and use the app fully on their own. No guardian confirmation is required.
- Parent and sponsor accounts require 18 or older.

**Protections for users aged 13 to 17 (no parent involvement needed)**
- [x] Shown to others as first name plus last initial.
- [x] In-person sessions are off by default. Turning them on shows the safety tips (§8).
- [x] Tutors aged 13 to 17 never appear in public search. They are found through invite links and program rosters.
- [x] Students aged 13 to 17 searching for adult tutors: allowed by default (PLAN.md decision D11). When such a student sends a request to an adult they found in search, show the safety tips first.
- [ ] A parent linked as a payer sees that student's sessions and charges, never their messages.
- [x] Report and block are one tap away in every conversation and on every session.
- [x] Contact between an adult and a 13 to 17 year old only exists after an invite link or accepted request, and stays inside the app.
- [ ] Saving a card for autopay requires a payer aged 18 or older (PLAN.md §2).
- [x] The Privacy Policy has a plain section for teens and parents, including how a parent can ask for a teen's account to be deleted.

**Neutral age screen**
- [x] Signup asks for birth **month and year** in neutral dropdowns, with no default and no hint about what answer is "allowed". (This follows FTC guidance on age screens.)
- [x] Only the birth month and year are stored, never the day. The age group is computed from them each time, so protections lift automatically at 18.
- [x] Under 13: a plain message ("Tutivo accounts are for people 13 and older. A parent or guardian can create an account and add you as a learner."). Nothing entered is stored. Retrying immediately with a different age is blocked for that browser session.
**Learner profiles**
- [x] First name and grade level only. Notes are optional, with helper text: "Don't include medical details or last names."
- [x] Learners don't have logins, emails, photos, or messaging.

---

## 5. Consent, cookies, legal pages, and business details

### 5.1 Form consents

- [x] Signup: "I agree to the [Terms of Service] and [Privacy Policy]". The checkbox is **unchecked by default** and required. The version accepted and the timestamp are stored.
- [ ] No marketing emails exist, so there is no marketing opt-in. If marketing emails are ever added, they need a separate, unchecked, optional checkbox.
- [ ] Tutor email invites: a required checkbox, "These people are my clients and expect to hear from me." Each address gets one invite email, with no automatic follow-ups. Every invite email includes "Don't email me again", which adds the address to a permanent suppression list.
- [ ] When the Terms or Privacy Policy change materially, existing users are emailed and shown a re-accept screen with a short summary of what changed.

### 5.2 Cookies

Tutivo uses **only strictly necessary storage**:

| Name | Type | Purpose | Lifetime |
|---|---|---|---|
| `session` | Cookie | Keeps you signed in and protects forms (CSRF) | Until browser close |
| `remember_token` | Cookie | Only set with "Keep me signed in" | 30 days |
| `theme` | Local storage | Remembers Light / Dark / System | Until cleared |
| `cookie_notice_seen` | Local storage | Hides the cookie notice after you dismiss it | Until cleared |

- [x] A small, dismissible notice at the bottom of the screen on first visit: "Tutivo only uses cookies needed to keep you signed in. No tracking or ads. [Cookie policy]". It has one "OK" button. It doesn't block the page or use a fake "Accept all / Reject" choice, because there is nothing optional to accept.
- [ ] If any non-essential cookie or tracker is ever added, this becomes a real consent banner: nothing loads before consent, "Accept" and "Reject" are equally prominent, and the choice can be changed later from a "Cookie settings" link in the footer.
- [x] The Cookie Policy page lists exactly the table above.

### 5.3 Legal and info pages

Each page lives as a versioned Markdown file (`content/legal/*.md`) with an effective date, rendered in the reading-width layout and linked in the footer.

- [x] **Privacy Policy:** who runs Tutivo (§5.4), what is collected (§1 table), why, who it's shared with (§3.2 table), "we don't sell your data or show ads", children's information (§4), retention, security measures in plain words, your rights (access, export, correction, deletion) and how to use them, response time (within 30 days), how changes are announced, and contact.
- [x] **Terms of Service:** eligibility (§4), account responsibilities, **Tutivo's role: a scheduling and communication tool. It doesn't employ, vet, or background-check tutors, and tutors are independent.** Payments are between the tutor and client. In autopay, Stripe processes the payment and the Terms explain charges, the 24-hour notice, flags, refunds, and disputes. Also: acceptable use (links the Community Guidelines), users own their content (with a license to Tutivo to operate the service), termination, disclaimers, limitation of liability, governing law (the operator's state), and contact. U.S. users only at launch.
- [x] **Refund and Cancellation Policy:** the app is free and takes no cut. Cancellation terms are set by each tutor and shown on their profile and before booking. For autopay: when and how a card is charged, how to flag a charge before it happens, how tutors issue full or partial refunds, how long refunds take, and what happens in a card dispute. For manual payments: refunds are arranged directly with the tutor. Explains what to do in a disagreement (talk to the tutor first, then report it).
- [x] **Cookie Policy** (§5.2).
- [x] **Community Guidelines:** respectful conduct, no harassment or discrimination, no sharing other people's personal information, no soliciting for anything other than tutoring, **academic integrity** (tutors help students learn; they don't complete graded work for them), special care with anyone under 18 (keep conversations about tutoring and on Tutivo, and never ask for personal social media or phone numbers), and how to report.
- [x] **Accessibility Statement:** the target (WCAG 2.2 AA), known issues if any, and how to report a barrier.
- [x] **About and Contact** (§5.4). *(Phase 6c. Approved by the operator on 2026-11-15, as relayed by the owner, including the $100 liability cap, the 5 business day accessibility reply, keeping anonymized reports after deletion, and "a high school student developer" on the About page. A lawyer review is still recommended before Stripe goes live. Names, state, and support address come from `OPERATOR_NAME`, `OPERATOR_STATE`, and `SUPPORT_EMAIL`, which production requires.)*

### 5.4 Business details

- [x] The About page states plainly who operates Tutivo (the D2 operator's name), who built it, the state and country, and how to reach support (`support@<domain>`).
- [x] The footer of every page and every email shows the operator name and a link to Contact.
- [x] No home address is published. Marketing emails (none exist) would legally need a postal address, and a PO box would be used then.
- [x] Nothing implies Tutivo is a larger company than it is (no "our team", "our offices", or invented company history).

---

## 6. Data rights: export and deletion

**Export**
- [x] Settings → "Download my data" produces a JSON file with the profile, learners, connections, sessions, payment records, messages in their own conversations, and notification preferences.

**Deletion**
- [x] Settings → "Delete account" is as easy to find as signup was. One screen explains exactly what happens, then a password confirmation. No retention offers and no confirmshaming.
- [x] A 14-day grace period follows. Signing in shows "Your account is scheduled for deletion on {date}" with a "Keep my account" button.
- [x] After 14 days, the scheduled job permanently: *(Built in 6a. The account row itself stays as an empty placeholder with no email, name, birth date, photo, or password, because the other person's sessions and payments point at it. It reads as "Former client" or "Former tutor".)*
  - deletes the user, tutor profile, learners, availability, invites, notifications, preferences, feed tokens, and blocks;
  - replaces the body of every message the user sent with nothing, shown as "Message deleted";
  - **anonymizes** sessions and payment records the other party still needs for their bookkeeping (the name becomes "Former client" or "Former tutor", and the learner name and notes are removed);
  - writes an audit log entry with the internal id only, no personal data.
- [x] An account with a scheduled or flagged charge, or an open dispute, can't be deleted until it is settled or cancelled. The screen says exactly what is pending.
- [x] Payment records needed for tax or dispute purposes are kept in anonymized form, and Stripe keeps its own records under its own policy. The Privacy Policy says so.
- [ ] A parent can ask support to delete the account of their child aged 13 to 17. The process is in `docs/OPERATIONS.md`.
- [ ] Deletion requests by email to support (for people who can't sign in) follow a documented process in `docs/OPERATIONS.md`: verify ownership, complete within 30 days, and reply when done.
- [x] The Privacy Policy states that backups roll off within 30 days, so deleted data fully disappears from backups within that window.

---

## 7. Fair practices (no dark patterns)

- [x] **No hidden fees.** The price shown before booking equals the amount recorded, every time. A test asserts it.
- [ ] No pre-checked boxes anywhere. *(Owner decision, 2026-11-14: consent, payment, and marketing choices are never pre-selected. A harmless setting can start with a sensible default, such as "Online" in tutor setup, per DESIGN.md §11.1 rule 3.)*
- [ ] Cancelling a session, ending a connection, unsubscribing, and deleting an account are each one clear path, with no trick wording.
- [ ] No fake urgency or scarcity ("Only 2 spots left!", countdown timers). Showing real open times is fine. Turning them into pressure isn't.
- [ ] No nagging. Prompts like "turn on notifications" or "finish your profile" appear at most once per session and can be dismissed.
- [ ] **No fake reviews, testimonials, ratings, or usage numbers**, anywhere, including the landing page, README, demo screenshots, and seed data. Demo data is labeled as demo data.
- [ ] **No unsupported claims.** Copy is checked against DESIGN.md §9. In particular, no "verified", "vetted", "background-checked", "safe", "secure", or "trusted by" claims.
- [x] Search ranks tutors by relevance only (subject match, then alphabetically). No paid or undisclosed boosting.

---

## 8. Safety and moderation

- [x] Messaging only exists between connected users. Connecting requires an invite or an accepted request.
- [x] Block: the blocked person can't message, request, or book. The connection ends quietly (the blocked person sees "unavailable", not "you were blocked").
- [x] Report: on any profile, message, or session, with a reason category plus an optional note. A confirmation tells the reporter what happens next.
- [x] Admin reports queue: shows the reported item and enough context to decide. Admin access to message contents is limited to reported conversations and is logged in `audit_log`.
- [x] Admin actions: dismiss, warn (by email), deactivate the account, or delete the content.
- [ ] *(Built in 4f and 6b: urgent reports are emailed to the operator, only the operator's admin account can open them, and the confirmation says to call 911. Still open: the police and NCMEC steps in `docs/OPERATIONS.md`, Phase 8.)* **Escalation:** the owner is a minor. Any report involving an adult and a user under 18, anything sexual, threats, or self-harm goes straight to the operator (the owner's parent), who handles it. The report form sends these categories to the operator's email, and the owner doesn't review that content alone. `docs/OPERATIONS.md` says when to contact the police or the NCMEC CyberTipline, and the report confirmation tells users to call 911 in an emergency.
- [x] Location safety: tutors share city and region only. In-person session locations are entered per session and are visible only to the two parties.
- [x] A "Safety tips" section in the Community Guidelines covers meeting in public places for in-person sessions with new clients, keeping communication on Tutivo, and a parent knowing about in-person sessions with anyone under 18.

---

## 9. Accessibility (WCAG 2.2 AA)

- [x] All color pairs pass contrast (DESIGN.md §2.3), verified automatically. *(axe checks contrast on every page in light and dark.)*
- [ ] Status and meaning are never shown by color alone.
- [ ] Every image has alt text (`alt=""` for decorative images). Icon-only buttons have `aria-label`. Decorative icons have `aria-hidden="true"`.
- [ ] Full keyboard support: logical tab order, a visible focus ring on everything, a "Skip to content" link, Escape closes dialogs, and arrow keys work in segmented controls, the calendar, and menus.
- [ ] Semantic HTML: one `<h1>` per page, ordered headings, landmarks (`header`, `nav`, `main`, `footer`), and real `<button>` and `<a>` elements (no clickable `div`s).
- [ ] Forms: visible labels, `autocomplete` attributes (`email`, `current-password`, `new-password`, `given-name`, `family-name`), errors announced and linked to fields, and nothing that relies on placeholder text.
- [x] Zoom: no `user-scalable=no`. Layout works at 200% zoom and at 320px width without horizontal scrolling.
- [ ] Touch targets of at least 44 × 44px.
- [x] `prefers-reduced-motion` and `prefers-reduced-transparency` are respected.
- [x] Unique, descriptive `<title>` on every page. `<html lang="en">`.
- [ ] No time limits on forms. Toasts don't hold essential information that disappears.
- [ ] CI runs axe-core on every page with zero violations allowed. A manual VoiceOver and keyboard pass happens in Phase 7. *(Phase 7: CI now runs axe on every page, and an automated keyboard-only booking test. Still open: the VoiceOver run by a person.)*

---

## 10. Email rules

- [ ] Emails are sent from `Tutivo <notifications@<domain>>` with reply-to `support@<domain>`. SPF, DKIM, and DMARC are configured.
- [ ] Security emails (verification, password reset, password or email changed, payment notices and receipts, deletion notices) always send, and say why they can't be turned off.
- [ ] Every other email type can be turned off individually in Settings → Email, and has a one-click unsubscribe (`List-Unsubscribe` plus `List-Unsubscribe-Post: List-Unsubscribe=One-Click`) and a visible "Unsubscribe" or "Manage email preferences" link in the footer that works without signing in.
- [ ] Every email has a plain-text version and readable light and dark rendering. No images are required to understand it, and there are no tracking pixels.
- [ ] Email footers name the operator (§5.4) and why the recipient is getting the email ("You're receiving this because you have a Tutivo account" or "...because {tutor} invited you").
