"""A request in your own words: a model picks the job and its inputs, and the job runs without one."""

from __future__ import annotations

import pytest
from typer.testing import CliRunner

from nightskill import ask, assistant, cli, jobs, watch, web_job


class Model:
    """Gives its moves one after the other, and keeps what it was asked."""

    def __init__(self, *moves: ask.Move | None) -> None:
        self.moves, self.asked, self.spent = list(moves), [], type("Spent", (), {"usd": 0.0})()

    async def __call__(self, system: str, text: str, form: type) -> ask.Move | None:
        self.asked.append((system, text))
        self.spent.usd += 0.001
        return self.moves.pop(0)


def move(tool: str = "", last: bool = False, answer: str = "", **args: str) -> ask.Move:
    return ask.Move(tool=tool, last=last, answer=answer, args=[assistant.Arg(name=k, value=v) for k, v in args.items()])


@pytest.fixture
def ran(tmp_path, monkeypatch):
    """Two saved jobs in a folder of their own, and what was run of them. "Umbrella" stops while the cart is filled."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "jobs")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "jobs"])
    monkeypatch.setattr(assistant, "learned_tools", dict)
    web_job.save(web_job.WebJob("order-items", "Orders any number of products.", "shop.example", ["await page.goto('https://shop.example/');",
                                "await page.locator('#add-<<products|slug>>').click();"], [], "Total 5", acts=True, repeat=[{"input": "products", "first": 1, "last": 1}],
                                inputs={"products": {"description": "", "example": ["Desk"], "list": True}, "name": {"description": "", "example": "Ada"}}))
    web_job.save(web_job.WebJob("rate", "A rate.", "rates.example", ["await page.goto('https://rates.example/<<to>>');"], [], "0.86",
                                inputs={"to": {"description": "", "example": "EUR"}}))
    calls = []

    async def run(job, given, browser, **_):
        calls.append((job.name, web_job.items(given["products"]) if "products" in given else given))
        if "Umbrella" in str(given):
            exc = web_job.WebJobError("step 2 did not work")
            exc.at = 1
            raise exc
        return job.answer

    async def start(self) -> None:
        pass
    monkeypatch.setattr(web_job, "run", run)
    monkeypatch.setattr(web_job.Browser, "start", start)
    (tmp_path / "input.csv").write_text("Item,Needed\nDesk,yes\nLamp,no\nChair,yes\n")
    return calls


async def test_one_short_call_and_the_job_does_the_rest(ran):
    model, said = Model(move("order-items", last=True, products="@input.csv:Item", name="Ada Park")), []
    got = await ask.ask("order the products in input.csv for Ada Park", said.append, model=model)
    assert ran == [("order-items", ["Desk", "Lamp", "Chair"])], got
    assert (got.answer, got.failed, got.model_calls) == ("Total 5", False, 1) and "order-items" in said[0]
    assert ask.summary(got, 0)[1] == "The same without a model, $0: nightskill run order-items products=@input.csv:Item name='Ada Park'"
    system, text = model.asked[0]
    assert "a table with 3 rows. Columns: Item, Needed" in text and "Lamp,no" in text  # the file it names, without a call for it
    assert "order-items(products: list of texts" in system and "python(" in system and "for_each_row(" in system


async def test_python_can_choose_the_rows_first(ran):
    code = "import csv; print([r['Item'] for r in csv.DictReader(open('input.csv')) if r['Needed'] == 'yes'])"
    model = Model(move("python", code=code), move("order-items", last=True, products="Desk\nChair", name="Ada"))
    said: list[str] = []
    got = await ask.ask("order what is needed in input.csv for Ada", said.append, model=model)
    assert said[1] == 'order-items(products=["Desk", "Chair"], name="Ada")'
    assert "['Desk', 'Chair']" in model.asked[1][1] and ran == [("order-items", ["Desk", "Chair"])] and not got.failed


async def test_a_command_does_not_see_the_keys_and_can_fail(ran, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "hidden-value")
    model = Model(move("python", code="import os; print(os.environ.get('SOME_API_KEY'))"), move("python", code="1/0"), move(answer="no"))
    got = await ask.ask("x", lambda _: None, model=model)
    text = model.asked[-1][1]
    assert "hidden-value" not in text and "None" in text and "ZeroDivisionError" in text and got.answer == "no"


async def test_without_code_there_is_no_python_and_no_shell(ran):
    model = Model(move("bash", command="echo hello"), move(answer="that is not possible"))
    said = []
    await ask.ask("x", said.append, code=False, model=model)
    assert "bash(" not in model.asked[0][0] and "python(" not in model.asked[0][0] and said == [] and "there is no such tool" in model.asked[1][1]


async def test_a_job_that_may_have_changed_something_is_not_tried_again(ran):
    model = Model(move("order-items", products="Umbrella", name="Ada"), move("order-items", products="Umbrella", name="Ada"))
    got = await ask.ask("order an umbrella", lambda _: None, model=model)
    assert len(ran) == 1 and got.failed and "look there before you run it again" in got.answer and len(ask.summary(got, 0)) == 1


async def test_what_worked_is_not_done_twice_and_the_answer_is_the_models(ran):
    model = Model(move("rate", to="JPY"), move("rate", to="JPY"), move(answer="It was 0.86."))
    got = await ask.ask("the rate?", lambda _: None, model=model)
    assert len(ran) == 1 and got.answer == "It was 0.86." and got.model_calls == 3


async def test_the_command_is_only_given_when_it_does_all_of_it(ran):
    model = Model(move("rate", to="JPY"), move("python", code="print(1)"), move(answer="saved"))
    assert len(ask.summary(await ask.ask("save the rate", lambda _: None, model=model), 0)) == 1


async def test_a_missing_input_is_not_made_up(ran):
    model = Model(move("order-items", last=True, products="Desk"), move(answer="For whom?"))
    got = await ask.ask("order a desk", lambda _: None, model=model)
    assert ran == [] and "needs name" in model.asked[1][1] and got.answer == "For whom?"


async def test_dry_run_and_the_budget(ran):
    got = await ask.ask("x", lambda _: None, dry_run=True, model=Model(move("rate", to="JPY")))
    assert ran == [] and got.answer == 'Would run rate(to="JPY"). Nothing was run.'
    got = await ask.ask("x", lambda _: None, budget=0.002, model=Model(None, None, None))
    assert got.failed and got.model_calls == 2


async def test_a_job_for_each_row_is_one_call(ran, monkeypatch):
    made = []

    class Done:
        returncode = 0

        async def communicate(self) -> tuple[bytes, None]:
            return b"3 done", None

    async def start(*cmd: str, **_: object) -> Done:
        made.append(cmd[3:])
        return Done()
    monkeypatch.setattr(ask.asyncio, "create_subprocess_exec", start)
    model = Model(move("for_each_row", last=True, job="rate", file="input.csv", columns="Item=to"))
    got = await ask.ask("the rate for each in input.csv", lambda _: None, model=model)
    assert made == [("run", "rate", "--from", "input.csv", "--map", "Item=to")] and got.answer == "3 done"
    assert ask.summary(got, 0)[1].endswith("nightskill run rate --from input.csv --map Item=to")


def test_the_files_that_a_request_names(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for name in ("input.csv", "my list.txt", "notes.md"):
        (tmp_path / name).write_text("x")
    assert ask.named_files('order input.csv, then "my list.txt" (notes.md) and other.csv for 3.50.') == ["input.csv", "my list.txt", "notes.md"]
    (tmp_path / "pic.png").write_bytes(b"\x89PNG\0\0")
    with pytest.raises(ValueError, match="not a text file"):
        ask.read_file("pic.png")
    (tmp_path / "long.txt").write_text("a" * 9000)
    assert "there is more" in ask.read_file("long.txt") and len(ask.read_file("long.txt")) < 6100


def test_the_command_line(ran, monkeypatch):
    model = Model(move("rate", last=True, to="JPY"))
    monkeypatch.setattr(watch, "Reader", lambda budget, role: model)
    ns = CliRunner()
    out = ns.invoke(cli.app, ["run", "the rate of the yen"])
    assert out.exit_code == 0 and "0.86" in out.output and "1 model call, $0.0010" in out.output and "nightskill run rate to=JPY" in out.output
    assert ns.invoke(cli.app, ["run", "the rate of the yen", "to=JPY"]).exit_code == 2
    plain = ns.invoke(cli.app, ["run", "rate", "to=JPY"])  # a job by its name asks no model
    assert "no model, $0" in plain.output and len(model.asked) == 1
