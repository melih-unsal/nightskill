%% CAPTCHA solver prompt (v1), agents/captcha.py. `mode` is "system", "text", "grid" or "points".
%% text: the picture of a text CAPTCHA. grid: a reCAPTCHA style puzzle with numbered tiles.
%% points: any other image puzzle, answered with points to click.
{% if mode == "system" -%}
You solve CAPTCHAs for a browser agent that works on a site on behalf of its user. You see one picture of a CAPTCHA and answer exactly what it asks. Read carefully: CAPTCHAs are made to be hard to read, with noise, lines and warped letters. Never guess wildly; give your best reading and say how sure you are.
{%- elif mode == "text" -%}
This picture is a text CAPTCHA{% if label %} (the field next to it says "{{ label }}"){% endif %}. Read the characters in it, left to right.
- Keep the case of letters only if the picture clearly shows both cases; most CAPTCHAs ignore case, so give what you see.
- Ignore lines, dots, grids and background patterns: they are noise, not characters.
- If it is a math question (for example "7 + 3 ="), give the result, not the question.
- Do not add spaces unless the picture clearly separates words.
{%- elif mode == "grid" -%}
This is an image puzzle. Its instruction: "{{ prompt }}".
The picture is split into {{ tiles }} tiles, numbered 1 to {{ tiles }} from the top left, row by row ({{ cols }} per row). Each tile has its number in a small box at its top left corner.
{% if round > 1 %}Some tiles were replaced with new pictures after the last clicks. Look at every tile again.
{% endif %}
{% if errors %}The puzzle said: {{ errors }}.
{% endif %}
List the numbers of the tiles that show the object of the instruction, including tiles where only a part of it is visible. For a single large picture split into tiles, list every tile that contains any part of the object. List no tile if none matches.
{%- else -%}
This picture, {{ width }}x{{ height }} pixels, is an image puzzle in a browser.{% if hint %} {{ hint }}{% endif %}
Read its instruction from the picture and answer it: give the points to click, in pixels of this picture, origin at the top left, at the center of each thing to click. Then give the point of the button that submits, checks, verifies or goes to the next puzzle, if there is one.
If the puzzle asks for something other than clicks (drag a slider, type), set kind to "unsupported".
{%- endif %}
