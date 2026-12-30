def ask(client, question):
    r = client.post("/api/ask", json={"question": question})
    assert r.status_code == 200
    return r.json()


def test_pages_open(client, hr):
    assert client.get("/").status_code == 200
    assert client.get("/hr", auth=hr).status_code == 200
    assert client.get("/api/health").json()["ok"]


def test_answer_has_the_section(client):
    a = ask(client, "How many sick days?")
    assert a["section"] == 44 and a["ticket_code"] is None


def test_unsure_question_goes_to_hr_and_the_reply_comes_back(client, hr):
    code = ask(client, "Where is my payslip?")["ticket_code"]
    assert client.get(f"/api/tickets/{code}").json()["reply"] is None
    waiting = client.get("/api/hr/tickets", auth=hr).json()
    assert [t["question"] for t in waiting] == ["Where is my payslip?"]
    client.post(f"/api/hr/tickets/{waiting[0]['id']}/reply", json={"reply": "In the portal."}, auth=hr)
    assert client.get(f"/api/tickets/{code}").json()["reply"] == "In the portal."
    assert client.get("/api/hr/tickets", auth=hr).json() == []


def test_off_topic_does_not_bother_hr(client, hr):
    assert ask(client, "What is the weather?")["ticket_code"] is None
    assert client.get("/api/hr/tickets", auth=hr).json() == []


def test_staff_can_ask_for_a_person(client):
    a = ask(client, "How many sick days?")
    url = f"/api/questions/{a['id']}/send-to-hr"
    assert client.post(url).json()["ticket_code"]
    assert client.post(url).status_code == 409


def test_feedback_and_numbers(client, hr):
    a = ask(client, "How many sick days?")
    ask(client, "What is the weather?")
    client.post(f"/api/questions/{a['id']}/feedback", json={"helpful": True})
    s = client.get("/api/hr/stats", auth=hr).json()
    assert (s["questions"], s["answered"], s["off_topic"], s["helpful"]) == (2, 1, 1, 1)


def test_hr_pages_need_the_password(client):
    for url in ("/hr", "/api/hr/tickets", "/api/hr/stats"):
        assert client.get(url).status_code == 401
        assert client.get(url, auth=("hr", "wrong")).status_code == 401


def test_bad_input(client):
    assert client.post("/api/ask", json={"question": "a"}).status_code == 422
    assert client.post("/api/ask", json={"question": "x" * 501}).status_code == 422
    assert client.get("/api/sections/184").status_code == 404
    assert client.get("/api/tickets/nope").status_code == 404
    assert client.post("/api/questions/999/feedback", json={"helpful": True}).status_code == 404


def test_hr_can_give_the_right_section(client, hr):
    ask(client, "Where is my payslip?")
    ticket = client.get("/api/hr/tickets", auth=hr).json()[0]
    url = f"/api/hr/tickets/{ticket['id']}/reply"
    assert client.post(url, json={"reply": "ok", "right_section": 200}, auth=hr).status_code == 422
    assert client.post(url, json={"reply": "ok", "right_section": 0}, auth=hr).json()["ok"]
