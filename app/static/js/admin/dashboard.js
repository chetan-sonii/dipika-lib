// static/js/admin/dashboard.js
(function () {
    "use strict";
  
    // -----------------------
    // small helper: centralized fetch wrapper
    // -----------------------
    async function apiRequest(method, url, data = null) {
      const headers = { "Accept": "application/json" };
//      const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
//      if (csrf) headers["X-CSRFToken"] = csrf;
  
      const opts = { method, headers, credentials: "same-origin" };
      if (data) {
        headers["Content-Type"] = "application/json";
        // if data is a FormData-like plain object, send JSON
        opts.body = JSON.stringify(data);
      }
  
      try {
        const res = await fetch(url, opts);
        const contentType = res.headers.get("content-type") || "";
        if (contentType.includes("application/json")) {
          const json = await res.json();
          return { ok: res.ok, status: res.status, json };
        }
        const text = await res.text();
        return { ok: res.ok, status: res.status, text };
      } catch (err) {
        console.error("Network error:", err);
        return { ok: false, status: 0, error: err.message };
      }
    }
  
    // -----------------------
    // DOM helpers
    // -----------------------
    function setText(id, value) {
      const el = document.getElementById(id);
      if (!el) return;
      el.textContent = value;
    }
  
    function formatCurrency(n) {
      // keep simple (₹ and two decimals)
      const num = Number(n) || 0;
      return "₹" + num.toFixed(2);
    }
  
    // -----------------------
    // Refresh functions
    // -----------------------
    async function refreshStats() {
      const resp = await apiRequest("GET", "/admin/api/stats");
      if (!resp.ok) {
        console.warn("refreshStats failed", resp);
        return;
      }
      const s = resp.json;
      setText("stat-total-users", s.total_users);
      setText("stat-active-issues", s.active_issues);
      setText("stat-overdue-issues", s.overdue_issues);
      setText("stat-total-fine", formatCurrency(s.total_fine));
    }
  
    async function refreshRecentIssues() {
      const resp = await apiRequest("GET", "/admin/api/recent-issues");
      if (!resp.ok) {
        console.warn("refreshRecentIssues failed", resp);
        return;
      }
      renderRecentIssues(resp.json || []);
    }
  
    // -----------------------
    // Render recent issues table rows (replaces tbody innerHTML)
    // -----------------------
    function renderRecentIssues(issues) {
      const tbody = document.getElementById("recent-issues-tbody");
      if (!tbody) return;
      // build rows
      const rows = issues.map(issue => {
        const avatar = (issue.user && issue.user[0]) ? issue.user[0].toUpperCase() : "U";
        const statusBadge = issue.returned ? 
          `<span class="badge bg-success-subtle text-success badge-pill-custom">Returned</span>` :
          (issue.fine && issue.fine > 0 ? 
            `<span class="badge bg-danger-subtle text-danger badge-pill-custom">Overdue</span>` :
            `<span class="badge bg-primary-subtle text-primary badge-pill-custom">On Loan</span>`);
  
        const actionBtn = issue.returned ? 
          `<button class="btn btn-sm btn-light disabled rounded-pill px-3">Done</button>` :
          `<a href="/admin/return-book/${issue.id}" class="btn btn-sm btn-outline-success rounded-pill px-3 js-return-book" data-issue-id="${issue.id}" data-action="/admin/api/return-book/${issue.id}">Return</a>`;
  
        return `
          <tr data-issue-id="${issue.id}">
            <td class="ps-4">
              <div class="d-flex align-items-center">
                <div class="avatar-sm me-3 bg-light rounded-circle p-2 text-center" style="width:40px;">
                  ${avatar}
                </div>
                <div>
                  <div class="fw-bold">${escapeHtml(issue.user)}</div>
                  <div class="text-muted small">ID: #${issue.user_id || ""}</div>
                </div>
              </div>
            </td>
            <td><span class="text-dark fw-medium">${escapeHtml(issue.book)}</span></td>
            <td><span class="small">${escapeHtml(issue.due)}</span></td>
            <td>${statusBadge}</td>
            <td class="text-end pe-4">${actionBtn}</td>
          </tr>
        `;
      }).join("");
      tbody.innerHTML = rows;
      bindReturnButtons(); // rebind after replacing innerHTML
    }
  
    // minimal HTML escaper for user/book strings
    function escapeHtml(str) {
      if (str === null || str === undefined) return "";
      return String(str)
        .replace(/&/g, "&amp;")
        .replace(/"/g, "&quot;")
        .replace(/'/g, "&#39;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;");
    }
  
    // -----------------------
    // Bind return buttons using event delegation
    // -----------------------
    function bindReturnButtons() {
      const tbody = document.getElementById("recent-issues-tbody");
      if (!tbody) return;
  
      // remove old handler if present (safe-guard)
      tbody.removeEventListener("click", onTbodyClick);
      tbody.addEventListener("click", onTbodyClick);
    }
  
    async function onTbodyClick(e) {
      const btn = e.target.closest(".js-return-book");
      if (!btn) return;
      e.preventDefault();
  
      const issueId = btn.dataset.issueId;
      const apiUrl = btn.dataset.action || btn.getAttribute("href");
      if (!issueId || !apiUrl) return;
  

  
      // optimistic UI
      btn.classList.add("disabled");
      const prevText = btn.textContent;
      btn.textContent = "Processing...";
  
      const resp = await apiRequest("POST", apiUrl);
      if (!resp.ok) {
        alert((resp.json && resp.json.error) || "Failed to mark returned.");
        btn.classList.remove("disabled");
        btn.textContent = prevText;
        return;
      }
  
      // success: refresh UI
      await Promise.all([refreshStats(), refreshRecentIssues()]);
    }
  
    // -----------------------
    // Issue book form (AJAX), keeps fallback intact
    // -----------------------
    function bindIssueForm() {
      const form = document.getElementById("issueBookForm");
      if (!form) return;
  
      form.addEventListener("submit", async function (ev) {
        ev.preventDefault();
        const submitBtn = form.querySelector("button[type='submit']");
        const originalText = submitBtn ? submitBtn.textContent : null;
        if (submitBtn) {
          submitBtn.disabled = true;
          submitBtn.textContent = "Issuing...";
        }
  
        // build payload from form fields
        const formData = new FormData(form);
        const payload = {};
        for (const [k, v] of formData.entries()) payload[k] = v;
  
        // prefer API endpoint; fall back to form action if user didn't create API
        const apiAction = "/admin/api/issue-book";
        const resp = await apiRequest("POST", apiAction, payload);
  
        if (!resp.ok) {
          // server returned non-OK; show message if present, else fallback submit to server
          const err = resp.json?.error || null;
          if (err) {
            alert(err);
          } else {
            // if backend API not available, do regular form submit as fallback
            form.submit();
            return;
          }
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = originalText;
          }
          return;
        }
  
        // success: close modal, clear form, update UI
        const modalEl = document.getElementById("issueBookModal");
        try {
          const bsModal = bootstrap.Modal.getInstance(modalEl) || new bootstrap.Modal(modalEl);
          bsModal.hide();
        } catch (ex) { /* ignore */ }
  
        form.reset();
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = originalText;
        }
  
        await Promise.all([refreshStats(), refreshRecentIssues()]);
      });
    }
  
    // -----------------------
    // Auto-poll to keep dashboard fresh (optional)
    // -----------------------
    let pollIntervalId = null;
    function startPolling(intervalMs = 30000) {
      if (pollIntervalId) clearInterval(pollIntervalId);
      pollIntervalId = setInterval(() => {
        refreshStats();
        refreshRecentIssues();
      }, intervalMs);
    }
  
    // -----------------------
    // Init
    // -----------------------
    function init() {
      refreshStats();
      refreshRecentIssues();
      bindIssueForm();
      bindReturnButtons();
      startPolling(30 * 1000); // every 30s
    }
  
    document.addEventListener("DOMContentLoaded", init);
  
    // expose small API for debugging/testing
    window.AdminDashboard = {
      refreshStats,
      refreshRecentIssues,
      startPolling,
      stopPolling: () => { if (pollIntervalId) clearInterval(pollIntervalId); pollIntervalId = null; }
    };
  })();
  