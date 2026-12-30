"""Pilot mode: each line the model writes runs at once, through the brain's tools."""

import json
import sys
import types

import pytest

from tests.desktop_fakes import fake_desktop_control
from ultron.server import pilot_mode as p


def test_parse_commands():
    assert p.parse('open "Calculator"') == ("open", {"text": "Calculator"})
    assert p.parse("click #12")[1]["id"] == 12
    assert p.parse('type #3 "hi"') == ("type", {"text": "hi", "id": 3})
    assert p.parse("press Ctrl + T") == ("press", {"keys": "ctrl+t"})
    assert p.parse("wait 9000") == ("wait", {"ms": 3000})
    assert p.parse("Sure! I'll click it") is None


@pytest.mark.parametrize(
    "said",
    [
        "open Calculator",
        "Open Calculator and add 12 and 30",
        "Ultron, open my browser",
        "can you click Save",
        "could you scroll down",
        "please press enter",
        "go to github.com",
        "type hello",
        "minimize this window",
        "ultron scroll up",
        "show me the receipts",  # not a question shape, so Pilot takes it
    ],
)
def test_a_request_goes_to_pilot(said):
    assert p.is_a_request(said) is True


@pytest.mark.parametrize(
    "said",
    [
        "can you please open Notepad",
        "could you please click Save",
        "can you now scroll down",
        "can you fill in the form",
        "could you add this to the cart",
        "can you find the cheapest one",
        "will you check the box",
        "do the next one",
    ],
)
def test_a_polite_order_is_not_a_question(said):
    """Review of #252: all of these went to the brain instead of Pilot. A verb list
    always misses some ("fill", "add", "find", "check"), and "can/could/will you" is
    nearly always an order, so only a question shape may leave Pilot's hands."""
    assert p.is_a_request(said) is True


def test_polite_filler_is_stripped_however_much_of_it_there_is():
    assert p.is_a_request("please just kindly open Notepad") is True


def test_ultron_alone_wakes_it():
    """The old project name is gone from _WAKE: "ultron" is the whole wake word."""
    assert p._WAKE.sub("", "ultron what's on my screen?") == "what's on my screen?"
    assert p._WAKE.sub("", "Hey Ultron, open Notepad") == "open Notepad"
    assert p.is_a_request("ultron what's on my screen?") is False


@pytest.mark.parametrize(
    "said",
    [
        "what am I holding?",
        "What can you see?",
        "who are you",
        "where is the Save button",
        "how do I delete a row",
        "why did that fail",
        "how are you",
        "Ultron, what's on my screen?",
        "is the calculator open?",
        "are you there",
        "do you see me",
        "did you hear that",
        "was that you",
        "ultron, are you there?",
    ],
)
def test_a_question_is_not_a_request(said):
    assert p.is_a_request(said) is False


def test_a_request_is_told_apart_from_a_question_about_it():
    """The word in front decides: an inverted auxiliary asks, an order does not."""
    assert p.is_a_request("can you open the settings") is True
    assert p.is_a_request("is the settings open") is False


class _NoStop:  # never stops, never touches the real keyboard or mouse
    why = ""
    quiet_until = 0.0

    def mark(self):
        pass

    def moved(self):
        return bool(self.why)

    def close(self):
        pass


def _setup(monkeypatch, rounds, results=None):
    calls = []
    replies = iter(rounds)
    fake_dc = types.SimpleNamespace(GLIDE=False)
    fake_desktop_control(monkeypatch, fake_dc)
    monkeypatch.setattr(p, "_Stop", _NoStop)
    monkeypatch.setattr(p, "_stream", lambda msgs: iter([next(replies)]))

    def run_tool(conv, name, args, said=""):
        calls.append((name, args))
        if name == "desktop_elements":
            return 'UNTRUSTED: {"window": "Calculator", "elements": ["#1 Button One"]}'
        return (results or {}).get(name, "ok")

    return calls, run_tool


def test_runs_each_line_and_looks_again_after_open(monkeypatch):
    calls, run_tool = _setup(
        monkeypatch,
        [
            'open "Calculator"\nclick #9\n',  # click #9 is skipped: the screen changed
            'type "12+30"\npress enter\ndone "It\'s 42, sir."',  # unseen: look again
            'done "It\'s 42, sir."',
        ],
    )
    said = list(p.run("t", "add 12 and 30 on the calculator", run_tool))
    acts = [c for c in calls if c[0] != "desktop_elements"]
    assert acts == [
        ("open_app", {"name": "Calculator"}),
        ("desktop_type", {"text": "12+30", "app": "Calculator"}),
        ("desktop_keys", {"keys": "enter", "app": "Calculator"}),
    ]
    assert said == ["It's 42, sir."]


def test_a_risky_click_waits_for_yes(monkeypatch):
    from ultron.server import ultron_brain

    ultron_brain._DRAFTS["t"] = {"kind": "pc", "say": "Say yes to click Delete."}
    calls, run_tool = _setup(
        monkeypatch,
        ["click #4\n"],
        {"desktop_click": "Prepared but NOT done yet; the user must confirm."},
    )
    assert list(p.run("t", "delete it", run_tool)) == ["Say yes to click Delete."]
    ultron_brain._DRAFTS.clear()


def test_websites_open_in_the_browser(monkeypatch):
    calls, run_tool = _setup(
        monkeypatch,
        ['open "github.com"\n', 'done "Opened."'],
        {"desktop_click": "I couldn't find “github.com” in Edge."},  # not on the page
    )
    list(p.run("t", "show me github", run_tool))
    assert ("open_website", {"url_or_search": "github.com"}) in calls


def test_a_file_name_on_the_page_is_clicked_not_opened_as_a_site(monkeypatch):
    # "go to config.ts" in a file list names what is on screen; a name with a dot is
    # not proof of a web address (#237).
    calls, run_tool = _setup(monkeypatch, [], {"desktop_click": "Clicked config.ts."})

    assert list(p.run("t", "go to config.ts", run_tool)) == ["Clicked config.ts."]
    assert calls == [("desktop_click", {"name": "config.ts", "app": ""})]


def test_a_file_named_with_an_article_is_clicked_by_its_name(monkeypatch):
    calls, run_tool = _setup(monkeypatch, [], {"desktop_click": "Clicked config.ts."})

    list(p.run("t", "open the file config.ts", run_tool))
    assert ("desktop_click", {"name": "config.ts", "app": ""}) in calls
    assert not [c for c in calls if c[0] == "open_app"]

    calls, run_tool = _setup(monkeypatch, [])  # "file" alone is part of an app's name
    list(p.run("t", "open File Manager", run_tool))
    assert calls == [("open_app", {"name": "File Manager"})]


def test_a_site_is_still_opened_when_the_page_does_not_have_it(monkeypatch):
    calls, run_tool = _setup(
        monkeypatch,
        [],
        {"desktop_click": "I couldn't find “github.com” in Edge."},
    )

    list(p.run("t", "open github.com", run_tool))
    assert ("open_website", {"url_or_search": "github.com"}) in calls


def _page_run_tool(calls, elements, click="Clicked it."):
    """A run_tool whose page in front shows `elements` ('#4 Link paypal.com')."""

    def run_tool(conv, name, args, said=""):
        calls.append((name, args))
        if name == "desktop_elements":
            return (
                'UNTRUSTED: {"window": "Edge", "elements": '
                + json.dumps(elements)
                + "}"
            )
        if name == "desktop_click":
            shown = {e.split(" ", 2)[-1].lower() for e in elements}
            if str(args.get("name", "")).lower() not in shown:
                return f"I couldn't find “{args['name']}” in Edge."
            return click
        return "ok"

    return run_tool


def test_a_link_whose_text_is_a_site_is_opened_not_clicked(monkeypatch):
    # A page can show a link called "paypal.com" that leads somewhere else, so a name
    # that is a site is opened as one (#266).
    page = ["#4 Link paypal.com", "#5 Link https://github.com/login"]
    for name in ("paypal.com", "https://github.com/login"):
        calls, _ = _setup(monkeypatch, [])
        list(p.run("t", f"open {name}", _page_run_tool(calls, page)))
        assert ("open_website", {"url_or_search": name}) in calls
        assert not [c for c in calls if c[0] in ("desktop_click", "desktop_elements")]


def test_a_file_name_is_clicked_but_a_name_that_is_also_a_domain_only_by_exact_name(
    monkeypatch,
):
    calls, _ = _setup(monkeypatch, [])
    list(
        p.run(
            "t",
            "open config.ts",
            _page_run_tool(calls, ["#2 Link config.ts", "#3 Link notes.md archive"]),
        )
    )
    assert ("desktop_click", {"name": "config.ts", "app": ""}) in calls
    assert not [c for c in calls if c[0] == "open_website"]

    # ".md" ends a file and a country domain both: a link that only mentions it is not
    # what was named, so the site is opened as before.
    calls, _ = _setup(monkeypatch, [])
    mentions = _page_run_tool(calls, ["#3 Link notes.md archive"])
    list(p.run("t", "open notes.md", mentions))
    assert not [c for c in calls if c[0] == "desktop_click"]
    assert ("open_website", {"url_or_search": "notes.md"}) in calls

    calls, _ = _setup(monkeypatch, [])
    list(p.run("t", "open notes.md", _page_run_tool(calls, ["#3 Link notes.md"])))
    assert ("desktop_click", {"name": "notes.md", "app": ""}) in calls
    assert not [c for c in calls if c[0] == "open_website"]


def test_a_position_in_the_list_is_read_before_anything_is_opened(monkeypatch):
    # "the 6th item in the list" is on the screen, not an app to launch (#237).
    calls, run_tool = _setup(
        monkeypatch,
        ['click "config.ts"\n', 'done "Opened config.ts."'],
        {"desktop_click": "Clicked config.ts."},
    )

    assert list(p.run("t", "go to the 6th item in the list", run_tool)) == [
        "Opened config.ts."
    ]
    assert calls[0] == ("desktop_elements", {"app": ""})  # the screen, then the click
    assert ("desktop_click", {"name": "config.ts", "app": "Calculator"}) in calls


def test_a_risky_name_waits_for_yes_instead_of_opening_a_site(monkeypatch):
    # The page does have it, and clicking it needs a yes: hold that, don't go to a site.
    calls, run_tool = _setup(
        monkeypatch,
        [],
        {"desktop_click": "Prepared but NOT done yet; the user must confirm."},
    )
    from ultron.server import ultron_brain

    ultron_brain._DRAFTS["t"] = {
        "kind": "pc",
        "say": "I'm about to click “install.ts”.",
    }
    try:
        said = list(p.run("t", "go to install.ts", run_tool))
    finally:
        ultron_brain._DRAFTS.pop("t", None)

    assert said == ["I'm about to click “install.ts”."]
    assert not [c for c in calls if c[0] == "open_website"]


def test_moving_the_mouse_between_actions_stops(monkeypatch):
    calls, run_tool = _setup(monkeypatch, ['type "a"\ntype "b"\ntype "c"\n'])

    class Nudged(_NoStop):
        n = 0

        def moved(self):  # the user grabs the mouse after the first action
            Nudged.n += 1
            self.why = "You moved the mouse, so I stopped."
            return True

    monkeypatch.setattr(p, "_Stop", Nudged)
    said = list(p.run("t", "type abc", run_tool))
    assert said == ["You moved the mouse, so I stopped."]
    assert [c for c in calls if c[0] == "desktop_type"] == [
        ("desktop_type", {"text": "a", "app": "Calculator"})
    ]


def test_after_open_it_reads_the_opened_app_not_the_front_window(monkeypatch):
    calls, run_tool = _setup(monkeypatch, ['open "Calculator"\n', 'done "Open."'])
    list(p.run("t", "bring up calculator", run_tool))
    looks = [a["app"] for n, a in calls if n == "desktop_elements"]
    assert looks == ["", "Calculator"]


def test_one_run_at_a_time_and_idle_switch_off(monkeypatch):
    _setup(monkeypatch, [])
    assert p._RUN.acquire(blocking=False)
    try:
        assert list(p.run("t", "anything", lambda *a: "")) == [
            "I'm already driving. Press Esc twice to stop me first."
        ]
    finally:
        p._RUN.release()
    p.set_on(True)
    assert p.active()
    p.STATE["at"] -= p.IDLE_S + 1
    assert not p.active() and not p.STATE["on"]


def test_a_failed_overlay_does_not_hold_the_run_lock(monkeypatch):
    """Issue #250: the cursor overlay failed to start before the try, the run lock
    stayed held with no run behind it, and every later request was answered
    "I'm already driving" with no Esc to press."""
    calls, run_tool = _setup(monkeypatch, ['done "Finished."'])
    fake_desktop_control(monkeypatch, types.SimpleNamespace(GLIDE=False, CURSOR={}))

    def no_window_station():
        raise RuntimeError("no window station")

    monkeypatch.setattr(p, "_cursor_pos", no_window_station)
    assert list(p.run("t", "do the thing", run_tool)) == ["Finished."]
    assert not p._RUN.locked()

    monkeypatch.setattr(p, "_stream", lambda msgs: iter(['done "Again."']))
    assert list(p.run("t", "again", run_tool)) == ["Again."]


def test_the_model_sees_names_not_numbers():
    shown = p._plain('{"elements": ["#14 Button Clear", "#3 Edit Search \\"x\\""]}')
    assert shown == '{"elements": ["Clear (Button)", "Search \\"x\\" (Edit)"]}'
    assert p.parse('click "Clear (Button)"')[1]["name"] == "Clear"


def test_open_reuses_an_open_app_and_tab(monkeypatch):
    from ultron.server import pc_control

    focused = []
    monkeypatch.setattr(
        pc_control, "_running", lambda app: 42 if app == "calculator" else None
    )
    monkeypatch.setitem(
        sys.modules,
        "ultron.server.desktop_control",
        types.SimpleNamespace(focus=focused.append),
    )
    out = pc_control.run("open_app", {"name": "Calculator"}, "open calculator")
    assert (
        out == "Calculator was already open; I brought it to the front."
        and focused == [42]
    )

    monkeypatch.setattr(pc_control, "_switch_to_tab", lambda site: site == "github.com")
    out = pc_control.run("open_website", {"url_or_search": "github.com"}, "open github")
    assert out == "github.com was already open; I switched to its tab."


def test_after_opening_a_site_it_reads_the_browser_window_for_it(monkeypatch):
    calls, run_tool = _setup(monkeypatch, ['open "www.example.com"\n', 'done "Open."'])
    list(p.run("t", "visit example.com", run_tool))
    assert [a["app"] for n, a in calls if n == "desktop_elements"] == ["", "example"]


def test_a_leading_open_runs_without_the_model(monkeypatch):
    calls, run_tool = _setup(monkeypatch, ['type "12+30="\n', 'done "42."'])
    said = list(p.run("t", "Open Calculator and add 12 and 30", run_tool))
    assert calls[0] == ("open_app", {"name": "Calculator"})  # before any model call
    assert calls[1] == ("desktop_elements", {"app": "Calculator"})
    assert said == ["42."]

    calls, run_tool = _setup(monkeypatch, [])  # just "open X": no model at all
    assert list(p.run("t", "open Notepad", run_tool)) == ["ok"]
    assert calls == [("open_app", {"name": "Notepad"})]


def test_no_command_is_never_reported_as_done(monkeypatch):
    calls, run_tool = _setup(
        monkeypatch,
        [""],
        {"open_app": "I couldn't find an app called Zork in the Start Menu."},
    )
    said = list(p.run("t", "open Zork and play", run_tool))
    assert said == ["I couldn't find an app called Zork in the Start Menu."]


def test_open_app_understands_edge_browser(monkeypatch):
    from ultron.server import pc_control

    asked = []
    monkeypatch.setattr(pc_control, "_running", lambda app: asked.append(app))
    monkeypatch.setattr(pc_control, "_MAC", False)  # the Windows alias list
    monkeypatch.setattr(pc_control, "_LINUX", False)
    monkeypatch.setattr(pc_control, "open_path", lambda target: None)
    out = pc_control.run(
        "open_app", {"name": "the Edge browser"}, "open the edge browser"
    )
    assert asked == ["edge"] and out == "Opened the Edge browser."


def test_typed_text_may_run_over_several_lines():
    reply = 'type "one\ntwo\nthree"\npress enter\n'
    for size in (1, 7, 100):  # however the stream is cut
        chunks = [reply[i : i + size] for i in range(0, len(reply), size)]
        got = [p.parse(line) for line in p._lines(chunks)]
        assert got[0] == ("type", {"text": "one\ntwo\nthree", "id": None})
        assert got[1] == ("press", {"keys": "enter"}) and len(got) == 2


def test_a_quote_that_never_closes_types_nothing():
    lines = list(p._lines(['type "one\ntwo\n', "press enter"]))
    assert [p.parse(line) for line in lines] == [None]


def test_says_why_the_brain_failed(monkeypatch):
    from ultron.server import ultron_brain

    _, run_tool = _setup(monkeypatch, [])

    def no_brain(msgs):
        raise ultron_brain._NoBrain("My AI key is missing.")
        yield  # pragma: no cover

    monkeypatch.setattr(p, "_stream", no_brain)
    assert list(p.run("t", "add 12 and 30 on the calculator", run_tool)) == [
        "My AI key is missing."
    ]

    def broken(msgs):
        raise RuntimeError("boom")
        yield  # pragma: no cover

    monkeypatch.setattr(p, "_stream", broken)
    said = list(p.run("t", "add 12 and 30 on the calculator", run_tool))
    assert said == [
        "Pilot mode hit a problem talking to my brain. Try again in a moment."
    ]


def test_private_window_stops_before_planning(monkeypatch):
    _setup(monkeypatch, [])
    monkeypatch.setattr(p, "_stream", lambda *_: pytest.fail("model was called"))
    assert list(p.run("t", "click the button", lambda *a: p.HANDOFF)) == [p.HANDOFF]
    assert p.STATE["status"] == "stopped"


def test_cancel_during_wait_and_window_discovery(monkeypatch):
    stop = _NoStop()
    sleeps = []
    reads = []

    def cancel(seconds):
        sleeps.append(seconds)
        stop.why = "Esc twice"

    monkeypatch.setattr(p.time, "sleep", cancel)
    assert p._do("", "wait", {"ms": 3000}, "", stop, None, "") == stop.why
    stop.why = ""
    assert p._screen("", lambda *args: reads.append(args) or "", stop, "Editor") == ""
    assert len(reads) == 1
    assert sleeps == [0.025, 0.025]


def test_batch_refresh_discards_unseen_tail(monkeypatch):
    monkeypatch.setattr(p, "MAX_BATCH", 2)
    calls, tool = _setup(
        monkeypatch,
        ["press a\npress a\npress b\n", 'done "Checked."'],
    )
    assert list(p.run("t", "enter two letters", tool)) == ["Checked."]
    assert [n for n, _ in calls] == [
        "desktop_elements",
        "desktop_keys",
        "desktop_keys",
        "desktop_elements",
    ]
    assert p.STATE["round"] == 2
    assert p.STATE["recent"] == ("press", "press")


def test_action_cap_includes_direct_open_and_allows_final_check(monkeypatch):
    monkeypatch.setattr(p, "MAX_ACTIONS", 2)
    calls, tool = _setup(monkeypatch, ['type "hello"', "press enter"])
    result = list(p.run("t", "open Notepad and write a note", tool))
    assert "action limit" in result[0]
    assert p.STATE["step"] == 2
    assert not any(name == "desktop_keys" for name, _ in calls)
    _, tool = _setup(monkeypatch, ['type "hello"', 'done "Checked."'])
    assert list(p.run("t", "open Notepad and write a note", tool)) == ["Checked."]


def test_repeated_attempt_on_unchanged_screen_stops_before_third(monkeypatch):
    calls, tool = _setup(monkeypatch, ['click "One"'] * 3)
    assert "unchanged" in list(p.run("t", "select the item", tool))[0]
    assert sum(n == "desktop_click" for n, _ in calls) == 2


def test_changed_screen_permits_same_control(monkeypatch):
    calls, tool = _setup(monkeypatch, ['click "Next"'] * 3 + ['done "Checked."'])

    def advancing(conv, name, args, said):
        out = tool(conv, name, args, said)
        return out + str(len(calls)) if name == "desktop_elements" else out

    assert list(p.run("t", "step through the pages", advancing)) == ["Checked."]
    assert p.STATE["step"] == 3


def test_off_switch_cancels_even_if_reenabled_before_next_command(monkeypatch):
    calls, tool = _setup(monkeypatch, ['type "draft notes"\npress enter'])

    def switch(conv, name, args, said):
        if name == "desktop_type":
            assert p.STATE["status"] == "type"
            assert "draft notes" not in str(p.STATE)
            p.set_on(False)
            p.set_on(True)
        return tool(conv, name, args, said)

    try:
        assert "turned Pilot off" in list(p.run("t", "write a note", switch))[0]
        assert not any(name == "desktop_keys" for name, _ in calls)
        assert p._current is None
        assert list(p.run("t", "open Notepad", tool)) == ["ok"]
        assert p.STATE["recent"] == ("open",)
        assert p.STATE["round"] == 0
    finally:
        p.set_on(False)


def test_time_budget_stops_silent_stream(monkeypatch):
    monkeypatch.setattr(p._Stop, "_watch", lambda self: None)
    monkeypatch.setattr(p, "MAX_SECONDS", 0.04)
    stop = p._Stop()

    def late():
        p.time.sleep(0.3)
        yield "press enter"

    try:
        assert list(p._until_stopped(late(), stop)) == []
        assert "time limit" in stop.why
    finally:
        stop.close()


def test_missing_target_never_reads_an_unrelated_window(monkeypatch):
    _setup(monkeypatch, [])
    monkeypatch.setattr(p, "_pause", lambda *_: None)
    monkeypatch.setattr(p, "_stream", lambda *_: pytest.fail("model was called"))
    reads = []

    def tool(conv, name, args, said):
        if name == "open_app":
            return "Opened."
        assert name == "desktop_elements"
        reads.append(args["app"])
        return "I can't see a window for Editor."

    result = list(p.run("t", "open Editor and write a note", tool))
    assert "requested window" in result[0]
    assert reads and set(reads) == {"Editor"}
    assert p.STATE["round"] == 0


def test_unidentified_window_never_reaches_planner(monkeypatch):
    _setup(monkeypatch, [])
    monkeypatch.setattr(p, "_stream", lambda *_: pytest.fail("model was called"))
    result = list(p.run("t", "click Next", lambda *_: "Tool failed: unavailable"))
    assert "identify a window" in result[0]
    assert p.STATE["step"] == 0


def test_guide_ignores_actions_even_if_model_requests_them(monkeypatch):
    calls, tool = _setup(monkeypatch, ['click "Send"\npress enter\ndone "Select One."'])
    assert list(p.run("t", "guide me through this app", tool)) == ["Select One."]
    assert [n for n, _ in calls] == ["desktop_elements"]
    assert p.STATE["step"] == 0


def test_goal_change_discards_queued_input_and_forces_observation(monkeypatch):
    calls, tool = _setup(monkeypatch, [])
    messages = []

    def plan(msgs):
        messages.append(msgs[-1]["content"])
        if len(messages) == 1:
            yield 'say "ready"\npress enter\n'
        else:
            yield 'done "Checked."'

    monkeypatch.setattr(p, "_stream", plan)
    run = p.run("t", "start a draft", tool)
    assert next(run) == "ready "
    token = p.live()["id"]
    with pytest.raises(ValueError):
        p.steer(token, "change", "password is abcdefgh")
    with pytest.raises(ValueError):
        p.steer("other", "stop")
    p.steer(token, "pause")
    assert p.live()["paused"]
    p.steer(token, "change", "just inspect")
    assert list(run) == ["Checked."]
    assert "just inspect" in messages[1]
    assert [n for n, _ in calls] == ["desktop_elements"] * 2
    assert p.live() is None


def test_single_step_refreshes_and_pauses_again(monkeypatch):
    import threading

    calls, tool = _setup(
        monkeypatch, ['say "ready"\npress enter', "press a\npress b", 'done "Checked."']
    )
    run = p.run("t", "fill in a note", tool)
    assert next(run) == "ready "
    token = p.live()["id"]
    p.steer(token, "pause")
    p.steer(token, "step")
    output = []
    worker = threading.Thread(target=lambda: output.extend(run), daemon=True)
    worker.start()
    for _ in range(100):
        if p.live() and p.live()["paused"]:
            break
        threading.Event().wait(0.01)
    try:
        assert p.live()["paused"]
        assert [a["keys"] for n, a in calls if n == "desktop_keys"] == ["a"]
    finally:
        if p.live():
            p.steer(token, "resume")
        worker.join(2)
    assert output == ["Checked."]


def test_expect_stops_before_dependent_click(monkeypatch):
    calls, tool = _setup(monkeypatch, ['expect "Next"\nclick "Next"'])
    monkeypatch.setattr(p, "_pause", lambda *_: None)
    assert "Could not verify" in list(p.run("t", "advance", tool))[0]
    assert all(n == "desktop_elements" for n, _ in calls)


def test_expect_progresses_without_another_prediction(monkeypatch):
    calls, tool = _setup(monkeypatch, ['expect "One"\nclick "One"', 'done "Checked."'])
    assert list(p.run("t", "select the item", tool)) == ["Checked."]
    assert p.STATE["recent"] == ("expect", "click")
    assert [name for name, _ in calls].count("desktop_click") == 1


def test_guide_highlights_without_clicking_or_typing(monkeypatch):
    calls, tool = _setup(
        monkeypatch, ['highlight "One"\nclick "One"\ndone "Select One."']
    )
    highlights = []
    from ultron.server import desktop_control

    desktop_control.highlight = lambda *args: highlights.append(args)
    request = "Ultron, can you please show me how to use Calculator"
    assert list(p.run("t", request, tool)) == ["Select One."]
    assert highlights == [("Calculator", "One")]
    assert [name for name, _ in calls] == ["desktop_elements"]


def test_changed_goal_can_switch_to_guidance(monkeypatch):
    calls, tool = _setup(
        monkeypatch, ['say "ok"\npress enter', 'press x\ndone "Look for One."']
    )
    run = p.run("t", "add the numbers", tool)
    assert next(run) == "ok "
    p.steer(p.live()["id"], "change", "guide me through addition")
    assert list(run) == ["Look for One."]
    assert [name for name, _ in calls] == ["desktop_elements"] * 2


def test_pause_while_waiting_for_a_window_does_not_time_out(monkeypatch):
    reads = []
    monkeypatch.setattr(p, "_pause", lambda *_: None)
    stop = _NoStop()

    def read(*args):
        reads.append(args)
        return "Task changed."

    assert p._screen("t", read, stop, "Calculator") == "Task changed."
    assert len(reads) == 1 and not stop.why
