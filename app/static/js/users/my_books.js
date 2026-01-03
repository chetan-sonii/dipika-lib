console.log("my_books.js loaded");
// static/js/users/my_books.js
document.addEventListener("DOMContentLoaded", function () {
    const confirmModalEl = document.getElementById("confirmModalLocal");
    const confirmModal = confirmModalEl ? new bootstrap.Modal(confirmModalEl) : null;
    const confirmOk = document.getElementById("confirmOkLocal");
    let pendingAction = null;
  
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
  
    // helpers to update counts on the left
    function updateCounts(delta) {
      // delta: { total:0, active: -1, overdue:-1, returned:+1, fine: "0.00"}
      function addInt(id, v) {
        const el = document.getElementById(id);
        if (!el) return;
        const n = parseInt(el.textContent || "0", 10);
        el.textContent = Math.max(0, n + v);
      }
      if (!delta) return;
      if (delta.total) addInt("countTotal", delta.total);
      if (delta.active) addInt("countActive", delta.active);
      if (delta.overdue) addInt("countOverdue", delta.overdue);
      if (delta.returned) addInt("countReturned", delta.returned);
      if (typeof delta.fine !== "undefined") {
        const fineEl = document.getElementById("countFine");
        if (fineEl) fineEl.textContent = delta.fine;
      }
    }
  
    // click delegation for renew/return buttons
    document.body.addEventListener("click", function (e) {
      const btn = e.target.closest("[data-action]");
      if (!btn) return;
      const action = btn.getAttribute("data-action");
      const id = btn.getAttribute("data-id");
      if (action === "return") {
        openConfirm("Return this book now?", () => doReturn(id));
      } else if (action === "renew") {
        openConfirm("Renew this book (extend due date)?", () => doRenew(id));
      }
    });
  
    function openConfirm(text, cb) {
      if (!confirmModal) {
        if (confirm(text)) cb();
        return;
      }
      document.getElementById("confirmTextLocal").textContent = text;
      // replace handler to avoid duplicates
      confirmOk.replaceWith(confirmOk.cloneNode(true));
      const newOk = document.getElementById("confirmOkLocal");
      newOk.addEventListener("click", function () { cb(); confirmModal.hide(); });
      confirmModal.show();
    }
  
    function doReturn(issueId) {
      fetch(`/users/api/return/${issueId}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      })
      .then(r => r.json())
      .then(json => {
        if (!json.success) {
          toast(json.message || "Failed to return", "danger");
          return;
        }
        toast(json.message || "Returned", "success");
        // Move row -> returned table
        const row = document.getElementById(`issue-${issueId}`);
        if (row) {
          // build returned row
          const title = row.querySelector(".book-title")?.innerText || "";
          const issued = row.cells[1]?.innerText || "";
          const returned_at = json.returned_at ? (new Date(json.returned_at)).toLocaleDateString() : (new Date()).toLocaleDateString();
          const fine = json.fine || "0.00";
  
          // remove current row
          const parentTbody = row.parentElement;
          row.remove();
  
          // find returned tbody
          const returnedTbody = document.querySelector("#tblReturned tbody");
          if (returnedTbody) {
            const tr = document.createElement("tr");
            tr.id = `issue-${issueId}`;
            tr.dataset.issueId = issueId;
            tr.innerHTML = `<td class="book-title">${escapeHtml(title)}</td>
                            <td>${escapeHtml(issued)}</td>
                            <td>${escapeHtml(returned_at)}</td>
                            <td>₹${escapeHtml(Number(fine).toFixed(2))}</td>`;
            returnedTbody.prepend(tr);
          }
  
          // update counts heuristically
          // If row was in overdue table initially, decrement overdue else decrement active
          const wasInOverdue = document.querySelector(`#tblOverdue #issue-${issueId}`) !== null;
          updateCounts({ active: -1, returned: 1, overdue: wasInOverdue ? -1 : 0 });
        }
      })
      .catch(()=> toast("Network error", "danger"));
    }
  
    function doRenew(issueId) {
      fetch(`/users/api/renew/${issueId}`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({})
      })
      .then(r => r.json())
      .then(json => {
        if (!json.success) {
          toast(json.message || "Failed to renew", "danger");
          return;
        }
        toast(json.message || "Renewed", "success");
        // update due cell and days left cell
        const row = document.getElementById(`issue-${issueId}`);
        if (row) {
          const newDueIso = json.new_due;
          const newDueDate = new Date(newDueIso);
          row.querySelector(".due-cell").textContent = newDueDate.toLocaleDateString();
          // recompute days left
          const now = new Date();
          const diffDays = Math.ceil((newDueDate - now) / (1000*60*60*24));
          const daysCell = row.querySelector(".days-cell");
          if (diffDays < 0) daysCell.innerHTML = `<span class="text-danger">Overdue by ${Math.abs(diffDays)}d</span>`;
          else if (diffDays <= 2) daysCell.innerHTML = `<span class="text-warning">Due in ${diffDays}d</span>`;
          else daysCell.innerHTML = `<span class="text-muted">${diffDays}d</span>`;
        }
      })
      .catch(()=> toast("Network error", "danger"));
    }
  
    // small HTML escape
    function escapeHtml(s) {
      return String(s).replace(/[&<>"']/g, function(m){ return ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[m]); });
    }
  
  });
  