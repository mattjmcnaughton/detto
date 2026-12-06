"""Sign-in admission and the ideas and captures API against real Postgres."""


def test_only_verified_allowlisted_emails_get_a_session(make_client) -> None:
    for code in ("stranger", "unverified"):
        client = make_client(code)
        assert "detto_session" not in client.cookies
        assert client.get("/api/ideas").status_code == 401
    assert make_client("author").get("/api/ideas").status_code == 200


def test_login_state_is_single_use(make_client) -> None:
    client = make_client("author")
    login = client.get("/api/auth/login")
    state = login.headers["location"].split("state=")[1]
    assert (
        client.get(f"/api/auth/callback?state={state}&code=author").status_code == 303
    )
    replay = client.get(f"/api/auth/callback?state={state}&code=author")
    assert replay.status_code == 401


def test_writes_need_the_csrf_token(make_client) -> None:
    client = make_client("author")
    client.headers.pop("x-csrf-token")
    assert client.post("/api/ideas", json={"title": "x"}).status_code == 403


def test_capture_unfiled_then_file_it_under_an_idea(make_client) -> None:
    client = make_client("author")
    note = "Toyota *built the checking in*.\n\n- every station"
    capture = client.post("/api/captures", json={"body_md": note}).json()
    assert capture["idea_id"] is None
    listing = client.get("/api/ideas").json()
    assert listing == {"ideas": [], "unfiled_count": 1}

    filed = client.patch(
        f"/api/captures/{capture['id']}",
        json={"new_idea_title": "What software can learn from Toyota"},
    ).json()
    idea = client.get(f"/api/ideas/{filed['idea_id']}").json()
    assert idea["title"] == "What software can learn from Toyota"
    # The note is stored exactly as written, Markdown included.
    assert [c["body_md"] for c in idea["captures"]] == [note]
    assert client.get("/api/ideas").json()["unfiled_count"] == 0


def test_filing_moves_an_idea_to_the_top_and_counts_sessions(make_client) -> None:
    client = make_client("author")
    older = client.post("/api/ideas", json={"title": "Older"}).json()
    client.post("/api/ideas", json={"title": "Newer"})
    for text in ("one", "two"):
        client.post("/api/captures", json={"body_md": text, "idea_id": older["id"]})
    ideas = client.get("/api/ideas").json()["ideas"]
    assert [(i["title"], i["capture_count"]) for i in ideas] == [
        ("Older", 2),
        ("Newer", 0),
    ]
    detail = client.get(f"/api/ideas/{older['id']}").json()
    assert [c["body_md"] for c in detail["captures"]] == ["two", "one"]


def test_people_never_see_or_file_into_each_others_ideas(make_client) -> None:
    author, second = make_client("author"), make_client("second")
    idea = author.post("/api/ideas", json={"title": "Mine"}).json()
    author.post("/api/captures", json={"body_md": "private", "idea_id": idea["id"]})

    assert second.get("/api/ideas").json() == {"ideas": [], "unfiled_count": 0}
    assert second.get(f"/api/ideas/{idea['id']}").status_code == 404
    stolen = second.post("/api/captures", json={"body_md": "x", "idea_id": idea["id"]})
    assert stolen.status_code == 404


def test_choosing_an_idea_and_a_new_title_is_refused(make_client) -> None:
    client = make_client("author")
    idea = client.post("/api/ideas", json={"title": "A"}).json()
    response = client.post(
        "/api/captures",
        json={"body_md": "x", "idea_id": idea["id"], "new_idea_title": "B"},
    )
    assert response.status_code == 422
    assert client.get("/api/ideas").json()["unfiled_count"] == 0


def test_readyz_checks_the_schema_revision(make_client) -> None:
    client = make_client("author")
    assert client.get("/readyz").json() == {"status": "ready"}


def test_logout_ends_the_session(make_client) -> None:
    client = make_client("author")
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/ideas").status_code == 401
