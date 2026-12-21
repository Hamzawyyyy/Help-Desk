# Agile Process – CampusHub

This folder documents how the CampusHub team worked with Scrum (issue #77).

| Document | What it contains |
|---|---|
| [milestones.md](milestones.md) | Phase milestones, sprint plan, sprint goals and the pull requests delivered in each sprint |
| [meeting-notes.md](meeting-notes.md) | Notes of every Scrum meeting (Tuesday lab sessions) |
| [retrospectives.md](retrospectives.md) | What went well, what to improve and the actions taken, per phase |

## Team and Scrum roles

| Member | Role in the project | Scrum role |
|---|---|---|
| Loujina (Member 1) | Frontend, portal, notifications, reports | Developer |
| Jomana (Member 2) | Accounts, profiles, departments, teams, deployment config, SRS | Team Leader / Scrum Master |
| Hamza (Member 3) | Repository owner; core tickets, attachments, search | Product Owner / reviewer (reviews and merges every PR) |
| Fatma (Member 4) | Ticket workflow, SLA, notes, rating and reopening | Developer |
| Habiba (Member 5) | Booking, migrations, CI/CD, integration tests | Developer |

## How we work

- **Sprint length:** one week, from one Tuesday lab session to the next.
- **Scrum meeting:** every Tuesday lab session. In each meeting we review what was
  merged since the last meeting (sprint review), agree the goal and the issues for the
  next week (sprint planning) and raise blockers.
- **Product backlog:** GitHub Issues, with labels (`enhancement`, `bug`, `documentation`).
- **Scrum board:** the GitHub Project board with the columns Todo → In Progress → Done.
- **Milestones:** GitHub Milestones "Phase 1" and "Phase 2"; the sprint of each issue
  is shown on the board and in [milestones.md](milestones.md).

## Definition of Done

An issue is **Done** only when:

1. the work is on its own branch (`feature/...`, `fix/...` or `docs/...`);
2. it has automated tests (for code) and the whole test suite passes locally;
3. a pull request is opened that references the issue;
4. the **Python Tests** GitHub Actions check is green;
5. Hamza has reviewed it, and requested changes are fixed;
6. it is merged into `main` and the issue is closed and moved to **Done** on the board.
