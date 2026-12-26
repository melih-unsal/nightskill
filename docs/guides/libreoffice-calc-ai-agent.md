---
title: "LibreOffice Calc from an AI agent or a script: four ways"
description: "Convert, fill and chart LibreOffice Calc sheets without clicking: headless convert in 0.3 seconds, openpyxl, UNO, or tools that operate the open app. Which one an agent should get for which job."
image: guides/img/calc-window.png
date: 2026-12-25
---

# How to use LibreOffice Calc from an AI agent or a script

**Short answer.** To convert a file use `soffice --headless --convert-to pdf`: a small CSV became a PDF in 0.3 seconds. To write cells and formulas let the agent write Python with `openpyxl`. To use what only the app can do, such as its charts, its filters or your open document, you need UNO, LibreOffice's own interface, or tools that operate the window.

<figure class="ns-fig" markdown>
![An empty sheet in LibreOffice Calc](img/calc-window.png)
</figure>

| Way | Good for | Not for |
| --- | --- | --- |
| `soffice --headless` | convert to PDF, CSV, XLSX | changing anything |
| `openpyxl` | cells, formulas, simple charts in an `.xlsx` | seeing the results of formulas |
| UNO | everything the app can do | quick jobs, it takes a while to learn |
| Tools for the open app | your own open sheet, a job that ends in a look | thousands of cells one by one |

## Convert without opening a window

```bash
soffice --headless --convert-to pdf costs.csv
soffice --headless --convert-to csv --outdir out report.ods
```

<figure class="ns-fig" markdown>
![The PDF page with the table of the CSV file](img/costs-pdf.png)
<figcaption>The first PDF, straight from a CSV with four rows.</figcaption>
</figure>

Two things to know:

- **It does nothing, without an error, while LibreOffice is open** with the same profile. Give it one of its own: `-env:UserInstallation=file:///tmp/lo-profile`.
- `--convert-to csv` writes the first sheet only.

## Fill in cells with Python

```python
from openpyxl import Workbook

book = Workbook()
sheet = book.active
sheet.append(["Month", "Rent", "Food"])
for row in [("Jan", 900, 310), ("Feb", 900, 295)]:
    sheet.append(row)
sheet["D1"], sheet["D2"], sheet["D3"] = "Total", "=B2+C2", "=B3+C3"
book.save("costs.xlsx")
```

`openpyxl` writes formulas and does not calculate them. If your agent has to read the totals, let LibreOffice do it once: `soffice --headless --convert-to csv costs.xlsx`, then read the CSV.

For most agent jobs this is all you need, and it is the way we would try first.

## Operate the app itself

There are three good reasons: the document is open and you want to see what happens, the result has to look the way Calc draws it, or the data is to go through several desktop apps.

An agent can do that with [computer use](computer-use-vs-mcp-tools.md) or with tools such as these, called over MCP:

```text
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tExpense\nBills\t10078.22")
libreoffice_calc_make_chart(range="A1:B6", title="Spending per category")
libreoffice_calc_set_page_orientation(orientation="Landscape")
libreoffice_calc_export_pdf(file_path="/home/ada/spending.pdf")
```

<video class="ns-video" src="../../videos/openclaw.mp4" poster="../../videos/posters/openclaw.jpg" controls muted loop playsinline preload="none"
       aria-label="An agent makes a table and a chart in LibreOffice Calc and exports a PDF, with computer use and with tools"></video>

In this job the tools cost $0.005 a run and computer use $0.055, median of three runs each.

### Traps in the window

- **A CSV opens an import window first**, with separators and column types. A script that expects a sheet waits forever.
- **"Tip of the day"** covers the sheet on the first start.
- **A PDF of two pages** in place of one. Landscape or "fit to page" repairs it, and a tool should say how many pages it wrote. We learned that from a run that looked fine and was not.
- **Numbers with a comma** become text in a sheet with an English locale. `10 078,22` has to be `10078.22`.

## Questions

### Is there an MCP server for LibreOffice?

Several, from volunteers, mostly built on UNO. Look at the date of the last commit and at the list of tools before you choose.

### Does this work with Excel?

`openpyxl` does, since it writes `.xlsx` files without any app. For Excel itself there is COM on Windows, and Office Scripts.

### Can an agent use my open sheet?

With UNO or with tools for the window, yes. Save first. LibreOffice does not mark unsaved changes in its window title, so a program cannot tell by that.

## Where these tools come from

`nightskill install libreoffice-calc` gives an agent 13 tools for Calc: write and read a table, chart, sort, filter, number format, page, save, export. They were learned by [nightskill](../developers.md), our open source project, from the app's window. They are slower than `openpyxl`, so use them for jobs that need the app. [All apps](../hub.md).

## Read next

- [Fill a web form from a CSV file](fill-web-form-from-csv.md): send the rows of the sheet to a website.
- [Export a web table to CSV](web-table-to-csv.md): get a table from a website into the sheet.
- [HomeBank monthly report](homebank-monthly-report.md): a source for a monthly sheet.
- [Make a QR code in Inkscape](inkscape-qr-code.md): another app with a good command line.
