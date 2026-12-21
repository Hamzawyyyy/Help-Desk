# Use Case Diagram – CampusHub

**Owner:** Fatma (Member 4) · **Related:** issue #76, SRS sections 2.3 and 3

A use case diagram shows **who** uses the system (actors) and **what** they can
do with it (use cases). The large box is the system boundary: everything inside
it is done by CampusHub.

## Actors

| Actor | Role in the app | Description |
|---|---|---|
| Visitor | – | Someone who is not logged in |
| Student / Staff | `user` | Requests campus services and books rooms |
| Technician | `support` | Works on tickets and decides on bookings |
| Administrator | `admin` | Manages the system; can also do everything a technician does |
| Scheduler / CLI | – | Commands run by the team or a timer, such as `escalate-overdue` and `db-upgrade` |

Generalisation: **Administrator → Technician** (an admin inherits every technician
use case), and **Student / Staff → Visitor** (a logged-in user can still do
everything a visitor can).

## Diagrams

The system is large, so the use cases are drawn in three diagrams, one per group
of actors. The big box in each diagram is the system boundary.

### 1. Visitor and Student / Staff

```mermaid
flowchart LR
    Visitor["🧑 Visitor"]
    User["🎓 Student / Staff<br/>role: user"]

    subgraph CampusHub["CampusHub system"]
        UC1(["Browse campus services"])
        UC2(["Register"])
        UC3(["Log in / Log out"])
        UC4(["Forgot / reset password"])
        UC5(["Manage own profile and password"])
        UC6(["Create ticket"])
        UC7(["View, search and edit own tickets"])
        UC8(["Comment on ticket"])
        UC9(["Attach files"])
        UC10(["Rate resolved ticket"])
        UC11(["Reopen ticket within 7 days"])
        UC12(["Book room or lab"])
        UC13(["Cancel own booking"])
        UC14(["View room calendar"])
        UC15(["Read notifications"])
        UC16(["View dashboard"])
        UC30(["Validate ticket form"])
        UC31(["Auto-assign technician"])
        UC32(["Notify affected users"])
    end

    Visitor --- UC1
    Visitor --- UC2
    Visitor --- UC3
    Visitor --- UC4
    User --- UC5
    User --- UC6
    User --- UC7
    User --- UC8
    User --- UC9
    User --- UC10
    User --- UC11
    User --- UC12
    User --- UC13
    User --- UC14
    User --- UC15
    User --- UC16

    UC6 -.->|"«include»"| UC30
    UC6 -.->|"«extend» if auto-assign is on"| UC31
    UC8 -.->|"«include»"| UC32
    UC10 -.->|"«include»"| UC32
```

### 2. Technician

```mermaid
flowchart LR
    Tech["🛠️ Technician<br/>role: support"]

    subgraph CampusHub["CampusHub system"]
        UC7(["View, search and edit all tickets"])
        UC17(["Change ticket status"])
        UC18(["Assign ticket"])
        UC19(["Add internal note"])
        UC20(["View SLA board"])
        UC21(["View reports"])
        UC22(["Approve or reject booking"])
        UC23(["View my assigned tickets"])
        UC32(["Notify affected users"])
        UC33(["Escalate overdue tickets"])
    end

    Tech --- UC7
    Tech --- UC17
    Tech --- UC18
    Tech --- UC19
    Tech --- UC20
    Tech --- UC21
    Tech --- UC22
    Tech --- UC23

    UC17 -.->|"«include»"| UC32
    UC18 -.->|"«include»"| UC32
    UC19 -.->|"«include»"| UC32
    UC33 -.->|"«extend» when a ticket is overdue"| UC20
    UC33 -.->|"«include»"| UC32
```

### 3. Administrator and Scheduler / CLI

```mermaid
flowchart LR
    Admin["🔑 Administrator<br/>role: admin"]
    Cli["⏱️ Scheduler / CLI"]

    subgraph CampusHub["CampusHub system"]
        UC24(["Manage users, roles and accounts"])
        UC35(["Create password reset link"])
        UC25(["Manage departments and request types"])
        UC26(["Manage rooms"])
        UC27(["Manage teams and auto-assignment"])
        UC36(["View workload"])
        UC21(["View reports"])
        UC28(["Export report CSV"])
        UC29(["View audit log"])
        UC33(["Escalate overdue tickets"])
        UC34(["Run database migrations"])
        UC37(["Record audit entry"])
    end

    Admin --- UC24
    Admin --- UC25
    Admin --- UC26
    Admin --- UC27
    Admin --- UC21
    Admin --- UC29
    Cli --- UC33
    Cli --- UC34

    UC35 -.->|"«extend»"| UC24
    UC24 -.->|"«include»"| UC37
    UC27 -.->|"«include»"| UC36
    UC28 -.->|"«extend»"| UC21
```

> GitHub draws these diagrams automatically from the Mermaid code.
> Ovals are use cases and solid lines connect an actor to what it can do.
> Dashed arrows show «include» (always happens as part of the use case) and
> «extend» (optional extra behaviour, only in some situations).
> The administrator can also do every technician use case (diagram 2), and the
> student can do every visitor use case, as the generalisation diagram shows.

### Actor generalisation

```mermaid
flowchart BT
    Admin["🔑 Administrator"] -->|"is a"| Tech["🛠️ Technician"]
    Tech -->|"is a"| User["🎓 Student / Staff"]
    User -->|"is a"| Visitor["🧑 Visitor"]
```

## Main use case descriptions

### UC6 – Create ticket

| Field | Description |
|---|---|
| Actor | Student / Staff (also technicians and admins) |
| Precondition | The user is logged in and the account is active |
| Main flow | 1. The user clicks **Create ticket**. 2. The system shows the form with departments, request types, buildings and rooms. 3. The user fills in title, description, category, priority and location and submits. 4. The system validates the form (UC30). 5. The system saves the ticket with status **Open** and records it in the history. 6. If auto-assignment is on, the least busy technician of the department is assigned (UC31) and notified (UC32). 7. The system shows the ticket page. |
| Alternative flow | 4a. A field is missing or invalid: the form is shown again with the entered values and a message. |
| Postcondition | The ticket exists, is visible to its creator and to staff, and has an SLA deadline. |

### UC17 – Change ticket status

| Field | Description |
|---|---|
| Actor | Technician or Administrator |
| Precondition | The ticket exists and the actor is staff |
| Main flow | 1. The technician opens the ticket. 2. The system shows only the allowed next statuses. 3. The technician chooses one and submits. 4. The system checks the transition, saves it, writes a history line and notifies the requester (UC32). |
| Alternative flow | 3a. The status is not allowed (for example Open → Resolved): the system refuses with a message. 3b. A `user` tries to change it: access denied (403). |
| Postcondition | The new status is saved and visible in the history. |

### UC12 – Book room or lab

| Field | Description |
|---|---|
| Actor | Any logged-in user |
| Precondition | At least one active room exists |
| Main flow | 1. The user opens **Bookings**. 2. Chooses a room, date, start and end time and a purpose. 3. The system checks opening hours (08:00–20:00), half-hour steps, length (30 min – 4 h), not in the past, at most 60 days ahead and no overlap. 4. The booking is saved as **confirmed**, or **pending** if the room needs approval (then UC22). |
| Alternative flow | 3a. A rule is broken or the slot is taken: the system explains why and nothing is saved. |
| Postcondition | The time slot is held for that room. |

### UC22 – Approve or reject booking

| Field | Description |
|---|---|
| Actor | Technician or Administrator |
| Precondition | A pending booking that has not started and that belongs to someone else |
| Main flow | 1. The technician opens **Booking requests**. 2. Chooses approve, or reject with a reason. 3. The booking becomes **confirmed** or **rejected**. |
| Alternative flow | 2a. Rejecting without a reason (at least 3 characters) is refused. 2b. Deciding on one's own booking is refused. |
