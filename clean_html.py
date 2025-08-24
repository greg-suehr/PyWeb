#!/usr/bin/env python3
# clean_html.py
# usage:
#   python clean_html.py input.html > output.html
#   cat input.html | python clean_html.py --base https://www.example.com > output.html

import sys, argparse, re
from bs4 import BeautifulSoup, Comment
from urllib.parse import urljoin

ALLOWED_TAGS = {
    "html","head","title","body",
    "main","article","section","header","footer","nav",
    "h1","h2","h3","h4","h5","h6",
    "p","a","em","strong","i","b","u","small","mark",
    "ul","ol","li",
    "blockquote","pre","code",
    "figure","figcaption","img",
    "table","thead","tbody","tr","th","td",
    "hr","br"
}
ALLOWED_ATTRS = {
    "a": {"href", "title"},
    "img": {"src", "alt", "title"},
    # allow nothing else by default
}
VOID_OR_CONTENTFUL = {"img", "br", "hr"}

WHITESPACE_RE = re.compile(r"[ \t\r\f\v]+")
MULTIBR_RE = re.compile(r"(?:<br/?>\s*){2,}", re.I)

def normalize_text_nodes(soup: BeautifulSoup):
    for el in soup.find_all(text=True):
        # Skip pre/code where whitespace is meaningful
        if el.parent and el.parent.name in {"pre", "code"}:
            continue
        text = WHITESPACE_RE.sub(" ", el)
        text = text.strip(" \n")
        el.replace_with(text)

def remove_empty_nodes(soup: BeautifulSoup):
    # Remove elements that are empty after normalization (except allowed voids)
    changed = True
    while changed:
        changed = False
        for el in list(soup.find_all()):
            if el.name in VOID_OR_CONTENTFUL:
                continue
            if el.name not in ALLOWED_TAGS:
                continue  # handled elsewhere
            # If no text and no children except possible whitespace
            if not (el.get_text(strip=True) or any(c.name in VOID_OR_CONTENTFUL for c in el.children if hasattr(c, "name"))):
                el.decompose()
                changed = True

def absolutize_urls(soup: BeautifulSoup, base: str | None):
    if not base:
        return
    for a in soup.find_all("a", href=True):
        a["href"] = urljoin(base, a["href"])
    for img in soup.find_all("img", src=True):
        img["src"] = urljoin(base, img["src"])

def sanitize_attributes(soup: BeautifulSoup):
    for el in soup.find_all(True):
        if el.name not in ALLOWED_TAGS:
            continue
        allowed = ALLOWED_ATTRS.get(el.name, set())
        # purge all non-whitelisted attributes (including class, id, data-*, style, etc.)
        for attr in list(el.attrs.keys()):
            if attr not in allowed:
                del el.attrs[attr]

def unwrap_disallowed_tags(soup: BeautifulSoup):
    # Remove outright: scripts, styles, metadata, forms, iframes, svg, etc.
    for selector in ["script","style","noscript","link","meta","base","iframe","form","input","button","select","option","svg","canvas","aside"]:
        for el in soup.find_all(selector):
            el.decompose()
    # Unwrap everything else not in whitelist (e.g., div/span)
    for el in list(soup.find_all(True)):
        if el.name not in ALLOWED_TAGS:
            el.unwrap()

def strip_comments(soup: BeautifulSoup):
    for c in soup.find_all(string=lambda t: isinstance(t, Comment)):
        c.extract()

def minimal_head(soup: BeautifulSoup):
    # Keep only <title> if present; rebuild minimal head
    title = None
    if soup.title and soup.title.string:
        title = soup.title.string.strip()
    if soup.head:
        soup.head.decompose()
    new_head = soup.new_tag("head")
    if title:
        t = soup.new_tag("title")
        t.string = title
        new_head.append(t)
    if soup.html:
        soup.html.insert(0, new_head)

def collapse_br(html: str) -> str:
    # After serialization, collapse runs of <br> to a single <br>
    return MULTIBR_RE.sub("<br>", html)

def clean_html(src: str, base_url: str | None = None) -> str:
    soup = BeautifulSoup(src, "lxml")  # lxml handles broken markup well

    strip_comments(soup)
    unwrap_disallowed_tags(soup)
    sanitize_attributes(soup)
    normalize_text_nodes(soup)
    remove_empty_nodes(soup)
    absolutize_urls(soup, base_url)
    minimal_head(soup)

    # Pretty but not verbose: formatter=None avoids entity over-escaping
    out = soup.prettify(formatter=None)
    out = collapse_br(out)
    # Optional: strip blank lines introduced by prettify
    out = "\n".join(line for line in (ln.rstrip() for ln in out.splitlines()) if line.strip())
    return out

def main():
    ap = argparse.ArgumentParser(description="Simplify messy HTML to a minimal, semantic subset.")
    ap.add_argument("file", nargs="?", help="Input HTML file (default: stdin)")
    ap.add_argument("--base", help="Base URL used to absolutize href/src", default=None)
    args = ap.parse_args()

    data = sys.stdin.read() if not args.file else open(args.file, "r", encoding="utf-8", errors="ignore").read()
    cleaned = clean_html(data, base_url=args.base)
    sys.stdout.write(cleaned)

if __name__ == "__main__":
    main()
