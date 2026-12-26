---
title: Make a QR code in Inkscape, by hand, by script or with an AI agent
description: "Inkscape has a QR code generator built in. Where the menu is, the command that makes a QR code as SVG and PNG in 1.2 seconds, the size it needs to be scanned, and an agent that makes a sticker from one sentence."
image: guides/img/inkscape-qr.jpg
date: 2026-12-25
---

# How to make a QR code in Inkscape

**Short answer.** Open Extensions, Render, Barcode, QR Code, type your link and press Apply. The code is a normal vector shape, so it stays sharp at any size. For many codes, run the same extension from the command line: one code as SVG and PNG took 1.2 seconds.

<figure class="ns-fig" markdown>
![A QR code sticker made in Inkscape, 5 tool calls, 46 seconds, $0.002](img/inkscape-qr.jpg)
<figcaption>This one was made by an AI agent with Inkscape. Scan it, it opens our repository.</figcaption>
</figure>

## By hand

1. **Extensions > Render > Barcode > QR Code**.
2. Put the full address into "Text", with `https://`. Without it some phones search for the text.
3. "Error correction level": **M** is fine. Take **H** if a logo covers a part of it.
4. Apply, then set the size at the top, with the lock closed so that it stays square.
5. File > Export, and choose the page, not the selection. That keeps the white edge.

## From the command line

```bash
echo '<svg xmlns="http://www.w3.org/2000/svg" width="90mm" height="90mm" viewBox="0 0 90 90"/>' > page.svg
python3 /usr/share/inkscape/extensions/render_barcode_qrcode.py \
    --text="https://example.com" --modulesize=2 page.svg > qr.svg
inkscape qr.svg --export-type=png --export-dpi=300 --export-filename=qr.png
```

`modulesize` is the size of one small square, in the unit of the page. The shortest address needs 21 squares, a long one 40 and more. We read the PNG back with a QR reader, and it said `https://example.com`.

<p class="ns-tested">Run with Inkscape 1.2 on Ubuntu 24.04. On your system the folder is shown under Edit > Preferences > System > "Inkscape extensions".</p>

For a list of links:

```bash
while IFS=, read -r name link; do
  python3 /usr/share/inkscape/extensions/render_barcode_qrcode.py --text="$link" --modulesize=2 page.svg > "$name.svg"
done < links.csv
```

If you do not need Inkscape for anything else, `qrencode -t SVG -o qr.svg "https://example.com"` does the same in one line.

## So that it can be scanned

| | Rule of thumb |
| --- | --- |
| Size | a tenth of the distance: 2 cm for a card in the hand, 20 cm for a poster at 2 m |
| White edge | four small squares on each side |
| Contrast | dark on light. Many readers do not know light on dark |
| Length | the shorter the address, the larger the squares |
| Test | print it once in the real size and scan it with two phones |

## With an AI agent

<video class="ns-video" src="../../videos/inkscape.mp4" poster="../../videos/posters/inkscape.jpg" controls muted loop playsinline preload="none"
       aria-label="Claude Haiku 5.5 makes a QR code sticker in Inkscape from one message and exports it to PNG, 5 tool calls"></video>

The message: "Make a square sticker, 90 x 90 mm, with a QR code for https://github.com/melih-unsal/nightskill in the middle, 74 mm wide. Export it as /tmp/sticker.png."

<figure class="ns-fig" markdown>
![Inkscape with the QR code and the five calls: set_page_size, make_qr_code, set_size, move_to, export_png](img/inkscape-work.jpg)
</figure>

Five calls, 46 seconds, $0.002 with Claude Haiku 5.5. Of course the command above is faster for one code. The agent is useful when the sentence is longer: "with our logo above it, the name below, and one for each room in rooms.csv".

## Questions

### Does an Inkscape QR code expire?

No. The address itself is in the picture, and nobody is in between. "Dynamic" codes from websites point to the seller's server, and stop when you stop paying.

### Can I change the color?

Yes, it is a normal shape. Keep it dark.

### PNG or SVG for the printer?

SVG or PDF.

## The tools in the video

`nightskill install inkscape` gives them to your agent. They come from [nightskill](../developers.md), the open source project behind this page, which learned them from Inkscape's menus and dialogs: QR code, calendar, size, position, rotate, opacity, page size, save, export. [More apps](../hub.md).

## Read next

- [GIMP with an AI agent](gimp-with-ai-agent.md): the same for photos and pixels.
- [LibreOffice Calc from a script or an agent](libreoffice-calc-ai-agent.md): keep the list of links in a sheet.
- [Automate a desktop app that has no API](automate-desktop-app-without-api.md): for apps without a command line.
