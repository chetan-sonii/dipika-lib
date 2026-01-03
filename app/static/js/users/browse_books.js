

console.log("browse_books.js LOADED");
// static/js/users/browse_books.js
document.addEventListener("DOMContentLoaded", function () {
  
    const searchInput = document.getElementById("searchInput");
    const categorySelect = document.getElementById("categorySelect");
    const sortSelect = document.getElementById("sortSelect");
    const applyBtn = document.getElementById("applyFiltersBtn");
    const perPageSelect = document.getElementById("perPageSelect");
    const booksGrid = document.getElementById("booksGrid");
    let currentBookId = null;
    let bookModalEl = document.getElementById("bookModal");
    let bookModal = new bootstrap.Modal(bookModalEl, {
      backdrop: "static",
      keyboard: true
    });

  
    // small toast (uses base.html toast-container)
    function toast(msg, type="success") {
      const container = document.querySelector(".toast-container") ||
        (() => { const c = document.createElement("div"); c.className = "toast-container position-fixed top-0 end-0 p-3"; document.body.appendChild(c); return c; })();
      const el = document.createElement("div");
      el.className = `toast align-items-center text-bg-${type} border-0 mb-2`;
      el.innerHTML = `<div class="d-flex"><div class="toast-body">${msg}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
      container.appendChild(el);
      const t = new bootstrap.Toast(el, { delay: 3000 });
      t.show();
      el.addEventListener("hidden.bs.toast", () => el.remove());
    }
  
    // Debounce search
    let debounceTimer = null;
    searchInput?.addEventListener("input", function () {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(() => { applyFilters(); }, 450);
    });
  
    applyBtn?.addEventListener("click", applyFilters);
    perPageSelect?.addEventListener("change", applyFilters);
  
    function applyFilters() {
      const params = new URLSearchParams(window.location.search);
      params.set("q", searchInput.value || "");
      params.set("category", categorySelect.value || "");
      params.set("sort", sortSelect.value || "");
      params.set("per_page", perPageSelect.value || "12");
      // reset to page 1 on filter change
      params.set("page", "1");
      window.location.search = params.toString();
    }
  
    // Click on view buttons (delegated)
    document.body.addEventListener("click", function (e) {
      const btn = e.target.closest(".btn-view");
      if (!btn) return;
      const id = btn.getAttribute("data-id");
      openBookModal(id);
    });
  
    // open book modal: load JSON details
    function openBookModal(bookId) {
      currentBookId = bookId;
      fetch(`/books/${bookId}/json`, { credentials: "same-origin" })
        .then(r => {
          if (!r.ok) throw new Error("Failed");
          return r.json();
        })
        .then(json => {
          if (!json.success) throw new Error("Failed");
          const b = json.book;
          document.getElementById("bookModalTitle").textContent = b.title;
          document.getElementById("bookModalThumb").src = b.thumbnail;
          document.getElementById("bookModalAuthor").textContent = b.author;
          document.getElementById("bookModalCategory").textContent = b.category ? `Category: ${b.category}` : "";
          document.getElementById("bookModalIsbn").textContent = b.isbn ? `ISBN: ${b.isbn}` : "";
          const availEl = document.getElementById("bookModalAvailability");
          if (b.available_copies > 0) {
            availEl.innerHTML = `<span class="badge bg-success">Available (${b.available_copies})</span>`;
            document.getElementById("checkoutBtn").disabled = false;
          } else {
            availEl.innerHTML = `<span class="badge bg-secondary">Unavailable</span>`;
            document.getElementById("checkoutBtn").disabled = true;
          }
          document.getElementById("bookModalMsg").innerHTML = "";
          bookModal.show();
        })
        .catch(() => {
          toast("Failed to load book details", "danger");
        });
    }
  
    // Checkout flow
    document.getElementById("checkoutBtn")?.addEventListener("click", function () {
      if (!currentBookId) return;
      const btn = this;
      btn.disabled = true;
      btn.textContent = "Checking out…";
  
      fetch(`/books/api/checkout/${currentBookId}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      })
      .then(r => r.json())
      .then(json => {
        if (json.success) {
          toast(json.message || "Book issued", "success");
          // update modal availability
          const availEl = document.getElementById("bookModalAvailability");
          availEl.innerHTML = `<span class="badge bg-success">Available (${json.available_copies})</span>`;
          // optionally update grid item badge
          const card = document.querySelector(`.book-card[data-book-id="${currentBookId}"]`);
          if (card) {
            const badge = card.querySelector(".badge");
            if (badge) badge.textContent = `Available (${json.available_copies})`;
            if (json.available_copies <= 0) {
              badge.className = "badge bg-secondary";
            } else {
              badge.className = "badge bg-success";
            }
            bookModal.hide();
          }
          // disable checkout button after success (user must go to My Books)
          btn.disabled = true;
          btn.textContent = "Checked out";
        } else {
          toast(json.message || "Failed to checkout", "danger");
          btn.disabled = false;
          btn.textContent = "Checkout";
          document.getElementById("bookModalMsg").innerHTML = `<div class="text-danger small">${json.message || ""}</div>`;
        }
      })
      .catch(() => {
        toast("Network error", "danger");
        btn.disabled = false;
        btn.textContent = "Checkout";
      });
    });
  
  });
  
  bookModalEl.addEventListener("hidden.bs.modal", function () {
    // Hard cleanup (Bootstrap sometimes fails)
    document.body.classList.remove("modal-open");
  
    document.querySelectorAll(".modal-backdrop").forEach(el => el.remove());
  
    document.body.style.removeProperty("overflow");
    document.body.style.removeProperty("padding-right");
  });
``  