# Scrum and project tracking — CampusHub

**Team:** five members · **Recorded:** 21 December 2026

This document is a retrospective Scrum record reconstructed from the issue, pull request and milestone history. The dates below are GitHub activity dates (UTC), not claims of dated meetings or attendance. The contributors listed are the members associated with the recorded work. The repository history remains the source of truth. For the team-provided Tuesday lab summaries, planning and retrospectives, see [the Scrum documentation index](scrum/README.md) and [meeting notes](scrum/meeting-notes.md).

## 1. Team and responsibilities

| Member | Area | GitHub |
| --- | --- | --- |
| Loujina (1) | Frontend, portal, notification centre, reports; Scrum documentation | [Loujinaettman](https://github.com/Loujinaettman) |
| Jomana (2) | Team Leader / Scrum Master; authentication, campus profiles, departments, account control, technician teams | [Jomanaamr90](https://github.com/Jomanaamr90) |
| Hamza (3) | Core tickets, campus locations, request types, search and private attachments; repository integration and hosting | [Hamzawyyyy](https://github.com/Hamzawyyyy) |
| Fatma (4) | Ticket workflow, status/history, comments, SLA, notes, rating and reopening | [Fatma2422](https://github.com/Fatma2422) |
| Habiba (5) | Database upgrades, room booking, booking approval, testing and CI/CD | [heshamhabiba277-dot](https://github.com/heshamhabiba277-dot) |

## 2. Backlog, sprint and board structure

- [Project board](https://github.com/users/Hamzawyyyy/projects/1/views/1): Todo, In Progress and Done.
- [Repository milestones](https://github.com/Hamzawyyyy/Help-Desk/milestones): Phase 1 (closed) and Phase 2 (open as of 21 December).
- Historical Phase 1 board iterations include Sprint 1 (1–14 November) and Sprint 2 (15–23 November). Later Phase 1 contributions are shown by their actual completion dates below.
- The planned Phase 2 Sprints 5–8 were consolidated into the **Phase 2** milestone, with the target date of 20 December 2026 retained on GitHub. The individual activity periods in section 4 are retrospective checkpoints, not new board iterations or fabricated sprint commitments.
- At the 21 December board review, there were 77 Done, 1 In Progress and 3 Todo cards (issues and PRs, not unique features). Outstanding cards were deployment #78 (In Progress), Scrum #77, final demo #79 and PR #80 (Todo). At that point the milestone showed 47 of 51 items closed. PRs #84 and #85 were subsequently associated with Phase 2 to reconcile its scope; the live board and milestone provide current counts.

### Working agreement

A backlog item describes the feature and acceptance criteria. Each feature has its own branch, implementation, tests and pull request. Members update their local main with `git pull origin main`, create a feature branch, commit their changes and push that branch. A PR targets main; the team checks the diff, resolves conflicts if present and waits for CI before merging. Items move to Done when their implementation and verification are complete. GitHub author, branch, PR, merge and workflow histories provide the evidence. A merge or green CI alone does not imply independent peer review.

**Definition of Done:** implementation satisfies the linked issue; instructions and tests are updated as needed; automated Python 3.12 and 3.13 checks pass; PR is merged to main; linked feature issue is closed and board status updated. For deployment and submission, live manual checks and required evidence also matter.

## 3. Phase 1 — HelpDesk baseline

| Activity period (2026) | Contributors associated with work | Completed / outcome | Blockers and follow-up |
| --- | --- | --- | --- |
| 1–14 Nov (Sprint 1 board range) | Hamza | Project setup [PR #1](https://github.com/Hamzawyyyy/Help-Desk/pull/1), initial Flask foundation | Establish shared authentication before ticket workflows. |
| 15–23 Nov (Sprint 2 board range) | Hamza | Authentication prerequisite [#4](https://github.com/Hamzawyyyy/Help-Desk/pull/4), ticket creation/viewing [#5](https://github.com/Hamzawyyyy/Help-Desk/pull/5), editing/assignment [#7](https://github.com/Hamzawyyyy/Help-Desk/pull/7), integration/CSRF fix [#9](https://github.com/Hamzawyyyy/Help-Desk/pull/9) | Missing shared auth and malformed CSRF inputs were addressed; remaining team features still needed integration. |
| 26–30 Nov | All five members (see linked individual PRs) | Roles and demo accounts [#13](https://github.com/Hamzawyyyy/Help-Desk/pull/13), [#15](https://github.com/Hamzawyyyy/Help-Desk/pull/15); workflow and comments [#16](https://github.com/Hamzawyyyy/Help-Desk/pull/16), [#18](https://github.com/Hamzawyyyy/Help-Desk/pull/18); layout and dashboard [#21](https://github.com/Hamzawyyyy/Help-Desk/pull/21), [#22](https://github.com/Hamzawyyyy/Help-Desk/pull/22); testing [#25](https://github.com/Hamzawyyyy/Help-Desk/pull/25), [#26](https://github.com/Hamzawyyyy/Help-Desk/pull/26); documentation [#29](https://github.com/Hamzawyyyy/Help-Desk/pull/29), [#30](https://github.com/Hamzawyyyy/Help-Desk/pull/30); assigned tickets [#32](https://github.com/Hamzawyyyy/Help-Desk/pull/32). | Complete integration, align README with implemented features, plan expansion. |

See [Phase 1 handover](phase1.md) and [readiness evidence](phase1-readiness.md) for more detail.

## 4. Phase 2 — CampusHub retrospective Scrum checkpoints

### 6 December — Campus identity foundation

- **Recorded contributors:** Jomana.
- **Goal:** extend HelpDesk accounts into campus profiles and technician teams.
- **Progress and outcome:** campus profiles/departments [#33](https://github.com/Hamzawyyyy/Help-Desk/issues/33) → [#34](https://github.com/Hamzawyyyy/Help-Desk/pull/34); password reset/account control [#35](https://github.com/Hamzawyyyy/Help-Desk/issues/35) → [#36](https://github.com/Hamzawyyyy/Help-Desk/pull/36); technician teams and automatic assignment [#37](https://github.com/Hamzawyyyy/Help-Desk/issues/37) → [#38](https://github.com/Hamzawyyyy/Help-Desk/pull/38).
- **Dependencies/next actions:** reuse departments for portal and request flows; keep role and account rules consistent.

### 7 December — Service workflow and portal

- **Recorded contributors:** Fatma and Loujina.
- **Goal:** make service requests trackable and the portal usable on desktop and phone.
- **Progress and outcome:** SLA escalation [#39](https://github.com/Hamzawyyyy/Help-Desk/issues/39) → [#40](https://github.com/Hamzawyyyy/Help-Desk/pull/40); staff notes [#41](https://github.com/Hamzawyyyy/Help-Desk/issues/41) → [#42](https://github.com/Hamzawyyyy/Help-Desk/pull/42); rating and reopening [#43](https://github.com/Hamzawyyyy/Help-Desk/issues/43) → [#44](https://github.com/Hamzawyyyy/Help-Desk/pull/44). Portal [#45](https://github.com/Hamzawyyyy/Help-Desk/issues/45) → [#46](https://github.com/Hamzawyyyy/Help-Desk/pull/46); notifications [#47](https://github.com/Hamzawyyyy/Help-Desk/issues/47) → [#48](https://github.com/Hamzawyyyy/Help-Desk/pull/48); reports [#49](https://github.com/Hamzawyyyy/Help-Desk/issues/49) → [#50](https://github.com/Hamzawyyyy/Help-Desk/pull/50).
- **Dependencies/next actions:** preserve requester/staff privacy; verify workflow, notifications and reporting together. Schema upgrade work was opened as #51.

### 8–9 December — Booking, database and integration

- **Recorded contributors:** Habiba, Jomana and Loujina.
- **Goal:** ship campus booking and safe schema upgrades, and integrate the new modules.
- **Progress and outcome:** migrations [#51](https://github.com/Hamzawyyyy/Help-Desk/issues/51) → [#52](https://github.com/Hamzawyyyy/Help-Desk/pull/52); room/lab booking [#53](https://github.com/Hamzawyyyy/Help-Desk/issues/53) → [#54](https://github.com/Hamzawyyyy/Help-Desk/pull/54); booking approval/calendar [#55](https://github.com/Hamzawyyyy/Help-Desk/issues/55) → [#56](https://github.com/Hamzawyyyy/Help-Desk/pull/56); integration/CI/CD [#57](https://github.com/Hamzawyyyy/Help-Desk/issues/57) → [#58](https://github.com/Hamzawyyyy/Help-Desk/pull/58); department icons/descriptions [#60](https://github.com/Hamzawyyyy/Help-Desk/pull/60); portal cards [#64](https://github.com/Hamzawyyyy/Help-Desk/pull/64); password visibility [#66](https://github.com/Hamzawyyyy/Help-Desk/pull/66) (9 Dec).
- **Blocker:** deployment test timestamps could expire during a slow test run ([#62](https://github.com/Hamzawyyyy/Help-Desk/issues/62)); fixed in [#63](https://github.com/Hamzawyyyy/Help-Desk/pull/63).
- **Next actions:** apply numbered schema upgrades; reuse the booking room/location structures for tickets; distinguish the optional deploy-hook implementation from the actual hosting service.

### 11–12 December — Ticket expansion and feature completion

- **Recorded contributor:** Hamza.
- **Goal:** connect requests with campus services, improve finding tickets and support private evidence.
- **Progress and outcome:** departments/locations [#67](https://github.com/Hamzawyyyy/Help-Desk/issues/67) → [#68](https://github.com/Hamzawyyyy/Help-Desk/pull/68) and request types [#69](https://github.com/Hamzawyyyy/Help-Desk/issues/69) → [#70](https://github.com/Hamzawyyyy/Help-Desk/pull/70) on 11 Dec; search/sorting/filtering [#71](https://github.com/Hamzawyyyy/Help-Desk/issues/71) → [#72](https://github.com/Hamzawyyyy/Help-Desk/pull/72) and attachments [#73](https://github.com/Hamzawyyyy/Help-Desk/issues/73) → [#74](https://github.com/Hamzawyyyy/Help-Desk/pull/74) on 12 Dec.
- **Dependencies:** existing departments, rooms and numbered migrations; attachment authorization and persistent private storage.
- **Next actions:** final submission backlog opened as #75–79. Last feature CI passed 486 tests on both supported Python versions (see [PR #74](https://github.com/Hamzawyyyy/Help-Desk/pull/74) and its checks).

### 21 December — Final design, operations and submission review

- **Recorded contributors:** Jomana, Fatma, Habiba and Hamza; Scrum documentation assigned to Loujina; team leadership to Jomana.
- **Goal:** make the implementation, diagrams, hosted product and submission evidence consistent.
- **Progress and outcome:** SRS [#81](https://github.com/Hamzawyyyy/Help-Desk/pull/81) closed #75. Use case/activity [#82](https://github.com/Hamzawyyyy/Help-Desk/pull/82), sequence/architecture/component/deployment [#83](https://github.com/Hamzawyyyy/Help-Desk/pull/83) and class/ERD/index [#84](https://github.com/Hamzawyyyy/Help-Desk/pull/84) completed #76. [#85](https://github.com/Hamzawyyyy/Help-Desk/pull/85) corrected an omitted deactivation relationship and optional ticket department wording.
- **Blocker:** the original production-server proposal could override the verified Railway startup command. [PR #80](https://github.com/Hamzawyyyy/Help-Desk/pull/80) was revised to pin Gunicorn and protect the dashboard-controlled startup; both CI checks passed and it merged on 21 December. Production configuration remains controlled by the Railway dashboard.
- **Next actions:** complete deployment documentation and evidence (#78), finish Scrum documentation (#77), and conduct the final demonstration/rehearsal (#79).

## 5. Retrospective

**What worked:** Separate feature branches and linked PRs made individual contributions traceable. Automated CI exposed integration regressions, and shared models and migration tooling supported the CampusHub expansion without replacing the original HelpDesk.

**What could improve:** Record decisions and meeting participation at the time of collaboration; coordinate migration numbers before schema changes; check production settings before proposing deployment changes; keep PR milestones and documentation aligned as the project evolves.

**Actions:** Retain both milestones and the actual board history. Link the final design PRs to Phase 2. Complete the live deployment checklist and keep credentials private. Each member should rehearse their own implementation and explain relevant tests.

## 6. Final task ownership and evidence

| Item | Responsible | Evidence / status at recording |
| --- | --- | --- |
| SRS | Jomana | [#75](https://github.com/Hamzawyyyy/Help-Desk/issues/75), closed |
| UML and design | Fatma, Habiba, Hamza | [#76](https://github.com/Hamzawyyyy/Help-Desk/issues/76), closed; [UML index](uml/README.md) |
| Scrum records and milestones | Loujina (documentation); Jomana (Scrum Master); Hamza (repository updates) | [#77](https://github.com/Hamzawyyyy/Help-Desk/issues/77), this retrospective report |
| Deployment documentation and verification | Jomana (documentation); Hamza (Railway owner); Habiba (CI/CD) | [#78](https://github.com/Hamzawyyyy/Help-Desk/issues/78), in progress; [live CampusHub](https://hearty-recreation-production-4329f668.up.railway.app/) |
| Final demonstration and submission | All five members | [#79](https://github.com/Hamzawyyyy/Help-Desk/issues/79), pending |

## 7. Meeting note template (for any further meeting)

Record a meeting's actual date, participants, purpose, progress, decisions, blockers and assigned next actions, with links to relevant issues. Historical attendance and minutes are not available in the repository; the activity checkpoints above document work rather than asserting that meetings occurred on those dates.

**Evidence:** [GitHub board](https://github.com/users/Hamzawyyyy/projects/1/views/1) · [Milestones](https://github.com/Hamzawyyyy/Help-Desk/milestones) · [Pull requests](https://github.com/Hamzawyyyy/Help-Desk/pulls?q=is%3Apr) · [Actions](https://github.com/Hamzawyyyy/Help-Desk/actions) · [SRS](SRS.md) · [Testing](testing.md).
