// static/js/admin/issues.js
document.addEventListener("DOMContentLoaded", () => {
    const issuesTbody = document.getElementById("issuesTbody");
    const issueSearch = document.getElementById("issueSearch");
    const statusFilter = document.getElementById("statusFilter");
    const refreshBtn = document.getElementById("refreshIssuesBtn");
    const issuesCount = document.getElementById("issuesCount");
  
    const detailsModalEl = document.getElementById("issueDetailsModal");
    const detailsModal = detailsModalEl ? new bootstrap.Modal(detailsModalEl) : null;
    const detailsContent = document.getElementById("issueDetailsContent");
  
    const confirmModalEl = document.getElementById("issueConfirmModal");
    const confirmModal = confirmModalEl ? new bootstrap.Modal(confirmModalEl) : null;
    const confirmTitle = document.getElementById("issueConfirmTitle");
    const confirmBody = document.getElementById("issueConfirmBody");
    const confirmActionBtn = document.getElementById("issueConfirmAction");
  
    let currentIssues = [];
    let pendingAction = null; // {type:'return'|'renew'|'delete', id:...}
  
    function fmtDateISO(iso) {
      if (!iso) return "—";
      const d = new Date(iso);
      return d.toLocaleString();
    }
  
    function setCountText(n) {
      if (issuesCount) issuesCount.textContent = `${n} result${n === 1 ? "" : "s"}`;
    }
  
    function renderRow(i, issue) {
      const tr = document.createElement("tr");
      tr.dataset.id = issue.id;
  
      const idxTd = `<td class="small-muted">${i + 1}</td>`;
      const memberTd = `<td>
        <div class="fw-semibold">${escapeHtml(issue.user.name)}</div>
        <div class="small-muted">${escapeHtml(issue.user.email)}</div>
      </td>`;
  
      const bookTd = `<td>
        <div class="fw-semibold">${escapeHtml(issue.book.title)}</div>
        <div class="small-muted">#${issue.book.id || "—"}</div>
      </td>`;
  
      const issuedTd = `<td class="small-muted">${fmtDateISO(issue.issued_at)}</td>`;
      const dueTd = `<td class="${issue.overdue ? "text-danger fw-semibold" : "small-muted"}">${fmtDateISO(issue.due_date)}</td>`;
  
      let statusHtml = "";
      if (issue.returned) {
        statusHtml = `<span class="badge-issue-returned badge">Returned</span>`;
      } else if (issue.overdue) {
        statusHtml = `<span class="badge-issue-overdue badge">Overdue</span>`;
      } else {
        statusHtml = `<span class="badge-issue-onloan badge">On loan</span>`;
      }
  
      const actionsTd = document.createElement("td");
      actionsTd.className = "text-end";
  
      const btnGroup = document.createElement("div");
      btnGroup.className = "d-flex justify-content-end gap-2";
  
      // Details
      const detailsBtn = document.createElement("button");
      detailsBtn.className = "btn btn-sm btn-outline-primary issue-action-btn";
      detailsBtn.textContent = "Details";
      detailsBtn.onclick = () => openDetails(issue.id);
  
      btnGroup.appendChild(detailsBtn);
  
      if (!issue.returned) {
        const returnBtn = document.createElement("button");
        returnBtn.className = "btn btn-sm btn-success issue-action-btn";
        returnBtn.textContent = "Return";
        returnBtn.onclick = () => confirmAction("return", issue.id, `Mark issue #${issue.id} as returned?`);
        btnGroup.appendChild(returnBtn);
  
        const renewBtn = document.createElement("button");
        renewBtn.className = "btn btn-sm btn-outline-secondary issue-action-btn";
        renewBtn.textContent = "Renew";
        renewBtn.onclick = () => confirmAction("renew", issue.id, `Extend due date for issue #${issue.id}?`);
        btnGroup.appendChild(renewBtn);
      } else {
        // allow delete if returned
        const delBtn = document.createElement("button");
        delBtn.className = "btn btn-sm btn-danger issue-action-btn";
        delBtn.textContent = "Delete";
        delBtn.onclick = () => confirmAction("delete", issue.id, `Delete the returned issue #${issue.id}? This removes it from history.`);
        btnGroup.appendChild(delBtn);
      }
  
      actionsTd.appendChild(btnGroup);
  
      tr.innerHTML = idxTd + memberTd + bookTd + issuedTd + dueTd + `<td>${statusHtml}${issue.fine ? ' <div class="small-muted">Fine: ₹' + (issue.fine||0).toFixed(2) + '</div>' : ''}</td>`;
      tr.appendChild(actionsTd);
  
      return tr;
    }
  
    function escapeHtml(s) {
      return (s||"").toString().replace(/[&<"'>]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    }
  
    // fetch list
    async function fetchIssues() {
      issuesTbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">Loading…</td></tr>`;
      try {
        const res = await fetch("/admin/api/issues");
        if (!res.ok) throw new Error("Failed to fetch issues");
        const data = await res.json();
        currentIssues = data;
        renderIssues(data);
      } catch (err) {
        console.error(err);
        issuesTbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-danger">Failed to load issues</td></tr>`;
        setCountText(0);
      }
    }
  
    function renderIssues(list) {
      // apply filters/search then render
      const q = (issueSearch.value || "").toLowerCase().trim();
      const status = (statusFilter.value || "all");
  
      const filtered = list.filter(i => {
        const combined = `${i.user.name} ${i.user.email} ${i.book.title} ${i.id}`.toLowerCase();
        if (q && !combined.includes(q)) return false;
        if (status === "on_loan" && (i.returned || i.overdue)) return false;
        if (status === "overdue" && !i.overdue) return false;
        if (status === "returned" && !i.returned) return false;
        return true;
      });
  
      issuesTbody.innerHTML = "";
      if (filtered.length === 0) {
        issuesTbody.innerHTML = `<tr><td colspan="7" class="text-center py-4 text-muted">No issues found</td></tr>`;
        setCountText(0);
        return;
      }
  
      const frag = document.createDocumentFragment();
      filtered.forEach((issue, idx) => {
        const tr = renderRow(idx, issue);
        frag.appendChild(tr);
      });
      issuesTbody.appendChild(frag);
      setCountText(filtered.length);
    }
  
    // details modal
    async function openDetails(id) {
      try {
        const res = await fetch(`/admin/api/issues`);
        if (!res.ok) throw new Error("Failed to fetch");
        const list = await res.json();
        const issue = list.find(x => x.id === Number(id));
        if (!issue) throw new Error("Issue not found");
  
        const html = `
          <div class="modal-header">
            <h5 class="modal-title">Issue #${issue.id} — ${escapeHtml(issue.book.title)}</h5>
            <button class="btn-close" data-bs-dismiss="modal"></button>
          </div>
          <div class="modal-body">
            <div class="row g-3">
              <div class="col-md-6">
                <h6>Member</h6>
                <div>${escapeHtml(issue.user.name)}<div class="small-muted">${escapeHtml(issue.user.email)}</div></div>
              </div>
              <div class="col-md-6">
                <h6>Book</h6>
                <div>${escapeHtml(issue.book.title)}</div>
              </div>
              <div class="col-md-4 mt-3">
                <strong>Issued</strong><div class="small-muted">${fmtDateISO(issue.issued_at)}</div>
              </div>
              <div class="col-md-4 mt-3">
                <strong>Due</strong><div class="${issue.overdue ? 'text-danger' : 'small-muted'}">${fmtDateISO(issue.due_date)}</div>
              </div>
              <div class="col-md-4 mt-3">
                <strong>Fine</strong><div class="small-muted">₹${(issue.fine||0).toFixed(2)}</div>
              </div>
              <div class="col-12 mt-3">
                <strong>Status:</strong> ${issue.returned ? '<span class="badge-issue-returned badge">Returned</span>' : (issue.overdue ? '<span class="badge-issue-overdue badge">Overdue</span>' : '<span class="badge-issue-onloan badge">On loan</span>')}
              </div>
            </div>
          </div>
          <div class="modal-footer">
            <button class="btn btn-link" data-bs-dismiss="modal">Close</button>
            ${issue.returned ? `<button class="btn btn-danger js-delete" data-id="${issue.id}">Delete</button>` : `<button class="btn btn-success js-return" data-id="${issue.id}">Return</button><button class="btn btn-outline-secondary js-renew" data-id="${issue.id}">Renew</button>`}
          </div>
        `;
        detailsContent.innerHTML = html;
        detailsModal.show();
  
        // bind inside-modal buttons
        detailsContent.querySelectorAll(".js-return").forEach(b => b.onclick = () => {
          detailsModal.hide();
          confirmAction("return", b.dataset.id, `Mark issue #${b.dataset.id} as returned?`);
        });
        detailsContent.querySelectorAll(".js-renew").forEach(b => b.onclick = () => {
          detailsModal.hide();
          confirmAction("renew", b.dataset.id, `Extend due date for issue #${b.dataset.id}?`);
        });
        detailsContent.querySelectorAll(".js-delete").forEach(b => b.onclick = () => {
          detailsModal.hide();
          confirmAction("delete", b.dataset.id, `Delete returned issue #${b.dataset.id}?`);
        });
  
      } catch (err) {
        console.error(err);
        alert("Failed to open details.");
      }
    }
  
    // confirm flows
    function confirmAction(type, id, message) {
      pendingAction = { type, id: Number(id) };
      confirmTitle.textContent = type === "return" ? "Confirm Return" : (type === "renew" ? "Confirm Renew" : "Confirm Delete");
      confirmBody.innerHTML = `<p>${escapeHtml(message)}</p>`;
      confirmActionBtn.textContent = type === "delete" ? "Delete" : "Confirm";
      confirmActionBtn.className = type === "delete" ? "btn btn-danger" : "btn btn-primary";
      if (confirmModal) confirmModal.show();
    }
  
    confirmActionBtn.addEventListener("click", async () => {
      if (!pendingAction) return;
      const { type, id } = pendingAction;
      confirmActionBtn.disabled = true;
  
      try {
        let res, body;
        if (type === "return") {
          res = await fetch(`/admin/api/issues/${id}/return`, { method: "POST" });
          body = await res.json();
        } else if (type === "renew") {
          res = await fetch(`/admin/api/issues/${id}/renew`, { method: "POST" });
          body = await res.json();
        } else if (type === "delete") {
          res = await fetch(`/admin/api/issues/${id}`, { method: "DELETE" });
          body = await res.json();
        }
  
        if (!res.ok) {
          alert(body && body.message ? body.message : "Server error");
        } else {
          // success: refresh list
          if (confirmModal) confirmModal.hide();
          await fetchIssues();
        }
      } catch (err) {
        console.error(err);
        alert("Server error");
      } finally {
        confirmActionBtn.disabled = false;
        pendingAction = null;
      }
    });
  
    // wire up filters / refresh
    if (issueSearch) issueSearch.addEventListener("input", () => renderIssues(currentIssues));
    if (statusFilter) statusFilter.addEventListener("change", () => renderIssues(currentIssues));
    if (refreshBtn) refreshBtn.addEventListener("click", () => fetchIssues());
  
    // optional CSV export
    const exportBtn = document.getElementById("exportCsv");
    if (exportBtn) {
      exportBtn.addEventListener("click", () => {
        // build CSV from currentIssues (filtered)
        const rows = [];
        rows.push(["IssueID","User","UserEmail","Book","IssuedAt","DueDate","Returned","Fine"]);
        currentIssues.forEach(i => {
          rows.push([i.id, i.user.name, i.user.email, i.book.title, i.issued_at, i.due_date, i.returned ? "yes":"no", (i.fine||0).toFixed(2)]);
        });
        const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g,'""')}"`).join(",")).join("\n");
        const blob = new Blob([csv], {type: "text/csv;charset=utf-8;"});
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `issues_export_${new Date().toISOString().slice(0,10)}.csv`;
        a.click();
        URL.revokeObjectURL(url);
      });
    }
  
    // initial load
    fetchIssues();
  });
  