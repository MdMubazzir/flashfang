#!/usr/bin/env python3
"""Send flashcards from your laptop to your Flashcards app.

Setup (once):
    export FLASHCARDS_URL="https://your-app.onrender.com"
    export FLASHCARDS_TOKEN="your-api-token"
    (Windows PowerShell:  $env:FLASHCARDS_URL="..."; $env:FLASHCARDS_TOKEN="...")

Usage:
    python push_cards.py cards.json
    python push_cards.py cards.csv
    python push_cards.py notes.md
    python push_cards.py notes.md --notebook "GATE CSE" --subject "OS"
    python push_cards.py --list            # show notebooks and subjects on the server

File formats
  JSON : {"decks": [{"notebook": "...", "subject": "...", "cards": [{"front": "...", "back": "..."}]}]}
  CSV  : columns notebook,subject,front,back (notebook/subject optional if you pass --notebook/--subject)
  MD   : # Notebook name
         ## Subject name
         Q: question (can continue on following lines)
         A: answer   (can continue on following lines)
Only the Python standard library is used.
"""
import argparse
import csv
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path


def parse_markdown(text, notebook=None, subject=None):
    decks, cards = {}, None
    nb, sub = notebook, subject
    card, field = None, None

    def finish():
        nonlocal card
        if card and card["front"].strip() and card["back"].strip():
            decks.setdefault((nb, sub), []).append({k: v.strip() for k, v in card.items()})
        card = None

    for line in text.splitlines():
        s = line.strip()
        if s.startswith("## "):
            finish(); sub = s[3:].replace("Subject:", "").strip()
        elif s.startswith("# "):
            finish(); nb = s[2:].replace("Notebook:", "").strip()
        elif s[:2].upper() == "Q:":
            finish(); card = {"front": s[2:].strip(), "back": ""}; field = "front"
        elif s[:2].upper() == "A:" and card is not None:
            card["back"] = s[2:].strip(); field = "back"
        elif s == "---":
            finish()
        elif card is not None and field:
            card[field] += "\n" + line.rstrip()
    finish()
    out = []
    for (n, sb), cs in decks.items():
        if not n or not sb:
            sys.exit("Markdown cards need a '# Notebook' and '## Subject' heading (or --notebook/--subject).")
        out.append({"notebook": n, "subject": sb, "cards": cs})
    return out


def parse_csv(text, notebook=None, subject=None):
    groups = {}
    for row in csv.DictReader(text.splitlines()):
        n = (row.get("notebook") or notebook or "").strip()
        sb = (row.get("subject") or subject or "").strip()
        if not n or not sb:
            sys.exit("CSV rows need notebook and subject columns (or pass --notebook/--subject).")
        groups.setdefault((n, sb), []).append({"front": row.get("front", ""), "back": row.get("back", "")})
    return [{"notebook": n, "subject": sb, "cards": cs} for (n, sb), cs in groups.items()]


def parse_json(text, notebook=None, subject=None):
    data = json.loads(text)
    decks = data if isinstance(data, list) else data.get("decks", [data])
    for d in decks:
        d.setdefault("notebook", notebook)
        d.setdefault("subject", subject)
    return decks


def request(method, url, token, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Token {token}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:  # free hosts can take ~1 min to wake up
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        sys.exit(f"Server said {e.code}: {e.read().decode(errors='replace')}")
    except urllib.error.URLError as e:
        sys.exit(f"Couldn't reach {url}: {e.reason}")


def main():
    ap = argparse.ArgumentParser(description="Send flashcards to your Flashcards app.")
    ap.add_argument("file", nargs="?", help=".json, .csv or .md file")
    ap.add_argument("--notebook", help="default notebook name")
    ap.add_argument("--subject", help="default subject name")
<<<<<<< HEAD
    ap.add_argument("--notes", help="text or markdown file with notes for the subject")
=======
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c
    ap.add_argument("--url", default=os.environ.get("FLASHCARDS_URL"))
    ap.add_argument("--token", default=os.environ.get("FLASHCARDS_TOKEN"))
    ap.add_argument("--list", action="store_true", help="list notebooks and subjects on the server")
    ap.add_argument("--dry-run", action="store_true", help="parse the file and show what would be sent")
    a = ap.parse_args()

    if not a.list and not a.file:
        ap.error("give a file to send, or --list")
    if not a.dry_run and (not a.url or not a.token):
        sys.exit("Set FLASHCARDS_URL and FLASHCARDS_TOKEN (or pass --url and --token).")
    base = (a.url or "").rstrip("/")

    if a.list:
        for nb in request("GET", base + "/api/tree/", a.token)["notebooks"]:
            print(nb["notebook"])
            for s in nb["subjects"]:
                print(f"   {s['name']}  ({s['cards']} cards)")
        return

    path = Path(a.file)
    text = path.read_text(encoding="utf-8-sig")
    parser = {".csv": parse_csv, ".md": parse_markdown, ".markdown": parse_markdown, ".txt": parse_markdown}.get(
        path.suffix.lower(), parse_json)
    decks = parser(text, a.notebook, a.subject)
<<<<<<< HEAD
    if a.notes:
        if len(decks) != 1:
            sys.exit("--notes works only when the card file has one subject.")
        decks[0]["notes"] = Path(a.notes).read_text(encoding="utf-8-sig")
=======
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c
    count = sum(len(d.get("cards", [])) for d in decks)

    if a.dry_run:
        print(json.dumps({"decks": decks}, indent=2, ensure_ascii=False))
        print(f"\n{count} cards in {len(decks)} subject(s). Nothing sent (dry run).")
        return

    print(f"Sending {count} cards in {len(decks)} subject(s)...")
    r = request("POST", base + "/api/import/", a.token, {"decks": decks})
<<<<<<< HEAD
    print(f"Done: {r['created']} new, {r['updated']} updated, {r['skipped']} unchanged, {r.get('notes', 0)} notes saved.")
=======
    print(f"Done: {r['created']} new, {r['updated']} updated, {r['skipped']} unchanged.")
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c


if __name__ == "__main__":
    main()
