---
title: "GIMP with Claude or another AI agent: batch mode, MCP or the window"
description: "Three ways to let an AI agent edit images in GIMP. A Script-Fu one-liner scaled a picture in 1.6 seconds, 20 tool calls made five remixes of the Mona Lisa for $0.36. When each one is right."
image: guides/img/gimp-before-after.jpg
date: 2026-12-25
---

# How to use GIMP with Claude or another AI agent

**Short answer.** For jobs that are clear, such as "scale 200 pictures", let the agent write a Script-Fu command and run GIMP without a window: our test took 1.6 seconds. For jobs where the agent should try and look, connect GIMP over MCP. With such tools Claude Code made five remixes of the Mona Lisa in 4 minutes for $0.36.

<figure class="ns-fig" markdown>
![The Mona Lisa and five versions: cubism, pop art, pixel art, X-ray, stained glass](img/gimp-before-after.jpg)
<figcaption>All made with GIMP's own filters, called by Claude Code. There is no image generator involved.</figcaption>
</figure>

## Way 1: batch mode, no window

```bash
gimp -i -b '(let* ((image (car (gimp-file-load RUN-NONINTERACTIVE "in.png" "in.png"))))
  (gimp-image-scale image 600 254)
  (file-png-save-defaults RUN-NONINTERACTIVE image
    (car (gimp-image-get-active-drawable image)) "out.png" "out.png")
  (gimp-image-delete image))' -b '(gimp-quit 0)'
```

```text
batch command executed successfully
real    0m1.631s
```

<p class="ns-tested">Run with GIMP 2.10. In GIMP 3 several of these functions have other names, so tell the agent your version.</p>

Agents know Script-Fu well enough, and make mistakes with the names of filters. The Procedure Browser (Help menu) has the right ones. [GIMP's page about batch mode](https://www.gimp.org/tutorials/Basic_Batch/).

If you only scale, crop or convert, ImageMagick is even simpler: `magick in.png -resize 600x out.png`.

## Way 2: an MCP server for GIMP

There are several. Most are a plug-in in GIMP that listens for commands and a small server in front of it. Check before you install one:

- your GIMP version, 2.10 or 3,
- does it offer fixed functions, or "run any Python code"? The second can do more, and it can also do anything else on your computer,
- does it work on the picture that you have open?

## Way 3: tools that operate the window

This is what we did in the video. The tools were learned from GIMP's menus and dialogs, with no plug-in: `open_image`, `posterize`, `cubism`, `adjust_hue_saturation`, `export_image` and a hundred more.

<video class="ns-video" src="../../videos/gimp-short.mp4" poster="../../videos/posters/gimp-short.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Code makes five remixes of the Mona Lisa in GIMP with the learned tools"></video>

The request was: "In GIMP, open photos/mona-lisa.jpg and tell me its size. Then make five bold remixes, opening the original fresh for each." That took 20 calls.

## Can an agent paint?

Not well. We asked for The Starry Night on an empty canvas, without filters, three times each way:

<figure class="ns-fig" markdown>
![Two unfinished paintings in GIMP, side by side](img/gimp-race.jpg)
</figure>

| Median of 3 runs, Claude Haiku 5.5 | Score of a judge | Cost | Calls | Time |
| --- | ---: | ---: | ---: | ---: |
| Computer use: screenshots, clicks, drags | 3 of 10 | $0.027 | 218 | 2:21 |
| Tools for GIMP | 5 of 10 | $0.011 | 38 | 5:05 |

All six were recognized, and none belongs on a wall. For new pictures use an image model. GIMP is for changing pictures that exist.

## What to ask for

Good requests name the file, the change and the result:

```text
Open photos/house.jpg. Make it brighter by about 20, crop it to 4:3 from the center,
scale it to 1200 pixels wide and export it as house-web.jpg with quality 85.
Then tell me the size of the exported file.
```

"Make it nicer" gives you something, and mostly more contrast.

## Questions

### Does the agent see the picture?

With batch mode and tools, no, unless you give it the exported file to look at. For brightness or a crop that is worth one extra step.

### Can it use layers?

Yes, in all three ways. Ask it to export the `.xcf` file too, so that you can go on by hand.

### Is it cheaper than Photoshop's AI features?

They are different things: those make new pixels, this one uses the normal functions of an editor.

## Get these tools

```bash
pip install "nightskill[lite]"
nightskill install gimp-2-10
```

That is our own open source project, [nightskill](../developers.md). It has 135 tools for GIMP 2.10 now. Learning GIMP took it 2 hours 16 minutes and $2.94, once. Installing them costs nothing. They click through menus, so they are slower than Script-Fu: for 200 pictures, use way 1.

## Read next

- [Make a QR code in Inkscape](inkscape-qr-code.md): the same for vector graphics.
- [Optimize an OpenRocket design with an agent](openrocket-optimization-ai.md): another job where the agent tries and looks.
- [Automate a desktop app that has no API](automate-desktop-app-without-api.md): for apps without a batch mode.
- [What MCP tool definitions cost](mcp-tool-definitions-cost.md): why 135 tools at once are too many for some clients.
