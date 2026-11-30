
const state = { categories: [], currentPage: "dashboard", allRows: [] };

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
  
  const titles = { dashboard: "Dashboard", expenses: "Expenses", optimiser: "Optimiser", analytics: "Analytics" };
  document.getElementById("page-title").textContent = titles[name] || name;

  if (name === "dashboard") loadDashboard();
  if (name === "expenses") loadExpenses();
  if (name === "optimiser") loadOptimiser();
}

async function loadDashboard() {
  try {
    const progress = await fetch("/analytics/budget-progress").then(r => r.json());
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
    document.getElementById("budget-progress-container").innerHTML = progHtml;

    const { rows } = await API.listExpenses("date", "desc", "merge_sort");
    state.allRows = rows;

    const now = new Date();
    const thisMonth = now.getFullYear() + "-" + String(now.getMonth() + 1).padStart(2, "0");
    const monthRows = rows.filter(r => r.date.startsWith(thisMonth));
    const monthTotal = monthRows.reduce((s, r) => s + r.amount_paise, 0);
    
    document.getElementById("stat-month").textContent = rupeesFromPaise(monthTotal);
    document.getElementById("stat-month-sub").textContent = `${monthRows.length} expenses this month`;
    document.getElementById("stat-count").textContent = rows.length;
    
    const allTotal = rows.reduce((s, r) => s + r.amount_paise, 0);
    document.getElementById("stat-avg").textContent = rows.length ? rupeesFromPaise(Math.round(allTotal / rows.length)) : "—";

    const byCat = {};
    for (const r of rows) byCat[r.category_name] = (byCat[r.category_name] || 0) + r.amount_paise;
    let topCat = null, topVal = -1;
    for (const [cat, val] of Object.entries(byCat)) if (val > topVal) { topCat = cat; topVal = val; }
    document.getElementById("stat-top-cat").textContent = topCat || "—";
    document.getElementById("stat-top-cat-sub").textContent = topCat ? rupeesFromPaise(topVal) : "";

    renderTable(document.getElementById("recent-table"), rows.slice(0, 8), false);
  } catch (e) { toast("Dashboard load failed: " + e.message, "error"); }
}

async function loadExpenses() {
  const field = document.getElementById("sort-field").value;
  const order = document.getElementById("sort-order").value;
  const algo = document.getElementById("sort-algo").value;
  try {
    const { rows, stats } = await API.listExpenses(field, order, algo);
    state.allRows = rows;
    document.getElementById("sort-stats").textContent = `${stats.algorithm} · ${stats.comparisons} comparisons · depth ${stats.max_depth}`;
    renderTable(document.getElementById("expenses-table"), rows, true);
  } catch (e) { toast(e.message, "error"); }
}

async function loadOptimiser() {
  try {
    const user = JSON.parse(localStorage.getItem('bt_user'));
    const res = await fetch("/optimize/goals", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ monthly_savings_paise: 50000 })
    }).then(r => r.json());
    const html = res.picked.map(p => `<div style="margin-bottom:8px; padding:10px; background:var(--surface-2); border-radius:6px;">
      <strong>${p.name}</strong> — ${rupeesFromPaise(p.weight_taken_paise)} (${Math.round(p.fraction*100)}% funded)
    </div>`).join("");
    document.getElementById("goals-result").innerHTML = html;
  } catch (e) {}
}

function renderTable(container, rows, showActions) {
  if (!rows || !rows.length) { container.innerHTML = "<p style='padding:12px;color:#94a3b8'>No records found.</p>"; return; }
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

async function boot() {
  const user = getUser();
  if (!user) { window.location.href = '/login-page'; return; }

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
    const payload = {
      amount_paise: paiseFromRupees(document.getElementById("f-amount").value),
      date: document.getElementById("f-date").value,
      category_id: Number(document.getElementById("f-category").value),
      description: document.getElementById("f-description").value.trim(),
      payment_mode: document.getElementById("f-mode").value,
    };
    await API.create(payload);
    toast("Expense added", "success");
    document.getElementById('modal-backdrop').classList.add("hidden");
    loadDashboard();
  });

  setupSettingsModal();
  await renderProfileWidget();
  showPage("dashboard");
}

document.addEventListener("DOMContentLoaded", boot);
