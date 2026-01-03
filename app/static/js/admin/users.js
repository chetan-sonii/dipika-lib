document.addEventListener("DOMContentLoaded", () => {
    const searchInput = document.getElementById("userSearch");
    const roleFilter = document.getElementById("roleFilter");
    const statusFilter = document.getElementById("statusFilter");
    const rows = document.querySelectorAll("#usersTable tr");
  
    function filterUsers() {
      const search = searchInput.value.toLowerCase();
      const role = roleFilter.value;
      const status = statusFilter.value;
  
      rows.forEach(row => {
        const name = row.dataset.name;
        const email = row.dataset.email;
        const rowRole = row.dataset.role;
        const rowStatus = row.dataset.status;
  
        const matchesSearch =
          name.includes(search) || email.includes(search);
  
        const matchesRole =
          role === "all" || rowRole === role;
  
        const matchesStatus =
          status === "all" || rowStatus === status;
  
        row.style.display =
          matchesSearch && matchesRole && matchesStatus ? "" : "none";
      });
    }
  
    searchInput.addEventListener("input", filterUsers);
    roleFilter.addEventListener("change", filterUsers);
    statusFilter.addEventListener("change", filterUsers);
  });
  
  document.addEventListener("click", async (e) => {
    const btn = e.target.closest(".js-toggle-user");
    if (!btn) return;
  
    const url = btn.dataset.url;
    const row = btn.closest("tr");
  
    btn.disabled = true;
    const originalText = btn.textContent;
    btn.textContent = "Processing...";
  
    try {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "Accept": "application/json",
//          "X-CSRFToken": document
//            .querySelector("meta[name='csrf-token']")?.content
        }
      });
  
      const data = await res.json();
  
      if (!res.ok || !data.success) {
        alert(data.message || "Failed to update user");
        btn.disabled = false;
        btn.textContent = originalText;
        return;
      }
  
      // UPDATE STATUS BADGE
      const statusCell = row.querySelector(".status-active, .status-blocked");
      statusCell.textContent = data.status_text;
      statusCell.className = "badge " +
        (data.is_active ? "status-active" : "status-blocked");
  
      // UPDATE BUTTON TEXT
      btn.textContent = data.action_text;
      btn.classList.toggle("btn-outline-danger", data.is_active);
      btn.classList.toggle("btn-outline-success", !data.is_active);
  
      // UPDATE ROW DATA (for filters)
      row.dataset.status = data.is_active ? "active" : "blocked";
  
      // nice feedback animation
      row.classList.add("animate__animated", "animate__flash");
      setTimeout(() => row.classList.remove("animate__flash"), 800);
  
    } catch (err) {
      console.error(err);
      alert("Server error");
      btn.textContent = originalText;
    }
  
    btn.disabled = false;
  });
  