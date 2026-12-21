# Architecture, Component and Deployment Diagrams – CampusHub

**Owner:** Habiba (Member 5) · **Related:** issue #76, SRS sections 2.1, 4 and 5

## 1. Layered architecture

CampusHub is a three-layer web application. Each layer only talks to the one below it.

```mermaid
flowchart TB
    subgraph P["Presentation layer"]
        Browser["Web browser"]
        Templates["Jinja2 templates + Bootstrap 5<br/>base.html and one folder per member"]
        Static["static/css, static/js<br/>show-password script"]
    end

    subgraph L["Application layer – Flask 3"]
        Factory["create_app() in app/__init__.py<br/>config, CSRF check, upload limits"]
        BPs["Blueprints: auth, tickets, attachments, request types,<br/>member1_frontend, member2_auth, member4_workflow, member5_platform"]
        Rules["Business rules and listeners<br/>workflow rules, SLA, auto-assign, history, notifications"]
    end

    subgraph D["Data layer"]
        ORM["SQLAlchemy models"]
        Mig["Migrations 0001-0006<br/>db-upgrade, db-status"]
        SQLite[("SQLite database")]
        Files[("Attachments folder")]
    end

    Browser <-->|"HTTPS requests and HTML pages"| Factory
    Factory --> BPs
    BPs --> Templates
    Templates --> Static
    BPs --> Rules
    BPs --> ORM
    Rules --> ORM
    ORM --> SQLite
    Mig --> SQLite
    BPs -->|"validated PNG, JPEG, PDF"| Files
```

## 2. Component diagram (who owns which part)

Each team member owns one component (a Flask blueprint and its folder). The
dashed arrows show where one component uses another member's work.

```mermaid
flowchart LR
    subgraph Core["Core – Member 3, Hamza"]
        Auth["auth<br/>register, login, logout"]
        Tickets["tickets<br/>create, list, edit, assign, search"]
        Att["attachments<br/>upload, preview, download"]
        RT["request types"]
        Models["models.py<br/>User, Ticket, RequestType, Attachment"]
    end

    subgraph M1["member1_frontend – Loujina"]
        Portal["home portal and dashboard"]
        Notif["notifications"]
        Reports["reports and CSV export"]
    end

    subgraph M2["member2_auth – Jomana"]
        Accounts["roles, profiles, reset password,<br/>deactivation, audit log"]
        Depts["departments"]
        Teams["teams, workload, auto-assign"]
    end

    subgraph M4["member4_workflow – Fatma"]
        Workflow["status, comments, notes, history"]
        SLA["SLA board and escalation"]
        Rating["rating and reopening"]
    end

    subgraph M5["member5_platform – Habiba"]
        Booking["rooms, bookings, calendar, approval"]
        Migr["migrations"]
        Deploy["deploy hook"]
    end

    Tickets --> Models
    Auth --> Models
    Att --> Tickets
    RT --> Depts
    Tickets -.-> Depts
    Tickets -.-> Booking
    Teams -.->|"assigns new tickets"| Tickets
    Workflow -.->|"history of ticket changes"| Tickets
    Notif -.->|"listens to comments, status, notes, ratings"| Workflow
    Reports -.->|"uses SLA results and ratings"| SLA
    Portal -.->|"shows departments"| Depts
    Migr -.->|"upgrades all tables"| Models
    Deploy -.-> Migr
```

## 3. Deployment diagram

```mermaid
flowchart LR
    subgraph Client["Client device"]
        Br["Web browser"]
    end

    subgraph GitHub["GitHub"]
        Repo["Repository Hamzawyyyy/Help-Desk<br/>branches, pull requests, issues, project board"]
        Actions["GitHub Actions<br/>tests.yml: Python Tests on 3.12 and 3.13"]
    end

    subgraph Railway["Railway cloud"]
        subgraph Service["CampusHub service (Linux container)"]
            Gun["Gunicorn, 1 worker / 2 threads<br/>startup runs db-upgrade and seed commands"]
            App["Flask app factory with secure session cookies"]
        end
        subgraph Volume["Persistent volume"]
            DBF[("helpdesk.db")]
            AttF[("attachments/")]
        end
        Vars["Startup exports runtime variables<br/>SECRET_KEY, DATABASE_URL, ATTACHMENT_ROOT"]
    end

    Br <-->|"HTTPS"| Gun
    Gun --> App
    App --> DBF
    App --> AttF
    Vars -.-> App
    Repo -->|"push or pull request"| Actions
    Actions -->|"tests pass on main"| Service
```

### Notes

- The database and the attachments live on a **persistent volume**, so they survive
  restarts and new deployments.
- The startup command generates a long random secret if needed, stores it privately on the volume and exports it at runtime; neither the value nor demo passwords are stored in the repository. The database is `/data/helpdesk.db` and attachments are `/data/attachments`.
- Railway has Wait for CI enabled on `main`. It only switches to a new version after its health check on `/` succeeds,
  so a broken deployment does not replace the working site.
- Hosting choice: Azure for Students rejected the university e-mail domain and
  Heroku (the remaining Student Pack host) needs a credit card, so the team uses Railway (see issue #78).
