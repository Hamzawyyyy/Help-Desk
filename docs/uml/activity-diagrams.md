# Activity Diagrams – CampusHub

**Owner:** Fatma (Member 4) · **Related:** issue #76, SRS sections 3.4, 3.6 and 3.7

An activity diagram shows the **steps of a process** in order, with decisions
(diamonds) and the different outcomes. These two diagrams show the life of a
support ticket and the SLA escalation process.

## 1. Ticket lifecycle (from creation to closing)

```mermaid
flowchart TD
    Start((" ")) --> Login{"Logged in?"}
    Login -- "No" --> DoLogin("Log in or register") --> Form
    Login -- "Yes" --> Form("Fill in the Create ticket form")
    Form --> Valid{"Form valid?"}
    Valid -- "No" --> ShowErrors("Show messages and keep the entered values") --> Form
    Valid -- "Yes" --> Save("Save ticket with status Open<br/>record history, start SLA clock")
    Save --> Auto{"Auto-assignment on?"}
    Auto -- "Yes" --> Pick("Assign least busy technician<br/>of the department and notify them")
    Auto -- "No" --> Manual("Staff assigns a technician manually")
    Pick --> Work
    Manual --> Work("Technician sets status to In Progress")
    Work --> Talk("Comments with the requester<br/>internal notes between staff")
    Talk --> Solved{"Problem solved?"}
    Solved -- "No, needs more information" --> BackOpen("Set back to Open") --> Work
    Solved -- "Yes" --> Resolve("Set status to Resolved<br/>requester is notified")
    Resolve --> Happy{"Requester satisfied?"}
    Happy -- "Yes" --> Rate("Requester rates 1-5 stars (optional)") --> Done(((" ")))
    Happy -- "No" --> Within{"Within 7 days of resolving?"}
    Within -- "Yes" --> Reopen("Requester reopens with a reason<br/>old rating is removed") --> Work
    Within -- "No" --> NewTicket("Requester creates a new ticket") --> Done
    classDef startNode fill:#000,stroke:#000
    classDef endNode fill:#000,stroke:#000,stroke-width:4px
    class Start startNode
    class Done endNode
```

### How to read it

- UML activity notation: the **black dot** is the start, the **circled black dot** is the end,
  **rounded rectangles** are actions and **diamonds** are decisions.
- Every arrow out of a diamond has a label with the answer to the question.
- Every status change and edit is written to the ticket history automatically,
  and the affected people get a notification.

## 2. SLA monitoring and escalation

```mermaid
flowchart TD
    S((" ")) --> Created("Ticket created") --> Deadline("Deadline = created time + SLA hours<br/>High 8 h, Medium 24 h, Low 72 h")
    Deadline --> Check{"Ticket resolved?"}
    Check -- "Yes" --> Met{"Resolved before the deadline?"}
    Met -- "Yes" --> SlaMet("SLA met") --> E(((" ")))
    Met -- "No" --> SlaMissed("SLA missed") --> E
    Check -- "No" --> Left{"Time left?"}
    Left -- "More than 25%" --> OnTrack("Show On track") --> Wait("Wait") --> Check
    Left -- "Less than 25%" --> Soon("Show Due soon") --> Wait
    Left -- "None" --> Overdue("Show Overdue")
    Overdue --> Already{"Already escalated?"}
    Already -- "Yes" --> Wait
    Already -- "No" --> Escalate("Escalate: from the SLA board<br/>or the escalate-overdue command")
    Escalate --> Notify("Notify the assigned technician and every admin") --> Wait
    classDef startNode fill:#000,stroke:#000
    classDef endNode fill:#000,stroke:#000,stroke-width:4px
    class S startNode
    class E endNode
```

### Notes

- A ticket is escalated **only once**, so people are not notified again and again.
- The SLA board shows the counts of each state, so staff can see the most urgent work first.
