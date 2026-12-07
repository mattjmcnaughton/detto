"""Drafts and the editor against real Postgres, with the stub editor model."""

from fastapi.testclient import TestClient

from detto.config import Settings

NOTE = "I don't review more code now. I review the gate."
DRAFT = (
    "It’s worth noting that agents made writing cheap. Toyota cut defects by 90% "
    "once the line could stop itself. The agent is the new hire."
)


def sources(draft: dict) -> str:
    """One letter per character: t typed, s said, a ai."""
    out = ["?"] * len(draft["body_md"])
    for span in draft["spans"]:
        out[span["start"] : span["end"]] = span["source"][0] * (
            span["end"] - span["start"]
        )
    return "".join(out)


def quoted(draft: dict, note: dict) -> str:
    return draft["body_md"][note["start"] : note["end"]]


def setup_draft(client: TestClient) -> dict:
    idea = client.post("/api/ideas", json={"title": "Toyota"}).json()
    client.post("/api/captures", json={"body_md": NOTE, "idea_id": idea["id"]})
    draft = client.post(
        "/api/drafts", json={"title": "Toyota", "idea_id": idea["id"]}
    ).json()
    # Starting from the idea copies the note in as said text.
    assert draft["body_md"] == NOTE
    assert set(sources(draft)) == {"s"}
    saved = client.put(
        f"/api/drafts/{draft['id']}",
        json={"title": "Toyota", "body_md": DRAFT, "revision": draft["revision"]},
    ).json()
    assert set(sources(saved)) == {"t"}
    return saved


def test_review_leaves_anchored_notes_and_never_changes_the_text(make_client) -> None:
    client = make_client("author")
    draft = setup_draft(client)
    reviewed = client.post(
        f"/api/drafts/{draft['id']}/review", json={"revision": draft["revision"]}
    ).json()
    assert reviewed["body_md"] == DRAFT
    assert reviewed["revision"] == draft["revision"]
    assert reviewed["reviewed"] is True
    kinds = {n["kind"]: n for n in reversed(reviewed["notes"])}
    assert quoted(reviewed, kinds["flag"]) == "It’s worth noting that"
    assert kinds["your_words"]["your_line"] == "I don't review more code now."

    # Edits before a note move it; rewriting its quote detaches it.
    edited = "New opening. " + DRAFT.replace("90%", "a lot")
    after = client.put(
        f"/api/drafts/{draft['id']}",
        json={"title": "Toyota", "body_md": edited, "revision": draft["revision"]},
    ).json()
    notes = {n["text"]: n for n in after["notes"]}
    hedge = notes["Hedge. The sentence stands without it."]
    assert quoted(after, hedge) == "It’s worth noting that"
    assert notes["No source. Cite it, or say what you actually know."]["start"] is None


def test_accepting_notes_marks_said_and_ai_text_until_retyped(make_client) -> None:
    client = make_client("author")
    draft = setup_draft(client)
    url = f"/api/drafts/{draft['id']}"
    draft = client.post(f"{url}/review", json={"revision": draft["revision"]}).json()
    by_kind = {n["kind"]: n for n in draft["notes"]}

    # Your own line replaces the sentence and stays said text.
    mine = by_kind["your_words"]
    draft = client.post(
        f"{url}/notes/{mine['id']}/accept", json={"revision": draft["revision"]}
    ).json()
    assert draft["body_md"].startswith("I don't review more code now. Toyota")
    assert sources(draft).startswith("s" * len("I don't review more code now."))

    # A note with no suggestion cannot write into the draft.
    keep = by_kind["keep"]
    refused = client.post(
        f"{url}/notes/{keep['id']}/accept", json={"revision": draft["revision"]}
    )
    assert refused.status_code == 422

    # A rewrite is only a suggestion until accepted; then it is AI text.
    flag = next(n for n in draft["notes"] if n["text"].startswith("No source"))
    offered = client.post(
        f"{url}/notes/{flag['id']}/rewrite", json={"revision": draft["revision"]}
    ).json()
    assert offered["body_md"] == draft["body_md"]
    note = next(n for n in offered["notes"] if n["id"] == flag["id"])
    sentence = "Toyota cut defects by 90% once the line could stop itself."
    assert quoted(offered, note) == sentence
    assert note["suggestion"]
    draft = client.post(
        f"{url}/notes/{flag['id']}/accept", json={"revision": offered["revision"]}
    ).json()
    start = draft["body_md"].index(note["suggestion"])
    marks = sources(draft)[start : start + len(note["suggestion"])]
    assert set(marks) == {"a"}
    assert draft["ai_chars"] == len(note["suggestion"])

    # Retyping one AI word turns that word typed; the rest stays marked.
    retyped = draft["body_md"].replace("Toyota", "Honda", 1)
    draft = client.put(
        url, json={"title": "Toyota", "body_md": retyped, "revision": draft["revision"]}
    ).json()
    at = draft["body_md"].index("Honda")
    assert set(sources(draft)[at : at + len("Honda")]) == {"t"}
    assert 0 < draft["ai_chars"] < len(note["suggestion"])


def test_stale_revisions_and_other_peoples_drafts_are_refused(make_client) -> None:
    author, second = make_client("author"), make_client("second")
    draft = setup_draft(author)
    url = f"/api/drafts/{draft['id']}"
    stale = author.put(url, json={"title": "x", "body_md": "y", "revision": 1})
    assert stale.status_code == 409
    review = author.post(f"{url}/review", json={"revision": 1})
    assert review.status_code == 409
    assert second.get(url).status_code == 404
    assert second.post(f"{url}/review", json={"revision": 2}).status_code == 404
    assert second.get("/api/drafts").json() == {"drafts": []}


def test_locked_rules_are_always_on_and_tuning_reaches_the_editor(make_client) -> None:
    client = make_client("author")
    settings = client.get("/api/editor").json()
    locked = [r for r in settings["rules"] if r["locked"]]
    assert [r["text"] for r in locked] == [
        "Never rewrite my sentences unless I ask.",
        "Anything you write stays marked as AI text until I retype it.",
    ]
    assert all(r["id"] is None and r["enabled"] for r in locked)
    rule = next(r for r in settings["rules"] if not r["locked"])
    off = client.patch(f"/api/editor/rules/{rule['id']}", json={"enabled": False})
    assert off.json()["enabled"] is False
    skill = client.post(
        "/api/editor/skills",
        json={"name": "punchy", "instructions": "Flag long sentences."},
    ).json()
    draft = setup_draft(client)
    reviewed = client.post(
        f"/api/drafts/{draft['id']}/review",
        json={"revision": draft["revision"], "skill_id": skill["id"]},
    )
    assert reviewed.status_code == 200
    # Another author's skill looks the same as none.
    other = make_client("second")
    other_draft = setup_draft(other)
    stolen = other.post(
        f"/api/drafts/{other_draft['id']}/review",
        json={"revision": other_draft["revision"], "skill_id": skill["id"]},
    )
    assert stolen.status_code == 404


def test_editor_off_answers_503(settings: Settings, make_client) -> None:
    settings.editor_model = ""
    client = make_client("author")
    draft = setup_draft(client)
    response = client.post(
        f"/api/drafts/{draft['id']}/review", json={"revision": draft["revision"]}
    )
    assert response.status_code == 503
    assert client.get("/api/editor").json()["available"] is False


def test_draft_text_never_reaches_the_logs(make_client, capsys) -> None:
    client = make_client("author")
    canary = "Zebracanary quietly said 42% of the words."
    draft = client.post("/api/drafts", json={"title": "Canary"}).json()
    draft = client.put(
        f"/api/drafts/{draft['id']}",
        json={"title": "Canary", "body_md": canary, "revision": draft["revision"]},
    ).json()
    reviewed = client.post(
        f"/api/drafts/{draft['id']}/review", json={"revision": draft["revision"]}
    ).json()
    assert reviewed["notes"]
    out = capsys.readouterr()
    assert "editor_review" in out.out + out.err
    assert "Zebracanary" not in out.out + out.err
