# Sprint Retrospectives – CampusHub

A retrospective looks back at a phase and asks three questions:
**What went well? What should we improve? What will we do differently?**

These retrospective observations are team-provided summaries; dated repository evidence is available in [the Scrum activity record](../scrum.md). The sprint numbers refer to lab-planning windows rather than literal board iterations.

## Phase 1 retrospective (Sprints 1–4)

### What went well
- Clear structure from the start: one folder and one blueprint per member, so
  members could work in parallel with few merge conflicts.
- The feature-branch and pull-request workflow was followed for every feature.
- Automated tests and GitHub Actions CI were in place before the Phase 1 discussion.
- Everyone completed their own part of the work.

### What we should improve
- Most member work was merged in the last week before the discussion (24 Nov – 1 Dec),
  which made integration and review rushed.
- An integration fix (#9) was needed after the first features were merged.
- The TA found the project too simple and asked for a proper deployment.
- It was hard to reach each other, because of different timetables and lab slots.

### Actions for Phase 2
- Plan Phase 2 features at the first Phase 2 meeting and spread the work over the sprints.
- Write tests together with each feature and keep CI green before asking for review.
- Use database migrations instead of recreating the database (done in #52).
- Every member adds 2–3 more features and the system is expanded into CampusHub (done in Phase 2).
- Coordinate online between labs, since we cannot always meet at the same time.

## Phase 2 retrospective (Sprints 5–7)

### What went well
- Every member delivered at least two Phase 2 features, each in its own branch and pull request.
- The test suite grew to 486 tests at the final feature merge, including end-to-end journeys across all members' features.
- Review comments (for example on technician teams and password reset) were fixed before merging.
- All members delivered their assigned core features; documentation and final verification continued after feature completion.

### What we should improve
- The deployment was left until the end, and the chosen Student Pack host (Azure)
  rejected our university domain, so we had to switch hosts late.
- Documentation (SRS, UML, Scrum records) was written at the end instead of alongside the features.
- We often waited for each other: one member had to open a PR before another could review, merge
  or build on it, and checking that everything was complete took several rounds.
- Busy and different schedules made it hard to find times when everyone was available.

### Actions for future projects
- Set up the hosting account and a first deployment in the first sprint.
- Update the documentation in the same pull request as each feature.
- Agree fixed review times so pull requests do not wait, and keep a shared checklist of what is merged.
