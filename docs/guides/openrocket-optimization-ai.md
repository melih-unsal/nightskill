---
title: "Optimize an OpenRocket design with an AI agent: 317 m to 510 m"
description: "Claude Code changed a model rocket in OpenRocket for 17 simulated flights and took it from 317 m to 510 m with the same motor, for $0.20. Which changes helped, what went wrong, and how to do it without AI."
image: guides/img/rocket-end.jpg
date: 2026-12-25
---

# Optimize an OpenRocket design with an AI agent

**Short answer.** It works, for small designs with a clear goal and a hard limit. We gave Claude Code the simple example rocket, one goal (fly higher) and two rules (same motor, at least 1 caliber of stability). After 17 simulated flights the apogee was 510 m in place of 317 m. It took 15 minutes and $0.20. If you want to vary one number only, OpenRocket's own
optimizer does that better and for free.

<figure class="ns-fig" markdown>
![OpenRocket and a bar chart of the apogee over 17 flights, from 317 m to 510 m](img/rocket-end.jpg)
<figcaption>The last flight. The purple bar is a flight that was not stable, so it did not count.</figcaption>
</figure>

<video class="ns-video" src="../../videos/rocket.mp4" poster="../../videos/posters/rocket.jpg" controls muted loop playsinline preload="none"
       aria-label="OpenRocket is learned, then Claude Code tunes a model rocket from 317 m to 510 m"></video>

## What it changed

A person who builds rockets would try the same things, mostly in this order:

| Change | Why it helps |
| --- | --- |
| Smaller parachute, 30 cm to 25 cm, later 23 cm | less weight |
| Lower fins, 3 cm to 2.5 cm | less drag, and less stability |
| Thinner body, 2.5 cm to 2.2 cm | less front area. The motor tube has 1.9 cm, so there is a limit |
| Thinner launch lug | a little less drag |
| Swept fins, 5.5 cm to 7 cm | brings the stability back |

<figure class="ns-fig" markdown>
![Flight 10 of 17: 441 m, stability 1.1, with the last four changes](img/rocket-mid.jpg)
<figcaption>Flight 10. The text at the bottom is Claude explaining why the body can be thinner.</figcaption>
</figure>

The steps are visible in the bars: many small gains, one failure in flight 9 when the fins got too small, and then a repair with more sweep.

## What to be careful with

- **The parachute got too small.** OpenRocket warns that it opens at 26 m/s. The agent was asked for height, and nobody asked for a soft landing. Put everything that matters into the rules.
- **A simulation is not a launch.** Drag of a real surface, glue and paint are not in it.
- **1.31 calibers of stability** is above the limit we gave, and still not much with wind.

So write the request like this:

```text
Raise the apogee of simulation 4. Rules: same motor, stability at least 1.5 calibers,
velocity at deployment below 15 m/s, velocity off the rod at least 15 m/s,
only parts that can be cut from balsa or cardboard. At most 20 flights.
After each flight say what you changed and what happened. Save the best design.
```

## Without AI

- **Analyze > Rocket optimization** in OpenRocket: choose the values to change, a goal such as "Total apogee", and a stability limit. For two or three numbers this is the right tool. It cannot decide to make the body thinner because the motor tube allows it.
- **Python**: [orhelper](https://github.com/SilentSys/orhelper) runs OpenRocket's simulations from a script, thousands of them if you like. Good for wind and landing areas.

| | Built-in optimizer | Python | Agent |
| --- | --- | --- | --- |
| Finds the exact best value | yes | yes | no |
| Chooses what to change | no | no | yes |
| Explains itself | no | no | yes |
| Cost | $0 | $0 | $0.20 here |

A good mix: the agent finds what is worth changing, the optimizer then finds the number.

## Questions

### Does Claude know about rockets?

Enough for this: it knew that fins shift the center of pressure and that stability is counted in calibers. The numbers came from the simulation, and that is the important part. Never let it guess an apogee.

### Is $0.20 the whole cost?

For the run. The tools for OpenRocket were learned before that, for $1.68 in 129 minutes. You can install them for nothing.

## The setup

Claude had 31 functions for OpenRocket, such as changing a fin set, running the simulations and reading the apogee. They were made by [nightskill](../developers.md), our open source tool that learns apps from their windows. OpenRocket is a Java app, and [that has its own traps](automate-java-swing-app.md).

```bash
pip install "nightskill[lite]"
nightskill install openrocket
```

## Read next

- [Automate a desktop app that has no API](automate-desktop-app-without-api.md): do this with another app.
- [GIMP with an AI agent](gimp-with-ai-agent.md): an agent that works on pictures.
- [Run a GUI app without a screen](run-gui-app-without-screen.md): let it run on a server.
