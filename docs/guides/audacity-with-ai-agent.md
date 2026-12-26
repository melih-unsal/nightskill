---
title: "Automate Audacity: scripting, ffmpeg or an AI agent"
description: "How to automate Audacity with mod-script-pipe, macros or an agent, and when ffmpeg is the better tool. Tested example: a 440 Hz tone with its peak at exactly -6 dB, made and measured both ways."
image: guides/img/audacity-done.jpg
date: 2026-12-25
---

# How to automate Audacity

**Short answer.** For the same effects on many files use Audacity's Macros (Tools > Macro Manager), no code needed. To control it from a program, switch on `mod-script-pipe` and send it commands from Python. If you never look at the waveform, `ffmpeg` is simpler than both. An AI agent makes sense when each file needs something else.

<figure class="ns-fig" markdown>
![A sine wave and the text: 440 Hz, peak -6.0 dB, 3 tool calls](img/audacity-done.jpg)
<figcaption>The test of this page: a tone of 440 Hz with its peak at -6 dB, measured in the saved file.</figcaption>
</figure>

## Macros

Tools > Macro Manager > New. Add the steps, for example "Noise Reduction", "Normalize" and "Export as MP3", then press **Files...** and choose the recordings. A macro uses fixed values. Noise reduction needs a noise profile that you took before.

## mod-script-pipe

1. Edit > Preferences > Modules, set `mod-script-pipe` to "Enabled".
2. Start Audacity again.
3. Write commands into its pipe:

```python
import os

uid = os.getuid()
to, back = open(f"/tmp/audacity_script_pipe.to.{uid}", "w"), open(f"/tmp/audacity_script_pipe.from.{uid}")


def do(command: str) -> str:
    to.write(command + "\n")
    to.flush()
    lines = []
    while (line := back.readline()) not in ("\n", ""):
        lines.append(line)
    return "".join(lines)


print(do("SelectAll:"))
print(do("Normalize: PeakLevel=-6 ApplyVolume=1"))
print(do('Export2: Filename="/home/ada/out.wav"'))
```

The names of the pipes are for Linux and macOS, on Windows they are different. [Audacity's manual has all commands](https://manual.audacityteam.org/man/scripting.html). We took this example from there and did not run it, unlike the rest of this page.

Audacity has to be open for this, with its window. On a server give it [a screen that nobody sees](run-gui-app-without-screen.md).

## The same with ffmpeg

```bash
ffmpeg -f lavfi -i "aevalsrc=0.501187*sin(2*PI*440*t):s=44100:d=5" -c:a pcm_s16le tone.wav
ffmpeg -i tone.wav -af volumedetect -f null -
```

```text
mean_volume: -9.0 dB
max_volume: -6.0 dB
```

-6 dB is an amplitude of 0.501187. To make a recording as loud as others, use `ffmpeg -i in.wav -af loudnorm=I=-16:TP=-1.5 out.wav`. For a podcast that is mostly better than a peak level, since it goes by how loud it sounds.

| Job | Use |
| --- | --- |
| Convert, cut at known times, same loudness for all | ffmpeg |
| The same effects on 40 recordings | a macro |
| Cut by listening | Audacity, by hand |
| "Take the hum out of these three, then export them for the web" | an agent |

## With an AI agent

<video class="ns-video" src="../../videos/audacity.mp4" poster="../../videos/posters/audacity.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Haiku 5.5 makes a 440 Hz test tone with its peak at -6 dB in Audacity and saves it as WAV, 3 tool calls"></video>

"I need a test tone for my speakers: a 440 Hz sine with its peak at exactly -6 dB. Save it as tone-440.wav in the folder /tmp."

Three calls, 21 seconds, $0.001 with Claude Haiku 5.5. We measured the file afterwards: 440 Hz, -6.0 dB. The tone is 30 seconds long, because the tool that the agent had can set the frequency and not the length.

The agent does not hear anything. It can set a level and cut at a time that you name. It cannot tell you whether it sounds good.

## Questions

### Can Claude edit a podcast?

It can cut by a transcript: transcribe with Whisper to get the times, let the agent choose, and cut with ffmpeg. Listen to the cuts yourself.

### Is there an MCP server for Audacity?

Some, mostly on top of `mod-script-pipe`. That module gives every program on your computer control over Audacity, which is why it is off at the start.

## Our tools for Audacity

There are four of them: tone, noise, normalize, export to WAV. That is little, and it is all that `nightskill install audacity` gives you today. They were learned by [nightskill](../developers.md), our open source project, and `nightskill teach audacity "..."` adds one for a task that you describe. [How teaching works](../record.md).

## Read next

- [Set up OBS with a script or an agent](obs-with-ai-agent.md): the same choice for the program that records.
- [Automate a desktop app that has no API](automate-desktop-app-without-api.md): the order to check for any other app.
- [Computer use vs MCP tools](computer-use-vs-mcp-tools.md): what an agent costs with and without tools for the app.
