# Agile Process – CampusHub

This folder contains the team's Scrum planning and retrospective records (issue #77). For the dated GitHub activity record and the board's actual iteration ranges, see [Scrum evidence and project tracking](../scrum.md). The lab-planning windows in these documents are separate from the recorded board iterations.

| Document | What it contains |
|---|---|
| [milestones.md](milestones.md) | Phase milestones, sprint plan, sprint goals and the pull requests delivered in each sprint |
| [meeting-notes.md](meeting-notes.md) | Retrospective summaries organized around reported Tuesday lab checkpoints |
| [retrospectives.md](retrospectives.md) | What went well, what to improve and the actions taken, per phase |
| [GitHub evidence](../scrum.md) | Dated issue/PR history, board milestones and recorded iteration ranges |

## Team and Scrum roles

| Member | Role in the project | Scrum role |
|---|---|---|
| Loujina (Member 1) | Frontend, portal, notifications, reports | Developer |
| Jomana (Member 2) | Accounts, profiles, departments, teams, deployment config, SRS | Team Leader / Scrum Master |
| Hamza (Member 3) | Repository owner; core tickets, attachments, search | Product Owner / repository reviewer |
| Fatma (Member 4) | Ticket workflow, SLA, notes, rating and reopening | Developer |
| Habiba (Member 5) | Booking, migrations, CI/CD, integration tests | Developer |

## How we work

- **Planning cadence:** one-week lab-based planning windows; the board's historical iteration ranges differ.
- **Scrum checkpoints:** the team's retrospective notes follow the Tuesday lab planning cadence, summarizing progress, next goals and blockers.
- **Product backlog:** GitHub Issues, with labels (`enhancement`, `bug`, `documentation`).
- **Scrum board:** the GitHub Project board with the columns Todo → In Progress → Done.
- **Milestones:** GitHub Milestones "Phase 1" and "Phase 2". Phase 1 board iterations and the consolidated Phase 2 milestone are documented in [milestones.md](milestones.md) and the [GitHub evidence record](../scrum.md).

## Definition of Done

An issue is **Done** only when:

1. the work is on its own branch (`feature/...`, `fix/...` or `docs/...`);
2. it has automated tests (for code) and the whole test suite passes locally;
3. a pull request is opened that references the issue;
4. the **Python Tests** GitHub Actions check is green;
5. Hamza has reviewed it, and requested changes are fixed;
6. it is merged into `main` and the issue is closed and moved to **Done** on the board.
