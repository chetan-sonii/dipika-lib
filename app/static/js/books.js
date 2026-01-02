document.addEventListener("DOMContentLoaded", function () {
  // Elements
  const searchInput = document.getElementById('searchInput');
  const categoryFilter = document.getElementById('categoryFilter');
  const availabilityFilter = document.getElementById('availabilityFilter');
  const tableBody = document.querySelector('#booksTable tbody');
  const rows = Array.from(tableBody.querySelectorAll('tr'));
  const resultCount = document.getElementById('resultCount');
  const paginationEl = document.getElementById('pagination');
  const perPage = 12;
  let currentPage = 1;
  let currentRows = rows.slice();

  // Tooltip init
  const tooltipTriggerList = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
  tooltipTriggerList.map(function (el) {
    return new bootstrap.Tooltip(el);
  });

  // Helper: apply filters
  function applyFilters() {
    const q = searchInput.value.trim().toLowerCase();
    const category = categoryFilter.value;
    const availability = availabilityFilter.value;

    const filtered = rows.filter(r => {
      const title = r.dataset.title || '';
      const author = r.dataset.author || '';
      const isbn = r.dataset.isbn || '';
      const cat = r.dataset.category || '';
      const available = parseInt(r.dataset.available || 0, 10);

      // search match
      const matchesSearch = !q || title.includes(q) || author.includes(q) || isbn.includes(q);

      // category
      const matchesCat = (category === 'all') || (cat === category);

      // availability
      let matchesAvail = true;
      if (availability === 'available') matchesAvail = available > 0;
      if (availability === 'none') matchesAvail = available <= 0;

      return matchesSearch && matchesCat && matchesAvail;
    });

    currentRows = filtered;
    currentPage = 1;
    renderPage();
  }

  // render page
  function renderPage() {
    // clear
    tableBody.innerHTML = '';
    const start = (currentPage - 1) * perPage;
    const pageRows = currentRows.slice(start, start + perPage);

    for (const r of pageRows) {
      tableBody.appendChild(r);
      // add a small animation
      r.classList.remove('animate__animated','animate__fadeInUp');
      r.offsetWidth; // reflow
      r.classList.add('animate__animated','animate__fadeInUp');
    }

    // update result count
    resultCount.textContent = currentRows.length;

    // build pagination
    buildPagination(Math.ceil(currentRows.length / perPage));
  }

  function buildPagination(totalPages) {
    paginationEl.innerHTML = '';
    if (totalPages <= 1) return;

    const createPageItem = (page, label = null, active=false) => {
      const li = document.createElement('li');
      li.className = 'page-item' + (active ? ' active' : '');
      li.innerHTML = `<a class="page-link" href="#">${label || page}</a>`;
      li.addEventListener('click', (e) => {
        e.preventDefault();
        currentPage = page;
        renderPage();
      });
      return li;
    };

    // prev
    const prev = document.createElement('li');
    prev.className = 'page-item' + (currentPage === 1 ? ' disabled' : '');
    prev.innerHTML = `<a class="page-link" href="#">&laquo;</a>`;
    prev.addEventListener('click', (e) => { e.preventDefault(); if (currentPage>1) { currentPage--; renderPage(); } });
    paginationEl.appendChild(prev);

    for (let p=1; p<=totalPages; p++) {
      paginationEl.appendChild(createPageItem(p, null, p===currentPage));
    }

    // next
    const next = document.createElement('li');
    next.className = 'page-item' + (currentPage === totalPages ? ' disabled' : '');
    next.innerHTML = `<a class="page-link" href="#">&raquo;</a>`;
    next.addEventListener('click', (e) => { e.preventDefault(); if (currentPage<totalPages) { currentPage++; renderPage(); } });
    paginationEl.appendChild(next);
  }

  // Sort handlers
  document.getElementById('sortTitle').addEventListener('click', () => {
    currentRows.sort((a,b) => a.dataset.title.localeCompare(b.dataset.title));
    renderPage();
  });

  document.getElementById('sortAvail').addEventListener('click', () => {
    currentRows.sort((a,b) => parseInt(b.dataset-available || b.dataset.available) - parseInt(a.dataset.available || a.dataset.available));
    renderPage();
  });

  // Wire up search & filters (debounced)
  let debounceTimer = null;
  function debounceApply() {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(applyFilters, 160);
  }
  searchInput.addEventListener('input', debounceApply);
  categoryFilter.addEventListener('change', applyFilters);
  availabilityFilter.addEventListener('change', applyFilters);

  // initial render
  applyFilters();

  // View modal
  const bookModal = new bootstrap.Modal(document.getElementById('bookModal'), {});
  document.querySelectorAll('.view-btn').forEach(btn => {
    btn.addEventListener('click', (e) => {
      const tr = e.target.closest('tr');
      if (!tr) return;
      document.getElementById('bookModalTitle').textContent = tr.querySelector('.fw-semibold').textContent.trim();
      document.getElementById('modalAuthor').textContent = tr.dataset.author || tr.querySelector('td:nth-child(2)').textContent.trim();
      document.getElementById('modalISBN').textContent = tr.dataset.isbn || tr.querySelector('td:nth-child(3)').textContent.trim();
      document.getElementById('modalCategory').textContent = tr.dataset.category || tr.querySelector('td:nth-child(4)').textContent.trim();
      document.getElementById('modalAvailable').textContent = tr.dataset.available + ' / ' + tr.dataset.total;
      document.getElementById('modalActive').textContent = tr.dataset.active;
      document.getElementById('modalTotalIssues').textContent = tr.querySelector('.badge-stat') ? tr.querySelector('.badge-stat').textContent.trim() : '0';
      const thumb = tr.dataset.thumb || '';
      document.getElementById('modalThumb').src = thumb;
      // Edit link
      const editBtn = document.getElementById('modalEditBtn');
      const bookId = (function(){ try { return tr.dataset.bookId } catch(e){ return null } })();
      // if your rows provide a data-book-id attribute you can use it; fallback to '#'
      editBtn.href = (bookId ? `{{ url_for('admin.book_edit', book_id='') }}/${bookId}` : '#');
      bookModal.show();
    });
  });

  // simple accessibility: press Enter in search triggers filter
  searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      applyFilters();
    }
  });

});