#!/usr/bin/env python3
"""Extract Spotify for Creators persisted-query documents from the public web bundles.

No login is needed: the bundles are served to anonymous visitors.

    python s4c_pq.py list                 # every operation: type, source bundle, variables
    python s4c_pq.py show getShowMetadata # the registered GraphQL document, as text
    python s4c_pq.py hashes > hashes.json # {"operationName": "sha256", ...}
    python s4c_pq.py catalogue            # Markdown table (used to build docs/operations.md)

Unofficial. Bundle layout can change without notice; if nothing is found, re-check
the entry pages and the regular expression below.
"""
import json
import re
import sys
import time

import requests

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/130.0 Safari/537.36"}
# (label, entry page, regex for the script URLs found in that page's HTML)
SOURCES = [
    ("analytics", "https://creators.spotify.com/analytics/show",
     r'https://[a-z0-9.-]+/analytics/_next/static/chunks/[^"\' ]+\.js'),
    ("interactivity", "https://creators.spotify.com/interactivity/show",
     r'https://[a-z0-9.-]+/interactivity/_next/static/chunks/[^"\' ]+\.js'),
    ("dashboard", "https://creators.spotify.com/pod/dashboard/home",
     r'https://[a-z0-9.-]+/builds/[^"\' ]+\.js'),
]
DOC_HEAD = re.compile(r'\{__meta__:\{hash:"([0-9a-f]{64})"\},kind:"Document",definitions:\[')


def _balanced(text, start):
    """Return the {...} object literal starting at text[start], honouring strings."""
    depth, i, in_str = 0, start, False
    while i < len(text):
        c = text[i]
        if in_str:
            if c == "\\":
                i += 1
            elif c == '"':
                in_str = False
        elif c == '"':
            in_str = True
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
        i += 1
    raise ValueError("unbalanced object literal")


def _to_json(literal):
    """Minified JS object literal -> JSON text (quote keys, expand !0 / !1)."""
    out, i, n = [], 0, len(literal)
    while i < n:
        c = literal[i]
        if c == '"':                      # copy a string verbatim
            j = i + 1
            while literal[j] != '"':
                j += 2 if literal[j] == "\\" else 1
            out.append(literal[i:j + 1])
            i = j + 1
            continue
        m = re.compile(r"[A-Za-z_$][\w$]*(?=:)").match(literal, i)
        if m and literal[i - 1] in "{,":
            out.append('"%s"' % m.group(0))
            i = m.end()
            continue
        if literal.startswith("!0", i):
            out.append("true"); i += 2; continue
        if literal.startswith("!1", i):
            out.append("false"); i += 2; continue
        if literal.startswith("void 0", i):
            out.append("null"); i += 6; continue
        out.append(c)
        i += 1
    return "".join(out)


def discover(delay=0.3, timeout=120):
    """Return {operationName: {"hash", "type", "source", "doc"}} from all sources.

    Raises on any HTTP error or if a source yields nothing, so that a partial
    result is never mistaken for a complete one. When an operation name occurs
    in more than one bundle, the first source in SOURCES order wins.
    """
    found = {}
    for label, page, pattern in SOURCES:
        resp = requests.get(page, headers=UA, timeout=timeout)
        resp.raise_for_status()
        urls = sorted(set(re.findall(pattern, resp.text)))
        if not urls:
            raise RuntimeError("%s: no script URLs found in %s (layout changed?)" % (label, page))
        in_source = 0
        for url in urls:
            resp = requests.get(url, headers=UA, timeout=timeout)
            resp.raise_for_status()
            js = resp.text
            for m in DOC_HEAD.finditer(js):
                try:
                    doc = json.loads(_to_json(_balanced(js, m.start())))
                except (ValueError, IndexError):
                    continue
                ops = [d for d in doc["definitions"] if d["kind"] == "OperationDefinition"]
                if not ops or not ops[0].get("name"):
                    continue
                name = ops[0]["name"]["value"]
                in_source += 1
                found.setdefault(name, {"hash": m.group(1), "type": ops[0]["operation"],
                                        "source": label, "doc": doc})
            time.sleep(delay)
        if not in_source:
            # A partial catalogue would look like "operations were removed" — fail instead.
            raise RuntimeError("%s: no persisted-query documents found (layout changed?)" % label)
        print("%s: %d documents" % (label, in_source), file=sys.stderr)
    return found


# ---- minimal GraphQL printer -------------------------------------------------

def _type(t):
    if t["kind"] == "NonNullType":
        return _type(t["type"]) + "!"
    if t["kind"] == "ListType":
        return "[" + _type(t["type"]) + "]"
    return t["name"]["value"]


def _value(v):
    k = v["kind"]
    if k == "Variable":
        return "$" + v["name"]["value"]
    if k in ("IntValue", "FloatValue", "EnumValue"):
        return str(v["value"])
    if k == "StringValue":
        return json.dumps(v["value"])
    if k == "BooleanValue":
        return "true" if v["value"] else "false"
    if k == "NullValue":
        return "null"
    if k == "ListValue":
        return "[" + ", ".join(_value(x) for x in v["values"]) + "]"
    if k == "ObjectValue":
        return "{" + ", ".join("%s: %s" % (f["name"]["value"], _value(f["value"]))
                               for f in v["fields"]) + "}"
    return "?"


def _args(args):
    if not args:
        return ""
    return "(" + ", ".join("%s: %s" % (a["name"]["value"], _value(a["value"])) for a in args) + ")"


def _directives(ds):
    return "".join(" @%s%s" % (d["name"]["value"], _args(d.get("arguments"))) for d in ds or [])


def _selection(sel, depth):
    pad = "  " * depth
    k = sel["kind"]
    if k == "Field":
        head = sel["name"]["value"]
        if sel.get("alias"):
            head = "%s: %s" % (sel["alias"]["value"], head)
        head += _args(sel.get("arguments")) + _directives(sel.get("directives"))
        if sel.get("selectionSet"):
            return "%s%s %s" % (pad, head, _set(sel["selectionSet"], depth))
        return pad + head
    if k == "FragmentSpread":
        return "%s...%s%s" % (pad, sel["name"]["value"], _directives(sel.get("directives")))
    cond = " on " + sel["typeCondition"]["name"]["value"] if sel.get("typeCondition") else ""
    return "%s...%s%s %s" % (pad, cond, _directives(sel.get("directives")),
                             _set(sel["selectionSet"], depth))


def _set(ss, depth):
    inner = "\n".join(_selection(s, depth + 1) for s in ss["selections"])
    return "{\n%s\n%s}" % (inner, "  " * depth)


def variables(doc):
    op = next(d for d in doc["definitions"] if d["kind"] == "OperationDefinition")
    return ["$%s: %s" % (v["variable"]["name"]["value"], _type(v["type"]))
            for v in op.get("variableDefinitions") or []]


def print_document(doc):
    parts = []
    for d in doc["definitions"]:
        if d["kind"] == "OperationDefinition":
            vs = variables(doc)
            head = "%s %s%s" % (d["operation"], d["name"]["value"],
                                "(%s)" % ", ".join(vs) if vs else "")
        else:
            head = "fragment %s on %s" % (d["name"]["value"], d["typeCondition"]["name"]["value"])
        parts.append("%s%s %s" % (head, _directives(d.get("directives")),
                                  _set(d["selectionSet"], 0)))
    return "\n\n".join(parts)


def main(argv):
    cmd = argv[0] if argv else "list"
    found = discover()
    if not found:
        print("No persisted-query documents found (bundle layout may have changed).",
              file=sys.stderr)
        return 1
    if cmd == "hashes":
        print(json.dumps({k: v["hash"] for k, v in sorted(found.items())}, indent=2))
    elif cmd == "show":
        missing = [name for name in argv[1:] if name not in found]
        for name in argv[1:]:
            if name not in found:
                print("# %s: not found" % name, file=sys.stderr)
                continue
            print("# %s  sha256Hash=%s  (%s)" % (name, found[name]["hash"], found[name]["source"]))
            print(print_document(found[name]["doc"]))
            print()
        if missing:
            return 1
    elif cmd == "catalogue":
        for label, _, _ in SOURCES:
            rows = sorted((k, v) for k, v in found.items() if v["source"] == label)
            print("\n## %s (%d)\n" % (label, len(rows)))
            print("| Operation | Type | Variables |")
            print("|-----------|------|-----------|")
            for name, v in rows:
                vs = ", ".join("`%s`" % x for x in variables(v["doc"])) or "—"
                print("| `%s` | %s | %s |" % (name, v["type"], vs))
    else:
        for name, v in sorted(found.items()):
            print("%-9s %-14s %s(%s)" % (v["type"], v["source"], name,
                                         ", ".join(variables(v["doc"]))))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
