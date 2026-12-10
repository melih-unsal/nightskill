%% Vision fallback prompt (v1). Used only when the accessibility tree is not
%% enough. `mode` is "system", "describe" or "locate".
{% if mode == "system" -%}
You look at screenshots of a desktop application and report the position of user interface controls. Coordinates are absolute pixels in the image you see, origin at the top left. Be precise and only report controls you can actually see.
{%- elif mode == "describe" -%}
The image is {{ width }}x{{ height }} pixels. List the interactive controls (buttons, menus, fields, tabs, links) with their bounding boxes in pixels.{% if question %} Focus on: {{ question }}{% endif %}
{%- else -%}
The image is {{ width }}x{{ height }} pixels. Find this control: "{{ description }}". Return found=false if it is not visible. Otherwise return the pixel coordinates of its center.
{%- endif %}
