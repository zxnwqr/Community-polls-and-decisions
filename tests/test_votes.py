import threading
from datetime import datetime, timedelta, timezone

from sqlalchemy import update

from app.models import Poll
from app.services.poll_service import _percentage
from tests.conftest import auth_headers, create_poll


def vote(client, poll_id, option_id, headers):
    return client.post(f"/api/polls/{poll_id}/vote", json={"option_id": option_id}, headers=headers)


def test_vote_success_and_has_voted(client, alice, bob):
    poll = create_poll(client, alice)
    option_id = poll["options"][1]["id"]
    response = vote(client, poll["id"], option_id, bob)
    assert response.status_code == 201
    assert response.json()["option_id"] == option_id

    detail = client.get(f"/api/polls/{poll['id']}", headers=bob).json()
    assert detail["has_voted"] is True
    assert detail["my_option_id"] == option_id
    assert detail["total_votes"] == 1
    assert detail["options_editable"] is False

    # Anonymous view never reports has_voted
    assert client.get(f"/api/polls/{poll['id']}").json()["has_voted"] is False


def test_vote_requires_login(client, alice):
    poll = create_poll(client, alice)
    response = client.post(f"/api/polls/{poll['id']}/vote", json={"option_id": poll["options"][0]["id"]})
    assert response.status_code == 401


def test_duplicate_vote_rejected(client, alice, bob):
    poll = create_poll(client, alice)
    assert vote(client, poll["id"], poll["options"][0]["id"], bob).status_code == 201
    second = vote(client, poll["id"], poll["options"][1]["id"], bob)
    assert second.status_code == 409
    assert second.json()["detail"] == "You have already voted in this poll"


def test_vote_on_manually_closed_poll_rejected(client, alice, bob):
    poll = create_poll(client, alice)
    client.post(f"/api/polls/{poll['id']}/close", headers=alice)
    response = vote(client, poll["id"], poll["options"][0]["id"], bob)
    assert response.status_code == 409
    assert response.json()["detail"] == "Voting is closed for this poll"


def test_vote_after_closing_time_rejected(client, db, alice, bob):
    poll = create_poll(client, alice)
    # Simulate the closing time passing (the API itself only accepts future times)
    db.execute(
        update(Poll).where(Poll.id == poll["id"]).values(closes_at=datetime.now(timezone.utc) - timedelta(minutes=1))
    )
    db.commit()

    assert client.get(f"/api/polls/{poll['id']}").json()["is_closed"] is True
    assert vote(client, poll["id"], poll["options"][0]["id"], bob).status_code == 409
    closed_ids = [p["id"] for p in client.get("/api/polls?status=closed").json()["items"]]
    assert poll["id"] in closed_ids


def test_option_from_another_poll_rejected(client, alice, bob):
    poll_a = create_poll(client, alice, title="Poll A")
    poll_b = create_poll(client, alice, title="Poll B")
    response = vote(client, poll_a["id"], poll_b["options"][0]["id"], bob)
    assert response.status_code == 400
    assert response.json()["detail"] == "Option does not belong to this poll"


def test_vote_on_missing_poll(client, bob):
    assert vote(client, 999, 1, bob).status_code == 404


def test_options_frozen_after_first_vote(client, alice, bob):
    poll = create_poll(client, alice)
    vote(client, poll["id"], poll["options"][0]["id"], bob)
    response = client.put(f"/api/polls/{poll['id']}/options", json={"options": ["New", "Options"]}, headers=alice)
    assert response.status_code == 409
    assert response.json()["detail"] == "Options cannot be changed after the first vote"
    texts = [o["text"] for o in client.get(f"/api/polls/{poll['id']}").json()["options"]]
    assert texts == ["Pizza", "Sushi", "Salad"]


def test_results_counts_and_percentages(client, alice, bob):
    poll = create_poll(client, alice)
    pizza, sushi, salad = (o["id"] for o in poll["options"])
    carol = auth_headers(client, "carol")

    vote(client, poll["id"], pizza, alice)
    vote(client, poll["id"], pizza, bob)
    vote(client, poll["id"], sushi, carol)

    body = client.get(f"/api/polls/{poll['id']}/results").json()
    assert body["total_votes"] == 3
    results = {r["option_id"]: r for r in body["results"]}
    assert results[pizza]["count"] == 2 and results[pizza]["percentage"] == 66.7
    assert results[sushi]["count"] == 1 and results[sushi]["percentage"] == 33.3
    assert results[salad]["count"] == 0 and results[salad]["percentage"] == 0.0


def test_results_zero_votes(client, alice):
    poll = create_poll(client, alice)
    body = client.get(f"/api/polls/{poll['id']}/results").json()
    assert body["total_votes"] == 0
    assert all(r["count"] == 0 and r["percentage"] == 0.0 for r in body["results"])
    assert [r["text"] for r in body["results"]] == ["Pizza", "Sushi", "Salad"]


def test_results_rounding_half_up(client, alice):
    """Results through the API: 1 of 8 votes = 12.5%, 7 of 8 = 87.5%."""
    poll = create_poll(client, alice, options=["A", "B"])
    a, b = (o["id"] for o in poll["options"])
    users = [auth_headers(client, f"user{i}") for i in range(8)]
    vote(client, poll["id"], a, users[0])
    for headers in users[1:]:
        vote(client, poll["id"], b, headers)
    results = client.get(f"/api/polls/{poll['id']}/results").json()["results"]
    assert [r["percentage"] for r in results] == [12.5, 87.5]


def test_percentage_rounds_half_up():
    # Python's round(6.25, 1) gives 6.2 (banker's rounding); the API must give 6.3
    assert _percentage(1, 16) == 6.3
    assert _percentage(1, 40) == 2.5
    assert _percentage(2, 3) == 66.7
    assert _percentage(0, 0) == 0.0
    assert _percentage(5, 5) == 100.0


def test_concurrent_duplicate_votes_only_one_succeeds(client, alice, bob):
    poll = create_poll(client, alice)
    option_id = poll["options"][0]["id"]
    statuses = []
    barrier = threading.Barrier(8)

    def worker():
        barrier.wait()
        statuses.append(vote(client, poll["id"], option_id, bob).status_code)

    threads = [threading.Thread(target=worker) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert sorted(statuses) == [201] + [409] * 7
    assert client.get(f"/api/polls/{poll['id']}/results").json()["total_votes"] == 1
