// static/js/users/browse_books.js
document.addEventListener("DOMContentLoaded", () => {

    const bookModalEl = document.getElementById("bookModal");
    const bookModal = new bootstrap.Modal(bookModalEl);
  
    let currentBookId = null;
    let checkoutInProgress = false;
  
    /* ----------------------------------
       Toast helper (JS ONLY – no Flask)
    ---------------------------------- */
    function toast(msg, type = "success") {
      let container = document.querySelector(".toast-container");
      if (!container) {
        container = document.createElement("div");
        container.className = "toast-container position-fixed top-0 end-0 p-3";
        document.body.appendChild(container);
      }
  
      const el = document.createElement("div");
      el.className = `toast align-items-center text-bg-${type} border-0 mb-2`;
      el.innerHTML = `
        <div class="d-flex">
          <div class="toast-body">${msg}</div>
          <button type="button" class="btn-close btn-close-white me-2 m-auto"
            data-bs-dismiss="toast"></button>
        </div>
      `;
  
      container.appendChild(el);
      const t = new bootstrap.Toast(el, { delay: 3000 });
      t.show();
      el.addEventListener("hidden.bs.toast", () => el.remove());
    }
  
    /* ----------------------------------
       CSRF headers
    ---------------------------------- */
    function getCsrfHeaders() {
      const token = document.querySelector('meta[name="csrf-token"]')?.content;
      return token
        ? { "Content-Type": "application/json", "X-CSRFToken": token }
        : { "Content-Type": "application/json" };
    }
  
    /* ----------------------------------
       OPEN BOOK MODAL (delegated)
    ---------------------------------- */
    document.body.addEventListener("click", async (e) => {
      const viewBtn = e.target.closest(".btn-view");
      if (!viewBtn) return;
  
      currentBookId = viewBtn.dataset.id;
      checkoutInProgress = false;
  
      const checkoutBtn = document.getElementById("checkoutBtn");
      checkoutBtn.disabled = true;
      checkoutBtn.textContent = "Loading…";
  
      try {
        const res = await fetch(`/books/${currentBookId}/json`);
        if (!res.ok) throw new Error();
  
        const json = await res.json();
        const b = json.book;
  
        document.getElementById("bookModalTitle").textContent = b.title;
        document.getElementById("bookModalThumb").src = b.thumbnail;
        document.getElementById("bookModalAuthor").textContent = b.author;
        document.getElementById("bookModalCategory").textContent = b.category || "";
        document.getElementById("bookModalIsbn").textContent = b.isbn || "";
  
        document.getElementById("bookModalAvailability").innerHTML =
          b.available_copies > 0
            ? `<span class="badge bg-success">Available (${b.available_copies})</span>`
            : `<span class="badge bg-secondary">Unavailable</span>`;
  
        checkoutBtn.disabled = b.available_copies <= 0;
        checkoutBtn.textContent = "Checkout";
  
        bookModal.show();
      } catch {
        toast("Failed to load book details", "danger");
      }
    });
  
    /* ----------------------------------
       CHECKOUT (delegated – SINGLE FIRE)
    ---------------------------------- */
    document.body.addEventListener("click", async (e) => {
      const checkoutBtn = e.target.closest("#checkoutBtn");
      if (!checkoutBtn) return;
  
      if (!currentBookId || checkoutInProgress) return;
  
      checkoutInProgress = true;
      checkoutBtn.disabled = true;
      checkoutBtn.textContent = "Checking out…";
  
      try {
        const res = await fetch(`/books/api/checkout/${currentBookId}`, {
          method: "POST",
          credentials: "same-origin",
          headers: getCsrfHeaders()
        });
  
        const data = await res.json();
        if (!res.ok) throw new Error(data.message);
  
        toast(data.message, "success");
  
        // update card badge
        const card = document.querySelector(
          `.book-card[data-book-id="${currentBookId}"]`
        );
        if (card) {
          const badge = card.querySelector(".badge");
          if (badge) {
            badge.textContent = `Available (${data.available_copies})`;
            badge.className =
              data.available_copies > 0
                ? "badge bg-success"
                : "badge bg-secondary";
          }
        }
  
        bookModal.hide();
      } catch (err) {
        toast(err.message || "Checkout failed", "danger");
        checkoutBtn.disabled = false;
        checkoutBtn.textContent = "Checkout";
      } finally {
        checkoutInProgress = false;
      }
    });
  
    /* ----------------------------------
       CLEAN MODAL STATE
    ---------------------------------- */
    bookModalEl.addEventListener("hidden.bs.modal", () => {
      currentBookId = null;
      checkoutInProgress = false;
  
      document.body.classList.remove("modal-open");
      document.querySelectorAll(".modal-backdrop").forEach(b => b.remove());
    });
  
  });
  