"""Spaced repetition: a binary-grade version of SM-2 (the Anki algorithm).

Know        -> interval grows 1d, 3d, then interval x ease; ease rises a little.
Don't know  -> back to 1 day, ease drops, and the app shows the card again
               later in the same session.
"""
import random
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import Flashcard

MIN_EASE, MAX_EASE = 1.3, 3.0


def apply_review(card, known, when=None):
    when = when or timezone.now()
    day = timezone.localdate(when)

    if known:
        if card.reps == 0:
            interval = 1
        elif card.reps == 1:
            interval = 3
        else:
            interval = max(card.interval + 1, round(card.interval * card.ease))
            if interval >= 7:  # small fuzz so cards don't bunch up on one day
                interval = round(interval * random.uniform(0.95, 1.05))
        card.reps += 1
        card.ease = min(MAX_EASE, card.ease + 0.05)
    else:
        interval = 1
        card.reps = 0
        card.lapses += 1
        card.ease = max(MIN_EASE, card.ease - 0.2)

    card.interval = max(1, interval)
    card.due = day + timedelta(days=card.interval)
    if card.first_reviewed is None:
        card.first_reviewed = day
    card.last_reviewed = when
    card.save()

def new_cards(cards):
    """Cards added today all show; older unreviewed cards are limited per day."""
    today = timezone.localdate()
    new = cards.filter(due__isnull=True)
    used = Flashcard.objects.filter(first_reviewed=today, created_at__date__lt=today).count()
    left = max(0, settings.NEW_CARDS_PER_DAY - used)
    return list(new.filter(created_at__date=today)) + list(new.filter(created_at__date__lt=today)[:left])

def build_queue(cards):
    """Today's deck: due cards (most overdue / most forgotten first),
    with a daily ration of new cards mixed in every 4th position."""
    today = timezone.localdate()
    cards = cards.select_related("subject__notebook")

    due = list(cards.filter(due__lte=today))
    due.sort(key=lambda c: (-(today - c.due).days, -c.lapses, c.ease))

    new = new_cards(cards)

    queue, ni = [], 0
    for i, card in enumerate(due, 1):
        queue.append(card)
        if i % 4 == 0 and ni < len(new):
            queue.append(new[ni])
            ni += 1
    queue.extend(new[ni:])
    return queue


def serialize(card):
    return {
        "id": card.id,
        "front": card.front,
        "back": card.back,
        "subject": card.subject.name,
        "notebook": card.subject.notebook.name,
        "new": card.is_new,
    }
