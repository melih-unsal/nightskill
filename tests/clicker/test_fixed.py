import random

import pytest

from nightskill.clicker.fixed import FixedConfig, run_fixed


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


def test_count_limit_is_exact():
    clicks = []
    clock = Clock()
    done = run_fixed(
        FixedConfig(interval=0.5, count=4),
        lambda x, y, b: clicks.append((x, y, b)),
        sleep=clock.sleep,
        clock=clock,
    )
    assert done == 4
    assert len(clicks) == 4
    assert clicks[0] == (None, None, "left")


def test_duration_limit_stops_on_time():
    clock = Clock()
    done = run_fixed(
        FixedConfig(interval=1.0, duration=3.5),
        lambda x, y, b: None,
        sleep=clock.sleep,
        clock=clock,
    )
    assert done == 4  # clicks at t=0,1,2,3; stops once 3.5s have passed


def test_fixed_position_and_button_are_passed_through():
    seen = []
    clock = Clock()
    run_fixed(
        FixedConfig(interval=0, count=1, x=30, y=40, button="right"),
        lambda x, y, b: seen.append((x, y, b)),
        sleep=clock.sleep,
        clock=clock,
    )
    assert seen == [(30, 40, "right")]


def test_stop_file_ends_before_first_click(tmp_path):
    stop = tmp_path / "stop"
    stop.write_text("")
    done = run_fixed(
        FixedConfig(interval=0, count=10, stop_file=str(stop)),
        lambda x, y, b: pytest.fail("should not click"),
    )
    assert done == 0


def test_jitter_keeps_delays_within_bounds():
    delays = []
    clock = Clock()

    def record(seconds):
        delays.append(seconds)
        clock.sleep(seconds)

    run_fixed(
        FixedConfig(interval=1.0, count=200, jitter=0.2),
        lambda x, y, b: None,
        sleep=record,
        clock=clock,
        rng=random.Random(1),
    )
    assert all(0.8 <= d <= 1.2 for d in delays)
    assert len(set(round(d, 6) for d in delays)) > 1


@pytest.mark.parametrize(
    "config",
    [
        FixedConfig(interval=-1),
        FixedConfig(button="wheel"),
        FixedConfig(x=5, y=None),
    ],
)
def test_bad_config_is_rejected(config):
    with pytest.raises(ValueError):
        run_fixed(config, lambda x, y, b: None, sleep=lambda s: None)
