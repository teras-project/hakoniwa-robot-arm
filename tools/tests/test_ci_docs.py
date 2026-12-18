"""Check repository links and the docs index without making network requests."""

import posixpath
import re
import subprocess
import unicodedata
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[2]
INDEX = "docs/README.md"
MARKDOWN = MarkdownIt().enable(["table", "strikethrough"])


class Page(HTMLParser):
    """Collect rendered links, including raw HTML in the README demo table."""

    def __init__(self, source):
        super().__init__()
        self.links = []
        self.anchors = set()
        self.heading = None
        self.feed(MARKDOWN.render(source))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if attrs.get("id"):
            self.anchors.add(attrs["id"])
        if tag == "a" and attrs.get("name"):
            self.anchors.add(attrs["name"])
        if tag in ("a", "img"):
            attr = "href" if tag == "a" else "src"
            if attrs.get(attr):
                self.links.append((tag, attrs[attr]))
        if re.fullmatch("h[1-6]", tag):
            self.heading = ""

    def handle_data(self, data):
        if self.heading is not None:
            self.heading += data

    def handle_endtag(self, tag):
        if self.heading is None or not re.fullmatch("h[1-6]", tag):
            return
        # GitHub-style fragments for Japanese and English headings.
        slug = "".join(
            c for c in self.heading.strip().lower()
            if c in " -_" or unicodedata.category(c)[0] in "LMN"
        ).replace(" ", "-")
        anchor = slug
        number = 0
        while anchor in self.anchors:
            number += 1
            anchor = f"{slug}-{number}"
        self.anchors.add(anchor)
        self.heading = None


def check_links(pages, files):
    directories = {parent.as_posix() for name in files for parent in Path(name).parents}
    graph = {path: set() for path in pages if path.startswith("docs/")}
    errors = []
    for source, page in pages.items():
        for tag, href in page.links:
            url = urlsplit(href)
            if url.scheme or url.netloc:
                continue
            path = unquote(url.path)
            if path.startswith("/"):
                target = posixpath.normpath(path.lstrip("/"))
            elif path:
                target = posixpath.normpath(posixpath.join(posixpath.dirname(source), path))
            else:
                target = source
            if tag == "a" and target in directories:
                readme = posixpath.normpath(posixpath.join(target, "README.md"))
                if readme not in pages:
                    if url.fragment:
                        errors.append(f"{source}: missing anchor {href}")
                    continue
                target = readme
            if target not in files:
                errors.append(f"{source}: missing target {href}")
            elif target in pages and url.fragment and unquote(url.fragment) not in pages[target].anchors:
                errors.append(f"{source}: missing anchor {href}")
            elif tag == "a" and source in graph and target in graph:
                graph[source].add(target)

    if INDEX not in graph:
        errors.append(f"missing index {INDEX}")
        return errors
    reachable = set()
    pending = [INDEX]
    while pending:
        page = pending.pop()
        if page not in reachable:
            reachable.add(page)
            pending.extend(graph[page])
    for path in sorted(graph.keys() - reachable):
        errors.append(f"{path}: unreachable from {INDEX}")
    return errors


def test_repository_documentation():
    tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")
    files = {name for name in tracked if name and (ROOT / name).is_file()}
    pages = {
        name: Page((ROOT / name).read_text(encoding="utf-8"))
        for name in sorted(files) if name.lower().endswith(".md") and not (ROOT / name).is_symlink()
    }
    errors = check_links(pages, files)
    assert not errors, "\n" + "\n".join(errors)


def test_rendered_links_and_headings():
    pages = {
        INDEX: Page("""
| Guide | Image |
| --- | --- |
| [Setup][guide] | ![Demo](../demo.gif) |

[guide]: how%20to.md#1-設定とrunsh-1

<a href="more/"><img src="/demo.gif"></a>

[Named](more/README.md#named) [External](https://example.org)
`[Inline](missing.md)`

```
[Code](missing.md)
```
"""),
        "docs/how to.md": Page("# 1. 設定と`run.sh`\n## 1. 設定と**run.sh**"),
        "docs/more/README.md": Page('<a name="named"></a>'),
    }
    assert check_links(pages, set(pages) | {"demo.gif"}) == []


def test_missing_targets_and_unreachable_cycle():
    pages = {
        INDEX: Page('[Broken](gone.md) [Heading](#old) <img src="gone.gif">'),
        "README.md": Page("[Shortcut](docs/a.md)"),
        "docs/a.md": Page("[B](b.md)"),
        "docs/b.md": Page("[A](a.md)"),
    }
    assert check_links(pages, set(pages)) == [
        f"{INDEX}: missing target gone.md",
        f"{INDEX}: missing anchor #old",
        f"{INDEX}: missing target gone.gif",
        f"docs/a.md: unreachable from {INDEX}",
        f"docs/b.md: unreachable from {INDEX}",
    ]


def test_missing_index_and_directory_fragment():
    pages = {"README.md": Page("[Assets](docs/media/) [Missing](docs/media/#title)")}
    assert check_links(pages, set(pages) | {"docs/media/demo.gif"}) == [
        "README.md: missing anchor docs/media/#title",
        f"missing index {INDEX}",
    ]
