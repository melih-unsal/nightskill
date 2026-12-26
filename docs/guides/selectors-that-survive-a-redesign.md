---
title: Which selectors survive a redesign? Six kinds, seven changes, one table
description: "We changed a page in seven ways and tried XPath, CSS class, id, text, role and data-testid on each. Role and name survived 5 of 7, a test id all 7, and full XPath clicked the wrong button."
image: guides/img/selector-matrix.png
date: 2026-12-25
---

# Which selectors survive a redesign?

**Short answer.** Use `data-testid` on pages you own and role plus name (`get_by_role("button", name="Save")`) on all others. In our test the test id survived all seven changes, an id and a generated class six, role plus name five. A full XPath survived
five as well, and in one case it did the worst thing a selector can do: it found the wrong button and would have pressed it.

<figure class="ns-fig" markdown>
![Table: seven page changes against six selector kinds, with finds it, nothing, two of them and wrong one](img/selector-matrix.png)
</figure>

## The table as text

| What changed on the page | full XPath | generated class | id | text | role and name | data-testid |
| --- | --- | --- | --- | --- | --- | --- |
| New CSS build | yes | nothing | yes | yes | yes | yes |
| A wrapper around the form | nothing | yes | yes | yes | yes | yes |
| Buttons swapped | **wrong button** | yes | yes | yes | yes | yes |
| A new id for every visit | yes | yes | nothing | yes | yes | yes |
| A heading "Save your work" | yes | yes | yes | two of them | yes | yes |
| Save becomes Create | yes | yes | yes | nothing | nothing | yes |
| Another language | yes | yes | yes | nothing | nothing | yes |

One Save button in a small form, looked for with Playwright 1.66 after each change. The test id wins partly because of how such a test is made: nobody in our list removed it. In a real project somebody does, and then it finds nothing. And
the generated class failed only once here, but its one failure, a new build of the CSS, happens with every release.

## Finding nothing is good news

There are three ways to fail, and they are not equally bad:

1. **Nothing found.** The script stops. You lose a few minutes.
2. **Two found.** Playwright stops as well, with "strict mode violation". Old tools take the first one and go on.
3. **The wrong one found.** No error at all. In our test Save and Cancel changed places, and `div[2]/button[2]` was Cancel.

So when you choose a selector, ask first whether it can silently mean something else after a change, and only then whether it survives. Anything that counts positions can.

## What to use

| Your case | Use |
| --- | --- |
| Your own app | `page.get_by_test_id("save-customer")` |
| Somebody else's app | `page.get_by_role("button", name="Save", exact=True)` |
| A form field | `page.get_by_label("Email")` |
| One row of a list | `page.get_by_role("row", name="Nora Lind").get_by_role("button", name="Delete")` |
| An app in several languages | the test id, or the field's `name` attribute |

`exact=True` matters more than it looks. Without it, `name="Save"` also matches "Save and add another", a button of every Django admin.

## Ids that are not ids

`#save-42` looks stable. React Select, Radix and many others number their elements anew for each page, so tomorrow it is `#save-97`. If an id has a number or a random part in it, treat it like a generated class.

## Try it on your own page

```python title="selectors_that_last.py"
--8<-- "docs/guides/code/selectors_that_last.py"
```

Put your own HTML into `BEFORE`, and the changes you expect into `CHANGES`.

## Questions

### Is XPath always bad?

No. `//button[normalize-space()="Save"]` is the same idea as the text selector. The full path from the root of the page is the bad one, and it is what "Copy full XPath" in the browser gives you.

### Can AI find the element again when a selector fails?

It can. The risk is case 3 from above: a guess that is wrong is worse than a stop. Let it guess for a field, and never for the button that sends.

## How our own tool chooses

[nightskill](../developers.md) records what an agent does in an app and makes tools of it. For websites it takes a test id, a hand written id or the field's name when there is one, and role plus name after that. Numbered ids such as `react-select-123` are ignored. When a field was
renamed, a small model may point to the new one, once. When the Save button was renamed, the job stops: 10 of 10 runs in our test with a renamed Save button or a missing field saved nothing. [Details](../jobs.md).

## Read next

- [When automation breaks after an app update](tools-break-after-app-update.md): find out the same night when one did not.
- [Record a browser task and replay it with other inputs](record-browser-task-with-inputs.md): check what a recorder picked.
- [Playwright: element intercepts pointer events](playwright-intercepts-pointer-events.md): when the element is right and the click still fails.
