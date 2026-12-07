"""Add a Content Security Policy and referrer policy to every page of kevinthibbles.com.

GitHub Pages cannot send custom HTTP headers, so the policy goes in each page as a
<meta http-equiv="Content-Security-Policy"> tag. Inline scripts are allowed only by
their exact SHA-256 hash, so any script that is injected into a page will not run.

Run this LAST, after any build script or hand edit that changes a page's scripts:
    python3 scripts/build_gulf.py
    python3 scripts/build_blog.py .
    python3 scripts/responsive_patch.py
    python3 scripts/security_headers.py

Safe to run more than once: it replaces the tags it added before.
"""
import base64, hashlib, pathlib, re, subprocess

ROOT = pathlib.Path(__file__).resolve().parent.parent
MARK_START, MARK_END = "<!-- security-headers -->", "<!-- /security-headers -->"
SCRIPT = re.compile(r"<script(?P<attrs>[^>]*)>(?P<body>.*?)</script>", re.S)
EXECUTABLE = re.compile(r'type\s*=\s*"(?!(?:text/javascript|module)")', re.I)  # JSON-LD etc. never run
INLINE_HANDLER = re.compile(r"""\son[a-z]+\s*=\s*["']""", re.I)


def policy(hashes):
    script_src = " ".join(["'self'"] + [f"'sha256-{h}'" for h in sorted(set(hashes))])
    return "; ".join([
        "default-src 'self'",
        f"script-src {script_src}",
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com",
        "font-src 'self' https://fonts.gstatic.com",
        "img-src 'self' data:",
        "connect-src 'self' https://api.web3forms.com",
        "manifest-src 'self'",
        "worker-src 'self'",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
        "upgrade-insecure-requests",
    ])


def patch(path):
    s = path.read_text(encoding="utf-8")
    s = re.sub(re.escape(MARK_START) + r".*?" + re.escape(MARK_END) + r"\n?", "", s, flags=re.S)
    if INLINE_HANDLER.search(re.sub(r"<script.*?</script>", "", s, flags=re.S)):
        raise SystemExit(f"{path.relative_to(ROOT)}: inline event handler (onclick= etc.) found; move it into a script first")
    hashes = []
    for m in SCRIPT.finditer(s):
        if "src=" in m.group("attrs") or EXECUTABLE.search(m.group("attrs")):
            continue
        hashes.append(base64.b64encode(hashlib.sha256(m.group("body").encode("utf-8")).digest()).decode())
    tags = (f'{MARK_START}\n<meta http-equiv="Content-Security-Policy" content="{policy(hashes)}">\n'
            f'<meta name="referrer" content="strict-origin-when-cross-origin">\n{MARK_END}\n')
    vp = re.search(r"<meta name=\"viewport\"[^>]*>\n?", s)
    if not vp:
        raise SystemExit(f"{path.relative_to(ROOT)}: no viewport meta to anchor the policy after")
    s = s[:vp.end()] + tags + s[vp.end():]
    path.write_text(s, encoding="utf-8")
    return len(hashes)


if __name__ == "__main__":
    files = subprocess.check_output(["git", "ls-files", "*.html"], cwd=ROOT, text=True).split()
    for f in files:
        print(f"{f}: {patch(ROOT / f)} inline script(s) allowed by hash")
