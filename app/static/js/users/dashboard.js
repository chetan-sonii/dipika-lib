// static/js/users/dashboard.js
// Single-file, idempotent dashboard script.
// Safe to include — it will run initialization only once.
console.log("dashboard.js Loaded");
if (!window.__users_dashboard_initialized) {
  window.__users_dashboard_initialized = true;

  document.addEventListener("DOMContentLoaded", function () {
    const actionStripEl = document.getElementById("actionStrip");
    const editModalEl = document.getElementById("editProfileModal");
    const editForm = document.getElementById("editProfileForm");
    const confirmModalEl = document.getElementById("confirmModal");
    const confirmOk = document.getElementById("confirmOk");

    // create modal instances once and reuse
    const editModalInstance = editModalEl ? new bootstrap.Modal(editModalEl) : null;
    const confirmModalInstance = confirmModalEl ? new bootstrap.Modal(confirmModalEl) : null;

    // Toast helper (uses base.html .toast-container)
    function showToast(message, type = "success") {
      const container = document.querySelector(".toast-container") ||
                        (() => {
                          const c = document.createElement("div");
                          c.className = "toast-container position-fixed top-0 end-0 p-3";
                          document.body.appendChild(c);
                          return c;
                        })();

      const toastEl = document.createElement("div");
      toastEl.className = `toast align-items-center text-bg-${type} border-0 mb-2`;
      toastEl.setAttribute("role", "alert");
      toastEl.innerHTML = `<div class="d-flex"><div class="toast-body">${message}</div>
        <button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>`;
      container.appendChild(toastEl);
      const t = new bootstrap.Toast(toastEl, { delay: 3000 });
      t.show();
      // remove from DOM after hidden
      toastEl.addEventListener("hidden.bs.toast", () => toastEl.remove());
    }

    // Helper: remove modal backdrop if any remains (fixes stuck overlay)
    function ensureBackdropCleared() {
      // Remove stray backdrop elements and body classes if present
      const backdrops = document.querySelectorAll(".modal-backdrop");
      backdrops.forEach(b => b.remove());
      document.body.classList.remove("modal-open");
    }

    // Build action strip (reads first row in the Upcoming table)
    function buildActionStrip() {
      if (!actionStripEl) return;
      const rows = document.querySelectorAll("table tbody tr[id^='issue-']");
      if (!rows || rows.length === 0) {
        actionStripEl.innerHTML = `<div class="action-strip">
          <div class="left"><div class="fw-semibold">No immediate actions</div>
          <div class="small text-muted">All good — no returns due soon</div></div>
          <div class="right"><a href="/users/my-books" class="btn btn-sm btn-outline-primary">My Books</a></div>
        </div>`;
        return;
      }

      // find overdue first, else first row
      let candidate = null;
      for (const r of rows) {
        const daysText = r.querySelector("td:nth-child(4)")?.innerText || "";
        if (/Overdue/i.test(daysText)) { candidate = r; break; }
      }
      if (!candidate) candidate = rows[0];

      const title = candidate.querySelector("td:nth-child(1)")?.innerText.trim() || "Book";
      const due = candidate.querySelector("td:nth-child(3)")?.innerText.trim() || "";
      const daysText = candidate.querySelector("td:nth-child(4)")?.innerText.trim() || "";
      const id = candidate.id.replace("issue-","");

      let severity = "ok";
      if (/Overdue/i.test(daysText)) severity = "overdue";
      else if (/Due in|Due soon/i.test(daysText) || /\d+d/.test(daysText)) severity = "soon";

      let html = "";
      if (severity === "overdue") {
        html = `<div class="action-strip">
          <div class="left"><div class="badge-important">Overdue</div>
            <div style="margin-left:10px"><div class="fw-semibold">${escapeHtml(title)}</div>
            <div class="small text-muted">Due ${escapeHtml(due)}</div></div></div>
          <div class="right">
            <button class="btn btn-sm btn-danger me-2" data-action="return" data-id="${id}">Return now</button>
            <button class="btn btn-sm btn-outline-primary" data-action="renew" data-id="${id}">Renew</button>
          </div></div>`;
      } else if (severity === "soon") {
        html = `<div class="action-strip">
          <div class="left"><div class="badge-warning">Due soon</div>
            <div style="margin-left:10px"><div class="fw-semibold">${escapeHtml(title)}</div>
            <div class="small text-muted">Due ${escapeHtml(due)}</div></div></div>
          <div class="right">
            <button class="btn btn-sm btn-outline-secondary me-2" data-action="renew" data-id="${id}">Renew</button>
            <button class="btn btn-sm btn-outline-primary" data-action="return" data-id="${id}">Return</button>
          </div></div>`;
      } else {
        html = `<div class="action-strip"><div class="left"><div class="fw-semibold">No immediate actions</div>
          <div class="small text-muted">Nothing urgent</div></div>
          <div class="right"><a href="/users/my-books" class="btn btn-sm btn-outline-primary">My Books</a></div></div>`;
      }
      actionStripEl.innerHTML = html;
    }

    // Escape helper for text in HTML (avoid XSS)
    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, function(m){ return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]); });
    }

    // Delegated click listener for return/renew
    document.body.addEventListener("click", function (e) {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-action");
      const id = btn.getAttribute("data-id");
      if (action === "return") confirmAndPerform("Return this book now?", () => performReturn(id));
      if (action === "renew") confirmAndPerform("Renew this book (extend due date)?", () => performRenew(id));
    });

    function confirmAndPerform(text, fn) {
      if (!confirmModalInstance) {
        if (confirm(text)) fn();
        return;
      }
      // set text
      document.getElementById("confirmText").textContent = text;
      // detach previous handler to avoid duplicates
      confirmOk.replaceWith(confirmOk.cloneNode(true));
      const newOk = document.getElementById("confirmOk");
      newOk.addEventListener("click", function () { fn(); confirmModalInstance.hide(); });
      confirmModalInstance.show();
    }

    // API calls
    function performReturn(issueId) {
      fetch(`/users/api/return/${issueId}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      })
      .then(r => r.json())
      .then(json => {
        if (json.success) {
          showToast(json.message || "Returned", "success");
          const row = document.getElementById(`issue-${issueId}`);
          if (row) row.remove();
          setTimeout(buildActionStrip, 200);
        } else {
          showToast(json.message || "Failed", "danger");
        }
      })
      .catch(() => showToast("Network error", "danger"));
    }

    function performRenew(issueId) {
      fetch(`/users/api/renew/${issueId}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      })
      .then(r => r.json())
      .then(json => {
        if (json.success) {
          showToast(json.message || "Renewed", "success");
          // you may prefer to refresh the page/fragment — we'll reload after a short delay
          setTimeout(() => location.reload(), 600);
        } else {
          showToast(json.message || "Failed to renew", "danger");
        }
      })
      .catch(() => showToast("Network error", "danger"));
    }

    // Edit profile: open modal (single instance)
    document.getElementById("openEditProfile")?.addEventListener("click", () => {
      if (editModalInstance) editModalInstance.show();
    });

    // Handle profile form submit (multipart) — disable submit to prevent double submit
    if (editForm) {
      editForm.addEventListener("submit", function (e) {
        e.preventDefault();

        const submitBtn = editForm.querySelector('[type="submit"]');
        if (submitBtn && submitBtn.disabled) return; // already submitting
        if (submitBtn) submitBtn.disabled = true;

        const fd = new FormData(editForm);

        fetch("/users/api/update-profile", {
          method: "POST",
          credentials: "same-origin",
          body: fd
        })
        .then(r => r.json())
        .then(json => {
          if (json.success) {
            showToast(json.message || "Profile updated", "success");
            // update avatar if provided by response
            if (json.avatar_url) {
              const img = document.getElementById("profileAvatar");
              if (img) img.src = json.avatar_url + "?v=" + Date.now();
            }
            // update navbar small name (if present)
            const newName = editForm.querySelector('[name="name"]')?.value;
            if (newName) {
              document.querySelectorAll(".navbar .text-muted.small").forEach(el => el.textContent = newName);
            }
            // hide modal cleanly
            if (editModalInstance) {
              editModalInstance.hide();
              // ensure no stray backdrop remains
              setTimeout(ensureBackdropCleared, 200);
            }
          } else {
            showToast(json.message || "Save failed", "danger");
          }
          if (submitBtn) submitBtn.disabled = false;
        })
        .catch(() => {
          showToast("Network error", "danger");
          if (submitBtn) submitBtn.disabled = false;
        });
      });
    }

    // Run initial build of action strip
    try { buildActionStrip(); } catch (err) { /* ignore */ }
  });
}
