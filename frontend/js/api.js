const API = {
  async _req(method, path, body) {
    const token = localStorage.getItem('bt_token');
    const opts = { method, headers: {} };
    if (token) {
      opts.headers["Authorization"] = `Bearer ${token}`;
    }
    if (body !== undefined) {
      opts.headers["Content-Type"] = "application/json";
      opts.body = JSON.stringify(body);
    }
    const res = await fetch(path, opts);
    if (!res.ok) {
      let msg = res.statusText;
      try { const j = await res.json(); msg = j.detail || j.message || msg; } catch {}
      throw new Error(msg);
    }
    return res.json();
  },

  listCategories: () => API._req("GET", "/categories"),
  listExpenses: (field, order, algo) => {
    const _u = JSON.parse(localStorage.getItem('bt_user') || '{}');
    const uid = _u.id || '';
    const role = _u.role || 'user';
    return API._req("GET", `/expenses?user_id=${uid}&role=${role}&field=${field}&order=${order}&algo=${algo}`);
  },
  create: (payload) => API._req("POST", "/expenses", payload),
  update: (id, p) => API._req("PUT", `/expenses/${id}`, p),
  del: (id) => API._req("DELETE", `/expenses/${id}`),
  undo: () => API._req("POST", "/undo"),
  redo: () => API._req("POST", "/redo"),
  undoRedoStatus: () => API._req("GET", "/undo-redo-status"),
  autocomplete: (q) => API._req("GET", `/autocomplete?q=${encodeURIComponent(q)}`),
  registry: () => API._req("GET", "/registry"),
};