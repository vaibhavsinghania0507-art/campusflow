import time
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from app import registrations
from app.clock import now

PASSWORD = "workshop123"


# ---------- Helpers ----------


def join(client, name, organizer=False):
    """Signs someone up, logs them in and returns their login header."""
    email = f"{name}@example.com"
    client.post("/auth/signup", json={"name": name, "email": email, "password": PASSWORD})
    token = client.post("/auth/login", data={"username": email, "password": PASSWORD}).json()["access_token"]
    header = {"Authorization": f"Bearer {token}"}
    if organizer:
        client.post("/auth/become-organizer", json={"code": "test-code"}, headers=header)
    return header


def details(days=7, **changes):
    start = now().replace(microsecond=0) + timedelta(days=days)
    event = {
        "title": "Intro to Git",
        "description": "Hands-on workshop",
        "venue": "SJT 401",
        "starts_at": start.isoformat(),
        "ends_at": (start + timedelta(hours=2)).isoformat(),
        "capacity": 50,
    }
    return {**event, **changes}


def make_event(client, organizer, publish=True, **changes):
    event_id = client.post("/events", json=details(**changes), headers=organizer).json()["id"]
    if publish:
        assert client.post(f"/events/{event_id}/publish", headers=organizer).status_code == 200
    return event_id


# ---------- Accounts ----------


def test_signup_hides_password_and_refuses_duplicates(client):
    person = {"name": "Harshil", "email": "harshil@example.com", "password": PASSWORD}
    first = client.post("/auth/signup", json=person)
    assert first.status_code == 201
    assert "password" not in first.text
    person["email"] = "HARSHIL@example.com"
    assert client.post("/auth/signup", json=person).status_code == 409


def test_wrong_login_and_fake_token(client):
    join(client, "harshil")
    wrong = client.post("/auth/login", data={"username": "harshil@example.com", "password": "nope"})
    nobody = client.post("/auth/login", data={"username": "nobody@example.com", "password": "nope"})
    assert wrong.status_code == nobody.status_code == 401
    assert wrong.json() == nobody.json()
    assert client.get("/auth/me", headers={"Authorization": "Bearer fake"}).status_code == 401


def test_organizer_needs_the_invite_code(client):
    harshil = join(client, "harshil")
    assert client.post("/auth/become-organizer", json={"code": "guess"}, headers=harshil).status_code == 403
    assert client.post("/events", json=details(), headers=harshil).status_code == 403


# ---------- Events ----------


def test_draft_is_hidden_until_published(client):
    aiden = join(client, "aiden", organizer=True)
    event_id = make_event(client, aiden, publish=False)
    assert client.get("/events").json() == []
    assert client.get(f"/events/{event_id}").status_code == 404
    assert client.post(f"/events/{event_id}/publish", headers=aiden).status_code == 200
    assert client.get("/events").json()[0]["id"] == event_id
    assert client.post(f"/events/{event_id}/publish", headers=aiden).status_code == 409


def test_bad_event_details_are_refused(client):
    aiden = join(client, "aiden", organizer=True)
    backwards = details()
    backwards["ends_at"] = backwards["starts_at"]
    assert client.post("/events", json=backwards, headers=aiden).status_code == 422
    assert client.post("/events", json=details(capacity=0), headers=aiden).status_code == 422
    past = client.post("/events", json=details(days=-1), headers=aiden).json()["id"]
    assert client.post(f"/events/{past}/publish", headers=aiden).status_code == 409


def test_organizers_cannot_touch_each_others_events(client):
    aiden, other = join(client, "aiden", organizer=True), join(client, "other", organizer=True)
    event_id = make_event(client, aiden)
    assert client.put(f"/events/{event_id}", json=details(), headers=other).status_code == 404
    assert client.post(f"/events/{event_id}/cancel", headers=other).status_code == 404
    assert client.get(f"/events/{event_id}/participants", headers=other).status_code == 404


def test_search(client):
    aiden = join(client, "aiden", organizer=True)
    make_event(client, aiden, title="Intro to Git")
    make_event(client, aiden, title="Robotics night")
    found = client.get("/events", params={"search": "robot"}).json()
    assert [event["title"] for event in found] == ["Robotics night"]
    assert client.get("/events", params={"search": "%"}).json() == []


# ---------- Registering ----------


def test_register_cancel_and_come_back(client):
    aiden, harshil = join(client, "aiden", organizer=True), join(client, "harshil")
    url = f"/events/{make_event(client, aiden)}/register"
    assert client.post(url, headers=harshil).status_code == 201
    assert client.post(url, headers=harshil).status_code == 409
    assert len(client.get("/me/registrations", headers=harshil).json()) == 1
    assert client.delete(url, headers=harshil).status_code == 204
    assert client.get("/me/registrations", headers=harshil).json() == []
    assert client.delete(url, headers=harshil).status_code == 404
    assert client.post(url, headers=harshil).status_code == 201


def test_full_event(client):
    aiden = join(client, "aiden", organizer=True)
    first, second = join(client, "first"), join(client, "second")
    event_id = make_event(client, aiden, capacity=1)
    assert client.post(f"/events/{event_id}/register", headers=first).status_code == 201
    assert client.get(f"/events/{event_id}").json()["seats_left"] == 0
    assert client.post(f"/events/{event_id}/register", headers=second).status_code == 409
    client.delete(f"/events/{event_id}/register", headers=first)
    assert client.post(f"/events/{event_id}/register", headers=second).status_code == 201


def test_two_students_cannot_take_the_last_seat_together(client, monkeypatch):
    real_count = registrations.count_registered

    def slow_count(db, event_id):
        """Pauses after counting, so that the requests really do overlap."""
        total = real_count(db, event_id)
        time.sleep(0.05)
        return total

    monkeypatch.setattr(registrations, "count_registered", slow_count)
    aiden = join(client, "aiden", organizer=True)
    students = [join(client, f"student{i}") for i in range(8)]
    event_id = make_event(client, aiden, capacity=1)
    with ThreadPoolExecutor(8) as pool:
        answers = list(pool.map(
            lambda student: client.post(f"/events/{event_id}/register", headers=student).status_code,
            students,
        ))
    assert sorted(answers) == [201] + [409] * 7


def test_cancelled_event(client):
    aiden, harshil = join(client, "aiden", organizer=True), join(client, "harshil")
    event_id = make_event(client, aiden)
    client.post(f"/events/{event_id}/register", headers=harshil)
    assert client.post(f"/events/{event_id}/cancel", headers=aiden).json()["status"] == "cancelled"
    assert client.post(f"/events/{event_id}/cancel", headers=aiden).status_code == 409
    assert client.get("/events").json() == []
    assert client.get("/me/registrations", headers=harshil).json()[0]["status"] == "cancelled"
    assert client.post(f"/events/{event_id}/register", headers=join(client, "late")).status_code == 409


def test_capacity_cannot_go_below_registrations(client):
    aiden = join(client, "aiden", organizer=True)
    event_id = make_event(client, aiden)
    for name in ("one", "two"):
        client.post(f"/events/{event_id}/register", headers=join(client, name))
    assert client.put(f"/events/{event_id}", json=details(capacity=1), headers=aiden).status_code == 409
    assert client.put(f"/events/{event_id}", json=details(capacity=2), headers=aiden).status_code == 200


# ---------- Saving and participants ----------


def test_save_twice_then_unsave(client):
    aiden, harshil = join(client, "aiden", organizer=True), join(client, "harshil")
    url = f"/events/{make_event(client, aiden)}/save"
    assert client.put(url, headers=harshil).status_code == 204
    assert client.put(url, headers=harshil).status_code == 204
    assert len(client.get("/me/saved", headers=harshil).json()) == 1
    assert client.delete(url, headers=harshil).status_code == 204
    assert client.get("/me/saved", headers=harshil).json() == []


def test_participant_list_and_csv(client):
    aiden, harshil = join(client, "aiden", organizer=True), join(client, "harshil")
    client.post("/auth/signup", json={"name": "=1+1", "email": "trick@example.com", "password": PASSWORD})
    trick = client.post("/auth/login", data={"username": "trick@example.com", "password": PASSWORD}).json()
    event_id = make_event(client, aiden)
    client.post(f"/events/{event_id}/register", headers=harshil)
    client.post(f"/events/{event_id}/register", headers={"Authorization": f"Bearer {trick['access_token']}"})
    people = client.get(f"/events/{event_id}/participants", headers=aiden).json()
    assert [person["name"] for person in people] == ["harshil", "=1+1"]
    assert client.get(f"/events/{event_id}/participants", headers=harshil).status_code == 403
    assert "'=1+1,trick@example.com" in client.get(f"/events/{event_id}/participants.csv", headers=aiden).text



def test_clashing_events(client):
    aiden, harshil = join(client, "aiden", organizer=True), join(client, "harshil")
    first = make_event(client, aiden, title="Intro to Git")
    second = make_event(client, aiden, title="Robotics night")
    other_day = make_event(client, aiden, days=8)
    assert client.post(f"/events/{first}/register", headers=harshil).status_code == 201
    answer = client.post(f"/events/{second}/register", headers=harshil)
    assert answer.status_code == 409
    assert "Intro to Git" in answer.json()["detail"]
    assert client.post(f"/events/{other_day}/register", headers=harshil).status_code == 201