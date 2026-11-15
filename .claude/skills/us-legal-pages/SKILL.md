---
name: us-legal-pages
description: Draft or review Tutivo's plain-English legal pages (Privacy Policy, Terms of Service, Refund and Cancellation Policy, Community Guidelines, Accessibility Statement, About and Contact) for a small free US app used by teens, parents, and tutors. Use when writing or changing anything in content/legal/, when a feature changes what data is collected or who it is shared with, or when checking the pages against COPPA, US state privacy and minors' laws, FERPA, CAN-SPAM, or card-payment rules.
---

# US legal pages for Tutivo

These pages are drafts written by an AI from the app's real behavior. They are **not legal advice**. The operator (PLAN.md D2) approves them, and a lawyer should review them before Stripe goes live. Say this in the PR every time.

## Source of truth, in order

1. `docs/TRUST_AND_SAFETY.md` §1 (data inventory), §3.2 (third parties), §4 (minors), §5 (consent, cookies, legal pages, business details), §6 (data rights), §8 (safety). Each page must cover every item listed there. If the docs and this skill disagree, the docs win; tell the owner.
2. The code. Every claim must match what the app actually does. Check models (`app/models/`), `app/services/data_rights.py`, `app/config.py`, the cookie table, and the jobs. Never describe a feature that doesn't exist yet as if it does; say "when autopay is turned on" or leave it out.
3. Current law. Laws below change often. Before finalizing, run a quick WebSearch on anything marked (verify), and note the date checked in the PR.

## Workflow

1. Build a claim list: for each page, list every factual sentence ("we keep server logs 30 days") and the file or doc line that proves it.
2. Draft in `content/legal/<page>.md` with front matter: `title`, `version`, `effective`. Plain English, short sentences, second person ("you"), headings a reader can scan. Follow DESIGN.md §9 copy rules: no em dashes, no emojis, no banned words.
3. Run the checklist below.
4. Add or update a test that compares the Privacy Policy against the data inventory (fields, third parties, cookies) so drift fails CI.
5. In the PR, list open questions for the operator (state for governing law, operator name, support address).

## Checklist of outside rules

**COPPA (children under 13)** (verify: FTC amended the COPPA Rule in 2025)
- Tutivo's design: no accounts for under 13, a neutral age screen, and learners are first name plus grade, entered by a parent. Say plainly that Tutivo doesn't knowingly collect personal information from children under 13, and what happens if it learns it did (delete it, contact the parent).
- Don't add anything that lets a child under 13 type into the app (messages, profiles). That would trigger COPPA's parental consent duties.

**Teens 13 to 17** (verify: state laws such as Connecticut's and Maryland's minors' privacy and design codes; California's Age-Appropriate Design Code has been in court)
- Describe the teen protections in plain words (no public search for teen tutors, no targeted ads, no selling data, safety tips).
- Explain how a parent can ask to delete a teen's account (TRUST_AND_SAFETY.md §6).

**State consumer privacy laws (CCPA/CPRA and similar)** (verify: thresholds)
- A small free app is probably below the thresholds, but give everyone the same rights anyway: access, download, correct, delete, and the 30-day response time. Say "we don't sell or share your personal information for advertising". Don't claim the app is "CCPA compliant".

**FERPA (school records)**
- FERPA covers schools. Tutivo is not a school. If a teacher-sponsored program (4i) uses it, say the program is organized by the teacher, and don't imply Tutivo holds school records. Flag for the operator if a school signs anything.

**CAN-SPAM and email**
- Account emails are transactional. If marketing email is ever added, it needs an unsubscribe and a postal address (PO box). Don't promise marketing email.

**Payments (when autopay exists)**
- Stripe processes cards; Tutivo never sees card numbers. Explain the 24-hour notice, how to flag a charge, refunds set by the tutor, and disputes through the card issuer. Don't describe autopay as live until it is.

**Accessibility**
- Target WCAG 2.2 AA. List known issues honestly. Give a way to report a barrier and a response time.

**Terms basics**
- Tutivo's role: a scheduling and communication tool. It doesn't employ, vet, or background-check tutors. Never use "verified", "vetted", "safe", or "background-checked".
- Eligibility, acceptable use (link the Community Guidelines), users own their content plus a license to run the service, termination, disclaimers, limitation of liability, governing law (the operator's state; leave a placeholder if unknown), US users only at launch, how changes are announced (email plus re-accept for material changes).

## Never

- Copy another company's policy text.
- Invent facts: an address, a company type, a lawyer review that hasn't happened, response times the operator hasn't agreed to.
- Publish the operator's home address.
