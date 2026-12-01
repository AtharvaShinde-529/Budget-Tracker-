
const state = { categories: [], currentPage: "dashboard", allRows: [], pageNum: 1, pageSize: 15 };
let categoryChart = null;

function rupeesFromPaise(p) { return "₹" + (p / 100).toLocaleString("en-IN", { maximumFractionDigits: 2 }); }
function paiseFromRupees(r) { return Math.round(parseFloat(r) * 100); }
function fmtDate(iso) { return new Date(iso + "T00:00:00").toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" }); }

function toast(msg, kind = "success") {
  const el = document.getElementById("toast");
  if (!el) return;
  el.textContent = msg; el.className = `toast ${kind}`; el.classList.remove("hidden");
  setTimeout(() => el.classList.add("hidden"), 3000);
}

function showPage(name) {
  state.currentPage = name;
  document.querySelectorAll(".page").forEach(p => p.classList.add("hidden"));
  const el = document.getElementById(name);
  if (el) el.classList.remove("hidden");
  
  document.querySelectorAll(".nav-item").forEach(b => b.classList.toggle("active", b.dataset.page === name));
  
  const titles = { dashboard: "Dashboard", expenses: "Expenses", analytics: "Analytics", optimiser: "Optimiser" };
  document.getElementById("page-title").textContent = titles[name] || name;

  if (name === "dashboard") loadDashboard();
  if (name === "expenses") loadExpenses();
  if (name === "analytics") loadAnalytics();
  if (name === "optimiser") loadOptimiser();
}

async function loadDashboard() {
  try {
    const _u = JSON.parse(localStorage.getItem('bt_user') || '{}');
    const progress = await fetch(`/analytics/budget-progress?user_id=${_u.id || ''}&role=${_u.role || 'user'}`).then(r => r.json());
    const progHtml = progress.map(p => `
      <div style="margin-bottom:12px">
        <div style="display:flex;justify-content:space-between;font-size:12px;margin-bottom:4px">
          <span><strong>${p.category}</strong> (${rupeesFromPaise(p.spent_paise)} / ${rupeesFromPaise(p.limit_paise)})</span>
          <span style="color:${p.over_budget ? 'var(--danger)' : 'var(--text-dim)'}">${p.percent}%</span>
        </div>
        <div style="width:100%;background:var(--surface-2);border-radius:4px;height:8px">
          <div style="width:${p.percent}%;background:${p.over_budget ? 'var(--danger)' : p.color};height:8px;border-radius:4px"></div>
        </div>
      </div>
    `).join("");
    const bpc = document.getElementById("budget-progress-container"); if (bpc) bpc.innerHTML = progHtml;

    const { rows } = await API.listExpenses("date", "desc", "merge_sort");
    state.allRows = rows;

    const now = new Date();
    const thisMonth = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0");
    const monthRows = rows.filter(r => r.date.startsWith(thisMonth));
    const monthTotal = monthRows.reduce((s, r) => s + r.amount_paise, 0);
    
    const sm = document.getElementById("stat-month"); if (sm) sm.textContent = rupeesFromPaise(monthTotal);
    const sms = document.getElementById("stat-month-sub"); if (sms) sms.textContent = `${monthRows.length} expenses this month`;
    const sc = document.getElementById("stat-count"); if (sc) sc.textContent = rows.length;
    
    const allTotal = rows.reduce((s, r) => s + r.amount_paise, 0);
    const sa = document.getElementById("stat-avg"); if (sa) sa.textContent = rows.length ? rupeesFromPaise(Math.round(allTotal / rows.length)) : "—";

    const byCat = {};
    for (const r of rows) byCat[r.category_name] = (byCat[r.category_name] || 0) + r.amount_paise;
    let topCat = null, topVal = -1;
    for (const [cat, val] of Object.entries(byCat)) if (val > topVal) { topCat = cat; topVal = val; }
    const stc = document.getElementById("stat-top-cat"); if (stc) stc.textContent = topCat || "—";
    const stcs = document.getElementById("stat-top-cat-sub"); if (stcs) stcs.textContent = topCat ? rupeesFromPaise(topVal) : "";

    const rt = document.getElementById("recent-table"); if (rt) renderTable(rt, rows.slice(0, 8), false);
    loadEarningsSummary();
  } catch (e) { toast("Dashboard load failed: " + e.message, "error"); }
}

async function loadExpenses() {
  const field = document.getElementById("sort-field").value;
  const order = document.getElementById("sort-order").value;
  const algo = document.getElementById("sort-algo").value;
  try {
    const { rows, stats } = await API.listExpenses(field, order, algo);
    state.allRows = rows;
    
    // Reset to page 1 on new sort/search
    state.pageNum = 1;
    
    document.getElementById("sort-stats").textContent = `${stats.algorithm} · ${stats.comparisons} comparisons · depth ${stats.max_depth}`;
    renderPaginatedTable();
  } catch (e) { toast(e.message, "error"); }
}

async function loadAnalytics() {
  try {
    const user = JSON.parse(localStorage.getItem('bt_user'));
    const q = `?user_id=${user.id}&role=${user.role}`;
    
    const [med, p90, streak, dom, dupRes, cats] = await Promise.all([
      fetch(`/analytics/median${q}`).then(r => r.json()),
      fetch(`/analytics/percentile?p=90&user_id=${user.id}&role=${user.role}`).then(r => r.json()),
      fetch(`/analytics/streak${q}`).then(r => r.json()),
      fetch(`/analytics/dominant-category${q}`).then(r => r.json()),
      fetch(`/analytics/duplicates${q}`).then(r => r.json()),
      fetch(`/analytics/category-totals${q}`).then(r => r.json()),
    ]);

    document.getElementById("an-median").textContent = rupeesFromPaise(med.median_paise || 0);
    document.getElementById("an-p90").textContent = rupeesFromPaise(p90.value_paise || 0);
    
    if (streak.start && streak.end) {
      document.getElementById("an-streak").textContent = rupeesFromPaise(streak.sum_paise);
      document.getElementById("an-streak-sub").textContent = `${streak.start} to ${streak.end}`;
    }
    if (dom.category) document.getElementById("an-dominant").textContent = dom.category;

    // Duplicates Table
    const dups = dupRes.duplicates || [];
    document.getElementById("duplicates-table").innerHTML = dups.length === 2 
      ? `<table class="data-table"><tr><td>${fmtDate(dups[0].date)}</td><td>${dups[0].description}</td><td>${rupeesFromPaise(dups[0].amount_paise)}</td></tr>
         <tr><td>${fmtDate(dups[1].date)}</td><td>${dups[1].description}</td><td>${rupeesFromPaise(dups[1].amount_paise)}</td></tr></table>`
      : "<p style='color:#94a3b8;'>No suspicious duplicates found.</p>";

    // Chart
    if (categoryChart) categoryChart.destroy();
    categoryChart = new Chart(document.getElementById("category-chart"), {
      type: "bar",
      data: { labels: cats.map(c => c.category), datasets: [{ label: "Total (₹)", data: cats.map(c => c.total_paise / 100), backgroundColor: cats.map(c => c.color) }] },
      options: { indexAxis: "y", plugins: { legend: { display: false } }, scales: { x: { ticks: { color: "#94a3b8" }, grid: { color: "#334155" } }, y: { ticks: { color: "#fff" }, grid: { display: false } } } }
    });
  } catch (e) { toast("Analytics failed: " + e.message, "error"); }
}

async function loadOptimiser() {
  try {
    const amount = parseInt(document.getElementById("savings-input").value || "5000", 10) * 100;
    
    // Goals
    const res = await fetch("/optimize/goals", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ monthly_savings_paise: amount })
    }).then(r => r.json());
    
    document.getElementById("goals-result").innerHTML = `
      <p style="color:#94a3b8; margin-bottom:10px;">Allocated ${rupeesFromPaise(res.total_spent_paise)} of ${rupeesFromPaise(res.monthly_savings_paise)}</p>
      <table class="data-table">
        <thead><tr><th>Goal</th><th>Cost</th><th>Status</th></tr></thead>
        <tbody>${res.picked.map(p => `<tr><td>${p.name}</td><td>${rupeesFromPaise(p.weight_taken_paise)}</td><td>${p.fraction === 1 ? "Fully funded" : `${Math.round(p.fraction*100)}% funded`}</td></tr>`).join("")}</tbody>
      </table>
    `;

    // Bills
    const bills = await fetch("/optimize/bills").then(r => r.json());
    document.getElementById("bills-result").innerHTML = `
      <p style="color:#94a3b8; margin-bottom:10px;">Penalty avoided: ${rupeesFromPaise(bills.penalty_saved_paise)}</p>
      <table class="data-table">
        <thead><tr><th>Day</th><th>Bill</th><th>Penalty</th></tr></thead>
        <tbody>${bills.scheduled.map(s => `<tr><td>Day ${s.slot}</td><td>${s.name}</td><td>${rupeesFromPaise(s.penalty_paise)}</td></tr>`).join("")}</tbody>
      </table>
    `;

    // Huffman
    const huf = await fetch("/compress/huffman").then(r => r.json());
    document.getElementById("huffman-result").innerHTML = `
      <p style="color:#94a3b8;">Compression ratio: <strong style="color:#10b981;">${(huf.compression_ratio * 100).toFixed(1)}%</strong> of original size. Unique chars: ${huf.unique_chars}. Prefix-free: ${huf.prefix_free ? "Yes" : "No"}.</p>
    `;
  } catch (e) { toast("Optimiser failed: " + e.message, "error"); }
}


function renderPaginatedTable() {
  const total = state.allRows.length;
  const maxPage = Math.ceil(total / state.pageSize) || 1;
  
  if (state.pageNum > maxPage) state.pageNum = maxPage;
  if (state.pageNum < 1) state.pageNum = 1;

  const start = (state.pageNum - 1) * state.pageSize;
  const end = start + state.pageSize;
  const pageRows = state.allRows.slice(start, end);

  renderTable(document.getElementById("expenses-table"), pageRows, true);

  const controls = document.getElementById("pagination-controls");
  if (controls) {
    controls.innerHTML = `
      <span style="color:#94a3b8; font-size:13px;">Showing ${total === 0 ? 0 : start + 1}-${Math.min(end, total)} of ${total}</span>
      <div>
        <button class="ghost-btn" onclick="window.changePage(-1)" ${state.pageNum === 1 ? 'disabled style="opacity:0.5"' : ''}>← Prev</button>
        <span style="margin:0 10px; font-size:13px;">Page ${state.pageNum} of ${maxPage}</span>
        <button class="ghost-btn" onclick="window.changePage(1)" ${state.pageNum === maxPage ? 'disabled style="opacity:0.5"' : ''}>Next →</button>
      </div>
    `;
  }
}

window.changePage = function(delta) {
  state.pageNum += delta;
  renderPaginatedTable();
};

window.exportToCSV = function() {
  if (!state.allRows.length) return toast("No expenses to export", "error");
  
  const headers = ["Date", "Description", "Category", "Payment Mode", "Amount (INR)"];
  const csvRows = state.allRows.map(r => [
    r.date,
    `"${(r.description || '').replace(/"/g, '""')}"`,
    r.category_name,
    r.payment_mode,
    (r.amount_paise / 100).toFixed(2)
  ]);

  const csvContent = [headers.join(","), ...csvRows.map(row => row.join(","))].join("\n");
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `expenses_${new Date().toISOString().slice(0,10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
};

function renderTable(container, rows, showActions) {
  if (!rows || !rows.length) { 
    container.innerHTML = `
      <div style="padding:40px 20px; text-align:center; color:#94a3b8;">
        <div style="font-size:40px; margin-bottom:10px;">📭</div>
        <div style="font-size:16px; font-weight:600; color:#e2e8f0; margin-bottom:4px;">No expenses found</div>
        <div style="font-size:13px;">Click "+ Add expense" to get started.</div>
      </div>`;
    return; 
  }
  const head = `<tr><th>Date</th><th>Description</th><th>Category</th><th>Mode</th><th style="text-align:right">Amount</th></tr>`;
  const body = rows.map(r => `
    <tr>
      <td>${fmtDate(r.date)}</td>
      <td>${r.description}</td>
      <td><span class="badge" style="border-left:3px solid ${r.category_color}">${r.category_name}</span></td>
      <td><span class="badge badge-mode">${r.payment_mode}</span></td>
      <td class="amount pos">${rupeesFromPaise(r.amount_paise)}</td>
    </tr>
  `).join("");
  container.innerHTML = `<table class="data-table"><thead>${head}</thead><tbody>${body}</tbody></table>`;
}

// ========== SETTINGS & PROFILE ==========
function getUser() { return JSON.parse(localStorage.getItem('bt_user') || 'null'); }

async function renderProfileWidget() {
  const user = getUser();
  if (!user) return;
  try {
    const p = await fetch(`/api/settings/profile?user_id=${user.id}`).then(r => r.json());
    document.getElementById("sidebar-user-widget").innerHTML = `
      <img src="${p.avatar_url}" style="width:36px; height:36px; border-radius:50%; background:#334155;">
      <div>
        <div style="font-weight:600; font-size:14px;">${p.username}</div>
        <div style="font-size:11px; color:#94a3b8; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; max-width:140px;">${p.bio}</div>
      </div>
    `;
  } catch(e) {}
}

function setupSettingsModal() {
  document.getElementById('btn-settings')?.addEventListener('click', async () => {
    const user = getUser();
    document.getElementById('settings-modal').classList.remove('hidden');
    const p = await fetch(`/api/settings/profile?user_id=${user.id}`).then(r => r.json());
    document.getElementById('settings-avatar').src = p.avatar_url;
    document.getElementById('settings-avatar-url').value = p.avatar_url;
    document.getElementById('settings-bio').value = p.bio;
  });

  document.getElementById('close-settings')?.addEventListener('click', () => {
    document.getElementById('settings-modal').classList.add('hidden');
  });

  document.getElementById('save-profile')?.addEventListener('click', async () => {
    const user = getUser();
    const bio = document.getElementById('settings-bio').value;
    const avatar_url = document.getElementById('settings-avatar-url').value;
    const res = await fetch('/api/settings/profile', {
      method: 'PUT', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ user_id: user.id, bio, avatar_url })
    });
    if (res.ok) { toast("Profile updated", "success"); renderProfileWidget(); }
  });

  document.getElementById('save-password')?.addEventListener('click', async () => {
    const user = getUser();
    const old_password = document.getElementById('old-pwd').value;
    const new_password = document.getElementById('new-pwd').value;
    const res = await fetch('/api/settings/password', {
      method: 'PUT', headers: {'Content-Type': 'application/json'},
      body: JSON.stringify({ user_id: user.id, old_password, new_password })
    });
    if (res.ok) { toast("Password updated", "success"); document.getElementById('old-pwd').value = ''; document.getElementById('new-pwd').value = ''; }
    else { const err = await res.json(); toast(err.detail || "Failed", "error"); }
  });

  document.getElementById('delete-account')?.addEventListener('click', async () => {
    if (!confirm("Permanently delete account?")) return;
    const user = getUser();
    const res = await fetch(`/api/settings/account?user_id=${user.id}`, { method: 'DELETE' });
    if (res.ok) { alert("Account deleted"); localStorage.removeItem('bt_user'); window.location.href = '/'; }
  });

  document.getElementById('btn-logout')?.addEventListener('click', () => {
    localStorage.removeItem('bt_user');
    window.location.href = '/';
  });
}


async function loadEarningsSummary() {
  const user = JSON.parse(localStorage.getItem('bt_user') || 'null');
  if (!user || !window.BT) return;
  const netEl = document.getElementById('net-income-container');
  const sumEl = document.getElementById('summary-container');
  try {
    const net = await window.BT.netIncome({ user_id: user.id, role: user.role, months: 1 });
    const months = net.months || [];
    const cur = months[months.length - 1] || {};
    const earned = cur.earned_paise || 0;
    const spent  = cur.spent_paise  || 0;
    const netVal = earned - spent;
    if (netEl) netEl.innerHTML = `
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px">
        <div style="padding:12px;background:#0b1220;border-radius:8px">
          <div style="font-size:11px;color:#94a3b8;text-transform:uppercase">Earned</div>
          <div style="font-size:20px;font-weight:700;color:#10b981;margin-top:4px">${window.BT.money(earned)}</div>
        </div>
        <div style="padding:12px;background:#0b1220;border-radius:8px">
          <div style="font-size:11px;color:#94a3b8;text-transform:uppercase">Spent</div>
          <div style="font-size:20px;font-weight:700;color:#ef4444;margin-top:4px">${window.BT.money(spent)}</div>
        </div>
        <div style="padding:12px;background:#0b1220;border-radius:8px">
          <div style="font-size:11px;color:#94a3b8;text-transform:uppercase">Net</div>
          <div style="font-size:20px;font-weight:700;color:${netVal >= 0 ? '#10b981' : '#ef4444'};margin-top:4px">${window.BT.money(netVal)}</div>
        </div>
      </div>`;
  } catch (e) {
    if (netEl) netEl.innerHTML = '<p style="color:#ef4444">Net income unavailable: ' + e.message + '</p>';
  }
  try {
    const s = await window.BT.naturalSummary({ user_id: user.id, role: user.role, period: 'month' });
    if (sumEl) sumEl.textContent = s.text || '(no summary)';
  } catch (e) {
    if (sumEl) sumEl.textContent = 'Summary unavailable: ' + e.message;
  }
}

async function boot() {
  const user = getUser();
  if (!user) { window.location.href = '/login-page'; return; }

  // Verify the session is still valid (handles mid-session blocking)
  try {
    const v = await fetch(`/api/auth/verify?user_id=${user.id}`).then(r => r.json());
    if (!v.valid) {
      localStorage.removeItem('bt_user');
      alert(v.reason === 'account_blocked'
        ? 'Your account has been blocked by the administrator.'
        : 'Your session has expired. Please log in again.');
      window.location.href = '/login-page';
      return;
    }
  } catch (e) {
    // Network error — let them continue, don't lock out on flake
  }

  try {
    state.categories = await API.listCategories();
    const sel = document.getElementById("f-category");
    if (sel) sel.innerHTML = state.categories.map(c => `<option value="${c.id}">${c.name}</option>`).join("");
  } catch (e) {}

  document.querySelectorAll(".nav-item").forEach(btn => btn.addEventListener("click", () => showPage(btn.dataset.page)));

  ["sort-field", "sort-order", "sort-algo"].forEach(id => {
    const el = document.getElementById(id);
    if (el) el.addEventListener("change", loadExpenses);
  });

  const addBtn = document.getElementById("add-btn");
  if (addBtn) addBtn.addEventListener("click", () => {
    document.getElementById('modal-backdrop').classList.remove('hidden');
    document.getElementById('modal-title').textContent = "Add expense";
    document.getElementById('f-date').value = new Date().toISOString().slice(0, 10);
  });

  document.getElementById("modal-close")?.addEventListener("click", () => document.getElementById('modal-backdrop').classList.add("hidden"));
  document.getElementById("modal-cancel")?.addEventListener("click", () => document.getElementById('modal-backdrop').classList.add("hidden"));
  
  document.getElementById("expense-form")?.addEventListener("submit", async (e) => {
    e.preventDefault();
    const _u = JSON.parse(localStorage.getItem('bt_user') || '{}');
    const payload = {
      amount_paise: paiseFromRupees(document.getElementById("f-amount").value),
      date: document.getElementById("f-date").value,
      category_id: Number(document.getElementById("f-category").value),
      description: document.getElementById("f-description").value.trim(),
      payment_mode: document.getElementById("f-mode").value,
      user_id: _u.id || 2,
    };
    await API.create(payload);
    toast("Expense added", "success");
    document.getElementById('modal-backdrop').classList.add("hidden");
    loadDashboard();
  });

  document.getElementById("run-goals")?.addEventListener("click", loadOptimiser);
  document.getElementById("export-csv-btn")?.addEventListener("click", window.exportToCSV);

  document.getElementById("pdf-btn")?.addEventListener("click", () => {
    const page = document.querySelector('.page:not(.hidden)');
    if (!page) return;
    
    toast("Generating PDF... Please wait.", "success");
    
    // Save original background and set to solid for the PDF
    const opt = {
      margin:       0.5,
      filename:     `Budget_Report_${new Date().toISOString().slice(0,10)}.pdf`,
      image:        { type: 'jpeg', quality: 0.98 },
      html2canvas:  { scale: 2, useCORS: true, backgroundColor: '#0f172a' },
      jsPDF:        { unit: 'in', format: 'letter', orientation: 'portrait' }
    };
    
    setTimeout(() => {
      html2pdf().set(opt).from(page).save().then(() => {
         toast("PDF downloaded successfully!", "success");
      });
    }, 500); // Slight delay to allow toast to render
  });

  
  document.getElementById("add-category-btn")?.addEventListener("click", async () => {
    const name = document.getElementById("new-cat-name").value.trim();
    const color = document.getElementById("new-cat-color").value;
    if (!name) return toast("Category name required", "error");
    try {
      await API._req("POST", "/categories", { name, color });
      toast("Category added!", "success");
      document.getElementById("new-cat-name").value = "";
      // Refresh categories
      state.categories = await API.listCategories();
      document.getElementById("f-category").innerHTML = state.categories.map(c => `<option value="${c.id}">${c.name}</option>`).join("");
    } catch (e) { toast("Failed to add category: " + e.message, "error"); }
  });

  setupSettingsModal();
  await renderProfileWidget();
  showPage("dashboard");
}

document.addEventListener("DOMContentLoaded", boot);
