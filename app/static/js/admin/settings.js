// static/js/admin/settings.js
document.addEventListener("DOMContentLoaded", () => {
    const form = document.getElementById("settingsForm");
    const saveBtn = document.getElementById("saveSettingsBtn");
    const resetBtn = document.getElementById("resetDefaultsBtn");
    const previewBtn = document.getElementById("previewRulesBtn");
    const exportBtn = document.getElementById("exportJsonBtn");
  
    const summaryMaxBooks = document.getElementById("summaryMaxBooks");
    const summaryLoanDays = document.getElementById("summaryLoanDays");
    const summaryGraceDays = document.getElementById("summaryGraceDays");
    const summaryFine = document.getElementById("summaryFine");
  
    function readFormValues() {
      const max_books = Number(document.getElementById("max_books").value || 0);
      const loan_days = Number(document.getElementById("loan_days").value || 0);
      const grace_days = Number(document.getElementById("grace_days").value || 0);
      const fine_per_day = Number(document.getElementById("fine_per_day").value || 0);
      return { max_books, loan_days, grace_days, fine_per_day };
    }
  
    function updateSummaryUI(values) {
      summaryMaxBooks.textContent = values.max_books;
      summaryLoanDays.textContent = values.loan_days;
      summaryGraceDays.textContent = values.grace_days;
      summaryFine.textContent = values.fine_per_day;
    }
  
    async function saveSettings() {
      const vals = readFormValues();
      // basic validation
      if (vals.loan_days <= 0) {
        alert("Loan days must be greater than 0");
        return;
      }
      saveBtn.disabled = true;
      saveBtn.textContent = "Saving...";
  
      try {
        const body = {
          loan_rules: {
            max_books_per_user: vals.max_books,
            loan_days: vals.loan_days,
            grace_days: vals.grace_days,
            fine_per_day: vals.fine_per_day
          }
        };
        const res = await fetch("/admin/api/settings", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(body)
        });
        const j = await res.json();
        if (!res.ok) throw new Error(j.message || "Save failed");
        // update summary
        updateSummaryUI({ max_books: vals.max_books, loan_days: vals.loan_days, grace_days: vals.grace_days, fine_per_day: vals.fine_per_day });
        // small success UX
        saveBtn.textContent = "Saved";
        setTimeout(()=> saveBtn.textContent = "Save", 1200);
      } catch (err) {
        console.error(err);
        alert(err.message || "Server error while saving");
        saveBtn.textContent = "Save";
      } finally {
        saveBtn.disabled = false;
      }
    }
  
    saveBtn.addEventListener("click", (ev) => {
      ev.preventDefault();
      saveSettings();
    });
  
    // Reset to defaults: confirm + API POST
    resetBtn.addEventListener("click", async () => {
      if (!confirm("Reset library rules to safe defaults? This cannot be undone.")) return;
      resetBtn.disabled = true;
      resetBtn.textContent = "Resetting...";
      try {
        const res = await fetch("/admin/api/settings/reset", { method: "POST" });
        const j = await res.json();
        if (!res.ok) throw new Error(j.message || "Reset failed");
        // populate form with returned config
        const cfg = j.config.loan_rules;
        document.getElementById("max_books").value = cfg.max_books_per_user;
        document.getElementById("loan_days").value = cfg.loan_days;
        document.getElementById("grace_days").value = cfg.grace_days;
        document.getElementById("fine_per_day").value = cfg.fine_per_day;
        updateSummaryUI({ max_books: cfg.max_books_per_user, loan_days: cfg.loan_days, grace_days: cfg.grace_days, fine_per_day: cfg.fine_per_day });
        alert("Reset to defaults successful.");
      } catch (err) {
        console.error(err);
        alert(err.message || "Server error while resetting");
      } finally {
        resetBtn.disabled = false;
        resetBtn.textContent = "Reset to Defaults";
      }
    });
  
    // preview changes (updates right summary only)
    previewBtn.addEventListener("click", (ev) => {
      ev.preventDefault();
      const vals = readFormValues();
      updateSummaryUI({ max_books: vals.max_books, loan_days: vals.loan_days, grace_days: vals.grace_days, fine_per_day: vals.fine_per_day });
    });
  
    // export JSON of current form values
    exportBtn.addEventListener("click", (ev) => {
      ev.preventDefault();
      const vals = readFormValues();
      const payload = {
        loan_rules: {
          max_books_per_user: vals.max_books,
          loan_days: vals.loan_days,
          grace_days: vals.grace_days,
          fine_per_day: vals.fine_per_day
        }
      };
      const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `library_settings_${new Date().toISOString().slice(0,10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
    });
  
    // initialise summary (read values already in the DOM)
    updateSummaryUI({
      max_books: Number(document.getElementById("max_books").value || 0),
      loan_days: Number(document.getElementById("loan_days").value || 0),
      grace_days: Number(document.getElementById("grace_days").value || 0),
      fine_per_day: Number(document.getElementById("fine_per_day").value || 0)
    });
  });
  