// Shorts-style revise deck: scroll up = next card, tap = flip,
// swipe right = know, swipe left = don't know.
(function () {
  const deck = document.getElementById('deck');
  const labelEl = document.getElementById('rv-label');
  const countEl = document.getElementById('rv-count');
  const fill = document.getElementById('progress-fill');
  const actions = document.querySelector('.rv-actions');
  const queueUrl = '/api/queue/' + location.search;
  const CACHE_KEY = 'fc-queue:' + location.search;

  let total = 0, graded = 0, known = 0, again = 0, current = null;

  const uid = () => (self.crypto && crypto.randomUUID) ? crypto.randomUUID()
    : Date.now().toString(36) + Math.random().toString(36).slice(2);

  // ---------- Loading (online, with an offline copy) ----------
  async function loadQueue() {
    const pendingIds = new Set(FC.pending().map((r) => r.card_id));
    try {
      const res = await fetch(queueUrl, { credentials: 'same-origin', headers: { Accept: 'application/json' } });
      if (res.status === 401) { location.href = '/login/?next=' + encodeURIComponent(location.pathname + location.search); return null; }
      if (!res.ok) throw new Error('HTTP ' + res.status);
      const data = await res.json();
      data.cards = data.cards.filter((c) => !pendingIds.has(c.id));
      localStorage.setItem(CACHE_KEY, JSON.stringify(data));
      return data;
    } catch (err) {
      const cached = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');
      if (!cached) throw err;
      cached.cards = cached.cards.filter((c) => !pendingIds.has(c.id));
      cached.offline = true;
      return cached;
    }
  }

  function dropFromCache(id) {
    try {
      const cached = JSON.parse(localStorage.getItem(CACHE_KEY) || 'null');
      if (!cached) return;
      cached.cards = cached.cards.filter((c) => c.id !== id);
      localStorage.setItem(CACHE_KEY, JSON.stringify(cached));
    } catch (e) {}
  }

  // ---------- Building slides ----------
  function makeSlide(card) {
    const slide = document.createElement('section');
    slide.className = 'slide';
    slide.innerHTML =
      '<div class="card" tabindex="0" role="button" aria-label="Flashcard. Tap to flip.">' +
        '<div class="card-inner">' +
          '<div class="face front"><div class="crumb"><span class="path"></span><span class="new"></span></div>' +
            '<div class="text"><span></span></div><div class="hint">Tap to see the answer</div></div>' +
          '<div class="face back"><div class="crumb"><span class="path"></span></div>' +
            '<div class="text"><span></span></div><div class="hint">Swipe left if you didn’t know it, right if you did</div></div>' +
        '</div>' +
        '<div class="stamp stamp-know">KNOW</div><div class="stamp stamp-again">AGAIN</div>' +
      '</div>';
    slide.querySelectorAll('.path').forEach((el) => { el.textContent = card.notebook + ' / ' + card.subject; });
    slide.querySelector('.new').textContent = card.new ? 'New' : '';
    slide.querySelector('.front .text span').textContent = card.front;
    slide.querySelector('.back .text span').textContent = card.back;
    slide._card = card;
    attachGestures(slide);
    observer.observe(slide);
    return slide;
  }

  // ---------- Gestures ----------
  function attachGestures(slide) {
    const card = slide.querySelector('.card');
    const stampK = card.querySelector('.stamp-know');
    const stampA = card.querySelector('.stamp-again');
    let active = false, axis = null, startX = 0, startY = 0, startT = 0, dx = 0;
    let lastX = 0, lastT = 0, vx = 0, raf = 0;

    const paint = () => {
      raf = 0;
      card.style.transform = 'translate3d(' + dx + 'px,0,0) rotate(' + (dx / 20) + 'deg)';
      const p = Math.min(Math.abs(dx) / 100, 1);
      stampK.style.opacity = dx > 0 ? p : 0;
      stampA.style.opacity = dx < 0 ? p : 0;
    };

    card.addEventListener('pointerdown', (e) => {
      if (slide.classList.contains('done') || e.button > 0) return;
      active = true; axis = null; dx = 0; vx = 0;
      startX = lastX = e.clientX; startY = e.clientY; startT = lastT = e.timeStamp;
      card.style.transition = 'none';
    });

    card.addEventListener('pointermove', (e) => {
      if (!active) return;
      const mx = e.clientX - startX, my = e.clientY - startY;
      if (!axis) {
        if (Math.abs(mx) < 8 && Math.abs(my) < 8) return;
        axis = Math.abs(mx) > Math.abs(my) ? 'x' : 'y';
        if (axis === 'y') { active = false; return; }   // let the browser scroll to the next card
        card.setPointerCapture(e.pointerId);
      }
      dx = mx;
      const dt = e.timeStamp - lastT;
      if (dt > 0) { vx = 0.8 * ((e.clientX - lastX) / dt) + 0.2 * vx; lastX = e.clientX; lastT = e.timeStamp; }
      if (!raf) raf = requestAnimationFrame(paint);
    });

    const end = (e) => {
      if (!active) return;
      active = false;
      if (axis === null) {
        if (e.type === 'pointerup' && e.timeStamp - startT < 450) flip(slide);
        return;
      }
      const fling = Math.abs(vx) > 0.55 && Math.abs(dx) > 40 && Math.sign(vx) === Math.sign(dx);
      if (Math.abs(dx) > window.innerWidth * 0.28 || fling) {
        grade(slide, dx > 0);
      } else {
        card.style.transition = 'transform .4s cubic-bezier(.2,1.4,.4,1)';
        dx = 0; paint();
      }
    };
    card.addEventListener('pointerup', end);
    card.addEventListener('pointercancel', end);
    card.addEventListener('keydown', (e) => { if (e.key === 'Enter') flip(slide); });
  }

  function flip(slide) {
    if (!slide || slide.classList.contains('done') || slide.classList.contains('end')) return;
    slide.querySelector('.card').classList.toggle('flipped');
  }

  // ---------- Grading ----------
  function grade(slide, isKnown) {
    if (!slide || slide.classList.contains('done') || slide.classList.contains('end')) return;
    slide.classList.add('done', isKnown ? 'known' : 'again');
    slide.dataset.result = isKnown ? 'Marked as known' : 'Moved to tomorrow’s pile';

    const card = slide.querySelector('.card');
    const off = (isKnown ? 1 : -1) * window.innerWidth * 1.4;
    const startX = (new DOMMatrixReadOnly(getComputedStyle(card).transform)).m41 || 0;
    card.querySelector(isKnown ? '.stamp-know' : '.stamp-again').style.opacity = 1;
    card.animate([
      { transform: 'translate3d(' + startX + 'px,0,0) rotate(' + (startX / 20) + 'deg)', opacity: 1 },
      { transform: 'translate3d(' + off + 'px,-60px,0) rotate(' + (isKnown ? 28 : -28) + 'deg)', opacity: 0 },
    ], { duration: 420, easing: 'cubic-bezier(.3,.6,.35,1)', fill: 'forwards' });
    if (navigator.vibrate) navigator.vibrate(isKnown ? 12 : [10, 50, 10]);

    const c = slide._card;
    FC.queueReview({ client_id: uid(), card_id: c.id, known: isKnown, at: new Date().toISOString() });
    dropFromCache(c.id);
    graded++;
    if (isKnown) known++; else again++;   // the server schedules forgotten cards for tomorrow
    updateProgress();
    setTimeout(() => goNext(slide), 280);
  }

  // Shrink long text so the whole card fits without an inner scroll area
  // (an inner scroller would steal the swipe gesture on Android)
  function fitText(slide) {
    slide.querySelectorAll('.face .text').forEach((box) => {
      const span = box.firstElementChild;
      const isBack = !!box.closest('.back');
      let size = parseFloat(getComputedStyle(span).fontSize);
      let guard = 0;
      while (box.scrollHeight > box.clientHeight + 1 && size > 12 && guard++ < 40) {
        size -= 1;
        span.style.fontSize = size + 'px';
        if (isBack && size < 17) span.style.lineHeight = Math.round(size * 1.6) + 'px';
      }
    });
  }

  function goNext(fromSlide) {
    let next = fromSlide.nextElementSibling;
    while (next && next.classList.contains('done')) next = next.nextElementSibling;
    if (next) next.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function updateProgress() {
    fill.style.transform = 'scaleX(' + (total ? graded / total : 1) + ')';
    countEl.textContent = total ? graded + ' / ' + total : '';
  }

  // ---------- End of session ----------
  const endSlide = document.createElement('section');
  endSlide.className = 'slide end';
  const endBox = document.createElement('div');
  endBox.className = 'end-box';
  endSlide.appendChild(endBox);

  function renderEnd() {
    const left = [...deck.querySelectorAll('.slide:not(.done):not(.end)')];
    endBox.innerHTML = '';
    const h = document.createElement('h2');
    const p = document.createElement('p');
    if (total === 0) {
      h.textContent = 'Nothing due right now';
      p.textContent = 'Every card here is scheduled for a later day. Come back tomorrow, or send new cards from your laptop.';
    } else if (left.length) {
      h.textContent = left.length + ' card' + (left.length > 1 ? 's' : '') + ' skipped';
      p.textContent = 'You scrolled past these without swiping. Swipe them now so they get scheduled.';
    } else {
      h.textContent = 'Done for today';
      p.innerHTML = '<span class="score"><span class="k">' + known + '</span> known, <span class="a">' + again + '</span> moved to tomorrow</span>';
    }
    endBox.append(h, p);
    if (left.length) {
      const b = document.createElement('button');
      b.className = 'btn btn-primary';
      b.textContent = 'Revise skipped cards';
      b.onclick = () => {
        left.forEach((s) => deck.insertBefore(s, endSlide));
        left[0].scrollIntoView({ block: 'start' });
      };
      endBox.appendChild(b);
    }
    const a = document.createElement('a');
    a.className = 'btn';
    a.href = '/';
    a.textContent = 'Back to library';
    endBox.appendChild(a);
    FC.flush();
  }

  // Track which slide is on screen
  const observer = new IntersectionObserver((entries) => {
    entries.forEach((en) => {
      if (!en.isIntersecting) return;
      current = en.target;
      const isEnd = current.classList.contains('end');
      actions.classList.toggle('hidden', isEnd || current.classList.contains('done'));
      if (isEnd) renderEnd();
    });
  }, { root: deck, threshold: 0.6 });

  // Buttons + keyboard (handy on a laptop)
  document.getElementById('btn-know').onclick = () => grade(current, true);
  document.getElementById('btn-again').onclick = () => grade(current, false);
  document.addEventListener('keydown', (e) => {
    if (e.key === 'ArrowRight') grade(current, true);
    else if (e.key === 'ArrowLeft') grade(current, false);
    else if (e.key === ' ') { e.preventDefault(); flip(current); }
  });

  // ---------- Start ----------
  (async () => {
    let data;
    try {
      data = await loadQueue();
    } catch (e) {
      labelEl.textContent = 'Offline';
      total = 0;
      endBox.innerHTML = '<h2>You’re offline</h2><p>Open this deck once while online and it will be saved for offline revision.</p><a class="btn" href="/">Back to library</a>';
      deck.appendChild(endSlide);
      actions.classList.add('hidden');
      return;
    }
    if (!data) return;
    labelEl.textContent = data.label;
    document.getElementById('rv-offline').hidden = !data.offline;
    total = data.cards.length;
    data.cards.forEach((c) => deck.appendChild(makeSlide(c)));
    deck.querySelectorAll('.slide:not(.end)').forEach(fitText);
    deck.appendChild(endSlide);
    observer.observe(endSlide);
    updateProgress();
  })();
})();