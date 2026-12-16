import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from skyfall_win import safety
from skyfall_win.commands import norm_to_px, parse_line, parse_plan
from skyfall_win.instant import instant
from skyfall_win.png import downscale_rgb, encode_png
from skyfall_win.providers import Planner, parse_spec


def test_parse_commands():
    assert parse_line("click #12").element() == 12
    assert parse_line("click 500 420").coords() == [(500, 420)]
    assert parse_line("type hello world").text == "hello world"
    assert parse_line("1. press ctrl+t").args == ["ctrl+t"]
    assert parse_line("random prose here") is None
    plan = parse_plan("say hi\nclick 1 2\ndone\nclick 3 3")
    assert [c.verb for c in plan] == ["say", "click", "done"]


def test_norm_to_px():
    assert norm_to_px(500, 500, (100, 200, 1100, 1200)) == (600, 700)
    assert norm_to_px(2000, -5, (0, 0, 100, 100)) == (100, 0)


def test_safety_gate():
    assert not safety.check(parse_line("type hunter2"), focused_is_password=True).allowed
    assert not safety.check(parse_line("open calc; del *")).allowed
    assert safety.check(parse_line("click #4"), element_text="Send").needs_confirm
    assert safety.check(parse_line("click #4"), element_text="Search").allowed
    assert not safety.check(parse_line("click 5000 10")).allowed


def test_instant():
    assert instant("scroll down").verb == "scroll"
    assert instant("next tab").args == ["ctrl+tab"]
    assert instant("open notepad").text == "notepad"
    assert instant("find the invoice from last week") is None


def test_png():
    png = encode_png(2, 2, bytes([255, 0, 0] * 4))
    assert png[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", png[16:24]) == (2, 2)
    w, h, rgb = downscale_rgb(2560, 100, bytes(2560 * 100 * 3))
    assert (w, h) == (1280, 50) and len(rgb) == 1280 * 50 * 3


def test_demo_provider_offline():
    assert parse_spec("openai:gpt-5-mini") == ("openai", "gpt-5-mini")
    plan = Planner("demo:demo").plan("hi", None, "", [])
    assert parse_plan(plan)[-1].verb == "done"
