# TutorHub: instructions for AI coding sessions

TutorHub started as a CS50 final project (Flask + SQLite) and is being rebuilt into a real product for independent tutors and their clients. The owner is a student who is new to programming tools (terminal, Git, GitHub, editors). They make the product decisions. You do the building and explain it.

## Read these first

- `docs/PLAN.md`: the master plan, phases, owner decisions, known bugs.
- `docs/DESIGN.md`: the design system and copy rules. Binding for all UI.
- `docs/TRUST_AND_SAFETY.md`: security, privacy, minors, legal pages, accessibility. Binding.

**`docs/PLAN.md` §0 (Strategy) decides what gets built and in what order.** Work only on Milestone A tasks until the owner says the pilot has passed its checkpoint. Find the first phase with unchecked Milestone A tasks and work on that phase only.

The product name is **Tutivo** (`APP_NAME`). The repo and folder are still called `tutorhub`.

## Teaching the owner (as important as the code)

The owner needs to understand this project well enough to explain and defend it without help. At the end of every phase:

- Walk through what was built, file by file, in plain language (10 minutes of reading at most).
- Ask the owner 3 to 5 questions about how it works and wait for their answers in their own words. Correct gently.
- Give one small hands-on task the owner does themselves (run a command, read a function and say what it does, make a one-line change and commit it).
- Add the phase's key ideas to `docs/LEARNING_LOG.md`.

The owner is open about using AI tools. Never write anything (README, commit history, About page) that claims or implies the owner wrote code they didn't. Keep the co-author lines on commits.

## How to work with the owner

- Explain in plain language. Define any technical term the first time you use it. Keep explanations short.
- Never ask the owner to edit code or files by hand. Do it yourself.
- If the owner must run something interactive (a login, for example), tell them to type `! <command>` in the prompt.
- **Ask before:** installing system software, signing up for or paying for any service, buying anything, making the repo public, deleting anything outside this repo, or changing a decision in PLAN.md §1.
- At the end of each phase, give a short summary written for a non-programmer: what changed, why it matters, what to check, and 3 to 5 points they should understand well enough to explain the project themselves (for example in a college interview).
- Show screenshots of any UI you build (mobile and desktop, light and dark).

## Git workflow

- One branch per phase (`phase-1-foundation`, and so on), one pull request per phase. Never commit directly to `main` after Phase 0.
- Small, meaningful commits with clear messages.
- Tick the checkboxes in `docs/PLAN.md` and `docs/TRUST_AND_SAFETY.md` in the same PR that does the work.
- Run lint and tests before every commit. CI must pass before you ask the owner to merge.
- The GitHub CLI is at `/opt/homebrew/bin/gh`. It may not be on `PATH`, so use the full path.
- Repo: `Shaan0215/tutorhub` (private until Phase 9).

## Never

- Commit `tutorhub.db`, `.env`, real user data, or any secret. Don't migrate the old `tutorhub.db` (it holds CS50 test accounts). Leave it untouched.
- Add a dependency, third-party service, script, font, or CDN without noting it in the PR (what it is, why, its license, and whether it touches user data) and updating TRUST_AND_SAFETY.md §3.2 if it does.
- Write fake testimonials, ratings, usage numbers, or claims like "verified" or "background-checked", even as placeholders.
- Use em dashes, emojis, or the banned words in DESIGN.md §9 in any user-facing text, including the README.
- Deviate from DESIGN.md or TRUST_AND_SAFETY.md silently. Propose a change instead.

## Commands (fill in during Phase 0)

- Set up and run locally: `scripts/dev.sh`
- Tests: `pytest`
- Lint and format: `ruff check . && ruff format .`
- Build CSS: (Phase 3)
