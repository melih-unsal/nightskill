# nightskill report: Audacity
- Last verified: 2026-12-24 (4 of 4 tools passed their tests)  

4 tools, taught one task at a time with `nightskill teach` and tested on Audacity 3.4.2 (2026-12-24). Every tool passed its tests on a fresh copy of the app. The exported files were measured too: a tone of 500 Hz, normalized to -6 dB, has 500 Hz and a peak of 0.501.

| Tool | What it does | Tests |
|---|---|---|
| `audacity_generate_sine_tone` | Generates a sine tone of a chosen frequency on a new track, with the default duration and amplitude | 2 passed |
| `audacity_normalize` | Selects the whole audio track and normalizes its peak amplitude to a chosen dB level | 2 passed |
| `audacity_generate_white_noise` | Generates white noise of a chosen amplitude | 2 passed |
| `audacity_export_wav` | Exports the whole project as a WAV file into a chosen folder under a chosen file name | 2 passed |

Audacity draws its duration fields itself, so no tool can set a duration yet: a tone has the 30 seconds Audacity starts with.
