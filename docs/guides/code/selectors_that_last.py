"""One Save button, six ways to find it, and seven changes that sites really make."""
from playwright.sync_api import sync_playwright

BEFORE = """<main><form><div class="row"><label for="mail">Email</label><input id="mail" name="email"></div>
<div class="actions"><button type="button" class="btn css-1x7ab">Cancel</button>
<button type="submit" id="save-42" class="btn btn-primary css-9k2lm" data-testid="save-customer">Save</button></div></form></main>"""
FIND = {
    "full XPath": "xpath=/html/body/main/form/div[2]/button[2]",
    "generated class": ".css-9k2lm",
    "id": "#save-42",
    "text": "text=Save",
    "role and name": "role=button[name='Save']",
    "data-testid": "[data-testid=save-customer]",
}
CHANGES = {
    "new CSS build": lambda h: h.replace("css-9k2lm", "css-7hq0z").replace("css-1x7ab", "css-c3dd1"),
    "a wrapper around the form": lambda h: h.replace("<form>", "<section><form>").replace("</form>", "</form></section>"),
    "buttons swapped": lambda h: h.replace("Cancel</button>", "@</button>").replace(
        '<button type="button" class="btn css-1x7ab">@</button>\n', "").replace("Save</button>", 'Save</button><button type="button">Cancel</button>'),
    "a new id for every visit": lambda h: h.replace("save-42", "save-97"),
    "a heading 'Save your work'": lambda h: h.replace("<form>", "<h2>Save your work</h2><form>"),
    "Save becomes Create": lambda h: h.replace(">Save<", ">Create<"),
    "another language": lambda h: h.replace(">Save<", ">Speichern<").replace("Cancel", "Abbrechen"),
}

with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    print(f"{'':28}" + "".join(f"{name:>17}" for name in FIND))
    for change, make in CHANGES.items():
        page.set_content(make(BEFORE))
        page.evaluate("document.querySelector('[data-testid=save-customer]').dataset.right = 1")
        line = f"{change:28}"
        for selector in FIND.values():
            found = page.locator(selector)
            count = found.count()
            said = "nothing" if count == 0 else "two of them" if count > 1 else (
                "finds it" if found.get_attribute("data-right") == "1" else "WRONG ONE")
            line += f"{said:>17}"
        print(line)
