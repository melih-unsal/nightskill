"""Command line: `autoclicker fixed ...` for a plain clicker, `autoclicker ai ...` for the Haiku agent."""

from __future__ import annotations

import argparse
import os
import sys

from .actions import Step


def _confirm(step: Step, reason: str) -> bool:
    print(f"\n  needs your OK: {step.describe()}")
    if reason:
        print(f"  why: {reason}")
    if step.reason:
        print(f"  model says: {step.reason}")
    answer = input("  run it? [y/N] ").strip().lower()
    return answer in {"y", "yes"}


def cmd_ai(args: argparse.Namespace) -> int:
    import asyncio

    from .graph import build_graph, run_task
    from .planner import make_model_planner
    from .screen import FakeDriver, PyAutoGUIDriver

    if not args.dry_run_screen and sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        print("error: no screen found (DISPLAY is not set). Run it on a desktop, or use --dry-run-screen.", file=sys.stderr)
        return 2
    driver = FakeDriver() if args.dry_run_screen else PyAutoGUIDriver()
    model_name, planner = make_model_planner(args.model)
    graph = build_graph(driver, planner, confirm=_confirm if args.ask else None)

    print(f"model: {model_name}")
    print(f"task: {args.task}")
    print(f"max steps: {args.max_steps}, stop by creating: {args.stop_file}")

    def show(update: dict) -> None:
        for line in update.get("history", [])[-1:]:
            print(f"  {line}")
        if update.get("error") and update.get("status") in {"needs_human", "refused", "error"}:
            print(f"  ended: {update['error']}")

    final = asyncio.run(run_task(
        graph,
        args.task,
        max_steps=args.max_steps,
        dry_run=args.dry_run,
        auto_confirm=not args.ask,
        stop_file=args.stop_file,
        on_update=show,
    ))
    if final.get("error") and final.get("status") == "error":
        print(f"error: {final['error']}", file=sys.stderr)
    print(f"finished: {final['status']} after {final['step_count']} step(s)")
    return 0 if final["status"] == "done" else 1


def cmd_fixed(args: argparse.Namespace) -> int:
    from .fixed import FixedConfig, pyautogui_click, run_fixed

    config = FixedConfig(
        interval=args.interval,
        count=args.count,
        duration=args.duration,
        button=args.button,
        x=args.x,
        y=args.y,
        jitter=args.jitter,
        stop_file=args.stop_file,
    )
    print("clicking. Move the mouse to a screen corner or create the stop file to stop.")
    try:
        clicks = run_fixed(config, pyautogui_click)
    except KeyboardInterrupt:
        clicks = -1
    print(f"done. clicks: {clicks if clicks >= 0 else 'interrupted'}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="autoclicker", description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    ai = sub.add_parser("ai", help="let Claude Haiku look at the screen and do a task")
    ai.add_argument("task", help="what to do, in plain words")
    ai.add_argument("--max-steps", type=int, default=20)
    ai.add_argument("--model", default=None, help="provider:model, e.g. anthropic:claude-haiku-5-5 (default), openai:gpt-4.1, google_genai:gemini-2.5-flash")
    ai.add_argument("--dry-run", action="store_true", help="plan and print steps, do not click or type")
    ai.add_argument("--dry-run-screen", action="store_true", help="use a fake screen, for trying the loop without a display")
    ai.add_argument("--ask", action="store_true", help="ask before risky steps instead of running them")
    ai.add_argument("--stop-file", default="autoclicker.stop", help="create this file to stop after the current step")
    ai.set_defaults(func=cmd_ai)

    fixed = sub.add_parser("fixed", help="classic autoclicker at a fixed rate, no model")
    fixed.add_argument("--interval", type=float, default=0.1, help="seconds between clicks")
    fixed.add_argument("--count", type=int, default=None, help="stop after this many clicks")
    fixed.add_argument("--duration", type=float, default=None, help="stop after this many seconds")
    fixed.add_argument("--button", choices=["left", "right", "middle"], default="left")
    fixed.add_argument("--x", type=int, default=None)
    fixed.add_argument("--y", type=int, default=None)
    fixed.add_argument("--jitter", type=float, default=0.0, help="random variation, 0.2 means plus or minus 20 percent")
    fixed.add_argument("--stop-file", default="autoclicker.stop")
    fixed.set_defaults(func=cmd_fixed)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
