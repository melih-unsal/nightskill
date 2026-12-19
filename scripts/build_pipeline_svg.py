"""Write docs/pipeline.svg, the animated pipeline picture on the README and the docs.

Run it after changing a stage: python scripts/build_pipeline_svg.py
The interactive version on docs/pipeline.md (docs/assets/pipeline.js) shows the same stages.
"""

from __future__ import annotations

from pathlib import Path

STAGES = [
    ("Research", "web search", "what the app does"),
    ("First look", "launch + VLM", "home screen plan"),
    ("Explore", "click to targets", "every control"),
    ("Catalog", "LLM per path", "capability + args"),
    ("Dedupe", "similarity", "copies dropped"),
    ("Tasks", "end to end", "with real data"),
    ("Codegen", "one tool each", "route + grounding"),
    ("Test", "fresh copy", "every free slot"),
    ("Ship", "MCP + skills", "hints, report"),
]

WIDTH, HEIGHT = 1320, 300
BOX, LEFT, TOP, BOX_H = 128, 30, 110, 104
STEP_S = 1.2


def build() -> str:
    gap = (WIDTH - 2 * LEFT - len(STAGES) * BOX) / (len(STAGES) - 1)
    dur = round(STEP_S * len(STAGES), 2)
    end = WIDTH - LEFT - BOX / 2 + BOX / 2 - 11
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" '
        f'viewBox="0 0 {WIDTH} {HEIGHT}" font-family="Inter, Segoe UI, Helvetica, Arial, sans-serif">',
        "  <defs>",
        '    <linearGradient id="pbg" x1="0" y1="0" x2="1" y2="1">',
        '      <stop offset="0" stop-color="#0b1020"/>',
        '      <stop offset="1" stop-color="#160f3a"/>',
        "    </linearGradient>",
        '    <linearGradient id="pbox" x1="0" y1="0" x2="0" y2="1">',
        '      <stop offset="0" stop-color="#15204a"/>',
        '      <stop offset="1" stop-color="#111733"/>',
        "    </linearGradient>",
        '    <linearGradient id="phead" x1="0" y1="0" x2="0" y2="1">',
        '      <stop offset="0" stop-color="#1d1a52"/>',
        '      <stop offset="1" stop-color="#151238"/>',
        "    </linearGradient>",
        '    <radialGradient id="pdot">',
        '      <stop offset="0" stop-color="#ffffff"/>',
        '      <stop offset="0.35" stop-color="#22d3ee"/>',
        '      <stop offset="1" stop-color="#22d3ee" stop-opacity="0"/>',
        "    </radialGradient>",
        "    <style>",
        "      .t { fill: #f1f4ff; font-size: 16px; font-weight: 700; }",
        "      .s { fill: #22d3ee; font-size: 12px; font-weight: 600; }",
        "      .u { fill: #a3acc6; font-size: 11.5px; }",
        "      .n { fill: #8b95b0; font-size: 11px; font-weight: 700; letter-spacing: 0.08em; }",
        "      .h { fill: #c4b5fd; font-size: 11px; font-weight: 700; letter-spacing: 0.08em; }",
        "    </style>",
        "  </defs>",
        f'  <rect width="{WIDTH}" height="{HEIGHT}" rx="20" fill="url(#pbg)"/>',
        f'  <text x="{LEFT}" y="46" fill="#f1f4ff" font-size="22" font-weight="800">The nightskill pipeline</text>',
        f'  <text x="{LEFT}" y="70" fill="#8b95b0" font-size="13">From an app with no API to tested MCP tools. '
        "Open the interactive version in the docs: melih-unsal.github.io/nightskill/pipeline</text>",
        f'  <text class="h" x="{LEFT}" y="98">FIRST UNDERSTAND THE APP</text>',
        f'  <text class="n" x="{LEFT + 2 * (BOX + gap)}" y="98">THEN LEARN IT</text>',
        "",
        f'  <path id="pline" d="M {LEFT + 10} {TOP + BOX_H / 2:.1f} H {end:.0f}" stroke="#2c3566" '
        'stroke-width="2" stroke-dasharray="4 6"/>',
    ]
    for i, (title, sub, under) in enumerate(STAGES):
        x = round(LEFT + i * (BOX + gap))
        fill = "url(#phead)" if i < 2 else "url(#pbox)"
        stroke = "#5b4bc4" if i < 2 else "#343b6b"
        begin = round(i * STEP_S, 2)
        anim = (
            f'values="{stroke};#22d3ee;#8b5cf6;{stroke}" keyTimes="0;0.06;0.14;1" dur="{dur}s" '
            f'begin="{begin}s" repeatCount="indefinite"'
        )
        out += [
            "  <g>",
            f'    <rect x="{x}" y="{TOP}" width="{BOX}" height="{BOX_H}" rx="14" fill="{fill}" '
            f'stroke="{stroke}" stroke-width="1.5">',
            f'      <animate attributeName="stroke" {anim}/>',
            f'      <animate attributeName="stroke-width" values="1.5;3;1.5;1.5" keyTimes="0;0.06;0.14;1" '
            f'dur="{dur}s" begin="{begin}s" repeatCount="indefinite"/>',
            "    </rect>",
            f'    <text class="n" x="{x + 14}" y="{TOP + 24}">{i + 1:02d}</text>',
            f'    <text class="t" x="{x + 14}" y="{TOP + 48}">{title}</text>',
            f'    <text class="s" x="{x + 14}" y="{TOP + 70}">{sub}</text>',
            f'    <text class="u" x="{x + 14}" y="{TOP + 88}">{under}</text>',
            "  </g>",
        ]
    out += [
        '  <circle r="9" fill="url(#pdot)">',
        f'    <animateMotion dur="{dur}s" repeatCount="indefinite" calcMode="linear"><mpath href="#pline"/>'
        "</animateMotion>",
        "  </circle>",
        f'  <text x="{LEFT}" y="262" fill="#a3acc6" font-size="12.5">A research subagent searches the web for what '
        "the app does and which actions are risky; a vision call reads the home screen and plans from it;</text>",
        f'  <text x="{LEFT}" y="282" fill="#a3acc6" font-size="12.5">explorers then work toward your targets (or '
        "everything), every path gets a verdict, and a tool ships only after it passes on a fresh copy.</text>",
        "</svg>",
        "",
    ]
    return "\n".join(out)


if __name__ == "__main__":
    path = Path(__file__).resolve().parent.parent / "docs" / "pipeline.svg"
    path.write_text(build())
    print(f"wrote {path}")
