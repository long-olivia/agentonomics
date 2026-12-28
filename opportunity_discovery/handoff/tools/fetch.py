"""Read-only page reader for the research tracks. Standard library only.

usage: python3 -I fetch.py URL [--grep REGEX] [--max CHARS] [--skip CHARS] [--links]
       python3 -I fetch.py --status FILE_WITH_URLS

Prints the final URL, HTTP status, title and readable text. GET requests only, generic
user agent, no cookies. Hacker News items and arXiv abstracts work best through:
  https://hn.algolia.com/api/v1/items/ID          (whole comment tree)
  https://export.arxiv.org/abs/ID  and  https://arxiv.org/html/IDv1   (full text)
"""
import concurrent.futures as cf
import gzip
import html
import html.parser
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
import zlib

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
LIMIT = 12_000_000


def get(url, timeout=40):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/json,*/*;q=0.8",
                                               "Accept-Language": "en-US,en;q=0.8", "Accept-Encoding": "gzip, deflate"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw, status, final, head = r.read(LIMIT), r.status, r.geturl(), r.headers
    except urllib.error.HTTPError as e:
        raw, status, final, head = e.read(LIMIT), e.code, e.geturl(), e.headers
    enc = (head.get("Content-Encoding") or "").lower()
    if enc == "gzip":
        raw = gzip.decompress(raw)
    elif enc == "deflate":
        try:
            raw = zlib.decompress(raw)
        except zlib.error:
            raw = zlib.decompress(raw, -zlib.MAX_WBITS)
    return status, final, head.get("Content-Type") or "", raw


class Text(html.parser.HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "template", "nav", "footer"}
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "section", "article", "blockquote", "pre", "table", "ul", "ol", "dd", "dt"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.depth, self.title, self.in_title, self.links = [], 0, "", False, []
        self.main, self.in_main = [], 0

    def handle_starttag(self, tag, attrs):
        if tag == "main":
            self.in_main += 1
        if tag in self.SKIP:
            self.depth += 1
        elif tag == "title" and not self.title:
            self.in_title = True
        elif tag in self.BLOCK:
            self.out.append("\n" + ("# " if tag in ("h1", "h2", "h3") else "- " if tag == "li" else ""))
        if tag == "a":
            href = dict(attrs).get("href")
            if href and href.startswith("http"):
                self.links.append(href)

    def handle_endtag(self, tag):
        if tag == "main" and self.in_main:
            self.in_main -= 1
        if tag in self.SKIP and self.depth:
            self.depth -= 1
        elif tag == "title":
            self.in_title = False
        elif tag in self.BLOCK:
            self.out.append("\n")

    def handle_data(self, data):
        if self.in_title:
            self.title += data
        elif not self.depth:
            self.out.append(data)
            if self.in_main:
                self.main.append(len(self.out) - 1)


def readable(ctype, raw):
    if raw[:5] == b"%PDF-":
        with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
            f.write(raw)
            f.flush()
            js = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pdf.js")
            r = subprocess.run(["osascript", "-l", "JavaScript", js, f.name], capture_output=True, text=True, timeout=120)
        return "PDF", r.stdout or None, []
    m = re.search(r"charset=([\w-]+)", ctype)
    try:
        s = raw.decode(m.group(1) if m else "utf-8", "replace")
    except LookupError:
        s = raw.decode("utf-8", "replace")
    if "json" in ctype or s[:1] in "{[":
        try:
            data = json.loads(s)
        except ValueError:
            return "", s, []
        lines = []
        if isinstance(data, dict) and isinstance(data.get("hits"), list):
            for h in data["hits"]:
                b = html.unescape(re.sub(r"<[^>]+>", " ", h.get("comment_text") or h.get("story_text") or ""))
                lines.append(f"[{h.get('created_at', '')[:10]} id={h.get('objectID')} points={h.get('points')} comments={h.get('num_comments')}] {h.get('title') or h.get('story_title')} | {h.get('url') or h.get('story_url') or ''}\n    {b[:700]}")
            return "Hacker News search", "\n".join(lines), []

        def walk(x, d=0):
            if isinstance(x, dict) and "children" in x and ("text" in x or "title" in x):
                body = html.unescape(re.sub(r"<[^>]+>", " ", x.get("text") or x.get("title") or ""))
                lines.append("  " * d + f"[{x.get('author')} {str(x.get('created_at'))[:10]} id={x.get('id')}] {x.get('url') or ''} {body}")
                for c in x["children"]:
                    walk(c, d + 1)
                return True
            return False
        if walk(data):
            return "Hacker News item", "\n".join(lines), []
        return "", json.dumps(data, indent=1, ensure_ascii=False), []
    p = Text()
    p.feed(s)
    body = p.out
    if sum(len(p.out[i]) for i in p.main) > 400:
        body = p.out[p.main[0]:p.main[-1] + 1]
    text = re.sub(r"[ \t\xa0]+", " ", "".join(body))
    text = re.sub(r" *\n *", "\n", text)
    return p.title.strip(), re.sub(r"\n{3,}", "\n\n", text).strip(), p.links


def status_line(url):
    try:
        status, final, ctype, raw = get(url, 30)
        title, text, _ = readable(ctype, raw)
        kind = "pdf" if raw[:5] == b"%PDF-" else f"{len(text or '')} chars"
        return f"{status}\t{url}\t{'' if final.rstrip('/') == url.rstrip('/') else '-> ' + final}\t{kind}\t{title[:110]}"
    except Exception as e:
        return f"ERR\t{url}\t{type(e).__name__}: {str(e)[:100]}"


def main(a):
    if a[:1] == ["--status"]:
        urls = [u.strip() for u in open(a[1]) if u.strip()]
        with cf.ThreadPoolExecutor(8) as ex:
            for line in ex.map(status_line, urls):
                print(line, flush=True)
        return
    opt = {k: a[a.index(k) + 1] for k in ("--grep", "--max", "--skip") if k in a}
    status, final, ctype, raw = get(a[0])
    title, text, links = readable(ctype, raw)
    print(f"STATUS {status}\nFINAL  {final}\nTYPE   {ctype}\nTITLE  {title}\n")
    if text is None:
        print(f"[PDF, {len(raw)} bytes. Look for an HTML version, or save it and use a PDF reader.]")
        return
    if "--links" in a:
        print("\n".join(dict.fromkeys(links)))
        return
    if "--grep" in opt:
        rx = re.compile(opt["--grep"], re.I)
        rows = text.split("\n")
        keep = sorted({j for i, r in enumerate(rows) if rx.search(r) for j in range(max(0, i - 2), min(len(rows), i + 3))})
        text = "\n".join(rows[i] for i in keep) or "[no match]"
    n, k = int(opt.get("--max", 20000)), int(opt.get("--skip", 0))
    print(text[k:k + n])
    if len(text) > k + n:
        print(f"\n[... {len(text) - k - n} more characters; use --skip {k + n}]")


if __name__ == "__main__":
    main(sys.argv[1:])
