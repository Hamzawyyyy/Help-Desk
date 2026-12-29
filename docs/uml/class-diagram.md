# Class Diagram and Entity-Relationship Diagram – CampusHub

**Owner:** Hamza (Member 3) · **Related:** issue #76, SRS section 6

A class diagram shows the **classes** of the system (here the database models),
their **attributes**, their main **methods**, and the **relationships** between
them with multiplicities (`1`, `0..1`, `0..*`).

- A plain line with an arrow (`-->`) is an association.
- A filled diamond (`*--`) is a composition: the part cannot exist without the
  whole, and it is deleted with it (for example a Ticket's attachments).

Foreign-key attributes are represented by the class relationships; the ER diagram lists every database column, including foreign keys.

## 1. Class diagram

```mermaid
classDiagram
    direction LR

    class User {
        +int id
        +str username
        +str email
        +str password_hash
        +str role
        +set_password(password)
        +check_password(password) bool
    }
    class UserProfile {
        +str user_type
        +str university_id
        +str phone
    }
    class Department {
        +int id
        +str name
        +str description
        +str icon
    }
    class PasswordResetToken {
        +int id
        +str token_hash
        +datetime expires_at
        +datetime used_at
    }
    class DeactivatedAccount {
        +datetime deactivated_at
    }
    class AuditLog {
        +int id
        +str action
        +str details
        +datetime created_at
    }
    class Setting {
        +str key
        +str value
    }
    class Ticket {
        +int id
        +str title
        +str description
        +str category
        +str priority
        +str status
        +str building
        +datetime created_at
        +datetime updated_at
    }
    class RequestType {
        +int id
        +str name
        +bool active
    }
    class Attachment {
        +int id
        +str filename
        +str storage_key
        +str content_type
        +int size_bytes
        +datetime created_at
    }
    class Comment {
        +int id
        +str body
        +datetime created_at
    }
    class InternalNote {
        +int id
        +str body
        +datetime created_at
    }
    class TicketHistory {
        +int id
        +str field
        +str old_value
        +str new_value
        +datetime created_at
    }
    class TicketRating {
        +int stars
        +str feedback
        +datetime created_at
    }
    class TicketEscalation {
        +datetime escalated_at
        +str reason
    }
    class Notification {
        +int id
        +str message
        +datetime created_at
        +datetime read_at
    }
    class Room {
        +int id
        +str name
        +str building
        +str kind
        +int capacity
        +bool active
        +bool needs_approval
    }
    class Booking {
        +int id
        +datetime start_at
        +datetime end_at
        +str purpose
        +str status
        +datetime created_at
        +datetime decided_at
        +str decision_note
    }
    class SchemaMigration {
        +str id
        +str description
        +datetime applied_at
    }

    User "1" -- "0..1" UserProfile : has
    UserProfile "0..*" --> "0..1" Department : belongs to
    User "1" -- "0..*" PasswordResetToken : can reset with
    User "1" -- "0..1" DeactivatedAccount : may be
    User "0..1" -- "0..*" DeactivatedAccount : deactivates
    User "0..1" -- "0..*" AuditLog : acts in
    User "0..1" -- "0..*" AuditLog : target of
    User "1" -- "0..*" Ticket : creates
    User "0..1" -- "0..*" Ticket : is assigned
    Ticket "0..*" --> "0..1" Department : sent to
    Ticket "0..*" --> "0..1" RequestType : of type
    Ticket "0..*" --> "0..1" Room : located in
    Department "1" -- "0..*" RequestType : offers
    Ticket "1" *-- "0..*" Attachment : has
    Ticket "1" *-- "0..*" Comment : has
    Ticket "1" *-- "0..*" InternalNote : has
    Ticket "1" *-- "0..*" TicketHistory : records
    Ticket "1" *-- "0..1" TicketRating : rated by requester
    Ticket "1" *-- "0..1" TicketEscalation : may have
    User "1" -- "0..*" Notification : receives
    Notification "0..*" --> "0..1" Ticket : about
    Room "1" *-- "0..*" Booking : has
    User "1" -- "0..*" Booking : makes
    User "0..1" -- "0..*" Booking : decides
    User "1" -- "0..*" Attachment : uploads
    User "1" -- "0..*" Comment : authors
    User "1" -- "0..*" InternalNote : authors
    User "0..1" -- "0..*" TicketHistory : acts in
    User "1" -- "0..*" TicketRating : rates
```

### Main business rules shown by the classes

| Class | Rule |
|---|---|
| User.role | One of `user`, `support`, `admin` |
| Ticket.status | `Open` → `In Progress` → `Resolved`, with reopening (see the SRS state diagram) |
| Ticket.priority | `Low` (72 h SLA), `Medium` (24 h), `High` (8 h) |
| Booking.status | `confirmed`, `pending`, `rejected`, `cancelled`; a room can never have two overlapping active bookings |
| Room | `kind` is `room` or `lab`; capacity 1–500 |
| PasswordResetToken | Only the hash is stored; valid for 30 minutes; used once |
| SchemaMigration | One row per applied migration, so each runs only once |

## 2. Entity-relationship diagram (database tables)

```mermaid
erDiagram
    USER ||--o| USER_PROFILE : has
    DEPARTMENT |o--o{ USER_PROFILE : groups
    USER ||--o{ TICKET : creates
    USER |o--o{ TICKET : "assigned to"
    DEPARTMENT |o--o{ TICKET : receives
    DEPARTMENT ||--o{ REQUEST_TYPE : offers
    REQUEST_TYPE |o--o{ TICKET : classifies
    ROOM |o--o{ TICKET : "location of"
    TICKET ||--o{ ATTACHMENT : has
    TICKET ||--o{ COMMENT : has
    TICKET ||--o{ INTERNAL_NOTE : has
    TICKET ||--o{ TICKET_HISTORY : records
    TICKET ||--o| TICKET_RATING : has
    TICKET ||--o| TICKET_ESCALATION : has
    USER ||--o{ NOTIFICATION : receives
    ROOM ||--o{ BOOKING : has
    USER ||--o{ BOOKING : makes
    USER ||--o{ PASSWORD_RESET_TOKEN : has
    USER ||--o| DEACTIVATED_ACCOUNT : has
    USER |o--o{ DEACTIVATED_ACCOUNT : deactivates
    USER |o--o{ AUDIT_LOG : "actor of"
    USER |o--o{ AUDIT_LOG : "target of"
    USER ||--o{ ATTACHMENT : uploads
    USER ||--o{ COMMENT : authors
    USER ||--o{ INTERNAL_NOTE : authors
    USER |o--o{ TICKET_HISTORY : acts
    USER ||--o{ TICKET_RATING : rates
    TICKET |o--o{ NOTIFICATION : concerns
    USER |o--o{ BOOKING : decides

    USER {
        int id PK
        varchar(80) username UK
        varchar(254) email UK
        varchar(255) password_hash
        varchar(20) role
    }
    USER_PROFILE {
        int user_id PK, FK
        varchar(10) user_type
        varchar(20) university_id
        varchar(20) phone
        int department_id FK "null"
    }
    DEPARTMENT {
        int id PK
        varchar(80) name UK
        varchar(200) description
        varchar(8) icon
    }
    DEACTIVATED_ACCOUNT {
        int user_id PK, FK
        datetime deactivated_at
        int deactivated_by_id FK "null"
    }
    PASSWORD_RESET_TOKEN {
        int id PK
        int user_id FK
        varchar(64) token_hash UK
        datetime expires_at
        datetime used_at "null"
    }
    AUDIT_LOG {
        int id PK
        int actor_id FK "null"
        int target_id FK "null"
        varchar(40) action
        varchar(200) details
        datetime created_at
    }
    SETTING {
        varchar(40) key PK
        varchar(40) value
    }
    TICKET {
        int id PK
        varchar(200) title
        text description
        varchar(30) category
        varchar(10) priority
        varchar(20) status
        int creator_id FK
        int request_type_id FK "null"
        int department_id FK "null"
        varchar(80) building
        int room_id FK "null"
        int assigned_to_id FK "null"
        datetime created_at
        datetime updated_at
    }
    REQUEST_TYPE {
        int id PK
        int department_id FK
        varchar(80) name
        boolean active
    }
    ATTACHMENT {
        int id PK
        int ticket_id FK
        int uploader_id FK
        varchar(180) filename
        varchar(40) storage_key UK
        varchar(40) content_type
        int size_bytes
        datetime created_at
    }
    COMMENT {
        int id PK
        int ticket_id FK
        int author_id FK
        text body
        datetime created_at
    }
    INTERNAL_NOTE {
        int id PK
        int ticket_id FK
        int author_id FK
        text body
        datetime created_at
    }
    TICKET_HISTORY {
        int id PK
        int ticket_id FK
        int actor_id FK "null"
        varchar(30) field
        varchar(200) old_value
        varchar(200) new_value
        datetime created_at
    }
    TICKET_RATING {
        int ticket_id PK, FK
        int rater_id FK
        int stars
        varchar(500) feedback
        datetime created_at
    }
    TICKET_ESCALATION {
        int ticket_id PK, FK
        datetime escalated_at
        varchar(200) reason
    }
    NOTIFICATION {
        int id PK
        int user_id FK
        int ticket_id FK "null"
        varchar(200) message
        datetime created_at
        datetime read_at "null"
    }
    ROOM {
        int id PK
        varchar(80) name UK
        varchar(80) building
        varchar(10) kind
        int capacity
        boolean active
        boolean needs_approval
    }
    BOOKING {
        int id PK
        int room_id FK
        int user_id FK
        datetime start_at
        datetime end_at
        varchar(200) purpose
        varchar(20) status
        datetime created_at
        int decided_by_id FK "null"
        datetime decided_at "null"
        varchar(200) decision_note
    }
    SCHEMA_MIGRATION {
        varchar(80) id PK
        varchar(200) description
        datetime applied_at
    }
```

