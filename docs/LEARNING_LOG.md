# Learning log

The key ideas from each phase, written so the owner can explain the project without help. Newest phase at the bottom.

## Phase 0: Setup and guardrails

- **Python and the virtual environment.** Python 3.13 is installed with Homebrew. `.venv/` is a private folder of packages just for this project, so Tutivo's packages never clash with anything else on the computer. It is gitignored and rebuilt by `scripts/dev.sh`.
- **Pinned dependencies.** `requirements.txt` lists every package the app needs with an exact version (`Flask==3.1.3`). Pinning means every computer, CI, and the server run the same code. `requirements-dev.txt` adds the tools only developers need (pytest, ruff, pip-audit).
- **Settings live outside the code.** `.env.example` lists every setting with a placeholder. Each machine copies it to `.env` and fills in real values. `.env` holds secrets, so Git ignores it.
- **One command to run.** `scripts/dev.sh` sets up everything and starts the app at http://localhost:8000. (Port 5000 is used by AirPlay on Macs.) It uses a fresh database in `instance/dev.db` and never touches the old `tutorhub.db`.
- **Lint, format, test.** `ruff check .` finds likely mistakes. `ruff format .` makes the code layout consistent. `pytest` runs the tests in `tests/`, which check the app starts and its public pages load.
- **Branch, commit, pull request.** A commit is a saved snapshot with a message. A branch is a separate line of commits, so work can happen without changing `main`. A pull request asks to merge a branch into `main` and is where the changes get reviewed.
- **Continuous integration (CI).** GitHub Actions reruns lint, tests, and `pip-audit` (a check for packages with known security problems) on every pull request. Dependabot opens pull requests when a pinned package has an update.
