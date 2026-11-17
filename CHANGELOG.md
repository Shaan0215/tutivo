# Changelog

Notable changes to Tutivo, newest first. During the pilot, each weekly fix is noted here.

## Unreleased

- Makeover, stage A (the frame). Inside the app, the footer is one quiet line with the legal pages folded under "Legal and policies". The cookie notice sits on the tab bar on phones and in a small corner card on bigger screens, so it no longer floats over buttons. Phones show the Tutivo name in the top bar instead of repeating the page title. The sidebar is in three groups (your day, your work, you), and Home and Messages show a small yellow count when something is waiting. Section headings are plain sentence case, and finished checklist items use ink instead of green.
- Tutivo's own look. One typeface with a voice (Bricolage Grotesque, open-licensed and served from this site), a palette of ink, paper, cobalt, and one yellow highlighter, and a highlighter stroke that marks the name, where you are, and one line of the landing headline. Cards lost their outlines, the sidebar's colored tiles are gone, and the next session is the one cobalt card on each home screen. The landing page's hero button says "Open Tutivo" when you're already signed in.
- Fixed: signing out (and deleting an account) now also forgets "Keep me signed in". Before, the 30-day cookie stayed, so the next visit signed the same person back in.
- Design refresh, modeled on apple.com and a24films.com: light is now the default theme. Every button presses in and springs back, pages slide into each other (Back slides the other way), the sidebar and tab bar markers glide to where you went, dialogs and toasts rise and settle, totals count up, and the sidebar has colored icon tiles. The landing page has very large type and colored bands. Reduced-motion settings turn all of it off.
- Phase 7 quality pass: a real landing page with product screenshots, two security fixes (a sign-in redirect trick and calendar-file line breaks), one-line cleanup for names and other short fields, accessibility checks on every page, tap counts and a keyboard-only booking test in CI, a speed script, and a copy-rules test.
- The operator approved the legal pages (version 1). The draft notes are gone, and new signups record Terms version 1.
- Phase 6c: draft legal and info pages (Privacy, Terms, Refunds, Community Guidelines with safety tips, Accessibility, Cookies, About, Contact) written as Markdown files, links to all of them in every footer, a contact line on every email, and a test that checks every stored column against the Privacy Policy.
- Phase 6b: the admin area (reports queue with operator-only urgent reports, user lookup, deactivate and reactivate, deletions log, feedback) and a metrics page with weekly snapshots and a CSV download.
- Phase 6a: Download my data, Delete my account (with a 14-day grace period), a Send feedback link on every page, the cookie notice, and the Cookie Policy.
- Phase 4g: manual payments (payment due after each paid session, pay links with the amount filled in, I've paid, Received, reminders), fixed prices, balances per client, and an Earnings page. Volunteer tutors see hours, never money.
- Phase 4f: messages between connected people that update live, with unread counts, report (with urgent reports sent to the operator), and block.
- Phase 4e: home screens (a tutor dashboard with one-tap confirm and complete, and a student and parent home with the next session and recent summaries) and week and month calendar views.
- Phase 4d: booking from open times in three taps, the session page (confirm, decline, cancel with late-cancel, complete, no-show, summary, topics, meeting link or place), reschedule proposals, Add to Calendar, session emails, and a Sessions list.
- Phase 4c: open times for tutors (weekly hours with one-tap quick starts, days off, minimum notice, and a break between sessions) with a preview of what clients will see.
- Phase 4b: invite links that connect instantly, tutor search by subject, city, or ZIP, connection requests with accept and decline, client and tutor lists, private notes, ending a connection, and learners for parents.
- Phase 4a: guided tutor setup, public tutor profiles at /t/<name>, subjects, cancellation policy, and profile photos for every account. Staging is deferred; `scripts/dev.sh --lan` lets phones on the same Wi-Fi try the app.
- Phase 3: the design system (light and dark), components, app layout with sidebar and tab bar, restyled sign-up, sign-in, and settings screens, an Appearance setting, and automatic accessibility checks.
- Phase 2: sign up with the age screen and consent, email confirmation, sign in and out, password reset, account settings, sign out everywhere, rate limits, and security headers.
- Phase 1: new app structure, database models and migrations, time zone and money helpers, console mailer, scheduled jobs command, demo data. The CS50 code is retired (tagged `cs50-original`).
- Phase 0: project setup, tests, and continuous integration.
