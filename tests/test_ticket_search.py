from datetime import datetime
from urllib.parse import urlencode
import pytest
from app import db
from app.models import Ticket, RequestType
from app.member2_auth.models import Department
from app.member5_platform.booking import Room
from test_tickets import users, login


@pytest.fixture
def searchable(app, users):
    with app.app_context():
        dept=Department(name="Search department")
        room=Room(name="Search room",building="North")
        db.session.add_all([dept,room]);db.session.flush()
        kind=RequestType(name="Printer service",department_id=dept.id)
        db.session.add(kind);db.session.flush()
        first=Ticket(title="Campus printer 100%",description="Paper_jam",category="Technical",priority="High",status="Open",creator_id=users["owner"],department_id=dept.id,room_id=room.id,building="North",request_type_id=kind.id,assigned_to_id=users["agent"],created_at=datetime(2026,1,2,23,59))
        second=Ticket(title="Library help",description="Borrowing",category="General",priority="Low",status="Resolved",creator_id=users["owner"],created_at=datetime(2026,1,3))
        private=Ticket(title="Private printer",description="Secret printer",category="Technical",priority="High",creator_id=users["other"],department_id=dept.id)
        db.session.add_all([first,second,private]);db.session.commit()
        return {"first":first.id,"second":second.id,"private":private.id,"department_id":dept.id,"room_id":room.id,"request_type_id":kind.id,"assigned_to_id":users["agent"]}


def search(client, **values): return client.get('/tickets?'+urlencode(values))


@pytest.mark.parametrize("filters",[{"q":"PRINTER"},{"q":"Paper_jam"},{"q":"%"},{"status":"Open"},{"priority":"High"},{"category":"Technical"},{"building":"North"},{"from":"2026-01-02","to":"2026-01-02"}])
def test_filters_find_matching_visible_ticket(client,users,searchable,filters):
    login(client,"owner")
    response=search(client,**filters)
    assert response.status_code==200
    assert b"Campus printer 100%" in response.data and b"Library help" not in response.data
    assert b"Private printer" not in response.data and b"Secret printer" not in response.data


@pytest.mark.parametrize("key",["department_id","room_id","request_type_id","assigned_to_id"])
def test_relationship_filters(client,users,searchable,key):
    login(client,"owner")
    response=search(client,**{key:searchable[key]})
    assert b"Campus printer 100%" in response.data and b"Library help" not in response.data
    assert b"Private printer" not in response.data
    assert b"Library help" in search(client,**{key:"none"}).data


def test_combined_filters_id_and_staff_visibility(client,users,searchable):
    login(client,"owner")
    response=search(client,q="printer",department_id=searchable["department_id"],priority="High",status="Open")
    assert response.status_code==200 and b"Campus printer 100%" in response.data
    assert b"Library help" in search(client,q=str(searchable["second"])).data
    assert b"Private printer" not in search(client,q=str(searchable["private"])).data
    from conftest import post_form
    post_form(client,"/auth/logout");login(client,"agent")
    assert b"Private printer" in search(client,q="printer").data


@pytest.mark.parametrize("filters",[{"status":"Closed"},{"priority":"Urgent"},{"category":"Bad"},{"department_id":"١"},{"room_id":"9"*100},{"assigned_to_id":"99999"},{"request_type_id":"-1"},{"sort":"title; DROP TABLE ticket"},{"from":"bad"},{"to":"9999-12-31"},{"from":"2026-02-30"},{"from":"2026-02-02","to":"2026-01-01"},{"page":"-1"},{"q":"x"*201}])
def test_invalid_filters_are_rejected(client,users,searchable,filters):
    login(client,"owner")
    response=search(client,**filters)
    assert response.status_code==400
    assert b"Campus printer 100%" not in response.data and b"Private printer" not in response.data


def test_sorting_and_empty_results(client,users,searchable):
    login(client,"owner")
    for sort in ("oldest","priority"):
        page=search(client,sort=sort).data
        assert page.index(b"Campus printer 100%") < page.index(b"Library help")
    assert b"No tickets match" in search(client,q="does-not-exist").data
    assert b"No tickets match" in search(client,q="%_wildcard").data


def test_pagination_preserves_filters_and_scopes_before_count(client,app,users,searchable):
    with app.app_context():
        for index in range(22):
            db.session.add(Ticket(title=f"Page needle {index}",description="d",category="General",priority="Low",creator_id=users["owner"]))
        db.session.commit()
    login(client,"owner")
    first=search(client,q="Page needle",priority="Low",sort="oldest")
    assert first.data.count(b'<td><a href="/tickets/')==20
    assert b'q=Page+needle' in first.data and b'priority=Low' in first.data and b'page=2' in first.data
    second=search(client,q="Page needle",priority="Low",sort="oldest",page=2)
    assert second.data.count(b'<td><a href="/tickets/')==2


def test_visibility_still_requires_login_and_known_role(client,users,searchable):
    assert search(client,q="printer").status_code==302
    login(client,"unknown")
    assert search(client,q="printer").status_code==403
