# UX tests

Results of hallway tests and five-second tests (DESIGN.md §11.2), and the §11.1 targets as measured.

For each test, record: date, flow, tester role (tutor, student, or parent), device, time taken, every pause, wrong tap, or question, and what was changed in response.

## Flows (written before building, DESIGN.md §11.2)

### 4a: Tutor setup (target: under 3 minutes on a phone)

A new tutor confirms their email and lands on setup. Every step has "Skip for now", and setup picks up where they left off.

1. **What do you tutor?** One subject box (suggestions as you type) and an optional level. "Add another subject" adds a row. Tap **Next**.
2. **Where do you tutor?** "Online" is already on. "In person" is off (for 13 to 17 year olds, turning it on shows safety tips). City, state, and ZIP are optional for online-only tutors. Tap **Next**.
3. **How do clients pay you?** Three choices: Free (volunteer), I collect payment myself (Venmo, Zelle, cash), and Autopay (shown as "Coming soon" with the reason). Choosing "I collect payment myself" shows the hourly rate box. Tap **Next**.
4. **Your profile.** Optional headline and photo. Tap **Finish**. This lands on the tutor's profile page with their link ready to copy.

Shortest path: type one subject, then 1 tap (Next), 1 tap (Next), 2 taps (choose Free, Next), 1 tap (Finish). That's **5 taps plus one word typed**. No step asks for anything the app can work out (time zone and name are already known).

Hallway test: *not yet run.* (Owner task: watch a tutor do this on their phone with `scripts/dev.sh --lan`.)

### 4b: Invite link to a connected tutor (target: under 60 seconds)

A tutor copies their invite link (Clients page) and texts it to a student.

1. The student opens the link. The page shows the tutor's name, photo or initials, and subjects, with one button: **Sign up to connect**. Tap.
2. **Create your account:** "Student" or "Parent or guardian" (tutor isn't offered on an invite) plus birth month and year. 3 taps, then **Next**.
3. **Your details:** name, email, password, and the agree box. Type, tap the box, tap **Create account**.
4. The account is created and **already connected** to the tutor. The check-email page says so, and the confirm link signs them in.

Taps: 1 + 4 + 2 = **7 taps plus typing name, email, and password**. Nothing is asked twice. A student who already has an account signs in and taps **Connect** (2 taps).

### 4b: Find a tutor and send a request

1. **Find** tab: subject, city, or ZIP code, then **Search**.
2. Tap a tutor to open their profile, then **Request to connect**. A student aged 13 to 17 sees a short safety note first, with the same button.
3. The request appears on the tutor's **Clients** page with **Accept** and **Decline**: one tap.

### 4b: Parent adds a learner

**Learners** tab, then first name, grade, optional notes, then **Add learner**. One screen.

Hallway test: *not yet run.* (Owner task: a student goes from the invite link to connected in under 60 seconds.)

### 4c: Tutor sets open times (target: under 2 minutes)

**Open times** tab (also on the tutor's "Finish your profile" checklist).

1. **Quick start:** one tap adds a common week. Choices: "Weekdays after school, 3:30 to 6:00 PM", "Weekday evenings, 6:00 to 9:00 PM", or "Weekend mornings, 9:00 AM to 12:00 PM".
2. **Or add hours:** tap the days (Mon to Sun toggles), type a start and an end ("4pm", "4:00 PM", and "16:00" all work), then tap **Add hours**.
3. Each day lists its hours, with **Remove** next to each.
4. **Booking rules** (already filled with sensible defaults): minimum notice and a break between sessions. Change them only if needed.
5. **Days off:** pick a first and last date, then tap **Block these days**.
6. A preview below shows the next open times clients will see, so the tutor can check the result without guessing.

Shortest path for a normal week: **1 tap** (a quick start). A custom week (Mon to Thu, 4 to 7 PM) takes 4 day taps, 2 times typed, and 1 tap: **5 taps plus 2 times**.

Hallway test: *not yet run.*

### 4d: Book a session (target: 4 taps or fewer from home)

Home for students and parents is **Your tutors** (the dashboard arrives in 4e).

1. Tap **Book** next to the tutor. The tutor's open times for the next two weeks appear, grouped by day. The length (30, 45, 60, or 90 minutes) starts at whatever was used last time, or 60. Times already taken, too soon, or on days off never appear (DESIGN.md §11.1 rule 5).
2. Tap a time. The review screen shows everything prefilled from last time: subject, length, learner (for parents), online or in person, plus the **full price** and the tutor's cancellation policy. "Topics to cover" is optional.
3. Tap **Request session**, or **Book session** if the tutor has auto-confirm on.

Taps: **3** (Book, a time, Request). Changing the length or subject adds one tap each.

**Tutor confirms:** the request email links straight to the session page, where **Confirm** is the main button: 1 tap. (The dashboard's one-tap confirm comes in 4e.)

**After the session:** the tutor's session page shows **Mark completed** as the main button: 1 tap. Then an optional summary.

**Reschedule:** on the session page, tap **Propose a new time**, then a time. The other person taps **Accept** or **Decline**.

Hallway test: *not yet run.* (Owner task: a student books a session on their phone with no help.)

### 4e: Home and calendar

**Tutor home** (where tutors land after signing in, once setup is done):

1. **Needs you** at the top, each with its button right there. Session requests have **Confirm** (1 tap) and Decline. Connection requests have **Accept**. Sessions that have ended have **Mark completed** (1 tap). New times proposed by clients have a button to answer.
2. **Next session:** who, when, and a link to it.
3. **Finish your profile** checklist, shown only until everything is done.
4. Your invite link with **Copy link**.

**Student and parent home:** next session, anything waiting on them (a proposed new time), recent summaries from tutors, and their tutors with **Book**.

**Calendar** (Sessions tab, then List, Week, or Month):
- Week: a time grid on wider screens, with sessions as blocks and a red line at the current time. On phones, the same week as a list by day, because 7 columns don't fit at 390px.
- Month: a grid with up to 3 sessions a day, then "+N more". Tapping a day opens that week.
- Previous, Next, and Today buttons.

Taps: tutor confirms a request in **1 tap** from home (target: 1). Marks a session completed in **1 tap** (target: 1).

### 4f: Messages

1. **Messages** tab: conversations, newest first, each with the other person, a preview of the last message, and how many are unread. Below that, connected people you haven't messaged yet, so starting a conversation is 1 tap.
2. Open a conversation: messages with times, newest at the bottom, and a box with **Send**. New messages appear on their own (no refresh) while the page is open and visible.
3. "Message" buttons on a client's page (for tutors) and on each session page jump straight into the conversation.
4. Each message has **Report**, and the conversation has **Block** (TRUST_AND_SAFETY.md §4: report and block are one tap away in every conversation).

Taps: open the tab, tap a conversation, type, then **Send**: **3 taps**.

### 4g: Getting paid (manual mode) and earnings

**Tutor setup (once):** Profile, then Payments: hourly rate, optional fixed prices for 30, 45, and 60 minutes, and how to pay you (Venmo, PayPal, Cash App, Zelle by email, or a note like "Cash at the session"). Payment details are only ever shown to connected clients.

**After a session:**
1. The tutor taps **Mark completed** (1 tap). A payment of the session's price is created as "Payment due".
2. The client sees **Payment due** on Home and on the session, with a **Pay with Venmo** (and so on) button that opens the app with the amount filled in where the service supports it. Then **I've paid** (1 tap, optional).
3. The tutor sees "Marked paid by client" and taps **Received** (1 tap). Or taps **Received** straight away for cash.
4. If nothing arrives, the tutor can tap **Send reminder** (never automatic, at most once a day per payment).

**Earnings** (tutor sidebar, and a summary on Home): this week, this month, this year, and all time, each split into collected and outstanding, plus the list of what's still due, with **Received** on each.

**Free (volunteer) mode:** no prices, balances, or earnings anywhere. Earnings shows **hours** instead.

### 6a: Download my data, delete my account, feedback

- **Download my data:** Settings, then **Download my data**: 1 tap. A JSON file downloads right away.
- **Delete my account** (TRUST_AND_SAFETY.md §6): Settings, then **Delete account**. One screen says exactly what happens, then you enter your password and tap **Delete my account**: 2 taps plus the password. That's as easy as signing up. No offers to stay, and no guilt-trip wording.
- **Changed your mind?** Sign in within 14 days and you'll see "Your account is scheduled for deletion on {date}" with **Keep my account**: 1 tap.
- **Send feedback:** a link in the footer of every page and in the app's sidebar opens a single text box.
- **Cookie notice:** a small bar at the bottom on your first visit with one **OK** button. It doesn't block the page.

### 6b: Admin (the operator)

The admin account is created only from the command line (`flask create-admin`) and lands on **Admin**:

1. **Reports.** Open reports, newest first, urgent ones marked. Tap one to see what was reported, with just enough context to decide (the reported message plus a few around it, the session, or the profile). Then one of four actions: **Dismiss**, **Warn** (sends an email), **Deactivate account**, or **Remove message**. Every look at message content, and every action, is written to the audit log.
2. **Urgent reports** (sexual content, threats, self-harm, minor safety, or adult and teen) can only be opened by the operator's own admin account (the one whose email is `OPERATOR_EMAIL`), so the owner never reviews them alone (TRUST_AND_SAFETY.md §8).
3. **Users:** search by email, then deactivate or reactivate. Admins never see passwords or messages here.
4. **Deletions:** accounts waiting to be deleted, and the log of finished deletions (internal ids only).
5. **Feedback:** what people sent with "Send feedback".
6. **Metrics:** the numbers from PLAN.md Phase 6, a weekly snapshot saved by the scheduled job, and a CSV download.

### Makeover B: Home as a planner, Sessions as a timetable

Nothing moves further away. Checked against the tap-count tests in `tests/browser/test_ux_targets.py`, which pass unchanged.

1. Tutor confirms a request: Home, "Confirm" in Needs you. **1 tap** (unchanged).
2. Tutor marks a session completed: Home, "Mark completed" in Needs you. **1 tap** (unchanged).
3. Client books: Home, "Book" next to the tutor, an open time, "Request session". **3 taps** (unchanged).
4. Open a later session: Home, its row in "Coming up". **1 tap** (before: "See all upcoming", then the row, 2 taps).
5. Switch Sessions between upcoming, past, week, and month: **1 tap** on the one switch (before: up to 2, "List" then "Past").
6. Tutor with nothing booked: Sessions shows their open times for the week, and "Share your invite link" goes straight to it on Home. **1 tap**.
7. Client with nothing booked: Sessions shows their tutors with Book buttons. Booking from there is **3 taps**, the same as from Home.

## §11.1 targets as measured (Phase 7, 2026-11-15)

Measured by `tests/browser/test_ux_targets.py`, which does each task in a real browser and counts every tap. These run in CI, so a change that adds a tap fails the build. Machine time isn't human time: the "under N minutes" targets still need the hallway tests below.

| Target | Goal | Measured | Status |
|---|---|---|---|
| Invite link to the booking screen | under 60 seconds | 9 taps (7 to sign up, 1 on the email link, 1 on **Book**) plus typing name, email, and password | Taps as designed. Time: needs a hallway test. |
| Book with a connected tutor, from home | 4 taps or fewer | **3 taps** (Book, a time, Request session) | Met |
| Tutor sets weekly open times the first time | under 2 minutes | **1 tap** for a common week (quick start) | Met for a normal week. Time for a custom week: hallway test. |
| Tutor confirms a request | 1 tap from the dashboard | **1 tap** | Met |
| Tutor marks a session completed | 1 tap | **1 tap** from the dashboard | Met |
| Client turns on autopay | one screen plus Stripe's page | Not built yet (Phase 4h) | Waiting on Stripe |

**Keyboard only:** signing in and booking a session work with Tab and Enter alone, a "Skip to content" link comes first, and every focused control shows a visible ring (`test_book_a_session_with_only_the_keyboard`).

**Speed** (`scripts/perf_check.py`: a phone-size Chromium with the CPU slowed 4x and a "slow 4G" connection):

| Page | First content | Largest content | Layout shift | Blocking time | Downloaded | Server answer |
|---|---|---|---|---|---|---|
| Landing (`/`) | 1.0 s | 1.0 s | 0 | 0 ms | 175 KB, 7 files | 2 ms |
| Sign up | 0.8 s | 0.8 s | 0 | 0 ms | 117 KB | 2 ms |
| Tutor profile | 0.7 s | 0.7 s | 0 | 0 ms | 113 KB | 2 ms |
| Tutor home | 0.7 s | 0.7 s | 0 | 0 ms | 122 KB | 3 ms |
| Week calendar | 0.7 s | 0.7 s | 0 | 0 ms | 131 KB | 3 ms |
| Student home | 0.7 s | 0.7 s | 0 | 0 ms | 119 KB | 3 ms |
| Booking times | 0.7 s | 0.7 s | 0 | 0 ms | 133 KB | 4 ms |

All are well inside Lighthouse's "good" lines (first content under 1.8 s, largest under 2.5 s, shift under 0.1, blocking under 200 ms). The Lighthouse score itself hasn't been run yet, because it needs a one-time download the owner hasn't approved.

**Widths:** 14 main pages have no sideways scrolling at 360, 390, 768, 1024, and 1440px (`test_no_sideways_scrolling_at_any_width`). Every page passes axe in light and dark.

**Still for a person to do:** the hallway tests above, and a VoiceOver run of signup and booking (macOS: Command-F5 turns VoiceOver on).
