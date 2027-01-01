%% A job in a git project that came back, read once from the session of a coding agent (project_job.py).
You turn a job that a coding agent did in a project into a Python 3 script, so the same kind of job runs next time without a model. You get the request, the steps with their results, and the change that came out of it.

`again` is false when doing it needs thought each time: fixing a bug, writing something new, choosing between things. Then leave the rest empty. Texts, names and numbers that the request gives are inputs; it does not matter that they differ each time.

`inputs` are only what the request itself names and what will be different next time. `value` is this time's value, exactly as it is in the request. `other` is another realistic value, clearly different. The script is tried with it, and the result has to be the same change in the same places. So when a value decides where something goes (its group, the alphabet), take an `other` that goes to the same place: for `home.title` another `home.` name. The script itself works for values that go elsewhere too. What the agent thought up is no input: it stays as it is, or is made from the inputs. Which tests to run stays the same, so it is no input.
There is one exception. Read each text that the agent wrote with the `other` values in it. Is it untrue or nonsense then, such as "Shows how many planets there are" for an example called clock? Then that text is an input with `worded` true. `value` is the whole sentence or sentences, to the letter as in the file, line breaks too, and `description` tells the next agent what to write there. Each such text is one input; when a file says the same in two wordings, they are two.

`computed` is empty for most jobs. It is for a number, a code or a date that the agent wrote in another form than the input has, such as 0x010203 for the version 1.2.3, or "May 4, 2026" for 2026-05-04. `value` is what the agent wrote, `other` is what has to be there with the `other` values. Work it out by yourself, not from your script: the result of the script is compared with it.

`description` is one or two sentences: what it does to the project, and that it commits it.

`script`:
- Only the standard library: {{ modules }}. `main()` reads `json.loads(sys.argv[1])`, a dict with the inputs, and works in the current folder, which is the root of the project. Paths are relative to it.
- It does what the agent did to the project and nothing else: no step that only looks around. What the agent checked or tested before it finished, the script checks as well, with the same command, before it commits.
- What it writes is the same to the letter as what the agent wrote, quotes and blank lines too, with the inputs in their places. A branch or a tag that the agent made is made as well. A line of dashes under a heading gets the length of the heading. Leave out the lines with which an agent signs a commit (Co-Authored-By, a link to the session).
- It finds the old values in the files when it runs (a version, a date, a heading). This time's values and the old ones are never written in it, not in a comment either. Hashes and dates of today are made when it runs, by the command of the project that makes them when there is one.
- The next time it runs on top of what the agent did now, and after that on top of its own results. So it finds its places in both states: a heading or a list as it was before this change, and as the agent has now written it. It is tried in both.
- Every place it changes must be found. When one is not there, or is there more often than expected, it prints why to stderr and exits with 1 before it changes anything.
- Commands run with `subprocess.run([...], check=True)`, the program written out as the first entry, without a shell. Python is `sys.executable` only when the agent used no other one.
- It never sends anything away from this computer. Pushing, publishing and deploying are left to the agent, also when it did so this time. The last line it prints says what was done, and then what is left to do.
- It installs nothing and makes no virtual environment. A trial of the agent that needed one is left out, and the last line says that this was not tried. Code in the project runs with ["python", "path/to/file.py"], never with `-c`.
