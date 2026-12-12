# Search and filter tickets

The Tickets page searches titles/descriptions (case-insensitive where supported
by SQLite) and ticket numbers, with combined status, priority, category,
department, request type, agent, building, room and UTC creation-date filters.
Percent and underscore characters are literal search text, not SQL wildcards.
Dates include the whole selected end day. Sort by newest, oldest, recently
updated or highest priority; pagination retains the active filters.

Users always see only their own tickets. Staff can search all tickets. Visibility
is applied before filters and pagination, so searching cannot expose someone
else's ticket or affect a user's visible result count. Invalid filters return
400 with validation messages and no results. Clear filters resets the list.
Fields with a None/unassigned choice can find legacy or unassigned tickets.
No database migration is required.

Demo: create tickets with different priorities/departments, search a title, add a
priority/date filter, change the sort and move between pages. Log in as another
regular user and repeat the same query to verify isolation.
