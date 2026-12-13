import asyncio
import base64
import io

from PIL import Image

from nightskill.clicker.actions import Step
from nightskill.clicker.uidriver import UIDriverScreen
from nightskill.drivers.base import Action, ActionResult


def png(width, height):
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), "white").save(buffer, format="PNG")
    return buffer.getvalue()


class RecordingUIDriver:
    """Stands in for nightskill's UIDriver: records each Action and can be told to fail."""

    def __init__(self, width=2560, height=1600, fail_on=None):
        self.size = (width, height)
        self.actions: list[Action] = []
        self.fail_on = fail_on

    async def screenshot(self) -> bytes:
        return png(*self.size)

    async def act(self, action: Action) -> ActionResult:
        self.actions.append(action)
        if self.fail_on == action.kind:
            return ActionResult(ok=False, error=f"{action.kind} not possible")
        return ActionResult(ok=True)


def run(coro):
    return asyncio.run(coro)


def test_screenshot_is_scaled_and_coordinates_map_back_to_the_real_screen():
    driver = RecordingUIDriver(width=2560, height=1600)
    screen = UIDriverScreen(driver)
    image, width, height = run(screen.screenshot())
    assert width <= 1568 and height <= 1568
    assert image
    assert run(screen.perform(Step(kind="click", x=width // 2, y=height // 2))) is None
    click = driver.actions[-1]
    assert click.kind == "click_xy"
    assert abs(click.x - 1280) <= 4 and abs(click.y - 800) <= 4


def test_double_click_is_two_clicks():
    driver = RecordingUIDriver()
    screen = UIDriverScreen(driver)
    run(screen.screenshot())
    run(screen.perform(Step(kind="double_click", x=10, y=10)))
    assert [a.kind for a in driver.actions] == ["click_xy", "click_xy"]


def test_typing_goes_to_the_last_clicked_point():
    driver = RecordingUIDriver()
    screen = UIDriverScreen(driver)
    run(screen.screenshot())
    run(screen.perform(Step(kind="click", x=50, y=60)))
    run(screen.perform(Step(kind="type_text", text="Ada")))
    typed = driver.actions[-1]
    assert typed.kind == "type" and typed.text == "Ada" and typed.x is not None


def test_key_names_map_to_xdotool_names():
    driver = RecordingUIDriver()
    screen = UIDriverScreen(driver)
    run(screen.screenshot())
    run(screen.perform(Step(kind="press_key", text="enter")))
    assert driver.actions[-1] == Action(kind="key", keys="Return")


def test_right_click_is_reported_not_faked():
    driver = RecordingUIDriver()
    screen = UIDriverScreen(driver)
    run(screen.screenshot())
    assert "not available" in run(screen.perform(Step(kind="right_click", x=1, y=1)))
    assert driver.actions == []


def test_driver_failure_is_returned_as_an_error_text():
    driver = RecordingUIDriver(fail_on="click_xy")
    screen = UIDriverScreen(driver)
    run(screen.screenshot())
    assert run(screen.perform(Step(kind="click", x=1, y=1))) == "click_xy not possible"
