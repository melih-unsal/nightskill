# 30 apps to teach nightskill

Drafts for issues. Nothing here is tried yet: each one is an idea, and the notes say what to look at first. Copy one into a new issue,
or take one yourself and share it: [how](../CONTRIBUTING.md#teach-nightskill-an-app).

The package names and the toolkits are those of Ubuntu 24.04. Labels: `app`, `help wanted`, and `good first issue` for the two marked as small.

## 1. Teach nightskill GnuCash

**For:** people who keep the books of a small business. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- add a transaction to an account with a date, a description and an amount
- read the balance of an account by its name
- create an account under a parent account
- run the income statement for a period and read its total

```bash
sudo apt install gnucash
nightskill learn gnucash --lite \
  -t "add a transaction to an account with a date, a description and an amount" \
  -t "read the balance of an account by its name" \
  -t "create an account under a parent account" \
  -t "run the income statement for a period and read its total"
nightskill hub publish gnucash --dry-run
```

Note: Work on a new file with made up accounts, never on real books.

## 2. Teach nightskill Grisbi

**For:** people who follow their household money. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- add an expense with a payee and a category
- read the balance of an account
- schedule a monthly payment
- read the spending of a month by category

```bash
sudo apt install grisbi
nightskill learn grisbi --lite \
  -t "add an expense with a payee and a category" \
  -t "read the balance of an account" \
  -t "schedule a monthly payment" \
  -t "read the spending of a month by category"
nightskill hub publish grisbi --dry-run
```

Note: Work on made up data.

## 3. Teach nightskill Gramps

**For:** family historians. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- add a person with a name, a birth date and a birth place
- link a child to its parents
- find a person by name and read the events
- export the tree as GEDCOM

```bash
sudo apt install gramps
nightskill learn gramps --lite \
  -t "add a person with a name, a birth date and a birth place" \
  -t "link a child to its parents" \
  -t "find a person by name and read the events" \
  -t "export the tree as GEDCOM"
nightskill hub publish gramps --dry-run
```

Note: Use the example tree that comes with Gramps.

## 4. Teach nightskill PSPP

**For:** students and researchers who would use SPSS. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a CSV file
- read the descriptive statistics of a variable
- run a t test between two groups and read the p value
- draw a histogram of a variable

```bash
sudo apt install pspp
nightskill learn pspp --lite \
  -t "open a CSV file" \
  -t "read the descriptive statistics of a variable" \
  -t "run a t test between two groups and read the p value" \
  -t "draw a histogram of a variable"
nightskill hub publish pspp --dry-run
```

Note: The output window is separate from the data window.

## 5. Teach nightskill gretl

**For:** economics students. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a sample data file
- run an OLS regression with a dependent variable and regressors by name
- read the coefficients and R squared
- save a graph of two variables

```bash
sudo apt install gretl
nightskill learn gretl --lite \
  -t "open a sample data file" \
  -t "run an OLS regression with a dependent variable and regressors by name" \
  -t "read the coefficients and R squared" \
  -t "save a graph of two variables"
nightskill hub publish gretl --dry-run
```

Note: Every model opens its own window.

## 6. Teach nightskill darktable

**For:** photographers. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- import a folder of photos
- set the star rating of a photo by its file name
- apply a style by its name
- export the selected photos as JPEG at a given width

```bash
sudo apt install darktable
nightskill learn darktable --lite \
  -t "import a folder of photos" \
  -t "set the star rating of a photo by its file name" \
  -t "apply a style by its name" \
  -t "export the selected photos as JPEG at a given width"
nightskill hub publish darktable --dry-run
```

Note: Much of the window is drawn by darktable itself, so see first what the accessibility tree shows.

## 7. Teach nightskill Krita

**For:** illustrators. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- create a document of a given size
- add a layer with a name
- set the opacity and the blending mode of a layer
- export the picture as PNG

```bash
sudo apt install krita
nightskill learn krita --lite \
  -t "create a document of a given size" \
  -t "add a layer with a name" \
  -t "set the opacity and the blending mode of a layer" \
  -t "export the picture as PNG"
nightskill hub publish krita --dry-run
```

Note: Painting on the canvas is not the goal here, the document and the layers are.

## 8. Teach nightskill Scribus

**For:** people who lay out flyers and booklets. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- create an A4 document
- add a text frame at a position with a text
- set the font and the size of a frame
- export the document as PDF

```bash
sudo apt install scribus
nightskill learn scribus --lite \
  -t "create an A4 document" \
  -t "add a text frame at a position with a text" \
  -t "set the font and the size of a frame" \
  -t "export the document as PDF"
nightskill hub publish scribus --dry-run
```

Note: Position and size are fields in the Properties window: no dragging is needed.

## 9. Teach nightskill calibre

**For:** people with many e-books. **Toolkit:** Qt 6.

Tasks an agent should be able to do:

- add a book from a file
- set the title, the author and the tags of a book
- convert a book to EPUB
- find books by tag and list them

```bash
sudo apt install calibre
nightskill learn calibre --lite \
  -t "add a book from a file" \
  -t "set the title, the author and the tags of a book" \
  -t "convert a book to EPUB" \
  -t "find books by tag and list them"
nightskill hub publish calibre --dry-run
```

Note: calibre also has a good command line: tools for what only the window can do are worth more.

## 10. Teach nightskill KiCad

**For:** electronics engineers. **Toolkit:** wxWidgets on GTK 3.

Tasks an agent should be able to do:

- open a project
- read the list of parts of a schematic
- run the electrical rules check and read the errors
- export the Gerber files of a board

```bash
sudo apt install kicad
nightskill learn kicad --lite \
  -t "open a project" \
  -t "read the list of parts of a schematic" \
  -t "run the electrical rules check and read the errors" \
  -t "export the Gerber files of a board"
nightskill hub publish kicad --dry-run
```

Note: The drawing area is not in the accessibility tree: start with the dialogs.

## 11. Teach nightskill QGIS

**For:** people who make maps. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- add a layer from a file
- read the attribute table of a layer
- filter a layer with an expression
- run a buffer on a layer with a distance

```bash
sudo apt install qgis
nightskill learn qgis --lite \
  -t "add a layer from a file" \
  -t "read the attribute table of a layer" \
  -t "filter a layer with an expression" \
  -t "run a buffer on a layer with a distance"
nightskill hub publish qgis --dry-run
```

Note: It has a Python API for scripts inside QGIS: say in the report why a tool from outside helps.

## 12. Teach nightskill MuseScore 3

**For:** musicians and teachers. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- create a score with a title, an instrument and a time signature
- transpose the score by an interval
- change the tempo
- export the score as PDF and MIDI

```bash
sudo apt install musescore3
nightskill learn musescore3 --lite \
  -t "create a score with a title, an instrument and a time signature" \
  -t "transpose the score by an interval" \
  -t "change the tempo" \
  -t "export the score as PDF and MIDI"
nightskill hub publish musescore3 --dry-run
```

Note: The score itself is drawn: read the result through the file or the properties.

## 13. Teach nightskill Kdenlive

**For:** video editors. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- import a clip into the project
- add a title clip with a text
- put a clip at the end of a track
- render the project with a preset

```bash
sudo apt install kdenlive
nightskill learn kdenlive --lite \
  -t "import a clip into the project" \
  -t "add a title clip with a text" \
  -t "put a clip at the end of a track" \
  -t "render the project with a preset"
nightskill hub publish kdenlive --dry-run
```

Note: The timeline is drawn by the app, so the project bin and the menus are the place to start.

## 14. Teach nightskill HandBrake

**For:** people who convert videos. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a video file
- choose a preset by its name
- set the output file and add the job to the queue
- start the queue and read the progress

```bash
sudo apt install handbrake
nightskill learn handbrake --lite \
  -t "open a video file" \
  -t "choose a preset by its name" \
  -t "set the output file and add the job to the queue" \
  -t "start the queue and read the progress"
nightskill hub publish handbrake --dry-run
```

Note: Use a short clip of your own.

## 15. Teach nightskill EasyTAG

**For:** people with a music collection. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a folder
- read the tags of a file
- set artist, album and year of a file and save
- number the tracks of an album

```bash
sudo apt install easytag
nightskill learn easytag --lite \
  -t "open a folder" \
  -t "read the tags of a file" \
  -t "set artist, album and year of a file and save" \
  -t "number the tracks of an album"
nightskill hub publish easytag --dry-run
```

Note: Work on copies of your files.

## 16. Teach nightskill MusicBrainz Picard

**For:** people with a music collection. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- add a folder
- look up a cluster and read the proposed album
- change a tag of a file
- save the files

```bash
sudo apt install picard
nightskill learn picard --lite \
  -t "add a folder" \
  -t "look up a cluster and read the proposed album" \
  -t "change a tag of a file" \
  -t "save the files"
nightskill hub publish picard --dry-run
```

Note: Lookups ask the MusicBrainz server: keep them few.

## 17. Teach nightskill digiKam

**For:** photographers with large archives. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- create an album
- set a tag and a rating on a photo by its file name
- find photos by tag and date
- export photos resized to a width

```bash
sudo apt install digikam
nightskill learn digikam --lite \
  -t "create an album" \
  -t "set a tag and a rating on a photo by its file name" \
  -t "find photos by tag and date" \
  -t "export photos resized to a width"
nightskill hub publish digikam --dry-run
```

Note: The first start asks a few questions: answer them once by hand.

## 18. Teach nightskill Xournal++

**For:** people who fill and sign PDFs. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a PDF for annotation
- add a text at a place on a page
- go to a page by its number
- export the result as PDF

```bash
sudo apt install xournalpp
nightskill learn xournalpp --lite \
  -t "open a PDF for annotation" \
  -t "add a text at a place on a page" \
  -t "go to a page by its number" \
  -t "export the result as PDF"
nightskill hub publish xournalpp --dry-run
```

Note: Placing a text needs a click on the page: check it in the exported file.

## 19. Teach nightskill Zim

**For:** people who keep notes as a wiki. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- create a page with a text
- find pages by a word
- add a check box item to a page
- read the pages that link to a page

```bash
sudo apt install zim
nightskill learn zim --lite \
  -t "create a page with a text" \
  -t "find pages by a word" \
  -t "add a check box item to a page" \
  -t "read the pages that link to a page"
nightskill hub publish zim --dry-run
```

Note: Notes are plain files, so a test can read them back.

## 20. Teach nightskill Dia

**For:** people who draw diagrams. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- create a diagram
- choose a sheet of shapes by its name
- set the text of a selected shape
- export the diagram as SVG or PNG

```bash
sudo apt install dia
nightskill learn dia --lite \
  -t "create a diagram" \
  -t "choose a sheet of shapes by its name" \
  -t "set the text of a selected shape" \
  -t "export the diagram as SVG or PNG"
nightskill hub publish dia --dry-run
```

Note: Drawing needs positions on the canvas: a good test of the canvas tools.

## 21. Teach nightskill FileZilla

**For:** people who still get files over FTP. **Toolkit:** wxWidgets on GTK 3.

Tasks an agent should be able to do:

- add a site to the Site Manager
- connect to a site by its name
- upload a file
- read the queue and the failed transfers

```bash
sudo apt install filezilla
nightskill learn filezilla --lite \
  -t "add a site to the Site Manager" \
  -t "connect to a site by its name" \
  -t "upload a file" \
  -t "read the queue and the failed transfers"
nightskill hub publish filezilla --dry-run
```

Note: Use a local test server. Never put a real password into a run.

## 22. Teach nightskill Remmina

**For:** system administrators. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- create a connection profile with a server and a protocol
- find a profile by name
- change the resolution of a profile
- export a profile

```bash
sudo apt install remmina
nightskill learn remmina --lite \
  -t "create a connection profile with a server and a protocol" \
  -t "find a profile by name" \
  -t "change the resolution of a profile" \
  -t "export a profile"
nightskill hub publish remmina --dry-run
```

Note: The tools are about the profiles, not about the computer behind them. No real passwords.

## 23. Teach nightskill Transmission

**For:** people who share large files such as Linux images. **Toolkit:** GTK 4.

Tasks an agent should be able to do:

- add a torrent file
- read the progress of every torrent
- set the speed limits
- pause a torrent by its name

```bash
sudo apt install transmission-gtk
nightskill learn transmission-gtk --lite \
  -t "add a torrent file" \
  -t "read the progress of every torrent" \
  -t "set the speed limits" \
  -t "pause a torrent by its name"
nightskill hub publish transmission-gtk --dry-run
```

Note: Use the torrent of a Linux distribution.

## 24. Teach nightskill Meld

**For:** developers. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- compare two files
- read the number of differences
- copy a change from left to right
- compare two folders and list the files that differ

```bash
sudo apt install meld
nightskill learn meld --lite \
  -t "compare two files" \
  -t "read the number of differences" \
  -t "copy a change from left to right" \
  -t "compare two folders and list the files that differ"
nightskill hub publish meld --dry-run
```

Note: Good next to an agent that writes code.

## 25. Teach nightskill DB Browser for SQLite

**For:** developers and analysts. **Toolkit:** Qt 5.

Tasks an agent should be able to do:

- open a database file
- run a query and read the rows
- add a column to a table
- export a table as CSV

```bash
sudo apt install sqlitebrowser
nightskill learn sqlitebrowser --lite \
  -t "open a database file" \
  -t "run a query and read the rows" \
  -t "add a column to a table" \
  -t "export a table as CSV"
nightskill hub publish sqlitebrowser --dry-run
```

Note: SQL alone is easier with sqlite3: the value is in the parts people do by hand.

## 26. Teach nightskill Wireshark

**For:** network engineers. **Toolkit:** Qt 6.

Tasks an agent should be able to do:

- open a capture file
- set a display filter and read the packets
- read the protocol hierarchy statistics
- follow a TCP stream and read its text

```bash
sudo apt install wireshark
nightskill learn wireshark --lite \
  -t "open a capture file" \
  -t "set a display filter and read the packets" \
  -t "read the protocol hierarchy statistics" \
  -t "follow a TCP stream and read its text"
nightskill hub publish wireshark --dry-run
```

Note: Use a sample capture. Do not record a real network.

## 27. Teach nightskill Virtual Machine Manager

**For:** system administrators. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- read the machines and their state
- read the memory and the processors of a machine
- change the memory of a stopped machine
- take a snapshot with a name

```bash
sudo apt install virt-manager
nightskill learn virt-manager --lite \
  -t "read the machines and their state" \
  -t "read the memory and the processors of a machine" \
  -t "change the memory of a stopped machine" \
  -t "take a snapshot with a name"
nightskill hub publish virt-manager --dry-run
```

Note: It needs libvirt. A machine without a disk is enough for a test.

## 28. Teach nightskill Geany

**For:** developers. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a file and go to a line
- replace a text in the open file
- read the symbols of a file
- set the file type and the encoding

```bash
sudo apt install geany
nightskill learn geany --lite \
  -t "open a file and go to a line" \
  -t "replace a text in the open file" \
  -t "read the symbols of a file" \
  -t "set the file type and the encoding"
nightskill hub publish geany --dry-run
```

Note: A small app: a good first one.

## 29. Teach nightskill PDF Arranger

**For:** everybody who gets scanned PDFs. **Toolkit:** GTK 3.

Tasks an agent should be able to do:

- open a PDF
- delete pages by their numbers
- rotate a page
- merge a second PDF and save the result

```bash
sudo apt install pdfarranger
nightskill learn pdfarranger --lite \
  -t "open a PDF" \
  -t "delete pages by their numbers" \
  -t "rotate a page" \
  -t "merge a second PDF and save the result"
nightskill hub publish pdfarranger --dry-run
```

Note: A small app: a good first one.

## 30. Teach nightskill wxMaxima

**For:** maths students and teachers. **Toolkit:** wxWidgets on GTK 3.

Tasks an agent should be able to do:

- enter an expression and read the result
- solve an equation for a variable
- plot a function over a range
- export the document as HTML

```bash
sudo apt install wxmaxima
nightskill learn wxmaxima --lite \
  -t "enter an expression and read the result" \
  -t "solve an equation for a variable" \
  -t "plot a function over a range" \
  -t "export the document as HTML"
nightskill hub publish wxmaxima --dry-run
```

Note: Results are drawn as formulas: ask for them as text.
