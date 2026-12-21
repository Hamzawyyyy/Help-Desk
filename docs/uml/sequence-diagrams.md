# Sequence Diagrams – CampusHub

**Owner:** Habiba (Member 5) · **Related:** issue #76, SRS section 3

A sequence diagram shows **how the parts of the system talk to each other over
time** for one scenario. Time goes from top to bottom; each arrow is a message
or call, and dashed arrows are replies. `alt` boxes show alternative paths.

## 1. Log in

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant A as Flask auth blueprint
    participant DB as SQLite database

    U->>B: Open /auth/login
    B->>A: GET /auth/login
    A-->>B: Login form with CSRF token
    U->>B: Enter e-mail and password, submit
    B->>A: POST /auth/login (email, password, csrf_token)
    A->>A: Check CSRF token
    A->>DB: Find user by e-mail
    DB-->>A: User row or nothing
    alt User found and password hash matches
        A->>A: login_user() starts the session
        A-->>B: Redirect to home page
        B-->>U: Home page with the user's menu
    else Wrong e-mail or password
        A-->>B: 400 with "Invalid email or password"
        B-->>U: Login form again
    end
    Note over A: On every later request, a deactivated<br/>account is logged out and refused.
```

## 2. Create a ticket (with automatic assignment and notification)

```mermaid
sequenceDiagram
    autonumber
    actor S as Student
    participant B as Browser
    participant T as Tickets blueprint
    participant SES as SQLAlchemy session
    participant AA as Auto-assign listener (Member 2)
    participant H as History listener (Member 4)
    participant N as Notification listener (Member 1)
    participant DB as SQLite database

    S->>B: Fill in Create ticket form, submit
    B->>T: POST /tickets/new
    T->>T: Check CSRF token and login
    T->>T: Validate title, description, category, priority
    T->>DB: Check department, request type and room exist and are active
    alt Form has errors
        T-->>B: 400, form with messages and entered values
    else Form is valid
        T->>SES: add(Ticket status=Open, creator=Student)
        T->>SES: commit()
        SES->>AA: before_flush
        AA->>DB: Is auto-assignment on? Least busy technician of the department?
        DB-->>AA: Technician
        AA->>SES: ticket.assigned_to = technician
        SES->>H: before_flush
        H->>SES: add TicketHistory "created"
        SES->>N: after flush
        N->>SES: add Notification for the technician
        SES->>DB: INSERT ticket, history, notification
        T-->>B: Redirect to the ticket page
        B-->>S: Ticket page, status Open, SLA deadline shown
    end
```

## 3. Technician changes the status

```mermaid
sequenceDiagram
    autonumber
    actor Tech as Technician
    participant B as Browser
    participant W as Workflow blueprint (Member 4)
    participant R as rules.change_status
    participant DB as SQLite database

    Tech->>B: Choose "Resolved" on the ticket page
    B->>W: POST /tickets/ID/status (status, csrf_token)
    W->>W: Check login, CSRF and that the ticket is visible
    W->>R: change_status(ticket, "Resolved", technician)
    alt Actor is not support or admin
        R-->>W: PermissionError
        W-->>B: 403 Forbidden
    else Transition not allowed
        R-->>W: WorkflowError
        W-->>B: Message "A ticket cannot go from Open to Resolved"
    else Allowed (In Progress to Resolved)
        R->>DB: UPDATE status, INSERT history line, INSERT notification for requester
        R-->>W: OK
        W-->>B: Redirect to the ticket page
        B-->>Tech: New status and history line shown
    end
```

## 4. Book a room

```mermaid
sequenceDiagram
    autonumber
    actor U as User
    participant B as Browser
    participant K as Booking blueprint (Member 5)
    participant DB as SQLite database

    U->>B: Choose room, date, start, end and purpose
    B->>K: POST /bookings
    K->>K: Check hours 08:00-20:00, half-hour steps, 30 min to 4 h
    K->>K: Check not in the past and at most 60 days ahead
    K->>DB: Any active booking of this room overlapping the time?
    alt A rule is broken or the slot is taken
        K-->>B: Message explaining why, nothing saved
    else Free
        K->>DB: INSERT booking and flush (locks the database for other writers)
        K->>DB: Check overlaps again, ignoring our own row
        alt Someone booked the same slot a moment earlier
            DB-->>K: Clash found
            K->>DB: ROLLBACK
            K-->>B: "was just booked by someone else"
        else No clash
            K->>DB: COMMIT
            K-->>B: Confirmed, or pending if the room needs approval
        end
    end
```

## 5. Continuous integration and deployment

```mermaid
sequenceDiagram
    autonumber
    actor Dev as Team member
    participant GH as GitHub
    participant GA as GitHub Actions
    participant RW as Railway
    participant G as gunicorn and Flask app

    Dev->>GH: Push branch, open pull request
    GH->>GA: Run "Python Tests" (Python 3.12 and 3.13)
    GA-->>GH: Checks pass or fail on the PR
    Dev->>GH: Hamza reviews and merges into main
    GH->>GA: Run "Python Tests" on main
    alt Tests fail
        GA-->>GH: Red check, nothing is deployed
    else Tests pass
        GA-->>GH: Green check
        GH->>RW: Deploy the new main commit
        RW->>RW: Build and install requirements
        RW->>G: Start gunicorn run:app
        G->>G: Apply pending database migrations
        RW->>G: Health check GET /
        G-->>RW: 200 OK
        RW-->>Dev: New version is live, old one is stopped
    end
```
