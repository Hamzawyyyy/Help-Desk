# Department-specific request types

Admins manage types at **Admin → Request types** (`/admin/request-types`). Add a
name and an existing department, then rename or deactivate types as needed.
Names are unique within each department. A type cannot be moved to another
department because doing so could invalidate existing tickets; create a new type
instead. Existing types are deactivated rather than deleted. Management changes
use the existing audit log and admin permissions.

The Create/Edit ticket form offers a request type alongside the department.
JavaScript filters its options by department; without JavaScript all choices
remain labelled and the server enforces the same rules. A selected type must
belong to the ticket's department and be active. Existing tickets can keep an
unchanged inactive type. A general ticket may omit both department and type.
Category remains the broad existing classification; request type identifies the
specific campus service. Existing visibility and editing permissions apply.

After pulling:

```powershell
.\.venv\Scripts\python -m flask --app run db-upgrade
.\.venv\Scripts\python -m flask --app run seed-campus
.\.venv\Scripts\python -m flask --app run seed-request-types
```

The seed command adds missing defaults for the existing IT Services, Facilities,
Library and Student Affairs departments. It does not create departments, delete
custom types, rename anything or re-enable inactive types. Running it again is
safe. Admins can add custom types for other departments through the page.

Migration `0006_ticket_request_type` adds a nullable indexed request-type reference
to existing tickets. The new RequestType table is created by the migration runner.
Old tickets remain general and keep their data. Detail pages show saved types;
changes reuse the existing workflow history.

Demo: create a type for IT Services as admin, create a ticket in that department,
select the type and a room, and save. Reopen/Edit to check persistence. Try a type
from a different department (rejected server-side); deactivate a type and check
it is unavailable on new tickets while existing tickets retain it. Verify that a
regular user cannot open or POST to the management page.
