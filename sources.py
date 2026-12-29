"""Read bounded snapshots. Never execute, check out or extract user code."""

import base64
import csv
import http.client
import io
import ipaddress
import json
import re
import socket
import ssl
import time
import zipfile
from pathlib import PurePosixPath
from urllib.parse import quote, urljoin, urlsplit

from openpyxl import load_workbook

MAX = 60000
EXT = set(
    "php py ts tsx js jsx vue svelte html css java go rb cs swift kt dart rs sql md txt csv xlsx".split()
)
SECRET = re.compile(
    r"(?i)secret|token|password|credential|private.key|api[_-]?key|authorization|BEGIN .*PRIVATE|sk-[\w-]{12}|gh[pousr]_\w{12}|AKIA[A-Z0-9]{16}|://[^/ ]+:[^/ ]+@"
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.\w+")


def eligible(name):
    p = PurePosixPath(name.replace(chr(92), "/"))
    return (
        0 < len(name) <= 220
        and not p.is_absolute()
        and not SECRET.search(name)
        and not any(
            x.startswith(".")
            or x.lower()
            in {
                "vendor",
                "node_modules",
                "build",
                "coverage",
                "dist",
                "target",
                "storage",
                "__pycache__",
            }
            for x in p.parts
        )
        and p.suffix.lower()[1:] in EXT
        and ".min." not in name
        and ".env" not in name.lower()
    )


def redact(s):
    return "\n".join(
        "[redacted]" if SECRET.search(line) else EMAIL.sub("[email]", line)
        for line in s.splitlines()
    )


def public_target(url):
    u = urlsplit(url)
    if (
        u.scheme != "https"
        or not u.hostname
        or u.username is not None
        or u.port not in (443, None)
        or "%" in u.hostname
        or "\\" in u.netloc
    ):
        raise ValueError("Public HTTPS only")
    host = u.hostname.encode("idna").decode()
    ips = [
        ipaddress.ip_address(a[4][0])
        for a in socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
    ]
    if not ips or any(
        not ip.is_global
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_link_local
        or (
            ip.version == 6
            and (
                ip.ipv4_mapped
                or ip.sixtofour
                or ip.teredo
                or ip in ipaddress.ip_network("64:ff9b::/96")
            )
        )
        for ip in ips
    ):
        raise ValueError("Address blocked")
    return u, host, ips


def get(url, cap=1500000):
    for _ in range(4):
        u, host, ips = public_target(url)
        conn = http.client.HTTPSConnection(
            host, 443, timeout=8, context=ssl.create_default_context()
        )
        conn._create_connection = lambda addr, *args: socket.create_connection(
            (str(ips[0]), 443), 8
        )
        try:
            path = quote(u.path or "/", safe="/%:@-._~!$&'()*+,;=")
            if u.query:
                path += "?" + quote(u.query, safe="=&%+-_/:")
            start = time.monotonic()
            conn.request(
                "GET",
                path,
                headers={
                    "User-Agent": "Business-X-Ray/1.0",
                    "Accept-Encoding": "identity",
                },
            )
            r = conn.getresponse()
            if r.status in (301, 302, 303, 307, 308):
                url = urljoin(url, r.getheader("Location", ""))
                continue
            if r.status != 200:
                raise ValueError("HTTP " + str(r.status))
            buf = bytearray()
            while len(buf) <= cap:
                chunk = r.read1(65536)
                if not chunk:
                    break
                buf.extend(chunk)
                if time.monotonic() - start > 14:
                    raise ValueError("Response timeout")
            if len(buf) > cap:
                raise ValueError("Response too large")
            return bytes(buf), r.getheader("Content-Type", ""), url
        finally:
            conn.close()
    raise ValueError("Redirect limit")


def unpack(raw):
    z = zipfile.ZipFile(io.BytesIO(raw))
    if len(z.infolist()) > 3000 or sum(i.file_size for i in z.infolist()) > 30000000:
        raise ValueError("Archive limit")
    return z


def decode(name, raw):
    if name.lower().endswith(".xlsx"):
        unpack(raw)
        book = load_workbook(
            io.BytesIO(raw), read_only=True, data_only=True, keep_links=False
        )
        out = io.StringIO()
        for sheet in book.worksheets[:4]:
            out.write(sheet.title + "\n")
            for row in sheet.iter_rows(
                max_row=min(sheet.max_row or 300, 300),
                max_col=min(sheet.max_column or 30, 30),
                values_only=True,
            ):
                csv.writer(out).writerow(row)
                if out.tell() > MAX:
                    break
        book.close()
        return out.getvalue()
    return raw.decode("utf-8-sig")


def snapshot(kind, target, files, focus=""):
    docs = []
    ref = ""
    seen = 0

    def add(name, s, limit):
        remaining = MAX - sum(len(d["text"]) for d in docs)
        if remaining <= 0 or not s.strip() or "\x00" in s:
            return
        clean = redact(s)
        size = min(remaining, limit)
        docs.append(
            dict(
                path=EMAIL.sub("[email]", name),
                text=clean[:size],
                partial=len(clean) > size,
            )
        )

    if kind == "web":
        if urlsplit(target).query or urlsplit(target).fragment:
            raise ValueError("Remove query and fragment")
        raw, mime, url = get(target)
        if mime.split(";")[0].lower() not in (
            "text/html",
            "application/xhtml+xml",
            "text/plain",
        ):
            raise ValueError("HTML or text required")
        html = raw.decode("utf-8", "replace")
        html = re.sub(r"(?is)<(script|style|svg)\b.*?</\1>|<!--.*?-->", "", html)
        if login_screen(url, html):
            return dict(login=True, docs=[], eligible=0, revision="")
        html = re.sub(r'(?i)\s(?:value|nonce|integrity|data-[\w-]+)="[^"]*"', "", html)
        add(url.split("?")[0], html.replace("><", ">\n<"), MAX)
        seen = 1
    else:
        entries = []
        if kind == "repo":
            match = re.fullmatch(
                r"https://github\.com/([\w-]+)/([\w.-]+?)(?:\.git)?/?", target, re.ASCII
            )
            if not match or match[2] in (".", ".."):
                raise ValueError("GitHub root URL required")
            api = "https://api.github.com/repos/" + match[1] + "/" + match[2]
            ref = json.loads(get(api + "/commits/HEAD")[0])["sha"]
            tree = json.loads(
                get(api + "/git/trees/" + ref + "?recursive=1", 6000000)[0]
            )
            if tree.get("truncated"):
                raise ValueError("Upload a focused folder")

            def blob(sha):
                return base64.b64decode(
                    json.loads(get(api + "/git/blobs/" + sha)[0])["content"]
                )

            entries = [
                (i["path"], lambda sha=i["sha"]: blob(sha))
                for i in tree["tree"]
                if i["type"] == "blob"
                and i.get("size", 0) <= 500000
                and eligible(i["path"])
            ]
        elif kind == "project":
            for name, b in files:
                if name.lower().endswith(".zip"):
                    z = unpack(b)
                    entries.extend(
                        (i.filename, lambda i=i, z=z: z.read(i))
                        for i in z.infolist()
                        if eligible(i.filename) and i.file_size <= 500000
                    )
                elif eligible(name):
                    entries.append((name, lambda b=b: b))
        else:
            raise ValueError("Unknown source")
        if focus:
            entries = [e for e in entries if focus.lower() in e[0].lower()]
        seen = len(entries)
        entries.sort(
            key=lambda e: (
                not bool(
                    re.search(
                        "order|invoice|checkout|payment|workflow|service|controller|test|csv|xlsx",
                        e[0],
                        re.I,
                    )
                ),
                len(e[0]),
            )
        )
        for name, read in entries[:16]:
            if sum(len(d["text"]) for d in docs) >= MAX:
                break
            try:
                add(name, decode(name, read()), MAX if seen == 1 else 9000)
            except UnicodeDecodeError:
                continue
    if not docs:
        raise ValueError("No readable material")
    return dict(docs=docs, eligible=seen, revision=ref)


def login_path(path):
    return bool(
        re.search(
            r"(?i)(?:^|/)(?:log[-_]?in|sign[-_]?in|otp|mfa|two-factor-challenge)(?:[./]|$)",
            path,
        )
    )


def login_screen(url, html):
    return login_path(urlsplit(url).path) or bool(
        re.search(
            r"""(?is)<input\b[^>]*\b(?:type\s*=\s*['"]?password\b|autocomplete\s*=\s*['"]?(?:current-password|one-time-code)\b)""",
            html,
        )
    )
