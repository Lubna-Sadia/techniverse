/**
 * DealFinder — Main JS
 * Handles: search UX, active state for category pills, misc UI
 */

document.addEventListener('DOMContentLoaded', () => {

  // ── Active category pill on list page ──────────────────────────────
  const params = new URLSearchParams(window.location.search);
  const currentCat = params.get('category');
  document.querySelectorAll('.category-pill').forEach(pill => {
    const href = pill.getAttribute('href') || '';
    if (currentCat && href.includes(`category=${currentCat}`)) {
      pill.classList.add('active');
    } else if (!currentCat && href.endsWith('products/') && !href.includes('?')) {
      // "All" pill
      pill.classList.add('active');
    }
  });

  // ── Search input: clear button ──────────────────────────────────────
  document.querySelectorAll('.navbar__search input, .hero__search input').forEach(input => {
    input.addEventListener('keydown', e => {
      if (e.key === 'Escape') {
        input.value = '';
        input.blur();
      }
    });
  });

  // ── Product card: whole card is clickable but buttons inside
  //    should not trigger navigation ──────────────────────────────────
  document.querySelectorAll('.product-card button').forEach(btn => {
    btn.addEventListener('click', e => e.preventDefault());
  });

  // ── Lazy image fallback ─────────────────────────────────────────────
  document.querySelectorAll('img[onerror]').forEach(img => {
    img.addEventListener('error', () => {
      img.src = '/static/images/placeholder.svg';
    });
  });

  // ── Filter form: auto-submit price range on Enter ───────────────────
  document.querySelectorAll('.filter-group input[type="number"]').forEach(input => {
    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') {
        input.closest('form')?.submit();
      }
    });
  });

  // ── Smooth scroll for anchor links ─────────────────────────────────
  document.querySelectorAll('a[href^="#"]').forEach(a => {
    a.addEventListener('click', e => {
      const target = document.querySelector(a.getAttribute('href'));
      if (target) {
        e.preventDefault();
        target.scrollIntoView({ behavior: 'smooth', block: 'start' });
      }
    });
  });

});
