import hmac
import json

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.templatetags.static import static
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from .importer import import_decks, normalize, parse_csv
from .models import Flashcard, Notebook, ReviewLog, Subject
from .scheduler import apply_review, build_queue, serialize


def _counts(path, today):
    return {
        "due": Count(path, filter=Q(**{f"{path}__due__lte": today})),
        "new": Count(path, filter=Q(**{f"{path}__due__isnull": True})),
        "total": Count(path),
    }


def _save_name(request, obj, label):
    name = request.POST.get("name", "").strip()[:120]
    if not name:
        return
    obj.name = name
    try:
        with transaction.atomic():
            obj.save()
        messages.success(request, f"Renamed to “{name}”.")
    except IntegrityError:
        messages.error(request, f"A {label} called “{name}” already exists here.")


# ---------------- Pages ----------------

@login_required
def library(request):
    if request.method == "POST":
        name = request.POST.get("name", "").strip()[:120]
        if name:
            _, created = Notebook.objects.get_or_create(name=name)
            if created:
                messages.success(request, f"Added notebook “{name}”.")
            else:
                messages.error(request, f"Notebook “{name}” already exists.")
        return redirect("library")

    today = timezone.localdate()
    introduced = Flashcard.objects.filter(first_reviewed=today).count()
    new_left = min(
        max(0, settings.NEW_CARDS_PER_DAY - introduced),
        Flashcard.objects.filter(due__isnull=True).count(),
    )
    stats = {
        "due": Flashcard.objects.filter(due__lte=today).count(),
        "new": new_left,
        "reviewed": ReviewLog.objects.filter(reviewed_at__date=today).count(),
    }
    stats["today"] = stats["due"] + stats["new"]
    return render(request, "cards/library.html", {
        "notebooks": Notebook.objects.annotate(**_counts("subjects__cards", today)),
        "stats": stats,
        "nav": "library",
    })


@login_required
def notebook_detail(request, pk):
    notebook = get_object_or_404(Notebook, pk=pk)
    if request.method == "POST":
        name = request.POST.get("name", "").strip()[:120]
        if name:
            _, created = Subject.objects.get_or_create(notebook=notebook, name=name)
            if created:
                messages.success(request, f"Added subject “{name}”.")
            else:
                messages.error(request, f"Subject “{name}” already exists in this notebook.")
        return redirect("notebook", pk=pk)

    today = timezone.localdate()
    subjects = notebook.subjects.annotate(**_counts("cards", today))
    due = sum(s.due for s in subjects)
    return render(request, "cards/notebook.html", {
        "notebook": notebook, "subjects": subjects, "due": due, "nav": "library",
    })


@login_required
def subject_detail(request, pk):
    subject = get_object_or_404(Subject.objects.select_related("notebook"), pk=pk)
    if request.method == "POST":
        front = request.POST.get("front", "").strip()
        back = request.POST.get("back", "").strip()
        if front and back:
            Flashcard.objects.create(subject=subject, front=front, back=back)
            messages.success(request, "Card added.")
        return redirect("subject", pk=pk)

    today = timezone.localdate()
    cards = subject.cards.all()
    due = cards.filter(Q(due__lte=today) | Q(due__isnull=True)).count()
    return render(request, "cards/subject.html", {
        "subject": subject, "cards": cards, "due": due, "today": today, "nav": "library",
    })


@login_required
@require_POST
def notebook_action(request, pk, action):
    notebook = Notebook.objects.filter(pk=pk).first()
    if notebook is None:  # already deleted (e.g. a double tap) - don't show an error page
        messages.info(request, "That notebook was already deleted.")
        return redirect("library")
    if action == "delete":
        name = notebook.name
        with transaction.atomic():
            notebook.delete()
        messages.success(request, f"Deleted notebook “{name}”.")
    elif action == "rename":
        _save_name(request, notebook, "notebook")
    return redirect("library")


@login_required
@require_POST
def subject_action(request, pk, action):
    subject = Subject.objects.filter(pk=pk).first()
    if subject is None:
        messages.info(request, "That subject was already deleted.")
        return redirect("library")
    notebook_id = subject.notebook_id
    if action == "delete":
        name = subject.name
        with transaction.atomic():
            subject.delete()
        messages.success(request, f"Deleted subject “{name}”.")
    elif action == "rename":
        _save_name(request, subject, "subject")
    return redirect("notebook", pk=notebook_id)


@login_required
@require_POST
def card_action(request, pk, action):
    card = Flashcard.objects.filter(pk=pk).first()
    if card is None:
        messages.info(request, "That card was already deleted.")
        return redirect("library")
    subject_id = card.subject_id
    if action == "delete":
        card.delete()
        messages.success(request, "Card deleted.")
    elif action == "edit":
        front = request.POST.get("front", "").strip()
        back = request.POST.get("back", "").strip()
        if front and back:
            card.front, card.back = front, back
            card.save(update_fields=["front", "back"])
            messages.success(request, "Card saved.")
    elif action == "reset":
        card.ease, card.interval, card.reps, card.lapses = 2.5, 0, 0, 0
        card.due = card.first_reviewed = card.last_reviewed = None
        card.save()
        messages.success(request, "Progress reset. The card is new again.")
    return redirect("subject", pk=subject_id)


@login_required
def revise(request):
    return render(request, "cards/revise.html")


@login_required
def upload(request):
    if request.method == "POST" and request.FILES.get("file"):
        f = request.FILES["file"]
        try:
            text = f.read().decode("utf-8-sig")
            decks = parse_csv(text) if f.name.lower().endswith(".csv") else normalize(json.loads(text))
            s = import_decks(decks)
            messages.success(request, f"Imported: {s['created']} new, {s['updated']} updated, {s['skipped']} unchanged.")
        except (ValueError, UnicodeDecodeError) as e:
            messages.error(request, f"Couldn’t import that file: {e}")
        return redirect("upload")
    return render(request, "cards/upload.html", {
        "token": settings.FLASHCARDS_API_TOKEN,
        "base_url": request.build_absolute_uri("/").rstrip("/"),
        "nav": "upload",
    })


# ---------------- JSON API used by the phone ----------------

def _scope(request):
    cards = Flashcard.objects.all()
    label = "All subjects"
    if request.GET.get("subject"):
        sub = get_object_or_404(Subject.objects.select_related("notebook"), pk=request.GET["subject"])
        cards, label = cards.filter(subject=sub), f"{sub.notebook.name} / {sub.name}"
    elif request.GET.get("notebook"):
        nb = get_object_or_404(Notebook, pk=request.GET["notebook"])
        cards, label = cards.filter(subject__notebook=nb), nb.name
    return cards, label


@never_cache
@require_GET
def api_queue(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "login required"}, status=401)
    cards, label = _scope(request)
    return JsonResponse({
        "label": label,
        "day": timezone.localdate().isoformat(),
        "cards": [serialize(c) for c in build_queue(cards)],
    })


@require_POST
def api_review(request):
    if not request.user.is_authenticated:
        return JsonResponse({"error": "login required"}, status=401)
    try:
        reviews = json.loads(request.body).get("reviews", [])
    except (ValueError, AttributeError):
        return JsonResponse({"error": "bad json"}, status=400)

    synced, now = [], timezone.now()
    for r in sorted(reviews, key=lambda r: str(r.get("at", ""))):
        cid = str(r.get("client_id", ""))[:64]
        if not cid:
            continue
        if ReviewLog.objects.filter(client_id=cid).exists():
            synced.append(cid)
            continue
        card = Flashcard.objects.filter(pk=r.get("card_id")).first()
        if card is None:  # card was deleted meanwhile
            synced.append(cid)
            continue
        when = parse_datetime(str(r.get("at") or "")) or now
        if timezone.is_naive(when):
            when = timezone.make_aware(when)
        when = min(when, now)
        with transaction.atomic():
            apply_review(card, bool(r.get("known")), when)
            ReviewLog.objects.create(card=card, known=bool(r.get("known")), reviewed_at=when, client_id=cid)
        synced.append(cid)
    return JsonResponse({"synced": synced})


# ---------------- Token API used by your laptop ----------------

def _token_ok(request):
    expected = settings.FLASHCARDS_API_TOKEN
    got = request.headers.get("Authorization", "")
    if got.startswith("Token "):
        got = got[6:]
    return bool(expected) and hmac.compare_digest(got.strip(), expected)


@csrf_exempt
@require_POST
def api_import(request):
    if not _token_ok(request):
        return JsonResponse({"error": "invalid or missing API token"}, status=401)
    try:
        stats = import_decks(normalize(json.loads(request.body)))
    except ValueError as e:
        return JsonResponse({"error": str(e)}, status=400)
    return JsonResponse({"ok": True, **stats})


@require_GET
def api_tree(request):
    if not _token_ok(request):
        return JsonResponse({"error": "invalid or missing API token"}, status=401)
    data = [{
        "notebook": nb.name,
        "subjects": [{"name": s.name, "cards": s.n} for s in nb.subjects.annotate(n=Count("cards"))],
    } for nb in Notebook.objects.all()]
    return JsonResponse({"notebooks": data})


# ---------------- PWA plumbing ----------------

def manifest(request):
    return JsonResponse({
        "name": "Flashcards",
        "short_name": "Flashcards",
        "description": "Revise your flashcards with smart daily scheduling.",
        "id": "/",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "orientation": "portrait",
        "background_color": "#141a2e",
        "theme_color": "#141a2e",
        "icons": [
            {"src": static("cards/icons/icon-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("cards/icons/icon-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("cards/icons/maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
        "shortcuts": [{"name": "Revise today’s cards", "url": "/revise/"}],
    }, content_type="application/manifest+json")


def service_worker(request):
    response = render(request, "cards/sw.js", content_type="application/javascript")
    response["Cache-Control"] = "no-cache"
    return response