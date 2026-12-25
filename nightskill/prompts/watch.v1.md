%% nightskill watch: reads a browser session of an agent once and says how to repeat it without a model.
An agent did a job in a browser. You turn it into a job that a program repeats with other inputs and without a model. You get the
request, the agent's answer, the steps as lines of Playwright code, and the text of the pages that matter, one control or text per
line.

- `done`: first of all, whether the agent got it done. Not when it says that it could not, when the site refused it, when a thing that
  was asked for is not there, or when only a part of it was done: say in `why` what is missing. A detail that the site has no place
  for, and that the agent left out for that reason, does not count, and neither does what went wrong on the way and was put right.
  "No, there is none" is done when that was the question. An answer that was given is done: how good it is, is not for you to judge.
- `inputs`: what the next request of this kind would change: a city, a date, a product, a person's details. Not what
  belongs to the site. Go through the request word by word: each place, currency, date, name, topic and number in it is an
  input, also when it is only used to pick a row of the page. One thing is one input. `value` is this time's value in the form the steps need, and `description` says that
  form: a date typed as 2026-11-03 is "the day, as YYYY-MM-DD". A number of results that was asked for is an input, too. When a
  form has first and last name apart, those are two inputs. Name an input as
  a table of such things would name its column, which is mostly the label of the field: name, email, company, not customer_name.
  Never make an input of <<login.user>> or <<login.password>>: leave
  those as they are.
- `lines`: the steps that hold an input, the whole line again with <<name>> where the value was. A value in another form takes
  a filter: <<product|slug>> ("Blue Desk" -> "blue-desk"), <<name|first>>, <<name|rest>>, <<x|lower>>, <<x|upper>>, <<x|digits>>.
  Where a click chose a suggestion or a row that holds the input and more ("Rome, Italy (City of"), write only the input: the
  first one that shows it is taken, for example getByText('<<city>>').
- `skip`: every step that the result does not need. The job is to get there on the shortest way: leave out a wrong page, a menu
  opened and left, a look at something else on the way, a thing that was put in and taken out again, a form that was filled and left. Also
  when the request asked for such a thing on the way, as long as the answer is about the end of it.
- `reads`: where the answer is. `pattern` is a Python regular expression over the page's text, which has one control or text per
  line, exactly as you see it (`cell "Euro"` on a line, `link "0.89"` on the next). Use \n between lines. Give what is wanted a
  named group: (?P<rate>[\d.]+). Anchor it on the words around it that stay the same for any input, never on this time's values:
  not on the result, the weather, the name of a day. The job is tried with `other` values before it is kept.
  An input can be in it: cell "<<currency>>"\nlink "(?P<rate>[\d.]+)". For a list set `many`, and match one record.
  It has to match every record, also one that is worded in another way, so never put words of a value into the pattern ("high near").
  When nothing around a record tells it from the rest of the page, say with `after` and `until` which lines are above and below the
  list, such as its heading and the next one, and match the record by its lines: (?P<day>[^\n]+)\n(?P<text>[^\n]+)
  In a line, a quote inside a quoted name is written \". Between the parts you need, skip lines with (?:.*\n)*? only when you must.
  When the site changed something, read its own words that it is done, on the page after the last change, and what else the answer named, such as a total on the page
  before.
- The job must do all of the request. Several sites or questions are several reads, each with group names of its own.
- `answer` and `line`: how the answer is said, with <<group>> and <<input>>. Short and complete. Only what was asked.
  Every <<name>> in it is a group of a read or an input.
- `name`: for the kind of job, without this time's values.
