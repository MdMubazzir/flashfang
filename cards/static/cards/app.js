// Shared helpers: service worker, toasts, delete confirmations, offline review sync
(function () {
  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => navigator.serviceWorker.register('/sw.js').catch(() => {}));
  }

  document.querySelectorAll('.toast').forEach((t, i) => {
    setTimeout(() => { t.classList.add('hide'); setTimeout(() => t.remove(), 400); }, 2600 + i * 400);
  });

  document.addEventListener('submit', (e) => {
    const form = e.target;
    const msg = form.dataset && form.dataset.confirm;
    if (msg && !confirm(msg)) { e.preventDefault(); return; }
    // Block double taps while a slow (sleeping) server is still answering
    if (form.dataset.sent) { e.preventDefault(); return; }
    form.dataset.sent = '1';
    setTimeout(() => form.querySelectorAll('button').forEach((b) => { b.disabled = true; }), 0);
  });

  // Close an open ⋮ menu when tapping elsewhere
  document.addEventListener('click', (e) => {
    document.querySelectorAll('details.menu[open]').forEach((d) => { if (!d.contains(e.target)) d.open = false; });
  });

  function csrf() {
    const m = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return m ? decodeURIComponent(m[1]) : '';
  }

  const KEY = 'fc-pending';
  const FC = {
    pending() { try { return JSON.parse(localStorage.getItem(KEY) || '[]'); } catch { return []; } },
    save(list) { localStorage.setItem(KEY, JSON.stringify(list)); },
    queueReview(r) { const l = this.pending(); l.push(r); this.save(l); this.flush(); },
    async flush() {
      if (this.busy || !navigator.onLine) return;
      const list = this.pending();
      if (!list.length) return;
      this.busy = true;
      try {
        const res = await fetch('/api/review/', {
          method: 'POST', credentials: 'same-origin',
          headers: { 'Content-Type': 'application/json', 'X-CSRFToken': csrf() },
          body: JSON.stringify({ reviews: list }),
        });
        if (res.ok) {
          const done = new Set((await res.json()).synced);
          this.save(this.pending().filter((r) => !done.has(r.client_id)));
        }
      } catch (e) { /* stay queued, retry later */ }
      finally { this.busy = false; }
    },
  };
  window.FC = FC;
  window.addEventListener('online', () => FC.flush());
  document.addEventListener('visibilitychange', () => { if (!document.hidden) FC.flush(); });
  FC.flush();
})();