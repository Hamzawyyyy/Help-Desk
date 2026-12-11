# Ticket departments and locations

Tickets can now refer to the existing campus Department and Room tables.
Department, building and room are optional so old tickets and general questions
remain valid. New and edit forms validate database IDs, reject inactive room
selection and mismatched room/building choices, and show the saved location on
the detail page. The room's building is used when only a room is selected.
Selecting a location does not create or reserve a booking.

Authenticated homepage service cards preselect their department. Cards for the
fallback service directory (before departments are seeded) remain general links.
Automatic assignment already prefers the selected department's support team;
no new assignment mechanism is introduced. Editing a department does not silently
reassign an existing ticket. Existing permissions and workflow history apply.

After pulling, run:

```powershell
.\.venv\Scripts\python -m flask --app run db-upgrade
.\.venv\Scripts\python -m flask --app run db-status
```

Migration `0005_ticket_department` adds nullable department/room references and a
building field to existing ticket tables, preserving old data. It is safe to run
again. `init-db` alone cannot upgrade existing columns.

Demo: seed campus departments/rooms using the existing commands, log in, choose
Create ticket on a service card, select a building/room, save and reopen. Change
the department/location through Edit ticket. Other users still cannot view or
edit the ticket. To exercise department-specific automatic assignment, configure
an active support technician's team and enable the existing admin switch.
