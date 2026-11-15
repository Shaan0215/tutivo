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
