from helpdesk.law import load_chunks, load_sections, split_parts


def test_all_183_sections_are_there():
    sections = load_sections()
    assert list(sections) == list(range(1, 184))
    assert all(s["title"] and s["text"] and s["chapter_name"] for s in sections.values())


def test_known_sections():
    sections = load_sections()
    assert sections[44]["title"] == "Sick leave"
    assert "twelve days" in sections[44]["text"]
    assert sections[31]["chapter"] == 7
    assert "1.5 times" in sections[31]["text"]


def test_no_page_headers_left():
    assert not any("lawcommission" in s["text"] for s in load_sections().values())


def test_changed_sections_have_an_update():
    sections = load_sections()
    assert "SIXTY" in sections[147]["update"]["note"]
    assert "WEEK" in sections[40]["update"]["note"]
    assert sections[44]["update"] is None


def test_split_skips_numbers_inside_a_sentence():
    text = "(1) First rule. (2) See sub-section (1) for more. (3) Last rule."
    assert split_parts(text) == ["(1) First rule.", "(2) See sub-section (1) for more.", "(3) Last rule."]


def test_every_section_can_be_searched():
    assert {c.section for c in load_chunks()} == set(range(1, 184))


def test_every_section_has_a_topic():
    from helpdesk.topics import topic_of
    sections = load_sections()
    topics = {n: topic_of(n, s["chapter"]) for n, s in sections.items()}
    assert (topics[44], topics[45], topics[31], topics[147]) == ("leave", "maternity", "working_hours", "leaving")
    assert topic_of(0, 0) == "ask_hr"
