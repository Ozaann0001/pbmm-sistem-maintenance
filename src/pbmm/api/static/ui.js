// Fungsi dasar: elemen, format angka, akses API, dan dialog. Tampilan ada di app.js dan style.css.

export const $ = (s) => document.querySelector(s);
export const state = { me: null, show: null };

// Semua teks dari server masuk lewat textContent, jadi isi alert tidak bisa menjadi HTML.
export function el(tag, props = {}, ...children) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k === "class") n.className = v;
    else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat(9)) if (c != null && c !== false) n.append(c);
  return n;
}

export const fmt = (v, d = 0) => (v == null ? "-" : v.toLocaleString("id-ID", { maximumFractionDigits: d }));
export const pct = (v) => (v == null ? "-" : `${fmt(v * 100, 1)}%`);
export const day = (v) => (v ? new Date(v).toLocaleDateString("id-ID", { day: "numeric", month: "short", year: "numeric" }) : "-");
// Umur pekerjaan dalam hari kalender. Server menyimpan waktu dalam UTC.
export const age = (created) => {
  const from = new Date(/Z|[+-]\d\d:\d\d$/.test(created) ? created : `${created}Z`);
  const days = Math.round((new Date().setHours(0, 0, 0, 0) - from.setHours(0, 0, 0, 0)) / 864e5);
  return days < 1 ? "Masuk hari ini" : `Terbuka ${days} hari`;
};
export const oldest = (rows) => [...rows].sort((a, b) => a.created.localeCompare(b.created));
export const can = (...roles) => state.me.role === "admin" || roles.includes(state.me.role);

export async function api(path, opt = {}) {
  const headers = { "X-API-Key": sessionStorage.getItem("key") || "" };
  if (opt.json) {
    headers["Content-Type"] = "application/json";
    opt.body = JSON.stringify(opt.json);
  }
  const r = await fetch(`/api/${path}`, { ...opt, headers });
  if (r.status === 401) {
    login();
    throw new Error("Masuk dulu dengan API key");
  }
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw new Error(Array.isArray(d) ? d.map((x) => `${x.loc.at(-1)}: ${x.msg}`).join("; ") : d || `Gagal (${r.status})`);
  }
  return opt.blob ? r.blob() : r.json();
}

export function toast(text) {
  $("#toast").textContent = text;
  clearTimeout(toast.t);
  toast.t = setTimeout(() => ($("#toast").textContent = ""), 6000);
}

export const act = (fn) => async (e) => {
  e?.preventDefault();
  const b = e?.submitter || e?.currentTarget;
  if (b?.tagName === "BUTTON") b.disabled = true;
  try {
    await fn(e);
  } catch (err) {
    toast(err.message);
  } finally {
    if (b?.tagName === "BUTTON") b.disabled = false;
  }
};

export function login() {
  const d = $("#login");
  if (!d.open) d.showModal();
}

export const today = () => new Date().toLocaleDateString("sv");
export function ask(title) {
  return new Promise((done) => {
    let value = null;
    const d = el("dialog", {}, el("h2", {}, title), el("form", { method: "dialog", onsubmit: (e) => { value = new FormData(e.target).get("note"); } },
      el("label", {}, "Yang sudah dilakukan", el("input", { name: "note", required: true, maxlength: 500 })), el("button", { class: "primary" }, "Tutup alert"), " ",
      el("button", { type: "button", onclick: () => d.close() }, "Batal")));
    d.addEventListener("close", () => { d.remove(); done(value); });
    document.body.append(d);
    d.showModal();
  });
}

export const svg = (tag, props = {}, ...children) => {
  const n = document.createElementNS("http://www.w3.org/2000/svg", tag);
  for (const [k, v] of Object.entries(props)) k.startsWith("on") ? n.addEventListener(k.slice(2), v) : v != null && n.setAttribute(k, v);
  n.append(...children.flat().filter((c) => c != null));
  return n;
};

export function modal(title, ...body) {
  const d = el("dialog", {}, el("h2", {}, title), ...body);
  d.addEventListener("close", () => d.remove());
  document.body.append(d);
  d.showModal();
  return d;
}

// Halaman dipilih dari alamat, misalnya #jadwal atau #unit/WL-82, supaya tautannya bisa dibagikan.
export function router(pages, draw) {
  const go = async () => {
    const [name, arg] = decodeURIComponent(location.hash.slice(1)).split("/");
    const page = pages[name] ? name : Object.keys(pages)[0];
    try {
      state.me ||= await api("me");
      await draw(page, arg);
      const nav = $("#nav"), on = nav.querySelector('[aria-current="page"]');  // di HP menu bisa digeser, jadi halaman aktif dibawa ke layar
      if (on) nav.scrollLeft += on.getBoundingClientRect().left - nav.getBoundingClientRect().left - 24;
    } catch (e) {
      $("#main").replaceChildren(el("p", { class: "empty" }, e.message));
    }
  };
  state.show = go;
  addEventListener("hashchange", go);
  $("#login").addEventListener("close", () => {
    sessionStorage.setItem("key", $("#key").value);
    $("#key").value = "";
    state.me = null;
    go();
  });
  go();
}
