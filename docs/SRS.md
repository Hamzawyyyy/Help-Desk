# Software Requirements Specification (SRS)

## CampusHub – Campus Services Portal

| Item | Value |
|---|---|
| Document | Software Requirements Specification |
| Product | CampusHub (repository: `Hamzawyyyy/Help-Desk`) |
| Version | 1.0 – Phase 2 |
| Date | 21 December 2026 |
| Course | Software Engineering – Nile University |
| Prepared by | Jomana (Member 2) for the CampusHub team |
| Related issue | #75 |

### Revision history

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0 | 21 Dec 2026 | Jomana | First complete SRS for Phase 2 |

---

## Table of contents

1. [Introduction](#1-introduction)
2. [Overall description](#2-overall-description)
3. [Functional requirements](#3-functional-requirements)
4. [External interface requirements](#4-external-interface-requirements)
5. [Non-functional requirements](#5-non-functional-requirements)
6. [Data requirements](#6-data-requirements)
7. [Traceability matrix](#7-traceability-matrix)
8. [Appendix](#8-appendix)

---

## 1. Introduction

### 1.1 Purpose

This document specifies the requirements of **CampusHub**, a web portal where
students and staff of a university campus request help from campus services
(IT Services, Facilities, Library, Student Affairs and others), follow their
requests until they are solved, and book rooms and labs.

It is written for:

- the **development team**, as the agreed description of what the system must do;
- the **teaching assistant and instructor**, to evaluate the project;
- **testers**, because every requirement has an ID that the test suite and the
  traceability matrix (section 7) refer to.

### 1.2 Scope

CampusHub is a single web application that provides:

- user accounts with roles (student/staff user, technician, administrator);
- a campus service directory on the home page;
- service requests ("tickets") with optional department, request type, building and room information;
- a support workflow: assignment, status changes, comments, internal notes,
  change history, ratings and reopening;
- service-level agreement (SLA) deadlines with escalation of overdue requests;
- in-app notifications;
- dashboards and reports with CSV export;
- room and lab booking with approval and a weekly calendar;
- file attachments on requests;
- administration of users, departments, request types, rooms and technician teams.

**Out of scope:** sending real e-mails or SMS, single sign-on with the university
account system, mobile apps, payments, and chat in real time.

### 1.3 Definitions, acronyms and abbreviations

| Term | Meaning |
|---|---|
| Requester | The person who created a ticket (role `user`: a student or staff member) |
| Technician / support agent | A user with role `support`, who works on tickets |
| Admin | A user with role `admin`, who manages the system |
| Staff roles | `support` and `admin` together |
| Ticket / request | A request for help sent to a campus service |
| Department | A campus service, e.g. IT Services, Facilities |
| Request type | A kind of request inside one department, e.g. "Wi-Fi issue" |
| SLA | Service Level Agreement: the time within which a ticket should be resolved |
| Escalation | Marking an overdue ticket so admins and the technician are warned |
| CSRF | Cross-Site Request Forgery, an attack that the system blocks with tokens |
| CI/CD | Continuous Integration / Continuous Deployment |
| FR / NFR | Functional / Non-functional requirement |

### 1.4 References

- IEEE Std 830-1998, *Recommended Practice for Software Requirements Specifications* (structure of this document).
- Repository README: `README.md`.
- Technical documents in `docs/`: `testing.md`, `ticket-attachments.md`,
  `ticket-campus-fields.md`, `ticket-request-types.md`, `ticket-search.md`, `phase1.md`.
- GitHub Issues, Project board and Milestones of the repository.

### 1.5 Overview of the document

Section 2 describes the product, its users and constraints. Section 3 lists the
functional requirements grouped by feature. Sections 4 and 5 give interface and
quality requirements. Section 6 describes the stored data, and section 7 links
every requirement to its owner and its tests.

---

## 2. Overall description

### 2.1 Product perspective

CampusHub is a new, self-contained web application. It extends a basic help-desk
system (Phase 1) into a full campus services portal (Phase 2).

It follows a three-layer structure:

| Layer | Technology |
|---|---|
| Presentation | HTML templates (Jinja2), Bootstrap 5, a small amount of JavaScript |
| Application | Python 3.12, Flask 3 (application factory and one blueprint per team member) |
| Data | SQLite through SQLAlchemy; versioned migrations (`flask --app run db-upgrade`) |

The system is developed on GitHub, tested by GitHub Actions on every push and pull
request, and deployed to a cloud host (Railway) with persistent storage.

### 2.2 Product functions (summary)

| Area | Main functions |
|---|---|
| Accounts | Register, log in/out, change password, forgot/reset password, profiles, roles, deactivate/activate, audit log |
| Portal | Home page with campus services, dashboard with counts, notifications |
| Tickets | Create, view, edit, search/filter/sort, assign, attachments |
| Workflow | Status changes, comments, internal notes, history, rating, reopening |
| SLA | Deadlines by priority, SLA board, escalation |
| Teams | Technician teams by department, workload page, automatic assignment |
| Reports | Statistics for a period and CSV export |
| Booking | Book rooms/labs, approval, cancel, weekly calendar, room administration |
| Operations | Database migrations, demo data commands, automatic deployment |

### 2.3 User classes and characteristics

| User class | Role value | Description | Main permissions |
|---|---|---|---|
| Visitor | – | Not logged in | See the home page, register, log in, ask for a password reset |
| Student | `user` (profile type `student`) | The largest group; basic computer skills | Create and follow own tickets, rate/reopen them, book rooms, profile |
| Staff member | `user` (profile type `staff`) | University employees who also need services | Same as student |
| Technician | `support` | Member of a service team (department) | See all tickets, be assigned, change status, internal notes, SLA board, reports, decide bookings |
| Administrator | `admin` | IT desk / system manager | Everything a technician can do, plus users, roles, departments, request types, rooms, teams, auto-assignment, audit log, CSV export |

### 2.4 Operating environment

- **Server:** Linux container with Python 3.12 or 3.13, served by gunicorn (production)
  or the Flask development server (local).
- **Client:** any modern browser (Chrome, Edge, Firefox, Safari) on desktop or mobile.
- **Storage:** an SQLite file and an attachments folder on persistent storage.

### 2.5 Design and implementation constraints

- C-1: Python/Flask and SQLite are required by the team's chosen stack.
- C-2: Each team member owns a separate folder (`app/memberN_*`, `tests/memberN_*`)
  and implements at least two features.
- C-3: Feature-first Git workflow: one branch and one pull request per feature,
  merged into `main` only after review and passing CI.
- C-4: Schema changes must be delivered as migrations, never by editing the
  database manually.
- C-5: Secrets (`SECRET_KEY`, deploy secrets, passwords) must never be stored in the repository.
- C-6: Hosting should use free student resources (GitHub Student Developer Pack
  where possible).

### 2.6 Assumptions and dependencies

- A-1: Users have a working internet connection and a browser.
- A-2: E-mail delivery is not available, so password-reset links are created for
  the IT desk (admin) to deliver privately.
- A-3: The campus time zone is used for bookings; ticket times are displayed in UTC.
- A-4: The hosting platform provides persistent storage for the database and attachments.

---

## 3. Functional requirements

Priority: **H** = must have, **M** = should have, **L** = nice to have.
Owner: the team member who implemented the requirement.

### 3.1 Authentication and accounts (Owner: Member 2 – Jomana; base login: Member 3 – Hamza)

| ID | Requirement | Priority |
|---|---|---|
| FR-AUTH-1 | A visitor shall register with a username (3–80 letters, digits or underscores), a valid e-mail (max 254 characters) and a password (8–128 characters). | H |
| FR-AUTH-2 | Usernames and e-mails shall be unique; a duplicate registration shall be refused with a message. | H |
| FR-AUTH-3 | Public registration shall always create the role `user`. | H |
| FR-AUTH-4 | A user shall log in with e-mail and password and log out with a POST request. Wrong credentials shall show one general message ("Invalid email or password"). | H |
| FR-AUTH-5 | Passwords shall be stored only as salted hashes. | H |
| FR-AUTH-6 | A logged-in user shall change their password from the profile page after entering the current password. | H |
| FR-AUTH-7 | A visitor shall request a password reset by e-mail; the answer shall be the same whether or not the account exists. | H |
| FR-AUTH-8 | An admin shall create a one-time reset link for a user. The link shall expire after 30 minutes, can be used only once (even if used twice at the same time), and only its hash is stored. Reset links shall not be written to logs unless explicitly enabled for local testing. | H |
| FR-AUTH-9 | An admin shall deactivate and reactivate accounts. A deactivated user cannot use the system, and an admin cannot deactivate their own account. | H |
| FR-AUTH-10 | An admin shall change a user's role (`user`, `support`, `admin`) on the Users page or with the command `flask --app run set-role EMAIL ROLE`. | H |
| FR-AUTH-11 | The system shall record an audit log entry for role changes, password changes and resets, reset requests, deactivation, activation, team changes and department changes, and show it to admins on the Audit log page. | M |
| FR-AUTH-12 | Every password box shall have a show/hide button. (Owner: Member 1) | L |

### 3.2 Profiles and departments (Owner: Member 2 – Jomana)

| ID | Requirement | Priority |
|---|---|---|
| FR-PRF-1 | Each user shall have a campus profile: user type (student or staff), university ID, phone and department. | M |
| FR-PRF-2 | A user shall view and edit their own profile. A technician cannot change their own team (department) from the profile; only an admin can. | M |
| FR-PRF-3 | An admin shall add and edit departments with a unique name, a description (max 200 characters) and an icon chosen from a fixed list. | M |
| FR-PRF-4 | The Users page shall show each user's campus details. The command `seed-campus` shall create the default departments. | L |

### 3.3 Campus portal, dashboard and notifications (Owner: Member 1 – Loujina)

| ID | Requirement | Priority |
|---|---|---|
| FR-PRT-1 | The home page shall show the CampusHub service directory: every department with its icon and description, and a "Create ticket" action. | H |
| FR-PRT-2 | A logged-in user shall see the number of their open requests on the home page. | M |
| FR-PRT-3 | The dashboard shall show ticket counts by status and priority and the 5 most recent tickets, counting only the tickets the user is allowed to see. Staff shall also see "assigned to me" and "unassigned" counts. | H |
| FR-PRT-4 | The layout shall be responsive and accessible, with menus that depend on the role. | M |
| FR-NTF-1 | The system shall create in-app notifications automatically: the requester when staff comment or the status changes; the assigned technician when a ticket is assigned to them, the requester comments, a colleague adds an internal note, the ticket is escalated or rated; every admin when a ticket is escalated. | H |
| FR-NTF-2 | Nobody shall be notified about their own actions. | M |
| FR-NTF-3 | The menu shall show a bell with the unread count. Users shall open a notification (marking it read) and mark all as read. A user can only see and open their own notifications. | M |

### 3.4 Tickets (Owner: Member 3 – Hamza)

| ID | Requirement | Priority |
|---|---|---|
| FR-TKT-1 | A user shall create a ticket with title (max 200), description (max 10,000), category (General, Technical, Account, Billing) and priority (Low, Medium, High). All four are required. | H |
| FR-TKT-2 | A ticket may have a department, building and room; a request type is optional and must belong to the selected department. Invalid references and newly selected inactive rooms or request types shall be refused. An existing inactive room or request type may be retained when editing. If a room is selected, its building shall be used and conflicting building choices shall be refused. | H |
| FR-TKT-3 | Creator, initial status (Open) and timestamps shall be set by the server, not by the form. | H |
| FR-TKT-4 | A `user` shall see only their own tickets; staff shall see all tickets. Someone else's ticket shall return the same "404 Not found" as a missing ticket. | H |
| FR-TKT-5 | The ticket list shall show 20 tickets per page, newest first, applying permissions before paging. | H |
| FR-TKT-6 | Anyone who can see a ticket shall edit its title, description, category, priority, department, request type and location. Creator, status and assignment shall not be editable from this form. | M |
| FR-TKT-7 | Staff shall assign a ticket to a technician (role `support`). | H |
| FR-TKT-8 | An admin shall manage request types per department (add, rename, activate/deactivate). The command `seed-request-types` adds default types without overwriting admin changes. | M |
| FR-SRCH-1 | Users shall search tickets by text and filter by status, priority, category, department, request type, assignee, building, room and date range, and sort by newest, oldest, recently updated or highest priority. Search shall never show tickets the user is not allowed to see. | M |

### 3.5 Attachments (Owner: Member 3 – Hamza)

| ID | Requirement | Priority |
|---|---|---|
| FR-ATT-1 | A user who can see a ticket shall attach PNG, JPEG or PDF files of up to 5 MB each, with at most 20 attachments per ticket. | M |
| FR-ATT-2 | The system shall check the real file content (not just the extension), re-encode images, reject images over 20 megapixels and reject unreadable PDFs. | H |
| FR-ATT-3 | Files shall be stored outside the public folder under random names; the original file name is never used as a path. Only users who can see the ticket can preview or download them. | H |
| FR-ATT-4 | The uploader or an admin shall delete an attachment. | M |

### 3.6 Support workflow (Owner: Member 4 – Fatma)

| ID | Requirement | Priority |
|---|---|---|
| FR-WF-1 | Ticket status shall follow these transitions: Open → In Progress; In Progress → Resolved or Open; Resolved → Open (reopen). Only staff can change the status. | H |
| FR-WF-2 | Users who can see a ticket shall add comments (max 2,000 characters). | H |
| FR-WF-3 | Every change to a ticket (creation, edit, assignment, status) shall be recorded in the ticket history with who, when, old value and new value. | H |
| FR-WF-4 | Staff shall add internal notes that only staff can see. | M |
| FR-WF-5 | The requester shall rate a resolved ticket once, with 1–5 stars and optional feedback (max 500). | M |
| FR-WF-6 | The requester shall reopen their own resolved ticket within 7 days, giving a reason of 5–500 characters. Reopening removes the old rating. | M |

### 3.7 SLA and escalation (Owner: Member 4 – Fatma)

| ID | Requirement | Priority |
|---|---|---|
| FR-SLA-1 | Each ticket shall have a resolution deadline by priority: High 8 hours, Medium 24 hours, Low 72 hours. | H |
| FR-SLA-2 | Each ticket shall show its SLA state: On track, Due soon (less than 25% of the time left), Overdue, or met/missed when resolved. | M |
| FR-SLA-3 | Staff shall see an SLA board listing tickets by SLA state with counts. | M |
| FR-SLA-4 | Overdue unresolved tickets shall be escalated (from the board or with the command `escalate-overdue`), once per ticket, notifying the technician and admins. | M |

### 3.8 Technician teams and workload (Owner: Member 2 – Jomana)

| ID | Requirement | Priority |
|---|---|---|
| FR-TEAM-1 | An admin shall put each technician in a team (department). | M |
| FR-TEAM-2 | The workload page shall show, for each active technician, their team and number of open assigned tickets. | M |
| FR-TEAM-3 | When automatic assignment is switched on by an admin, a new ticket shall be assigned to the least busy active technician of the ticket's department. | M |
| FR-TEAM-4 | Technicians and admins shall see a "My assigned tickets" page, most urgent first (High → Low, then oldest first). | M |

### 3.9 Reports (Owner: Member 1 – Loujina)

| ID | Requirement | Priority |
|---|---|---|
| FR-RPT-1 | Staff shall see a report for the last 7, 30 or 90 days: tickets by status, priority and category, SLA results, average rating and average resolve time. | M |
| FR-RPT-2 | An admin shall export the report's tickets as a CSV file. Cell values starting with `=`, `+`, `-`, `@`, tab or carriage return shall be neutralised to prevent CSV injection. | M |

### 3.10 Room and lab booking (Owner: Member 5 – Habiba)

| ID | Requirement | Priority |
|---|---|---|
| FR-BKG-1 | A logged-in user shall book an active room or lab with a purpose (3–200 characters). | H |
| FR-BKG-2 | Bookings shall be between 08:00 and 20:00, on the hour or half hour, 30 minutes to 4 hours long, not in the past and at most 60 days ahead. | H |
| FR-BKG-3 | A room shall never have two active (confirmed or pending) bookings that overlap, including when two people book at the same moment. | H |
| FR-BKG-4 | Users shall cancel their own future bookings; admins can cancel any future booking. | M |
| FR-BKG-5 | Bookings of rooms marked "needs approval" (labs by default) shall be pending until a technician or admin approves or rejects them. Nobody can decide on their own booking, and rejections need a reason. | M |
| FR-BKG-6 | Users shall see a weekly calendar for each room; other people's booking details shall stay private. | M |
| FR-BKG-7 | An admin shall add rooms (name 2–80 characters, building, kind room/lab, capacity 1–500), switch them on/off and switch approval on/off. | M |

### 3.11 Platform and operations (Owner: Member 5 – Habiba; deployment: Members 2 and 3)

| ID | Requirement | Priority |
|---|---|---|
| FR-OPS-1 | The database schema shall be updated with numbered migrations: `flask --app run db-upgrade` applies pending migrations once and in order; `db-status` lists them. A failed migration shall not be recorded. | H |
| FR-OPS-2 | The production server shall apply pending migrations automatically at start-up. | H |
| FR-OPS-3 | Commands `seed-demo`, `seed-campus`, `seed-rooms` and `seed-request-types` shall create demo and default data without built-in passwords in the code. | L |
| FR-OPS-4 | Every push and pull request shall run the full test suite in GitHub Actions; a successful run on `main` shall deploy the new version automatically. | H |
| FR-OPS-5 | The signed deploy hook `POST /ops/deploy` shall accept only requests with a valid HMAC-SHA256 signature less than 5 minutes old, and shall be disabled (404) when no secret is configured. | M |

---

## 4. External interface requirements

### 4.1 User interfaces

- UI-1: Every page extends one shared layout (`base.html`) with the CampusHub
  navigation bar, flash messages and footer.
- UI-2: Navigation links depend on the role: Users, Departments, Request types,
  Rooms, Workload and Audit log appear only for admins; SLA board, Reports and
  Booking requests only for staff.
- UI-3: Forms keep the entered values and show clear messages when validation fails.
- UI-4: The layout works on screens from 360 px (phone) to desktop.

### 4.2 Hardware interfaces

None. The system runs on standard cloud or personal computers.

### 4.3 Software interfaces

| Interface | Purpose |
|---|---|
| SQLite via SQLAlchemy | Data storage |
| Pillow, pypdf | Validating image and PDF attachments |
| Flask-Login | Sessions and login protection |
| gunicorn | Production web server |
| GitHub Actions | Automated tests and deployment |
| Railway | Cloud hosting with a persistent volume |

### 4.4 Communication interfaces

- HTTPS between browser and server in production (provided by the host).
- HTML forms with POST for every action that changes data.
- One machine interface: `POST /ops/deploy` (signed JSON request from GitHub Actions).
- One file download interface: `GET /reports/export.csv`.

---

## 5. Non-functional requirements

### 5.1 Security

| ID | Requirement |
|---|---|
| NFR-SEC-1 | Every POST form shall include a CSRF token; requests without a valid token shall be rejected (except the signed deploy hook). |
| NFR-SEC-2 | Access shall be checked on the server for every page and action, by role and by ticket ownership. |
| NFR-SEC-3 | Private resources (tickets, attachments, notifications) of other users shall answer 404, not revealing that they exist. |
| NFR-SEC-4 | Passwords and reset tokens shall be stored only as hashes. |
| NFR-SEC-5 | `SECRET_KEY` and deploy secrets shall come from environment variables in production. |
| NFR-SEC-6 | Request bodies shall be limited to 1 MB (attachment uploads: 5 MB plus form overhead). |
| NFR-SEC-7 | Template output shall be HTML-escaped automatically to prevent cross-site scripting. |
| NFR-SEC-8 | The production server shall not run in debug mode. |

### 5.2 Performance

| ID | Requirement |
|---|---|
| NFR-PERF-1 | Normal pages shall load in under 2 seconds for up to 50 simultaneous users. |
| NFR-PERF-2 | Lists shall be paginated (20 per page) and frequently searched columns shall be indexed (migration 0002). |

### 5.3 Reliability and availability

| ID | Requirement |
|---|---|
| NFR-REL-1 | The live site shall be reachable online at all times during the evaluation period. |
| NFR-REL-2 | Data (database and attachments) shall survive restarts and redeployments. |
| NFR-REL-3 | A broken deployment shall not replace the working version (health check on `/`). |
| NFR-REL-4 | Double booking and double use of reset links shall be impossible even with simultaneous requests. |

### 5.4 Usability

| ID | Requirement |
|---|---|
| NFR-USE-1 | A new student shall be able to create a ticket within 2 minutes without training. |
| NFR-USE-2 | Error messages shall say what is wrong and how to fix it. |
| NFR-USE-3 | Pages shall use semantic HTML, labels on all inputs and sufficient colour contrast. |

### 5.5 Maintainability and portability

| ID | Requirement |
|---|---|
| NFR-MNT-1 | The code shall be organised in one blueprint and folder per team member. |
| NFR-MNT-2 | Every feature shall have automated tests; the whole suite (about 490 tests) shall pass before merging. |
| NFR-MNT-3 | The application shall run on Windows (development) and Linux (production) with Python 3.12 or 3.13. |
| NFR-MNT-4 | Setup and deployment shall be documented in `README.md` and `docs/`. |

---

## 6. Data requirements

### 6.1 Main entities

| Entity | Important fields | Owner |
|---|---|---|
| User | username, email, password_hash, role | Member 3 / 2 |
| UserProfile | user_type, university_id, phone, department | Member 2 |
| Department | name, description, icon | Member 2 |
| PasswordResetToken | token_hash, expires_at, used_at | Member 2 |
| DeactivatedAccount | user, deactivated_at, deactivated_by | Member 2 |
| AuditLog | actor, target, action, details, created_at | Member 2 |
| Setting | key, value (e.g. auto-assignment on/off) | Member 2 |
| Ticket | title, description, category, priority, status, creator, assignee, department, request type, building, room, timestamps | Member 3 |
| RequestType | department, name, active | Member 3 |
| Attachment | ticket, uploader, filename, storage_key, content_type, size | Member 3 |
| Comment, InternalNote | ticket, author, body, created_at | Member 4 |
| TicketHistory | ticket, actor, field, old_value, new_value | Member 4 |
| TicketRating | ticket, rater, stars, feedback | Member 4 |
| TicketEscalation | ticket, escalated_at, reason | Member 4 |
| Notification | user, ticket, message, read state | Member 1 |
| Room | name, building, kind, capacity, active, needs_approval | Member 5 |
| Booking | room, user, start_at, end_at, purpose, status, decision note | Member 5 |
| SchemaMigration | id, description, applied_at | Member 5 |

### 6.2 Data rules

- DR-1: Deleting a ticket deletes its attachments records (cascade).
- DR-2: Times are stored in UTC.
- DR-3: Applied migrations are recorded so they never run twice.
- DR-4: The database and attachments are backed by persistent storage in production.

---

## 7. Traceability matrix

| Requirements | Owner | Tests |
|---|---|---|
| FR-AUTH-1 … 5 | Member 3 – Hamza | `tests/test_auth.py` |
| FR-AUTH-6 … 11, FR-PRF-1 … 4 | Member 2 – Jomana | `tests/member2_auth/test_accounts.py`, `test_profiles.py`, `test_roles.py`, `test_department_details.py`, `test_demo_accounts.py` |
| FR-AUTH-12 | Member 1 – Loujina | `tests/member1_frontend/test_show_password.py` |
| FR-PRT-1 … 4 | Member 1 – Loujina | `tests/member1_frontend/test_portal.py`, `test_dashboard.py`, `test_layout.py`, `tests/test_home.py` |
| FR-NTF-1 … 3 | Member 1 – Loujina | `tests/member1_frontend/test_notifications.py` |
| FR-TKT-1 … 7 | Member 3 – Hamza | `tests/test_tickets.py`, `test_ticket_edit_assign.py`, `test_ticket_departments.py` |
| FR-TKT-8 | Member 3 – Hamza | `tests/test_request_types.py` |
| FR-SRCH-1 | Member 3 – Hamza | `tests/test_ticket_search.py` |
| FR-ATT-1 … 4 | Member 3 – Hamza | `tests/test_attachments.py` |
| FR-WF-1 … 6 | Member 4 – Fatma | `tests/member4_workflow/test_status_history.py`, `test_comments.py`, `test_internal_notes.py`, `test_rating_reopen.py`, `tests/test_workflow_http.py` |
| FR-SLA-1 … 4 | Member 4 – Fatma | `tests/member4_workflow/test_sla.py` |
| FR-TEAM-1 … 4 | Member 2 – Jomana | `tests/member2_auth/test_teams.py`, `test_my_tickets.py` |
| FR-RPT-1 … 2 | Member 1 – Loujina | `tests/member1_frontend/test_reports.py` |
| FR-BKG-1 … 7 | Member 5 – Habiba | `tests/member5_testing/test_booking.py`, `test_booking_approval.py` |
| FR-OPS-1, FR-OPS-5 | Member 5 – Habiba | `tests/member5_testing/test_migrations.py`, `test_deploy.py` |
| FR-OPS-2 | Member 2 – Jomana | Production-server test proposed in PR #80 (pending integration); Railway currently runs `db-upgrade` before starting Gunicorn. |
| End-to-end journeys | Member 5 – Habiba | `tests/member5_testing/test_integration.py`, `test_phase2_journey.py` |
| FR-OPS-4 | Member 5 – Habiba | `.github/workflows/tests.yml`, `.github/workflows/deploy.yml` |

---

## 8. Appendix

See the [UML and system design diagrams](uml/README.md) for the detailed class, entity-relationship, use case, activity, sequence, component and deployment models.

### 8.1 Ticket status diagram

```mermaid
stateDiagram-v2
    [*] --> Open: ticket created
    Open --> InProgress: staff starts work
    InProgress --> Resolved: staff resolves
    InProgress --> Open: staff sends back
    Resolved --> Open: staff reopens, or requester within 7 days
    Resolved --> [*]
```

### 8.2 Booking status diagram

```mermaid
stateDiagram-v2
    [*] --> confirmed: room does not need approval
    [*] --> pending: room needs approval
    pending --> confirmed: staff approves
    pending --> rejected: staff rejects (with reason)
    pending --> cancelled: owner or admin cancels
    confirmed --> cancelled: owner or admin cancels before start
```

### 8.3 Open issues

- The hosting platform is Railway because Azure for Students rejected the
  university e-mail domain and the remaining Student Pack host (Heroku) requires
  a credit card. This is recorded in issue #78.
- Real e-mail delivery for notifications and password resets is future work.
