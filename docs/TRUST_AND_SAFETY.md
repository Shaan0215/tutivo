# TutorHub Trust, Safety, Privacy, and Accessibility

TutorHub handles information about families, children, schedules, and money. People will trust it because it is careful, not because it says "secure" on the landing page. This document lists every requirement. Each checkbox is ticked in the PR that implements it.

> **About the legal pages:** an AI drafts the policies described here from the actual behavior of the app. They're written in plain English, but they are **not legal advice**. The operator of record (PLAN.md decision D2) must read and approve them before launch, and a lawyer should review them before TutorHub processes payments or grows beyond the first few hundred users.

---

## 1. Data inventory and minimization

**Rule:** if a field isn't needed for a feature in PLAN.md §3, it isn't collected. This table must match the models exactly. Phase 6 verifies it.

| Data | Why it's needed | Who can see it | Kept until |
|---|---|---|---|
| Email address | Login, notifications | The user, admin | Account deletion |
| First and last name | Identifying people to each other | Connected users. Tutors under 18 are shown publicly as first name plus last initial. | Account deletion |
| Password hash (never the password) | Login | Nobody (not even admin) | Account deletion |
| Time zone | Showing times correctly | The user | Account deletion |
| Age bracket (`18_plus` or `13_17`), **not** the birth date | Eligibility and minor protections | Admin | Account deletion |
| Guardian email (tutors aged 13 to 17) | Guardian confirmation and notices | Admin | Account deletion |
| Tutor profile: headline, bio, subjects, rate, city and region, policies | The public profile and booking | Public (link or directory), or connections only for payment handles | Account deletion |
| Tutor payment handles (for example a Venmo username) | The "Pay" button | **Connected clients only** | Account deletion |
| Learner first name, grade level, notes | Booking for a child | The parent and their connected tutors | Removed by the parent or at deletion |
| Sessions, topics, summaries | Core feature | The two parties | Anonymized at deletion (§6) |
| Payment records (amount, method name, status) | Payment tracking | The two parties | Anonymized at deletion (§6) |
| Messages | Messaging | The two parties. Admin only for reported messages. | Deleted at the sender's account deletion (§6) |
| IP address and user agent in server logs | Security and rate limiting | Admin | 30 days |

**Explicitly not collected:** street address, ZIP code, phone number, full date of birth, gender, school name, photos (v1), precise location, contacts or address book, any child's last name, and any data from analytics or advertising tools.

- [ ] Registration and settings forms only contain fields listed above.
- [ ] Removed fields: `street_address`, `zip_code`, `state` (for clients), `username`, `profile_pic`.

---

## 2. Security checklist

**Accounts and sessions**
- [ ] Passwords are hashed with werkzeug's default (scrypt) or argon2. They're never logged and never emailed.
- [ ] Minimum password length is 10, with no forced complexity rules. Passwords up to 128 characters are allowed, and pasting is allowed.
- [ ] Email verification is required before booking, messaging, or sending invites.
- [ ] Login rate limit (per IP and per account), with a short lockout after repeated failures and a generic "Email or password is incorrect" message.
- [ ] Password reset tokens are single-use, expire after 30 minutes, and are invalidated by a password change. The response is the same whether or not the email exists.
- [ ] Changing the password or email requires the current password, notifies the old email, and signs out other sessions.
- [ ] The session ID rotates on login. Cookies are `Secure` (in production), `HttpOnly`, and `SameSite=Lax`.
- [ ] "Remember me" is optional and unchecked by default.
- [ ] Admin accounts can only be created from the command line, never through the web.

**Requests and data**
- [ ] CSRF protection on every state-changing request (Flask-WTF).
- [ ] Every route that loads a record checks ownership or party membership, with tests showing that another user gets a 404 (prefer 404 over 403 so record IDs don't leak).
- [ ] All database access goes through SQLAlchemy. There is no string-built SQL.
- [ ] Jinja autoescaping stays on. `|safe` is never used on user content. JS inserts user text with `textContent` only.
- [ ] Server-side length limits on every text field (for example bio 1,000, message 4,000, summary 4,000).
- [ ] `MAX_CONTENT_LENGTH` is set on the app.
- [ ] Rate limits on signup, password reset, invites (for example 50 a day per tutor), messages (for example 30 a minute), and reports.
- [ ] Invite, calendar feed, and unsubscribe tokens are random (`secrets.token_urlsafe(32)`), stored hashed where possible, and revocable.

**Headers and configuration**
- [ ] Content Security Policy: `default-src 'self'`, no inline scripts (use nonces if unavoidable), `frame-ancestors 'none'`, `form-action 'self'`, and `base-uri 'self'`.
- [ ] HSTS in production. Also `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`, and a `Permissions-Policy` that disables the camera, microphone, and geolocation.
- [ ] `SECRET_KEY` and all credentials come from environment variables. `.env` is gitignored, and `.env.example` has placeholders only.
- [ ] Debug mode is impossible in production (config refuses to start with `DEBUG` on when `ENV=production`).
- [ ] Error pages never show stack traces. Logs never contain passwords, tokens, or message bodies.

**Supply chain**
- [ ] Every dependency is pinned. Dependabot is on. `pip-audit` runs in CI.
- [ ] Before any new dependency is added, the PR notes what it is, why it's needed, its license, and whether it talks to the network.

---

## 3. Files, images, and third-party services

### 3.1 Images

Profile pictures are kept from the original app (owner's rule: no original feature is removed). Initials are the default avatar until a user uploads a photo. This overrides the "no photos" and "no ZIP code" lines in §1: tutors give a ZIP code for search, and any account holder may upload a profile picture.

- [ ] Account holders only (no photos on under-13 learner profiles, ever).
- [ ] Re-encode every upload with Pillow to JPEG or WebP. This strips EXIF data (including GPS location) and neutralizes disguised files.
- [ ] Maximum 5 MB in, resized to a maximum of 800px.
- [ ] Random filenames, stored in object storage (for example Cloudflare R2), never in `static/`.
- [ ] Alt text "Photo of {first name}".

### 3.2 Third-party audit

The only services that touch user data are listed here and in the Privacy Policy. The CSP blocks everything else from loading in the browser.

| Service | Purpose | User data it receives |
|---|---|---|
| Render | Hosting and database | All app data (encrypted at rest by the provider) |
| Resend or Postmark | Sending email | Recipient email, email contents |
| Cloudflare | Domain, DNS, email forwarding | Visitor IP addresses (DNS and proxy); support emails |
| GitHub | Source code | **None.** No user data is ever committed. |
| Uptime monitor | Pings `/healthz` | None |
| Sentry (optional, only if added) | Error reports | Scrubbed error context (PII scrubbing on, no request bodies) |

- [ ] No analytics scripts, ad pixels, social media embeds, chat widgets, Google Fonts, or runtime CDNs.
- [ ] Email open tracking and click tracking are **turned off** in the email provider.
- [ ] Every new third party requires updating this table and the Privacy Policy in the same PR.

### 3.3 Licenses for assets and code

- [ ] Fonts: system fonts only, nothing bundled. SF Pro is referenced by name, never shipped (Apple's license forbids it).
- [ ] Icons: custom SVGs, or a permissively licensed set with the license kept in `static/icons/LICENSE`. No SF Symbols.
- [ ] Images: only screenshots of TutorHub itself. No stock or AI-generated images.
- [ ] Python and JS dependencies: run `pip-licenses` and confirm every license is permissive (MIT, BSD, Apache 2.0, or similar). Record the result in `docs/THIRD_PARTY_LICENSES.md`.

---

## 4. Minors and age

TutorHub will have children in its data (learners) and possibly teenagers as tutors. The v1 design keeps children from ever interacting with the site directly.

**Account rules (PLAN.md decision D3, decided by the owner)**
- **Under 13:** cannot create an account. A parent or guardian creates a client account and adds the child as a learner (first name and grade only). This means the app never collects personal information directly from a child under 13, which is the situation the U.S. COPPA law regulates.
- **13 and older:** can create a tutor or student account and use the app fully on their own. No guardian confirmation is required.
- The owner's decision replaces the guardian confirmation flow below. **Skip the "Guardian confirmation" checklist and the `guardian_email` fields.** Keep the age bracket, because the protections for 13 to 17 year olds depend on it.

**Protections for users aged 13 to 17 (no parent involvement needed)**
- [ ] Shown to others as first name plus last initial.
- [ ] In-person sessions are off by default. Turning them on shows the safety tips (§8).
- [ ] Never listed in a public directory.
- [ ] Report and block are one tap away in every conversation and on every session.
- [ ] Contact between an adult and a 13 to 17 year old only exists after an invite link or accepted request, and stays inside the app.
- [ ] Saving a card for autopay requires a payer aged 18 or older (PLAN.md §2).
- [ ] The Privacy Policy has a plain section for teens and parents, including how a parent can ask for a teen's account to be deleted.

**Neutral age screen**
- [ ] Signup asks for birth **month and year** in neutral dropdowns, with no default and no hint about what answer is "allowed". (This follows FTC guidance on age screens.)
- [ ] Only the computed age bracket is stored. The month and year are discarded.
- [ ] Under 13: a plain message ("TutorHub accounts are for people 13 and older. A parent or guardian can create an account and add you as a learner."). Nothing entered is stored. Retrying immediately with a different age is blocked for that browser session.
**Guardian confirmation for tutors aged 13 to 17 (NOT USED: superseded by the owner's decision above)**
- [ ] The teen enters a guardian's email. The guardian receives an email explaining what TutorHub is, what data is collected, and what the teen will be able to do, with "Confirm" and "This isn't right" links.
- [ ] Until confirmed, the account can set up its profile but can't send invites, accept connections, or be listed.
- [ ] Teen tutor defaults: never listed in the public directory (invite links only), shown publicly as first name plus last initial, and in-person sessions off by default.
- [ ] The guardian is emailed when the teen gets a new connection, and can request account deletion with a link in any guardian email.

**Learner profiles**
- [ ] First name and grade level only. Notes are optional, with helper text: "Don't include medical details or last names."
- [ ] Learners don't have logins, emails, or messaging in v1.

---

## 5. Consent, cookies, legal pages, and business details

### 5.1 Form consents

- [ ] Signup: "I agree to the [Terms of Service] and [Privacy Policy]". The checkbox is **unchecked by default** and required. The version accepted and the timestamp are stored.
- [ ] No marketing emails exist in v1, so there is no marketing opt-in. If marketing emails are ever added, they need a separate, unchecked, optional checkbox.
- [ ] Tutor email invites: a required checkbox, "These people are my clients and expect to hear from me." Each address gets one invite email, with no automatic follow-ups. Every invite email includes "Don't email me again", which adds the address to a permanent suppression list.
- [ ] When the Terms or Privacy Policy change materially, existing users are emailed and shown a re-accept screen with a short summary of what changed.

### 5.2 Cookies

TutorHub uses **only strictly necessary storage**:

| Name | Type | Purpose | Lifetime |
|---|---|---|---|
| `session` | Cookie | Keeps you signed in and protects forms (CSRF) | Until browser close, or 30 days with "Remember me" |
| `theme` | Local storage | Remembers Light / Dark / System | Until cleared |
| `cookie_notice_seen` | Local storage | Hides the cookie notice after you dismiss it | Until cleared |

- [ ] A small, dismissible notice at the bottom of the screen on first visit: "TutorHub only uses cookies needed to keep you signed in. No tracking or ads. [Cookie policy]". It has one "OK" button. It doesn't block the page or use a fake "Accept all / Reject" choice, because there is nothing optional to accept.
- [ ] If any non-essential cookie or tracker is ever added, this becomes a real consent banner: nothing loads before consent, "Accept" and "Reject" are equally prominent, and the choice can be changed later from a "Cookie settings" link in the footer.
- [ ] The Cookie Policy page lists exactly the table above.

### 5.3 Legal and info pages

Each page lives as a versioned Markdown file (`content/legal/*.md`) with an effective date, rendered in the reading-width layout and linked in the footer.

- [ ] **Privacy Policy:** who runs TutorHub (§5.4), what is collected (§1 table), why, who it's shared with (§3.2 table), "we don't sell your data or show ads", children's information (§4), retention, security measures in plain words, your rights (access, export, correction, deletion) and how to use them, response time (within 30 days), how changes are announced, and contact.
- [ ] **Terms of Service:** eligibility (§4), account responsibilities, **TutorHub's role: a scheduling and communication tool. It doesn't employ, vet, or background-check tutors, and tutors are independent.** Payments and cancellations are between the tutor and client. Also: acceptable use (links the Community Guidelines), users own their content (with a license to TutorHub to operate the service), termination, disclaimers, limitation of liability, governing law (the operator's state), and contact. U.S. users only at launch.
- [ ] **Refund and Cancellation Policy:** TutorHub is free and processes no payments, so TutorHub doesn't issue refunds. Refund and cancellation terms are set by each tutor and shown on their profile and before booking. Explains how late cancellations are flagged and what to do in a dispute (talk to the tutor first, then report fraud or abuse). States that this page will be updated **before** any paid feature launches.
- [ ] **Cookie Policy** (§5.2).
- [ ] **Community Guidelines:** respectful conduct, no harassment or discrimination, no sharing other people's personal information, no soliciting for anything other than tutoring, **academic integrity** (tutors help students learn; they don't complete graded work for them), special care with minors (communicate with guardians, don't request learners' personal social media or phone numbers), and how to report.
- [ ] **Accessibility Statement:** the target (WCAG 2.2 AA), known issues if any, and how to report a barrier.
- [ ] **About and Contact** (§5.4).

### 5.4 Business details

- [ ] The About page states plainly who operates TutorHub (the D2 operator's name), who built it, the state and country, and how to reach support (`support@<domain>`).
- [ ] The footer of every page and every email shows the operator name and a link to Contact.
- [ ] No home address is published. Marketing emails (none in v1) would legally need a postal address, and a PO box would be used then.
- [ ] Nothing implies TutorHub is a larger company than it is (no "our team", "our offices", or invented company history).

---

## 6. Data rights: export and deletion

**Export**
- [ ] Settings → "Download my data" produces a JSON file with the profile, learners, connections, sessions, payment records, messages in their own conversations, and notification preferences.

**Deletion**
- [ ] Settings → "Delete account" is as easy to find as signup was. One screen explains exactly what happens, then a password confirmation. No retention offers and no confirmshaming.
- [ ] A 14-day grace period follows. Signing in shows "Your account is scheduled for deletion on {date}" with a "Keep my account" button.
- [ ] After 14 days, the scheduled job permanently:
  - deletes the user, tutor profile, learners, availability, invites, notifications, preferences, feed tokens, and blocks;
  - replaces the body of every message the user sent with nothing, shown as "Message deleted";
  - **anonymizes** sessions and payment records the other party still needs for their bookkeeping (the name becomes "Former client" or "Former tutor", and the learner name and notes are removed);
  - writes an audit log entry with the internal id only, no personal data.
- [ ] A guardian can trigger deletion of a teen tutor's account from a link in any guardian email.
- [ ] Deletion requests by email to support (for people who can't sign in) follow a documented process in `docs/OPERATIONS.md`: verify ownership, complete within 30 days, and reply when done.
- [ ] The Privacy Policy states that backups roll off within 30 days, so deleted data fully disappears from backups within that window.

---

## 7. Fair practices (no dark patterns)

- [ ] **No hidden fees.** The price shown before booking equals the amount recorded, every time. A test asserts it.
- [ ] No pre-checked boxes anywhere.
- [ ] Cancelling a session, ending a connection, unsubscribing, and deleting an account are each one clear path, with no trick wording.
- [ ] No fake urgency or scarcity ("Only 2 spots left!", countdown timers). Showing real open times is fine. Turning them into pressure isn't.
- [ ] No nagging. Prompts like "turn on notifications" or "finish your profile" appear at most once per session and can be dismissed.
- [ ] **No fake reviews, testimonials, ratings, or usage numbers**, anywhere, including the landing page, README, demo screenshots, and seed data. Demo data is labeled as demo data.
- [ ] **No unsupported claims.** Copy is checked against DESIGN.md §9. In particular, no "verified", "vetted", "background-checked", "safe", "secure", or "trusted by" claims.
- [ ] The directory ranks tutors by relevance only (subject match, then alphabetically). No paid or undisclosed boosting.

---

## 8. Safety and moderation

- [ ] Messaging only exists between connected users. Connecting requires an invite or an accepted request.
- [ ] Block: the blocked person can't message, request, or book. The connection ends quietly (the blocked person sees "unavailable", not "you were blocked").
- [ ] Report: on any profile, message, or session, with a reason category plus an optional note. A confirmation tells the reporter what happens next.
- [ ] Admin reports queue: shows the reported item and enough context to decide. Admin access to message contents is limited to reported conversations and is logged in `audit_log`.
- [ ] Admin actions: dismiss, warn (by email), deactivate the account, or delete the content.
- [ ] Location safety: tutors share city and region only. In-person session locations are entered per session and are visible only to the two parties.
- [ ] A "Safety tips" section in the Community Guidelines covers meeting in public places for in-person sessions with new clients, keeping communication on TutorHub, and guardians being present for sessions with minors.

---

## 9. Accessibility (WCAG 2.2 AA)

- [ ] All color pairs pass contrast (DESIGN.md §2.3), verified automatically.
- [ ] Status and meaning are never shown by color alone.
- [ ] Every image has alt text (`alt=""` for decorative images). Icon-only buttons have `aria-label`. Decorative icons have `aria-hidden="true"`.
- [ ] Full keyboard support: logical tab order, a visible focus ring on everything, a "Skip to content" link, Escape closes dialogs, and arrow keys work in segmented controls, the calendar, and menus.
- [ ] Semantic HTML: one `<h1>` per page, ordered headings, landmarks (`header`, `nav`, `main`, `footer`), and real `<button>` and `<a>` elements (no clickable `div`s).
- [ ] Forms: visible labels, `autocomplete` attributes (`email`, `current-password`, `new-password`, `given-name`, `family-name`), errors announced and linked to fields, and nothing that relies on placeholder text.
- [ ] Zoom: no `user-scalable=no`. Layout works at 200% zoom and at 320px width without horizontal scrolling.
- [ ] Touch targets of at least 44 × 44px.
- [ ] `prefers-reduced-motion` and `prefers-reduced-transparency` are respected.
- [ ] Unique, descriptive `<title>` on every page. `<html lang="en">`.
- [ ] No time limits on forms. Toasts don't hold essential information that disappears.
- [ ] CI runs axe-core on every page with zero violations allowed. A manual VoiceOver and keyboard pass happens in Phase 7.

---

## 10. Email rules

- [ ] Emails are sent from `TutorHub <notifications@<domain>>` with reply-to `support@<domain>`. SPF, DKIM, and DMARC are configured.
- [ ] Security emails (verification, password reset, password or email changed, guardian confirmation, deletion notices) always send, and say why they can't be turned off.
- [ ] Every other email type can be turned off individually in Settings → Email, and has a one-click unsubscribe (`List-Unsubscribe` plus `List-Unsubscribe-Post: List-Unsubscribe=One-Click`) and a visible "Unsubscribe" or "Manage email preferences" link in the footer that works without signing in.
- [ ] Every email has a plain-text version and readable light and dark rendering. No images are required to understand it, and there are no tracking pixels.
- [ ] Email footers name the operator (§5.4) and why the recipient is getting the email ("You're receiving this because you have a TutorHub account" or "...because {tutor} invited you").
