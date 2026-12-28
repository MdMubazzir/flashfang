import csv
import io

from django.db import transaction

from .models import Flashcard, Notebook, Subject


def normalize(payload):
    """Accept {"decks": [...]}, a single deck {...}, or a list of decks."""
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict):
        return payload.get("decks", [payload])
    raise ValueError("Expected a JSON object or list.")


def parse_csv(text):
    """CSV with columns: notebook, subject, front, back"""
    groups = {}
    for row in csv.DictReader(io.StringIO(text)):
        key = ((row.get("notebook") or "").strip(), (row.get("subject") or "").strip())
        groups.setdefault(key, []).append({"front": row.get("front", ""), "back": row.get("back", "")})
    return [{"notebook": nb, "subject": sub, "cards": cards} for (nb, sub), cards in groups.items()]


@transaction.atomic
def import_decks(decks):
<<<<<<< HEAD
    stats = {"created": 0, "updated": 0, "skipped": 0, "notes": 0}
=======
    stats = {"created": 0, "updated": 0, "skipped": 0}
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c
    for deck in decks:
        if not isinstance(deck, dict):
            raise ValueError("Each deck must be an object.")
        nb_name = str(deck.get("notebook") or "").strip()[:120]
        sub_name = str(deck.get("subject") or "").strip()[:120]
        if not nb_name or not sub_name:
            raise ValueError("Each deck needs a 'notebook' and a 'subject'.")

        notebook, _ = Notebook.objects.get_or_create(name=nb_name)
        subject, _ = Subject.objects.get_or_create(notebook=notebook, name=sub_name)
<<<<<<< HEAD
        notes = str(deck.get("notes") or "").strip()
        if notes and notes != subject.notes:
            subject.notes = notes
            subject.save(update_fields=["notes"])
            stats["notes"] += 1

=======
>>>>>>> ef76a9edc77000157c2d16fa9ba11a3aaedd2c4c
        existing = {c.front.strip(): c for c in subject.cards.all()}

        for raw in deck.get("cards") or []:
            front = str(raw.get("front", "")).strip()
            back = str(raw.get("back", "")).strip()
            if not front or not back:
                stats["skipped"] += 1
                continue
            card = existing.get(front)
            if card is None:
                existing[front] = Flashcard.objects.create(subject=subject, front=front, back=back)
                stats["created"] += 1
            elif card.back != back:
                card.back = back
                card.save(update_fields=["back"])
                stats["updated"] += 1
            else:
                stats["skipped"] += 1
    return stats
