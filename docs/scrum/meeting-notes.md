# Scrum Meeting Notes – CampusHub

These team-provided retrospective notes were compiled for submission on 21 December 2026 and organized around the reported Tuesday lab schedule. They are not contemporaneous minutes or independently verified attendance records. GitHub merge dates and actual board iterations are recorded in [Scrum evidence and project tracking](../scrum.md).

The planned review format has three parts:

1. **Sprint review** – what was finished and merged since the last meeting;
2. **Sprint planning** – the goal and the issues for the next week, and who takes each one;
3. **Blockers** – problems that stop someone, and who helps.

The progress lists reference merged pull requests on GitHub; lab-planning checkpoints and repository timestamps are distinct.


---

## Meeting 1 – Tuesday 3 November 2026 (start of Sprint 1)

**Team:** Jomana, Loujina, Hamza, Fatma, Habiba (individual attendance not independently recorded)

**Sprint review**
- Repository created and project foundation merged (#1): Flask app structure,
  requirements, `.gitignore`.

**Sprint planning – Sprint 1 goal: project foundation and plan**
- Agree on the project idea, the five feature areas and one folder per member.
- Agree on the Git workflow: one branch and one pull request per feature, Hamza reviews and merges.
- Create the first issues and the Project board.

**Decisions**
- Project idea, the five feature areas and one folder per member agreed.
- Git workflow agreed: one branch and one pull request per feature, merged by Hamza after review.
- Because our timetables and lab slots are different, we agreed to coordinate online between labs.

---

## Meeting 2 – Tuesday 10 November 2026 (Sprint 1 review, Sprint 2 planning)

**Team:** Jomana, Loujina, Hamza, Fatma, Habiba (individual attendance not independently recorded)

**Sprint review**
- Foundation in place on `main`.

**Sprint planning – Sprint 2 goal: accounts and ticket creation**
- User registration, login and logout with secure passwords.
- Creating and viewing tickets.

**Decisions / blockers**
- Authentication and ticket creation planned as the first features, because every other feature depends on them.

---

## Meeting 3 – Tuesday 17 November 2026 (Sprint 2 review, Sprint 3 planning)

**Team:** Jomana, Loujina, Hamza, Fatma, Habiba (individual attendance not independently recorded)

**Sprint review**
- #4 user authentication and #5 ticket creation merged (Hamza).

**Sprint planning – Sprint 3 goal: edit, assign and integrate**
- Ticket editing and assignment.
- Prepare the shared contract (User model, roles, CSRF) so every member can start their Phase 1 feature.
- Each member chooses their Phase 1 features.

**Decisions / blockers**
- Each member chose their Phase 1 features and their folder (`app/memberN_*`, `tests/memberN_*`).

---

## No lab – week of 21 – 26 November 2026

There were no labs in the week after the midterms (course announcement).
Work continued without a meeting; merged that week: #9, #11 and the first member
features (#13, #15, #16, #18, #21, #22, #25, #26).

---

## Meeting 4 – Tuesday 1 December 2026 (Phase 1 discussion, Sprints 3–4 review, Sprint 5 planning)

**Team:** Jomana, Loujina, Hamza, Fatma, Habiba (individual attendance not independently recorded)

**Sprint review – Phase 1 delivered**
- Jomana: #13 role management, #15 demo accounts, #29 README fixes, #32 my assigned tickets.
- Fatma: #16 status changes and history, #18 comments.
- Loujina: #21 frontend layout, #22 dashboard.
- Habiba: #25 testing and CI, #26 integration tests.
- Hamza: #7 edit and assign, #9 integration fix, #11 and #30 Phase 1 documents.

**Feedback from the Phase 1 discussion**
- The TA said the project was too simple and needed a proper deployment.
- He suggested that every member adds 2–3 more features and expands the system.

**Sprint planning – Sprint 5 goal: Phase 2 features (turn HelpDesk into CampusHub)**
- Jomana: campus profiles and departments, password reset and account controls, technician teams.
- Fatma: SLA deadlines and escalation, internal notes, rating and reopening.
- Loujina: CampusHub portal, notifications, reports.
- Habiba: database migrations, room booking (next sprint).
- Hamza: review and merge; core ticket changes for departments and locations.

**Decisions / blockers**
- Following the TA's feedback, the project was expanded from a simple help desk into **CampusHub**, a campus services portal, and every member planned 2–3 more features.
- A proper live deployment was added to the plan.

---

## Meeting 5 – Tuesday 8 December 2026 (Sprint 5 review, Sprint 6 planning)

**Team:** Jomana, Loujina, Hamza, Fatma, Habiba (individual attendance not independently recorded)

**Sprint review**
- Jomana: #34 campus profiles, #36 password reset and account controls, #38 technician teams.
- Fatma: #40 SLA and escalation, #42 internal notes, #44 rating and reopening.
- Loujina: #46 CampusHub portal, #48 notifications, #50 reports.

**Sprint planning – Sprint 6 goal: platform features, core ticket features and CI/CD**
- Habiba: migrations, room booking, booking approval, automatic deployment after tests pass.
- Hamza: ticket departments and locations, request types, search and filters, attachments.
- Jomana and Loujina: small improvements (department details, Create ticket on the home page, show/hide password).

**Decisions / blockers**
- Blocker: some pull requests waited for others to be opened, reviewed and merged before the next one could build on them. We agreed to post in the group as soon as a PR is ready, so it is reviewed quickly.

---

## Meeting 6 – Tuesday 15 December 2026 (Sprint 6 review, Sprint 7 planning)

**Team:** Jomana, Loujina, Hamza, Fatma, Habiba (individual attendance not independently recorded)

**Sprint review**
- Habiba: #52 migrations, #54 room booking, #56 booking approval, #58 CI/CD deploy hook, #63 deploy test fix.
- Jomana: #60 department details. Loujina: #64 Create ticket on the home page, #66 show/hide password.
- Hamza: #68 departments and locations, #70 request types, #72 search and filters, #74 attachments.
- All core features finished; the last feature CI reported 486 passing tests in GitHub Actions.

**Sprint planning – Sprint 7 goal: documentation, deployment and discussion readiness**
- Live deployment using the GitHub Student Developer Pack (#78).
- SRS (#75) – Jomana. UML diagrams (#76) – Fatma, Habiba, Hamza.
- Scrum records (#77) – Loujina. README update and demo accounts – Hamza.
- Everyone tests their own features on the live site (#79).

**Decisions / blockers**
- Blocker: it was hard to find times when everyone was free, because of different schedules and lab slots, so final checks were coordinated online.
- Agreed to check together that every member's work is merged and complete before the discussion.

---

## Sprint 7 progress (between meetings)

- Azure for Students rejected the university e-mail domain and Heroku needs a credit
  card, so the team deployed on **Railway** instead (Hamza), with automatic deployment
  after CI and a persistent volume for the database.
- Railway startup configured by Hamza with Gunicorn and automatic migrations; Jomana's #80 pins the production Gunicorn dependency and protects the existing dashboard startup command.
- SRS merged (#81); UML diagrams merged (#82 Fatma, #83 Habiba, #84 Hamza, with the README update);
  Scrum records opened as a pull request.

---

## Phase 2 discussion — future record (date to be confirmed)

**Attendees:** record after discussion

**Sprint review – Phase 2 delivered:** to be filled in after the discussion

**Feedback from the discussion:** to be filled in after the discussion
