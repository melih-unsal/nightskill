"""What stays at the old address of the docs, https://melih-unsal.github.io/nightskill/.

Every page becomes a small one that sends people and search engines to the same page of the new docs, also with the part after the
#, since the links of shared jobs carry the job there. Videos, pictures and the files of the hub stay as they are.

    python scripts/moved_docs.py site
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

NEW = "https://nightskill-agent.web.app/docs/"
PAGE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{title}</title>
<link rel="canonical" href="{url}">
{keep}<script>location.replace({url!r} + location.search + location.hash)</script>
<meta http-equiv="refresh" content="1; url={url}">
</head>
<body><p>This page is now at <a href="{url}">{url}</a></p></body>
</html>
"""
OLD_PAGES = {"index.html": "developers/"}  # the front page was the one for developers


def main(site: Path) -> int:
    pages = [p for p in sorted(site.rglob("*.html")) if (site / "files") not in p.parents]
    for p in pages:
        path = p.relative_to(site).as_posix()
        text = p.read_text()
        title = re.search(r"<title>(.*?)</title>", text, re.S)
        verify = re.search(r"<meta name=\"google-site-verification\"[^>]*>", text)
        url = NEW + OLD_PAGES.get(path, "" if path == "404.html" else re.sub(r"index\.html$", "", path))
        p.write_text(PAGE.format(title=title[1].strip() if title else "nightskill", url=url, keep=verify[0] + "\n" if verify else ""))
    for name in ("sitemap.xml", "sitemap.xml.gz", "search"):
        gone = site / name
        if gone.is_file():
            gone.unlink()
        elif gone.is_dir():
            for f in gone.iterdir():
                f.unlink()
            gone.rmdir()
    return len(pages)


if __name__ == "__main__":
    print(main(Path(sys.argv[1])), "pages now point to", NEW)
