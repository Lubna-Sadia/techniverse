/**
 * Techniverse — Main JS
 */
document.addEventListener('DOMContentLoaded', () => {

  // Active nav link based on current URL
  const path = window.location.pathname;
  document.querySelectorAll('.navbar__links a').forEach(a => {
    if (a.getAttribute('href') === path) {
      a.classList.add('active');
    }
  });

  // Active category pill
  const params = new URLSearchParams(window.location.search);
  const currentCat = params.get('category');
  document.querySelectorAll('.cat-pill').forEach(pill => {
    const href = pill.getAttribute('href') || '';
    if (currentCat && href.includes(`category=${currentCat}`)) {
      pill.classList.add('active');
    }
  });

  // Search: clear on Escape
  document.querySelectorAll('.navbar__search input').forEach(input => {
    input.addEventListener('keydown', e => {
      if (e.key === 'Escape') { input.value = ''; input.blur(); }
    });
  });

  // Prevent card navigation when clicking compare button
  document.querySelectorAll('.product-card__compare-btn').forEach(btn => {
    btn.addEventListener('click', e => { e.preventDefault(); e.stopPropagation(); });
  });

  // Price range: submit on Enter
  document.querySelectorAll('input[type="number"]').forEach(input => {
    input.addEventListener('keydown', e => {
      if (e.key === 'Enter') { input.closest('form')?.submit(); }
    });
  });

});
