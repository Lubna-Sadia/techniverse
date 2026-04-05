/**
 * Compare feature — floating bar with product queue.
 * Stores selected product IDs in sessionStorage.
 * Max 5 products at once.
 */

const MAX_COMPARE = 5;
const STORAGE_KEY = 'df_compare_ids';

function getCompareList() {
  try {
    return JSON.parse(sessionStorage.getItem(STORAGE_KEY)) || {};
  } catch {
    return {};
  }
}

function saveCompareList(list) {
  sessionStorage.setItem(STORAGE_KEY, JSON.stringify(list));
}

function toggleCompare(event, productId, productTitle) {
  event.preventDefault();
  event.stopPropagation();

  const list = getCompareList();

  if (list[productId]) {
    delete list[productId];
  } else {
    if (Object.keys(list).length >= MAX_COMPARE) {
      alert(`You can compare up to ${MAX_COMPARE} products at once.`);
      return;
    }
    list[productId] = productTitle;
  }

  saveCompareList(list);
  renderCompareBar();
  updateCardButtons();
}

function clearCompare() {
  saveCompareList({});
  renderCompareBar();
  updateCardButtons();
}

function renderCompareBar() {
  const list = getCompareList();
  const ids = Object.keys(list);
  const bar = document.getElementById('compareBar');
  const itemsContainer = document.getElementById('compareItems');
  const compareBtn = document.getElementById('compareBtn');

  if (!bar || !itemsContainer) return;

  if (ids.length === 0) {
    bar.classList.remove('visible');
    return;
  }

  bar.classList.add('visible');

  itemsContainer.innerHTML = ids.map(id => `
    <div class="compare-bar__item">
      <span>${list[id]}</span>
      <button onclick="toggleCompare(event, '${id}', '')" aria-label="Remove">✕</button>
    </div>
  `).join('');

  if (compareBtn) {
    const params = ids.map(id => `ids=${id}`).join('&');
    compareBtn.href = `/compare/?${params}`;
    compareBtn.textContent = `Compare (${ids.length})`;
    compareBtn.style.opacity = ids.length >= 2 ? '1' : '0.5';
    compareBtn.style.pointerEvents = ids.length >= 2 ? 'auto' : 'none';
  }
}

function updateCardButtons() {
  const list = getCompareList();
  document.querySelectorAll('[data-product-id]').forEach(btn => {
    const id = btn.dataset.productId;
    if (list[id]) {
      btn.classList.add('active');
      btn.textContent = '✓ Added';
    } else {
      btn.classList.remove('active');
      btn.textContent = '+ Compare';
    }
  });
}

// Init on page load
document.addEventListener('DOMContentLoaded', () => {
  renderCompareBar();
  updateCardButtons();
});
