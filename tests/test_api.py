"""API tests: real HTTP requests against the app, backed by a throwaway DB."""


def register(client, email):
    r = client.post("/auth/register", json={"email": email, "password": "password123"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['token']}"}


def test_index_answers_get_and_head(client):
    assert client.get("/").status_code == 200
    r = client.head("/")
    assert r.status_code == 200
    assert r.content == b""  # HEAD: headers only


def test_register_then_login(client):
    register(client, "login@test.dev")
    r = client.post(
        "/auth/login", json={"email": "login@test.dev", "password": "password123"}
    )
    assert r.status_code == 200
    assert r.json()["token"]


def test_duplicate_email_rejected(client):
    register(client, "dupe@test.dev")
    r = client.post(
        "/auth/register", json={"email": "dupe@test.dev", "password": "password123"}
    )
    assert r.status_code == 409


def test_wrong_password_rejected(client):
    register(client, "wrongpw@test.dev")
    r = client.post(
        "/auth/login", json={"email": "wrongpw@test.dev", "password": "not-the-password"}
    )
    assert r.status_code == 401


def test_short_password_rejected(client):
    r = client.post("/auth/register", json={"email": "short@test.dev", "password": "abc"})
    assert r.status_code == 422


def test_routes_require_token(client):
    for path in ("/problems", "/queue", "/stats", "/stats/patterns"):
        assert client.get(path).status_code == 401


def test_new_problem_is_due_immediately(client):
    h = register(client, "queue@test.dev")
    r = client.post(
        "/problems",
        json={"name": "Group Anagrams", "pattern": "Arrays & Hashing"},
        headers=h,
    )
    assert r.status_code == 201
    queue = client.get("/queue", headers=h).json()
    assert [p["name"] for p in queue] == ["Group Anagrams"]


def test_good_rep_schedules_tomorrow_and_clears_queue(client):
    h = register(client, "rep@test.dev")
    pid = client.post("/problems", json={"name": "Two Sum"}, headers=h).json()["id"]
    r = client.post(f"/problems/{pid}/reps", json={"grade": 2}, headers=h)
    body = r.json()
    assert r.status_code == 200
    assert body["interval_days"] == 1
    assert body["rep_count"] == 1
    assert client.get("/queue", headers=h).json() == []


def test_users_cannot_touch_each_others_problems(client):
    h1 = register(client, "owner@test.dev")
    h2 = register(client, "intruder@test.dev")
    pid = client.post("/problems", json={"name": "Valid Parentheses"}, headers=h1).json()["id"]
    r = client.post(f"/problems/{pid}/reps", json={"grade": 2}, headers=h2)
    assert r.status_code == 404
    assert client.get("/problems", headers=h2).json() == []


def test_patch_updates_only_sent_fields(client):
    h = register(client, "edit@test.dev")
    pid = client.post(
        "/problems",
        json={"name": "Two Sum", "pattern": "Arrays", "notes": "hash map"},
        headers=h,
    ).json()["id"]
    r = client.patch(
        f"/problems/{pid}",
        json={"name": "Two Sum II", "url": "https://leetcode.com/problems/two-sum"},
        headers=h,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Two Sum II"
    assert body["url"] == "https://leetcode.com/problems/two-sum"
    assert body["pattern"] == "Arrays"  # untouched
    assert body["notes"] == "hash map"  # untouched
    assert body["archived"] is False


def test_patch_rejects_empty_name(client):
    h = register(client, "editbad@test.dev")
    pid = client.post("/problems", json={"name": "3Sum"}, headers=h).json()["id"]
    assert client.patch(f"/problems/{pid}", json={"name": ""}, headers=h).status_code == 422


def test_patch_other_users_problem_404(client):
    h1 = register(client, "editowner@test.dev")
    h2 = register(client, "editintruder@test.dev")
    pid = client.post("/problems", json={"name": "LRU Cache"}, headers=h1).json()["id"]
    r = client.patch(f"/problems/{pid}", json={"name": "stolen"}, headers=h2)
    assert r.status_code == 404


def test_archive_removes_from_queue_and_stats_but_keeps_history(client):
    h = register(client, "archive@test.dev")
    pid = client.post(
        "/problems", json={"name": "Two Sum", "pattern": "Arrays"}, headers=h
    ).json()["id"]
    client.post("/problems", json={"name": "Min Stack", "pattern": "Stack"}, headers=h)
    client.post(f"/problems/{pid}/reps", json={"grade": 0}, headers=h)

    r = client.patch(f"/problems/{pid}", json={"archived": True}, headers=h)
    assert r.json()["archived"] is True

    assert [p["name"] for p in client.get("/queue", headers=h).json()] == ["Min Stack"]
    s = client.get("/stats", headers=h).json()
    assert s["problems"] == 1
    assert s["total_reps"] == 0  # the archived problem's rep is hidden, not deleted
    assert [r["pattern"] for r in client.get("/stats/patterns", headers=h).json()] == ["Stack"]

    # still visible in the library, flagged, with history intact
    lib = client.get("/problems", headers=h).json()
    archived = next(p for p in lib if p["id"] == pid)
    assert archived["archived"] is True
    assert archived["rep_count"] == 1


def test_restore_puts_problem_and_history_back(client):
    h = register(client, "restore@test.dev")
    pid = client.post("/problems", json={"name": "Coin Change"}, headers=h).json()["id"]
    client.post(f"/problems/{pid}/reps", json={"grade": 0}, headers=h)
    client.patch(f"/problems/{pid}", json={"archived": True}, headers=h)
    client.patch(f"/problems/{pid}", json={"archived": False}, headers=h)
    s = client.get("/stats", headers=h).json()
    assert s["problems"] == 1
    assert s["total_reps"] == 1  # history came back with the problem


def test_pattern_stats_groups_and_counts(client):
    h = register(client, "patterns@test.dev")
    arrays = {"pattern": "Arrays & Hashing"}
    p1 = client.post("/problems", json={"name": "Two Sum", **arrays}, headers=h).json()["id"]
    client.post("/problems", json={"name": "Group Anagrams", **arrays}, headers=h)
    p3 = client.post("/problems", json={"name": "Min Stack", "pattern": "Stack"}, headers=h).json()["id"]

    client.post(f"/problems/{p1}/reps", json={"grade": 0}, headers=h)  # fail
    client.post(f"/problems/{p1}/reps", json={"grade": 2}, headers=h)
    client.post(f"/problems/{p3}/reps", json={"grade": 2}, headers=h)

    rows = client.get("/stats/patterns", headers=h).json()
    assert [r["pattern"] for r in rows] == ["Arrays & Hashing", "Stack"]

    arrays_row, stack_row = rows
    assert arrays_row["problems"] == 2
    assert arrays_row["total_reps"] == 2
    assert arrays_row["failed_reps"] == 1
    assert arrays_row["due_today"] == 1  # Group Anagrams unrepped; Two Sum rescheduled

    assert stack_row["problems"] == 1
    assert stack_row["total_reps"] == 1
    assert stack_row["failed_reps"] == 0
    assert stack_row["due_today"] == 0


def test_pattern_stats_handles_missing_pattern_and_no_reps(client):
    h = register(client, "nopattern@test.dev")
    client.post("/problems", json={"name": "Word Ladder"}, headers=h)
    rows = client.get("/stats/patterns", headers=h).json()
    assert rows == [
        {"pattern": "", "problems": 1, "total_reps": 0, "failed_reps": 0, "due_today": 1}
    ]


def test_pattern_stats_only_count_own_problems(client):
    h1 = register(client, "mine@test.dev")
    h2 = register(client, "theirs@test.dev")
    client.post("/problems", json={"name": "Two Sum", "pattern": "Arrays"}, headers=h1)
    assert client.get("/stats/patterns", headers=h2).json() == []


def test_stats_counts(client):
    h = register(client, "stats@test.dev")
    pid = client.post("/problems", json={"name": "3Sum"}, headers=h).json()["id"]
    client.post("/problems", json={"name": "Course Schedule"}, headers=h)
    client.post(f"/problems/{pid}/reps", json={"grade": 0}, headers=h)
    s = client.get("/stats", headers=h).json()
    assert s["problems"] == 2
    assert s["total_reps"] == 1
    assert s["reps_last_7_days"] == 1
    assert s["due_today"] == 1  # Course Schedule still due; 3Sum pushed to tomorrow
