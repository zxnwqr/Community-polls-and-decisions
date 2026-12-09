from tests.conftest import create_poll, future


def test_create_poll_success(client, alice):
    response = client.post(
        "/api/polls",
        json={"title": "  Team outing  ", "description": "Where?", "options": [" Park ", "Museum"]},
        headers=alice,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Team outing"
    assert [o["text"] for o in body["options"]] == ["Park", "Museum"]
    assert body["author"]["username"] == "alice"
    assert body["is_author"] is True
    assert body["is_closed"] is False
    assert body["total_votes"] == 0
    assert body["options_editable"] is True


def test_author_id_from_body_is_ignored(client, alice, bob):
    """The author always comes from the JWT, never from the request body."""
    poll = create_poll(client, alice, author_id=999)
    assert poll["author"]["username"] == "alice"


def test_create_poll_with_one_option_rejected(client, alice):
    response = client.post("/api/polls", json={"title": "Too few", "options": ["Only"]}, headers=alice)
    assert response.status_code == 422
    assert "options" in response.json()["detail"]


def test_create_poll_with_six_options_rejected(client, alice):
    response = client.post(
        "/api/polls", json={"title": "Too many", "options": ["a", "b", "c", "d", "e", "f"]}, headers=alice
    )
    assert response.status_code == 422


def test_create_poll_duplicate_or_empty_options_rejected(client, alice):
    duplicate = client.post("/api/polls", json={"title": "Dupes", "options": ["Yes", " yes "]}, headers=alice)
    assert duplicate.status_code == 422
    assert "unique" in duplicate.json()["detail"]
    empty = client.post("/api/polls", json={"title": "Empty", "options": ["Yes", "   "]}, headers=alice)
    assert empty.status_code == 422


def test_create_poll_invalid_title_and_past_closing_time(client, alice):
    short = client.post("/api/polls", json={"title": "ab", "options": ["a", "b"]}, headers=alice)
    assert short.status_code == 422
    past = client.post(
        "/api/polls",
        json={"title": "Past", "options": ["a", "b"], "closes_at": "2020-01-01T00:00:00Z"},
        headers=alice,
    )
    assert past.status_code == 422
    assert "future" in past.json()["detail"]


def test_list_polls_with_filters_and_search(client, alice, bob):
    lunch = create_poll(client, alice, title="Lunch place")
    create_poll(client, bob, title="Office music")
    closed = create_poll(client, alice, title="Old lunch question")
    client.post(f"/api/polls/{closed['id']}/close", headers=alice)

    all_polls = client.get("/api/polls").json()
    assert all_polls["total"] == 3
    assert all_polls["items"][0]["option_count"] == 3

    open_titles = {p["title"] for p in client.get("/api/polls?status=open").json()["items"]}
    assert open_titles == {"Lunch place", "Office music"}

    closed_items = client.get("/api/polls?status=closed").json()["items"]
    assert [p["id"] for p in closed_items] == [closed["id"]]

    mine = client.get("/api/polls?mine=true", headers=bob).json()["items"]
    assert [p["title"] for p in mine] == ["Office music"]

    search = client.get("/api/polls?q=LUNCH&status=open").json()["items"]
    assert [p["id"] for p in search] == [lunch["id"]]

    # LIKE wildcards are matched literally
    assert client.get("/api/polls?q=%25").json()["total"] == 0


def test_list_mine_requires_login(client):
    assert client.get("/api/polls?mine=true").status_code == 401


def test_get_poll_not_found(client):
    response = client.get("/api/polls/12345")
    assert response.status_code == 404
    assert response.json() == {"detail": "Poll not found"}


def test_update_poll_by_author(client, alice):
    poll = create_poll(client, alice)
    response = client.patch(
        f"/api/polls/{poll['id']}", json={"title": "Updated title", "description": None}, headers=alice
    )
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "Updated title"
    assert body["description"] is None
    # Fields that were not sent stay unchanged
    assert len(body["options"]) == 3


def test_title_and_description_editable_after_votes(client, alice, bob):
    poll = create_poll(client, alice)
    client.post(f"/api/polls/{poll['id']}/vote", json={"option_id": poll["options"][0]["id"]}, headers=bob)
    response = client.patch(f"/api/polls/{poll['id']}", json={"description": "Clarified"}, headers=alice)
    assert response.status_code == 200
    assert response.json()["description"] == "Clarified"


def test_other_user_cannot_edit_close_or_delete(client, alice, bob):
    poll = create_poll(client, alice)
    pid = poll["id"]

    edit = client.patch(f"/api/polls/{pid}", json={"title": "Hacked"}, headers=bob)
    assert edit.status_code == 403
    assert edit.json()["detail"] == "Only the poll author can perform this action"
    assert client.put(f"/api/polls/{pid}/options", json={"options": ["x", "y"]}, headers=bob).status_code == 403
    assert client.post(f"/api/polls/{pid}/close", headers=bob).status_code == 403
    assert client.delete(f"/api/polls/{pid}", headers=bob).status_code == 403

    # Nothing changed
    after = client.get(f"/api/polls/{pid}").json()
    assert after["title"] == poll["title"]
    assert after["is_closed"] is False


def test_replace_options_before_votes(client, alice):
    poll = create_poll(client, alice)
    response = client.put(f"/api/polls/{poll['id']}/options", json={"options": ["Tacos", "Ramen"]}, headers=alice)
    assert response.status_code == 200
    assert [o["text"] for o in response.json()["options"]] == ["Tacos", "Ramen"]


def test_replace_options_invalid_count(client, alice):
    poll = create_poll(client, alice)
    response = client.put(f"/api/polls/{poll['id']}/options", json={"options": ["Only"]}, headers=alice)
    assert response.status_code == 422


def test_close_poll(client, alice):
    poll = create_poll(client, alice)
    response = client.post(f"/api/polls/{poll['id']}/close", headers=alice)
    assert response.status_code == 200
    assert response.json()["is_closed"] is True
    again = client.post(f"/api/polls/{poll['id']}/close", headers=alice)
    assert again.status_code == 409
    edit = client.patch(f"/api/polls/{poll['id']}", json={"title": "Too late"}, headers=alice)
    assert edit.status_code == 409


def test_delete_poll_without_votes(client, alice):
    poll = create_poll(client, alice)
    response = client.delete(f"/api/polls/{poll['id']}", headers=alice)
    assert response.status_code == 204
    assert client.get(f"/api/polls/{poll['id']}").status_code == 404


def test_poll_with_votes_cannot_be_deleted(client, alice, bob):
    poll = create_poll(client, alice)
    client.post(f"/api/polls/{poll['id']}/vote", json={"option_id": poll["options"][1]["id"]}, headers=bob)
    response = client.delete(f"/api/polls/{poll['id']}", headers=alice)
    assert response.status_code == 409
    assert response.json()["detail"] == "A poll with votes cannot be deleted"
    assert client.get(f"/api/polls/{poll['id']}").status_code == 200


def test_closes_at_can_be_set_and_cleared(client, alice):
    poll = create_poll(client, alice, closes_at=future(48))
    assert poll["closes_at"] is not None
    response = client.patch(f"/api/polls/{poll['id']}", json={"closes_at": None}, headers=alice)
    assert response.status_code == 200
    assert response.json()["closes_at"] is None
