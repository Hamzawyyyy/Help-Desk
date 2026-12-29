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

Generalisation: **Administrator → Technician → Student / Staff → Visitor**: each
actor inherits every use case of the actor it points to (diagram 4).

## Notation (as in CSCI313 Lab 04)

| Symbol | Meaning |
|---|---|
| Stick figure | **Actor**: a person or another system that uses CampusHub |
| Ellipse | **Use case**: something the system does for an actor |
| Rectangle | **System boundary**: everything inside is done by CampusHub |
| Solid line | **Association**: the actor takes part in the use case |
| Dashed arrow «include» | The base use case **always** includes the other one (the arrow points from the base to the included use case) |
| Dashed arrow «extend» | **Optional** extra behaviour that only happens in some situations (the arrow points from the extension to the base use case) |
| Hollow triangle | **Generalisation**: the child actor can do everything the parent actor can do |

As the lab notes say, the diagrams do not show the order of events or communication
between actors; that is shown in the [sequence diagrams](sequence-diagrams.md).

## Diagrams

The system is large, so the use cases are drawn in three diagrams, one per group
of actors, plus one diagram for the actor generalisation.

### 1. Visitor and Student / Staff

![Use case diagram 1 – Visitor and Student / Staff](images/use-case-1-visitor-student.svg)

- «include»: creating a ticket always validates the form; commenting and rating always
  notify the affected users; booking always checks the booking rules and clashes.
- «extend»: when automatic assignment is switched on, creating a ticket is extended by
  assigning the least busy technician.

### 2. Technician

![Use case diagram 2 – Technician](images/use-case-2-technician.svg)

- Changing the status, assigning a ticket and adding an internal note always notify the affected users.
- Escalating overdue tickets extends the SLA board (it only happens when tickets are overdue)
  and always notifies the technician and the admins.

### 3. Administrator and Scheduler / CLI

![Use case diagram 3 – Administrator and Scheduler / CLI](images/use-case-3-admin-cli.svg)

- The **Scheduler / CLI** is a non-human actor (like the "Bank" actor in the lab example):
  commands run by the team or a timer, such as `escalate-overdue` and `db-upgrade`.
- Creating a password reset link and exporting the report as CSV are optional extensions;
  managing users always records an audit entry, and managing teams includes viewing the workload.

### 4. Actor generalisation

![Actor generalisation](images/use-case-actor-generalisation.svg)

The administrator can do every technician use case (diagram 2), the technician every
student / staff use case, and a logged-in user everything a visitor can do.

## Use case label reference

The UC identifiers correspond to the labels on the existing diagrams and to the detailed descriptions below.

| ID | Use case | Diagram |
|---|---|---|
| UC1 | Browse campus services | 1 |
| UC2 | Register | 1 |
| UC3 | Log in / Log out | 1 |
| UC4 | Forgot / reset password | 1 |
| UC5 | Manage own profile and password | 1 |
| UC6 | Create ticket | 1 |
| UC7 | View, search and edit tickets (own/all according to role) | 1, 2 |
| UC8 | Comment on ticket | 1 |
| UC9 | Attach files | 1 |
| UC10 | Rate resolved ticket | 1 |
| UC11 | Reopen ticket within 7 days | 1 |
| UC12 | Book room or lab | 1 |
| UC13 | Cancel own booking | 1 |
| UC14 | View room calendar | 1 |
| UC15 | Read notifications | 1 |
| UC16 | View dashboard | 1 |
| UC17 | Change ticket status | 2 |
| UC18 | Assign ticket | 2 |
| UC19 | Add internal note | 2 |
| UC20 | View SLA board | 2 |
| UC21 | View reports | 2, 3 |
| UC22 | Approve or reject booking | 2 |
| UC23 | View my assigned tickets | 2 |
| UC24 | Manage users, roles and accounts | 3 |
| UC25 | Manage departments and request types | 3 |
| UC26 | Manage rooms | 3 |
| UC27 | Manage teams and auto-assignment | 3 |
| UC28 | Export report CSV | 3 |
| UC29 | View audit log | 3 |
| UC30 | Validate ticket form | 1 |
| UC31 | Auto-assign technician | 1 |
| UC32 | Notify affected users | 1, 2 |
| UC33 | Escalate overdue tickets | 2, 3 |
| UC34 | Run database migrations | 3 |
| UC35 | Create password reset link | 3 |
| UC36 | View workload | 3 |
| UC37 | Record audit entry | 3 |
| UC38 | Check booking rules and clashes | 1 |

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

