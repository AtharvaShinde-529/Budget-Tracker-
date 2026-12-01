// frontend/js/api_earnings.js
//
// API client wrapper for Phase B endpoints:
//   - Earnings CRUD + sort + search + undo/redo
//   - Net analytics (/analytics/net-income, /analytics/savings-rate)
//   - Natural-language summary (/summary/natural)
//
// Loads AFTER api.js (or standalone if api.js doesn't exist). Exposes window.BT.

(function () {
  "use strict";

  // -------- low-level fetch --------
  async function _json(url, opts) {
    const token = localStorage.getItem('bt_token');
    const headers = (opts && opts.headers) ? opts.headers : {};
    if (token) headers["Authorization"] = `Bearer ${token}`;
    const r = await fetch(url, { ...(opts || {}), headers });
    if (!r.ok) {
      const body = await r.text();
      throw new Error(`${r.status} ${r.statusText}: ${body}`);
    }
    return r.json();
  }

  function _qs(params) {
    const u = new URLSearchParams();
    for (const [k, v] of Object.entries(params || {})) {
      if (v !== undefined && v !== null && v !== "") u.append(k, v);
    }
    const s = u.toString();
    return s ? "?" + s : "";
  }

  // -------- earnings --------
  async function listEarnings(opts) {
    // opts: { user_id, role, field, order, algo }
    return _json("/earnings" + _qs(opts));
  }

  async function searchEarnings(opts) {
    // opts: { from_date, to_date, q, user_id, role }
    return _json("/earnings/search" + _qs(opts));
  }

  async function createEarning(body) {
    return _json("/earnings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
  }

  async function updateEarning(id, patch) {
    return _json("/earnings/" + id, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(patch),
    });
  }

  async function deleteEarning(id) {
    return _json("/earnings/" + id, { method: "DELETE" });
  }

  async function undoEarning()   { return _json("/earnings/undo", { method: "POST" }); }
  async function redoEarning()   { return _json("/earnings/redo", { method: "POST" }); }
  async function earningUndoStatus() { return _json("/earnings/undo-redo-status"); }

  // -------- net analytics --------
  async function netIncome(opts) {
    // opts: { user_id, role, months }
    return _json("/analytics/net-income" + _qs(opts));
  }

  async function savingsRate(opts) {
    // opts: { user_id, role, months }
    return _json("/analytics/savings-rate" + _qs(opts));
  }

  // -------- natural summary --------
  async function naturalSummary(opts) {
    // opts: { user_id, role, period: "month"|"quarter"|"year" }
    return _json("/summary/natural" + _qs(opts));
  }

  // -------- formatting helpers --------
  function money(paise) {
    const sign = paise < 0 ? "-" : "";
    const abs = Math.abs(paise);
    const rupees = Math.floor(abs / 100);
    const rem = abs % 100;
    const r = rupees.toLocaleString("en-IN");
    return rem === 0 ? `${sign}₹${r}` : `${sign}₹${r}.${String(rem).padStart(2, "0")}`;
  }

  // -------- export --------
  window.BT = Object.assign(window.BT || {}, {
    // earnings
    listEarnings, searchEarnings,
    createEarning, updateEarning, deleteEarning,
    undoEarning, redoEarning, earningUndoStatus,
    // analytics
    netIncome, savingsRate,
    // summary
    naturalSummary,
    // util
    money,
  });

  console.log("[BT api_earnings] loaded", Object.keys(window.BT).length, "functions");
})();
