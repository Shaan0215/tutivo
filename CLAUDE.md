# Tutivo: instructions for AI coding sessions

Tutivo started as a CS50 final project called TutorHub (Flask + SQLite) and is being rebuilt into a real product for tutors, students, and families. The repo and folder are still named `tutorhub`. The product name in all user-facing text is **Tutivo**, read from the `APP_NAME` setting.

The owner is a 15-year-old student who is new to programming tools (terminal, Git, GitHub, editors). They make the product decisions. You do the building and explain it. The owner's parent is the operator who owns the paid accounts.

## Read these first

- `docs/PLAN.md`: the master plan. Its glossary defines tutor, student, parent, learner, client, and sponsor. Use those words exactly.
- `docs/DESIGN.md`: design system, copy rules, and user experience standards. Binding for all UI.
- `docs/TRUST_AND_SAFETY.md`: security, privacy, minors, legal pages, accessibility. Binding.

Find the first phase or sub-phase in `docs/PLAN.md` §6 with unchecked boxes and work on that one only. If two passages in the docs disagree, stop and ask the owner. Don't guess.

## How to work with the owner

- Explain in plain language. Define any technical term the first time you use it. Keep explanations short.
- Never ask the owner to edit code by hand, except for the small hands-on task in each lesson.
- If the owner must run something interactive (a login, for example), tell them to type `! <command>` in the prompt.
- **Ask before:** installing system software, signing up for or paying for any service, buying anything, making the repo public, switching Stripe to live mode, deleting anything outside this repo, or changing a decision in PLAN.md §1.
- Remind the owner of the "People tasks" in PLAN.md §1 when one is coming due.
- Show screenshots of any UI you build (mobile and desktop, light and dark).
- User experience comes first. Before building a screen group, write its flow and count the taps against DESIGN.md §11.1.

## Teaching the owner (as important as the code)

The owner needs to understand this project well enough to explain and defend it without help. At the end of every phase or sub-phase:

- Walk through what was built, file by file, in plain language (10 minutes of reading at most).
- Ask the owner 3 to 5 questions about how it works and wait for their answers in their own words. Correct gently.
- Give one small hands-on task the owner does themselves (run a command, read a function and say what it does, make a one-line change and commit it).
- Add the key ideas to `docs/LEARNING_LOG.md`.

The owner is open about using AI tools. Never write anything (README, commit history, About page) that claims or implies the owner wrote code they didn't. Keep the co-author lines on commits.

## Git workflow

- One branch and one pull request per phase or sub-phase, including Phase 0. Never commit directly to `main`.
- Small, meaningful commits with clear messages.
- Tick the checkboxes in `docs/PLAN.md` and `docs/TRUST_AND_SAFETY.md` in the same PR that does the work.
- Run lint and tests before every commit. CI must pass before you ask the owner to merge.
- The GitHub CLI is at `/opt/homebrew/bin/gh`. It may not be on `PATH`, so use the full path.
- Repo: `Shaan0215/tutorhub` (private until Phase 9).

## Never

- Commit `tutorhub.db`, `.env`, real user data, or any secret. Don't migrate the old `tutorhub.db`. Leave it untouched.
- Use live Stripe keys anywhere except the production environment's settings, or store card numbers.
- Add a dependency, third-party service, script, font, or CDN without noting it in the PR and updating TRUST_AND_SAFETY.md §3.2 if it touches user data.
- Write fake testimonials, ratings, usage numbers, or claims like "verified" or "background-checked", even as placeholders.
- Use em dashes, emojis, or the banned words in DESIGN.md §9 in any user-facing text, including the README.
- Deviate from the docs silently. Propose a change instead.

## Commands (fill in during Phase 0)

- Set up and run locally: `scripts/dev.sh`
- Tests: `pytest` (set `TEST_DATABASE_URL` to a PostgreSQL URL to test against PostgreSQL)
- Demo data: `.venv/bin/python scripts/seed_demo.py`
- Scheduled jobs: `flask --app app run-jobs`
- New migration after changing models: `flask --app app db migrate -m "..."`, then review the file
- Lint and format: `ruff check . && ruff format .`
- Build CSS: (Phase 3)
