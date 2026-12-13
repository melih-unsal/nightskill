from nightskill.clicker.actions import Step
from nightskill.clicker.safety import CONFIRM, RETRY, RUN, STOP, review, stop_requested


def test_plain_click_runs():
    step = Step(kind="click", x=10, y=20, label="Search box", reason="open the search")
    assert review(step, 100, 100).action == RUN


def test_point_outside_screenshot_is_retried_not_run():
    step = Step(kind="click", x=500, y=20, label="Next")
    verdict = review(step, 100, 100)
    assert verdict.action == RETRY
    assert "outside" in verdict.reason


def test_click_without_coordinates_is_retried():
    assert review(Step(kind="click", label="Next"), 100, 100).action == RETRY


def test_human_check_always_stops():
    step = Step(kind="click", x=5, y=5, label="Verify you are human checkbox", reason="continue")
    assert review(step, 100, 100).action == STOP


def test_cloudflare_challenge_stops_even_without_model_flag():
    step = Step(kind="click", x=5, y=5, label="Cloudflare checkbox")
    assert review(step, 100, 100).action == STOP


def test_risky_flag_needs_confirmation():
    step = Step(kind="click", x=5, y=5, label="Save", risky=True)
    assert review(step, 100, 100).action == CONFIRM


def test_risky_word_in_label_needs_confirmation():
    step = Step(kind="click", x=5, y=5, label="Delete account")
    assert review(step, 100, 100).action == CONFIRM


def test_type_text_needs_text():
    assert review(Step(kind="type_text", label="field"), 100, 100).action == RETRY


def test_stop_file(tmp_path):
    path = tmp_path / "stop"
    assert stop_requested(str(path)) is False
    path.write_text("")
    assert stop_requested(str(path)) is True
    assert stop_requested(None) is False
