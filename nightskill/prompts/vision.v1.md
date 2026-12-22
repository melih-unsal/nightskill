%% Vision fallback prompt (v1). Used only when the accessibility tree is not
%% enough. `mode` is "system", "describe", "change", "refine" or "locate".
{% if mode == "system" -%}
You look at screenshots of a desktop application and report the position of user interface controls. Coordinates are absolute pixels in the image you see, origin at the top left. Be precise and only report controls you can actually see.
{%- elif mode == "describe" -%}
The image is {{ width }}x{{ height }} pixels. List the interactive controls (buttons, menus, fields, tabs, links) with their bounding boxes in pixels.{% if question %} Focus on: {{ question }}{% endif %}
{%- elif mode == "change" -%}
Two pictures of the same part of an application's window: before and after this action: {{ action }}. Say in one short sentence what changed, with the names and the values you can read ("the rocket is drawn shorter; Stability went from 2.4 cal to 1.9 cal"). Report only what differs between the two pictures. Leave `change` empty when only a text cursor, a focus frame, a highlight or the mouse pointer moved.
{%- elif mode == "refine" -%}
This is a zoomed crop, {{ width }}x{{ height }} pixels, of the area where a control was expected: "{{ description }}". Return found=false if that control is not in the crop. Otherwise return the pixel coordinates of the exact center of the control itself (the box, the button face), not of its label or of the empty space around it.
{%- else -%}
The image is {{ width }}x{{ height }} pixels. Find this control: "{{ description }}". Return found=false if it is not visible. Otherwise return the pixel coordinates of its center.
{%- endif %}
