# Flashcards PWA (Django)

Notebook > Subject > Flashcards. Send cards from your laptop, revise them on your
Android phone in a Shorts-style deck, with spaced-repetition scheduling.

## Run locally

```bash
python -m venv venv && source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```
Open http://127.0.0.1:8000 and sign in. Push the sample cards:
```bash
export FLASHCARDS_URL=http://127.0.0.1:8000 FLASHCARDS_TOKEN=dev-token-123
python push_cards.py sample_cards.json
python push_cards.py sample_cards.md
```

## Deploy (Render + Neon, both free)

1. Create a free Postgres database at https://neon.tech and copy its connection string.
2. Push this folder to a GitHub repo.
3. On https://render.com choose **New > Blueprint**, pick the repo (it reads `render.yaml`).
4. Fill in the prompted env vars: `DATABASE_URL` (Neon string), `DJANGO_SUPERUSER_USERNAME`,
   `DJANGO_SUPERUSER_PASSWORD`, `DJANGO_SUPERUSER_EMAIL`. Render generates `SECRET_KEY`
   and `FLASHCARDS_API_TOKEN` for you.
5. After the deploy finishes, open the URL, sign in, and go to **Send cards** to see your API token.

Free Render services sleep after ~15 minutes idle, so the first load can take up to a minute.
The app shell and your last-loaded deck are cached, so revising still works offline.

## Install on Android

Open the site in Chrome, tap ⋮ > **Add to Home screen** / **Install app**. It opens full-screen like a native app.

## Sending cards from your laptop

```bash
export FLASHCARDS_URL="https://your-app.onrender.com"
export FLASHCARDS_TOKEN="token-from-the-Send-cards-page"
python push_cards.py cards.json      # or .csv / .md
python push_cards.py --list          # see notebooks and subjects
python push_cards.py notes.md --dry-run
```
Formats are documented at the top of `push_cards.py`. Missing notebooks/subjects are created;
re-sending the same question updates the answer instead of duplicating it.

## Revising

- Scroll up: next card (skipping is allowed, skipped cards are offered again at the end)
- Tap: flip
- Swipe right / ✓: know. Swipe left / ✕: don't know (the card returns 4 cards later)
- On a laptop: ← → keys and Space

## Scheduling

Binary SM-2: know gives intervals of 1 day, 3 days, then interval × ease (ease 1.3–3.0);
don't know resets to 1 day and lowers ease. Each day's queue is overdue cards first
(most overdue and most-forgotten first) with up to `NEW_CARDS_PER_DAY` new cards mixed in.
Days reset at midnight IST (`TIME_ZONE` in settings).
