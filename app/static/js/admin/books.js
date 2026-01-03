// static/js/admin/books.js
document.addEventListener("DOMContentLoaded", () => {
  const booksGrid = document.getElementById("booksGrid");
  const bookSearch = document.getElementById("bookSearch");
  const categoryFilter = document.getElementById("categoryFilter");
  const refreshBtn = document.getElementById("refreshBooksBtn");

  // DOM nodes for modals
  const bookFormModalEl = document.getElementById("bookFormModal");
  const bookViewModalEl = document.getElementById("bookViewModal");
  const bookDeleteModalEl = document.getElementById("bookDeleteModal");

  // If required nodes are missing, bail early
  if (!booksGrid || !bookFormModalEl || !bookViewModalEl || !bookDeleteModalEl) {
    console.warn("Books admin JS: missing DOM nodes - aborting initialization.");
    return;
  }

  const bookFormModal = new bootstrap.Modal(bookFormModalEl);
  const bookViewModal = new bootstrap.Modal(bookViewModalEl);
  const bookDeleteModal = new bootstrap.Modal(bookDeleteModalEl);

  const bookForm = document.getElementById("bookForm");
  const bookFormTitle = document.getElementById("bookFormTitle");
  const bookFormSubmit = document.getElementById("bookFormSubmit");
  const thumbPreview = document.getElementById("thumbPreview");
  const deleteBookTitle = document.getElementById("deleteBookTitle");
  const confirmDeleteBtn = document.getElementById("confirmDeleteBtn");

  let currentEditId = null;
  let deleteTargetId = null;

  function escapeHtml(unsafe) {
    return (unsafe || "").toString().replace(/[&<"'>]/g, c => ({
      '&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'
    }[c]));
  }

  // ---------- Fetch & render ----------
  async function fetchAndRenderBooks() {
    booksGrid.innerHTML = `<div class="col-12 text-center py-5 text-muted">Loading books…</div>`;
    try {
      const res = await fetch("/admin/api/books");
      if (!res.ok) throw new Error("Failed to fetch books");
      const data = await res.json();
      renderBooks(data);
    } catch (err) {
      console.error(err);
      booksGrid.innerHTML = `<div class="col-12 text-danger text-center py-5">Failed to load books</div>`;
    }
  }

  function renderBooks(books) {
    booksGrid.innerHTML = "";
    if (!Array.isArray(books) || books.length === 0) {
      booksGrid.innerHTML = `<div class="col-12 text-center py-5 text-muted">No books found</div>`;
      return;
    }

    const fragment = document.createDocumentFragment();
    books.forEach(b => {
      const col = document.createElement("div");
      col.className = "col-xl-3 col-lg-4 col-md-6 book-card";
      col.dataset.id = b.id;
      col.dataset.title = (b.title || "").toLowerCase();
      col.dataset.author = (b.author || "").toLowerCase();
      col.dataset.isbn = (b.isbn || "");
      col.dataset.categoryId = (b.category_id || "");

      const thumb = b.thumbnail_url || "/static/img/book-placeholder.png";
      col.innerHTML = `
        <div class="card h-100 border-0 shadow-sm">
          <div class="thumb-wrap">
            <img src="${escapeHtml(thumb)}" alt="${escapeHtml(b.title || '')}" class="book-thumb" />
          </div>
          <div class="card-body d-flex flex-column">
            <h6 class="mb-1 fw-semibold book-title">${escapeHtml(b.title || '')}</h6>
            <div class="text-muted small mb-2">${escapeHtml(b.author || '')}</div>
            <div class="mb-2">
              <span class="${(b.available_copies || 0) > 0 ? 'badge status-active' : 'badge status-blocked'}">
                ${(b.available_copies || 0)} / ${(b.total_copies || 0)} available
              </span>
            </div>
            <div class="text-muted small mb-2">ISBN: ${escapeHtml(b.isbn || '')}</div>
            <div class="text-muted small mb-2">Category: ${escapeHtml(b.category || '')}</div>
            <div class="mt-auto d-flex gap-2 justify-content-between align-items-center">
              <div>
                <button class="btn btn-sm btn-outline-primary js-view" data-id="${b.id}">View</button>
                <button class="btn btn-sm btn-outline-secondary js-edit" data-id="${b.id}">Edit</button>
              </div>
              <button class="btn btn-sm btn-danger js-delete" data-id="${b.id}">Delete</button>
            </div>
          </div>
        </div>
      `;
      fragment.appendChild(col);
    });

    booksGrid.appendChild(fragment);

    // Re-bind handlers to the new DOM
    bindCardButtons();
    applyFilters(); // apply current filters after re-render
  }

  // ---------- Bind card action buttons ----------
  function bindCardButtons() {
    booksGrid.querySelectorAll(".js-view").forEach(btn => {
      btn.onclick = () => openViewModal(btn.dataset.id);
    });
    booksGrid.querySelectorAll(".js-edit").forEach(btn => {
      btn.onclick = () => openEditModal(btn.dataset.id);
    });
    booksGrid.querySelectorAll(".js-delete").forEach(btn => {
      btn.onclick = () => openDeleteModal(btn.dataset.id);
    });
  }

  // ---------- Filtering ----------
  function applyFilters() {
    if (!bookSearch || !categoryFilter) return;
    const q = (bookSearch.value || "").toLowerCase().trim();
    const catVal = categoryFilter.value;

    document.querySelectorAll(".book-card").forEach(card => {
      const title = (card.dataset.title || "");
      const author = (card.dataset.author || "");
      const isbn = (card.dataset.isbn || "");
      const cat = (card.dataset.categoryId || "");
      const matchesSearch = q === "" || title.includes(q) || author.includes(q) || isbn.includes(q);
      const matchesCategory = catVal === "all" || String(catVal) === String(cat);
      card.style.display = (matchesSearch && matchesCategory) ? "" : "none";
    });
  }

  if (bookSearch) bookSearch.addEventListener("input", applyFilters);
  if (categoryFilter) categoryFilter.addEventListener("change", applyFilters);
  if (refreshBtn) refreshBtn.addEventListener("click", fetchAndRenderBooks);

  // ---------- Modal flows (Add/Edit/View/Delete) ----------
  // open Add
  const openAddBtn = document.getElementById("openAddBook");
  if (openAddBtn) openAddBtn.addEventListener("click", () => {
    currentEditId = null;
    bookFormTitle.textContent = "Add Book";
    if (bookForm) bookForm.reset();
    if (thumbPreview) thumbPreview.innerHTML = "";
    const idEl = document.getElementById("bookId");
    if (idEl) idEl.value = "";
    if (bookFormSubmit) bookFormSubmit.textContent = "Create";
    bookFormModal.show();
  });

  // open Edit
  async function openEditModal(id) {
    currentEditId = id;
    bookFormTitle.textContent = "Edit Book";
    bookFormSubmit.textContent = "Save";
    if (thumbPreview) thumbPreview.innerHTML = "";

    try {
      const res = await fetch(`/admin/api/books/${id}`);
      if (!res.ok) throw new Error("Failed to load book");
      const data = await res.json();

      document.getElementById("bookId").value = data.id;
      document.getElementById("title").value = data.title || "";
      document.getElementById("author").value = data.author || "";
      document.getElementById("isbn").value = data.isbn || "";
      document.getElementById("total_copies").value = data.total_copies || 0;
      document.getElementById("available_copies").value = data.available_copies || 0;
      document.getElementById("category_id").value = data.category_id || "";
      document.getElementById("description").value = data.description || "";

      if (data.thumbnail_url) {
        thumbPreview.innerHTML = `<img src="${escapeHtml(data.thumbnail_url)}" style="max-width:120px;border-radius:8px;" />`;
      } else {
        thumbPreview.innerHTML = "";
      }

      bookFormModal.show();
    } catch (err) {
      console.error(err);
      alert("Failed to load book details");
    }
  }

  // open View
  async function openViewModal(id) {
    try {
      const res = await fetch(`/admin/api/books/${id}`);
      if (!res.ok) throw new Error("Failed to fetch");
      const b = await res.json();

      const html = `
        <div class="modal-header">
          <h5 class="modal-title">${escapeHtml(b.title)}</h5>
          <button class="btn-close" data-bs-dismiss="modal"></button>
        </div>
        <div class="modal-body">
          <div class="d-flex gap-3">
            <img src="${escapeHtml(b.thumbnail_url)}" style="width:160px;height:220px;object-fit:cover;border-radius:6px;" />
            <div>
              <p class="mb-1"><strong>Author:</strong> ${escapeHtml(b.author)}</p>
              <p class="mb-1"><strong>ISBN:</strong> ${escapeHtml(b.isbn)}</p>
              <p class="mb-1"><strong>Category:</strong> ${escapeHtml(b.category || '')}</p>
              <p class="mb-1"><strong>Copies:</strong> ${b.available_copies} / ${b.total_copies}</p>
            </div>
          </div>
        </div>
        <div class="modal-footer">
          <button class="btn btn-link" data-bs-dismiss="modal">Close</button>
          <button class="btn btn-outline-secondary js-edit" data-id="${b.id}">Edit</button>
          <button class="btn btn-danger js-delete" data-id="${b.id}">Delete</button>
        </div>
      `;
      document.getElementById("bookViewContent").innerHTML = html;
      bookViewModal.show();

      // bind view modal buttons
      document.querySelectorAll(".js-edit").forEach(btn => btn.onclick = () => {
        bookViewModal.hide();
        setTimeout(()=>openEditModal(btn.dataset.id), 250);
      });
      document.querySelectorAll(".js-delete").forEach(btn => btn.onclick = () => {
        bookViewModal.hide();
        setTimeout(()=>openDeleteModal(btn.dataset.id), 250);
      });

    } catch (err) {
      console.error(err);
      alert("Failed to open view");
    }
  }

  // delete flow
  function openDeleteModal(id) {
    deleteTargetId = id;
    const card = document.querySelector(`.book-card[data-id="${id}"]`);
    const title = card ? card.querySelector(".book-title").textContent : "";
    deleteBookTitle.textContent = title;
    bookDeleteModal.show();
  }

  // helper: try parse JSON, return null if not JSON
async function safeJson(response) {
  try {
    return await response.json();
  } catch (e) {
    return null;
  }
}

confirmDeleteBtn.addEventListener("click", async () => {
  if (!deleteTargetId) return;
  confirmDeleteBtn.disabled = true;
  confirmDeleteBtn.textContent = "Deleting...";
  try {
    const res = await fetch(`/admin/api/books/${deleteTargetId}`, { method: "DELETE" });
    const body = await safeJson(res);
    if (res.ok && body && body.success) {
      bookDeleteModal.hide();
      await fetchAndRenderBooks();
    } else {
      // show server-provided message if present, else show generic text
      const msg = (body && (body.message || body.error)) || `Delete failed (${res.status} ${res.statusText})`;
      alert(msg);
    }
  } catch (err) {
    console.error(err);
    alert("Server error — could not delete book.");
  } finally {
    confirmDeleteBtn.disabled = false;
    confirmDeleteBtn.textContent = "Delete";
  }
});


  // thumbnail preview
  const thumbInput = document.getElementById("thumbnail");
  if (thumbInput) {
    thumbInput.addEventListener("change", (e) => {
      const f = e.target.files[0];
      if (!f) { if (thumbPreview) thumbPreview.innerHTML = ""; return; }
      const url = URL.createObjectURL(f);
      if (thumbPreview) thumbPreview.innerHTML = `<img src="${url}" style="max-width:120px;border-radius:8px;" />`;
    });
  }

  // submit create/update
  if (bookForm) {
    bookForm.addEventListener("submit", async (ev) => {
      ev.preventDefault();
      const id = document.getElementById("bookId").value;
      const formData = new FormData(bookForm);

      const url = id ? `/admin/api/books/${id}` : `/admin/api/books`;
      try {
        const res = await fetch(url, { method: "POST", body: formData });
        const body = await res.json();
        if (res.ok && body.success) {
          bookFormModal.hide();
          await fetchAndRenderBooks();
        } else {
          alert(body.message || "Failed to save");
        }
      } catch (err) {
        console.error(err);
        alert("Server error");
      }
    });
  }

  // initial load on page ready
  fetchAndRenderBooks();
});
