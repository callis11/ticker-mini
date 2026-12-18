#!/usr/bin/env python3
"""Builds demo/index.html, the one-file demo site, from demo/demo.src.html plus the real phone page
(board/page.html) and the real trivia file (board/trivia.txt).

    python3 demo/build.py           write demo/index.html
    python3 demo/build.py --check   exit 1 if demo/index.html is out of date (test/run.sh uses this)

Run it again whenever board/page.html, board/trivia.txt or demo/demo.src.html changes.
"""
import base64, json, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def build():
    src = open(os.path.join(HERE, "demo.src.html"), encoding="utf-8").read()
    page = open(os.path.join(ROOT, "board", "page.html"), encoding="utf-8").read()
    trivia = open(os.path.join(ROOT, "board", "trivia.txt"), encoding="utf-8").read()
    css = "\n".join(re.findall(r"<style>(.*?)</style>", page, re.S))
    js = "\n".join(re.findall(r"<script>(.*?)</script>", page, re.S))
    body = re.search(r"<body>(.*?)</body>", page, re.S).group(1)
    body = re.sub(r"<script>.*?</script>", "", body, flags=re.S)
    assert css and js and "<main>" in body
    css, n = re.subn(r"(^|\})body\{", r"\1.pg{", css)      # the page's own "body" rule applies to its box here
    assert n == 1
    out = src
    for mark, text in (("/*PAGE_CSS*/", css), ("<!--PAGE_BODY-->", body), ("/*PAGE_JS*/", js),
                       ("/*TRIVIA*/", json.dumps(trivia).replace("</", "<\\/")),
                       ("/*FONTS*/", json.dumps({k: base64.b64encode(open(os.path.join(ROOT, "board", k + ".fnt"), "rb").read()).decode()
                                                for k in ("h8", "h10", "h12", "h14", "d18", "d24")}))):
        assert out.count(mark) == 1, mark
        out = out.replace(mark, text)
    assert "</script>" not in js and "</template>" not in body
    note = "<!-- Built by demo/build.py from demo.src.html, board/page.html, board/trivia.txt and the board's font files. Edit those, not this file. -->"
    return out.replace("<head>", "<head>\n" + note, 1)


if __name__ == "__main__":
    out = build()
    target = os.path.join(HERE, "index.html")
    if "--check" in sys.argv:
        ok = os.path.exists(target) and open(target, encoding="utf-8").read() == out
        print("demo/index.html is up to date" if ok else "demo/index.html is OUT OF DATE: run python3 demo/build.py")
        sys.exit(0 if ok else 1)
    open(target, "w", encoding="utf-8").write(out)
    print("wrote demo/index.html,", len(out.encode()), "bytes")
