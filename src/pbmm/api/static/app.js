// Meja kerja Planner. Susunan menu mengikuti dokumentasi Atlas CMMS: Work Orders, Preventive Maintenance, Assets, Meters, Analytics.
import { $, act, age, api, ask, can, day, el, fmt, modal, oldest, pct, router, state, svg, toast, today } from "./ui.js";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"];
const STAGES = [250, 500, 1000, 2000];
const PAGES = { pekerjaan: ["Pekerjaan", jobs], jadwal: ["Jadwal PS", board], prioritas: ["Prioritas", priority], unit: ["Unit", units], hm: ["Hour meter", meters], biaya: ["Biaya", costs], kpi: ["KPI", kpis] };
const jt = (v) => fmt(v / 1e6, 1);
const top = (title, text, ...tools) => el("div", { class: "top" }, el("div", {}, el("h2", {}, title), text && el("p", {}, text)), ...tools);
const keep = (k, v) => (v === undefined ? sessionStorage.getItem(k) : sessionStorage.setItem(k, v));
const grid = (cols, rows) => el("div", { class: "scroll", tabindex: 0 }, el("table", {},
  el("thead", {}, el("tr", {}, cols.map(([name, , num]) => el("th", { scope: "col", class: num && "num" }, name)))),
  el("tbody", {}, rows.map((r) => el("tr", {}, cols.map(([, get, num]) => el("td", { class: num && "num" }, get(r))))))));

router(PAGES, async (page, arg) => {
  const alerts = await api("alerts");
  $("#nav").replaceChildren(...Object.entries(PAGES).map(([id, [name]]) =>
    el("a", { href: `#${id}`, "aria-current": id === page ? "page" : null }, name, id === "pekerjaan" && alerts.length ? el("b", {}, alerts.length) : null)));
  $("#who").textContent = `${state.me.name} (${state.me.role})`;
  const nodes = await PAGES[page][1](arg, alerts);
  $("#main").replaceChildren(...nodes.flat(3).filter(Boolean));
});

// Pekerjaan: alert sebagai daftar kerja per PIC

async function jobs(_, alerts) {
  const closed = (await api("alerts?status=closed")).slice(0, 20);
  const pic = keep("pic") || "";
  const view = keep("view") || "kolom";
  const pics = [...new Set(alerts.map((a) => a.pic))].sort();
  const mine = oldest(alerts.filter((a) => !pic || a.pic === pic));
  const past = closed.filter((a) => !pic || a.pic === pic);
  const set = (k, v) => () => { keep(k, v); state.show(); };
  const move = (a, status) => act(async () => {
    const note = status === "closed" ? await ask(`Tindakan untuk ${a.subject}`) : "";
    if (note === null) return;
    await api(`alerts/${a.id}`, { method: "POST", json: { status, note } });
    state.show();
  });
  const name = (a) => (/^(DZ|WL)-/.test(a.subject) ? el("a", { href: `#unit/${a.subject}` }, a.subject) : a.subject === "ARMADA" ? "Semua unit" : a.subject);
  const actions = (a) => el("span", { class: "do" }, a.status === "open" && el("button", { onclick: move(a, "ack") }, "Kerjakan"), " ", el("button", { onclick: move(a, "closed") }, "Tutup"));
  const card = (a) => el("article", { class: "job" }, el("header", {}, el("span", {}, name(a)), el("span", {}, a.pic)), el("p", {}, a.message),
    a.status === "closed" && el("p", { class: "muted" }, `${a.handled_by || "Sistem"}: ${a.note || "Data sudah normal"}`),
    el("footer", {}, a.status === "closed" ? a.source : `${age(a.created)}. ${a.status === "ack" ? `Dikerjakan ${a.handled_by}` : a.source}`, a.status !== "closed" && actions(a)));
  const column = (title, rows, empty) => el("section", {}, el("h3", {}, title, el("span", {}, rows.length)), rows.length ? rows.map(card) : el("p", { class: "empty" }, empty));
  return [
    top("Pekerjaan", "Setiap baris berasal dari data yang di-import dan punya satu PIC. Tutup pekerjaan setelah tindakannya selesai.",
      el("div", { class: "seg", role: "group", "aria-label": "PIC" }, ["", ...pics].map((p) => el("button", { "aria-pressed": String(p === pic), onclick: set("pic", p) }, p || "Semua PIC"))),
      el("div", { class: "seg", role: "group", "aria-label": "Tampilan" }, [["kolom", "Kolom"], ["daftar", "Daftar"]].map(([v, t]) => el("button", { "aria-pressed": String(v === view), onclick: set("view", v) }, t))),
      can("planner", "spv", "sistem") && el("button", { onclick: act(async () => { const r = await api("rules/run", { method: "POST" }); await state.show(); toast(`${r.maintenance.new} pekerjaan baru, ${r.maintenance.resolved} selesai karena datanya sudah normal.`); }) }, "Hitung ulang")),
    view === "kolom"
      ? el("div", { class: "columns" }, column("Baru", mine.filter((a) => a.status === "open"), "Tidak ada pekerjaan baru."),
        column("Dikerjakan", mine.filter((a) => a.status === "ack"), "Tekan Kerjakan di kolom Baru."))
      : mine.length ? grid([["Unit", name], ["Pekerjaan", (a) => a.message], ["PIC", (a) => a.pic], ["Umur", (a) => age(a.created)], ["Sumber", (a) => a.source], ["Status", (a) => (a.status === "ack" ? "Dikerjakan" : "Baru")], ["", actions]], mine)
        : el("p", { class: "empty" }, "Tidak ada pekerjaan aktif."),
    past.length > 0 && el("details", { class: "past" }, el("summary", {}, `Selesai (${past.length} terakhir)`), el("div", { class: "columns" }, past.map(card))),
  ];
}

// Jadwal PS setahun: satu baris satu unit, satu kotak satu PS

async function pickYear(kind, key) {
  const list = (await api("years"))[kind];
  const saved = Number(keep(key));
  const year = list.includes(saved) ? saved : list.at(-1);
  return [year, list.length > 1 && el("label", {}, "Tahun", el("select", { onchange: (e) => { keep(key, e.target.value); state.show(); } }, list.map((y) => el("option", { selected: y === year }, y))))];
}

async function board() {
  const [year, yearField] = await pickYear("ps", "psyear");
  if (!year) return [top("Jadwal PS"), el("p", { class: "empty" }, "Belum ada rencana PS. Import Draft PS dengan perintah pbmm import-draft-ps.")];
  const all = await api(`ps-board?year=${year}`);
  const loc = keep("loc") || "";
  const locs = [...new Set(all.map((r) => r.location || "-"))].sort();
  const rows = all.filter((r) => !loc || (r.location || "-") === loc);
  const at = (p) => Number(p.month.slice(5, 7)) - 1;
  const load = MONTHS.map((_, i) => rows.reduce((n, r) => n + r.plan.filter((p) => at(p) === i).length, 0));
  const max = Math.max(...load, 1);
  const gaps = rows.reduce((n, r) => n + r.missing.length, 0);
  const box = (r, p) => el("button", { class: `ps ps${p.stage}${p.done ? " done" : ""}`, onclick: () => editPs(r, p), title: `PS ${p.stage}${p.at_hm ? ` di HM ${fmt(p.at_hm)}` : ""}` }, p.stage, p.parts_ready && !p.done ? " ●" : "");
  const gap = (r, m) => el("button", { class: "ps gone", onclick: () => modal(`${r.unit}, PS ${m.stage} belum direncanakan`, el("p", {}, `Unit ini melewati HM ${fmt(m.at_hm)} sekitar ${MONTHS[at(m)]} ${year}, tetapi PS ${m.stage} tidak ada di Draft PS.`),
    el("p", {}, "Perbaiki di Draft PS lalu import ulang."), el("form", { method: "dialog" }, el("button", {}, "Tutup"))), "aria-label": `PS ${m.stage} ${r.unit} belum direncanakan` }, m.stage);
  return [
    top(`Jadwal PS ${year}`, `${rows.reduce((n, r) => n + r.plan.length, 0)} PS untuk ${rows.length} unit. ${gaps ? `${gaps} PS seharusnya ada menurut hour meter, tetapi belum direncanakan.` : "Semua batas hour meter sudah punya PS."}`, yearField,
      el("label", {}, "Lokasi", el("select", { onchange: (e) => { keep("loc", e.target.value); state.show(); } }, el("option", { value: "" }, "Semua lokasi"), locs.map((l) => el("option", { selected: l === loc }, l))))),
    el("div", { class: "legend" }, STAGES.map((s) => el("span", {}, el("i", { class: `ps${s}` }), `PS ${fmt(s)}`)), el("span", {}, el("i", { class: "ps gone", style: "min-height:0" }), "Belum direncanakan"), el("span", {}, "● Part siap")),
    el("div", { class: "board", tabindex: 0 }, el("div", { class: "in" },
      el("div", { class: "line head" }, ["Unit", "Lokasi"].map((t) => el("span", {}, t)), el("span", { class: "num" }, "HM Jan"), MONTHS.map((m) => el("span", {}, m)), el("span", { class: "num" }, "HM Des")),
      el("div", { class: "line load" }, el("span", {}, "Jumlah"), el("span"), el("span"), load.map((n) => el("span", {}, el("span", { class: "bar", style: `height:${22 + (n / max) * 40}px` }, n))), el("span")),
      rows.map((r) => el("div", { class: "line" }, el("span", {}, el("a", { href: `#unit/${r.unit}` }, r.unit)), el("span", {}, r.location || "-"), el("span", { class: "num" }, fmt(r.hm_start)),
        MONTHS.map((_, i) => el("span", {}, r.plan.filter((p) => at(p) === i).map((p) => box(r, p)), r.missing.filter((m) => at(m) === i).map((m) => gap(r, m)))),
        el("span", { class: "num" }, fmt(r.hm_start + r.hm_per_month * 11)))))),
  ];
}

function editPs(r, p) {
  const edit = can("planner");
  const field = (name, label, type, value) => el("label", { class: type === "checkbox" && "check" }, type === "checkbox" ? "" : label, el("input", { name, type, value: type === "checkbox" ? null : value, checked: type === "checkbox" && value, disabled: !edit, maxlength: type === "text" ? 32 : null }), type === "checkbox" ? label : "");
  const d = modal(`${r.unit}, PS ${p.stage}`, el("p", { class: "muted" }, p.at_hm ? `Jatuh di HM ${fmt(p.at_hm)}, rencana ${MONTHS[Number(p.month.slice(5, 7)) - 1]}.` : "Tidak cocok dengan batas hour meter. Cek Draft PS."),
    el("form", { onsubmit: act(async (e) => {
      const f = new FormData(e.target);
      await api(`ps-plan/${p.id}`, { method: "PATCH", json: { due: f.get("due") || null, mo_no: f.get("mo_no") || null, parts_ready: f.has("parts_ready"), done: f.get("done") || null } });
      d.close();
      await state.show();
      toast(`PS ${p.stage} ${r.unit} tersimpan.`);
    }) },
      field("due", "Tanggal pengerjaan", "date", p.due), field("mo_no", "Nomor MO di SAP", "text", p.mo_no), field("parts_ready", "Part sudah siap", "checkbox", p.parts_ready), field("done", "Selesai tanggal", "date", p.done),
      edit ? el("button", { class: "primary" }, "Simpan") : el("p", { class: "muted" }, "Hanya Planner yang bisa mengubah."), " ", el("button", { type: "button", onclick: () => d.close() }, edit ? "Batal" : "Tutup")));
}

// Unit: semua catatan satu unit di satu halaman

async function units(code, alerts) {
  const [list, years] = await Promise.all([api("unit-status"), api("years")]);
  if (!list.length) return [top("Unit"), el("p", { class: "empty" }, "Belum ada unit. Import Draft PS lebih dulu.")];
  code = list.some((u) => u.code === code) ? code : (alerts.find((a) => list.some((u) => u.code === a.subject))?.subject ?? list[0].code);
  const year = years.ps.at(-1);
  const [u, kpi, plans] = await Promise.all([api(`unit-detail/${code}`), api("kpi"), year ? api(`ps-board?year=${year}`) : []]);
  const now = list.find((x) => x.code === code), k = kpi.find((x) => x.unit === code), plan = plans.find((x) => x.unit === code);
  const count = (c) => alerts.filter((a) => a.subject === c).length;
  const locs = [...new Set(list.map((x) => x.location || "-"))].sort();
  const fact = (t, v) => el("div", {}, el("dt", {}, t), el("dd", {}, v));
  const panel = (t, ...c) => el("section", { class: "panel" }, el("h3", {}, t), ...c);
  return [
    top(`${u.code}`, `${u.kind}, lokasi ${u.location || "-"}`),
    el("div", { class: "split" },
      el("div", { class: "units" }, locs.map((l) => [el("h3", {}, l), list.filter((x) => (x.location || "-") === l).map((x) => el("a", { href: `#unit/${x.code}`, "aria-current": String(x.code === code) }, x.code, count(x.code) ? el("span", {}, `${count(x.code)} pekerjaan`) : null))])),
      el("div", {},
        el("dl", { class: "facts", style: "margin-top:0" }, fact("Hour meter", now.hm == null ? "Belum diisi" : fmt(now.hm, 1)), fact("PS berikutnya", now.next_ps ? `PS ${now.next_ps} di ${fmt(now.next_ps_hm)}` : "-"),
          fact("PA 30 hari", pct(k?.pa)), fact("MTBF", k?.mtbf_hours == null ? "-" : `${fmt(k.mtbf_hours)} jam`), fact("MTTR", k?.mttr_hours == null ? "-" : `${fmt(k.mttr_hours, 1)} jam`)),
        u.alerts.length > 0 && panel("Pekerjaan aktif", u.alerts.map((a) => el("p", {}, el("b", {}, `${a.pic}. `), a.message))),
        panel(`Rencana PS ${year ?? ""}`, plan ? [plan.plan.length ? el("p", {}, plan.plan.map((p) => `PS ${p.stage} ${MONTHS[Number(p.month.slice(5, 7)) - 1]}`).join(", ")) : el("p", {}, "Tidak ada PS di rencana."),
          plan.missing.length > 0 && el("p", { class: "bad" }, `Belum direncanakan: ${plan.missing.map((m) => `PS ${m.stage} di HM ${fmt(m.at_hm)}`).join(", ")}`)] : el("p", { class: "muted" }, "Unit ini tidak ada di Draft PS.")),
        panel("Oil analysis", u.oil.length ? oil(u.oil) : el("p", { class: "muted" }, "Belum ada hasil lab untuk unit ini.")),
        panel(u.costs ? `Biaya ${u.costs.year}` : "Biaya", u.costs ? bars(u.costs.months) : el("p", { class: "muted" }, "Belum ada data biaya untuk unit ini.")),
        panel("Laporan harian", u.reports.length ? grid([["Tanggal", (r) => day(r.day)], ["Pekerjaan", (r) => r.work], ["HM", (r) => fmt(r.hm, 1), 1], ["Status", (r) => r.status], ["Pelapor", (r) => r.by]], u.reports)
          : el("p", { class: "muted" }, "Belum ada laporan. Kirim dari halaman Hour meter.")),
        panel("Riwayat MO dan breakdown", u.orders.length || u.breakdowns.length
          ? [u.orders.length > 0 && grid([["MO", (m) => m.mo_no], ["Jenis", (m) => m.kind], ["Komponen", (m) => m.component || "-"], ["Dibuat", (m) => day(m.created)], ["Selesai", (m) => day(m.finished)]], u.orders),
            u.breakdowns.length > 0 && grid([["Breakdown", (b) => b.component || "-"], ["Mulai", (b) => day(b.started)], ["Selesai", (b) => day(b.ended)], ["Penyebab", (b) => b.cause || "-"]], u.breakdowns)]
          : el("p", { class: "muted" }, "Terisi setelah MO dan breakdown dari SAP di-import.")))),
  ];
}

function oil(samples) {
  const s = samples.at(-1);
  const cls = { NORMAL: "good", CAUTION: "warn", CRITICAL: "bad" };
  const row = ([key, [caution, critical]]) => {
    const v = s.results[key];
    if (v == null) return null;
    const max = Math.max(critical * 1.5, v), x = (n) => `${(n / max) * 100}%`;
    return el("div", { class: "gauge" }, el("span", {}, key === "water" ? "Air" : key === "pq" || key === "tan" ? key.toUpperCase() : key[0].toUpperCase() + key.slice(1)),
      el("span", { class: "track" }, el("i", { class: v >= critical ? "b" : v >= caution ? "w" : "", style: `width:${x(v)}` }), el("u", { style: `left:${x(caution)}` }), el("u", { style: `left:${x(critical)}` })),
      el("span", { class: v >= critical ? "bad" : v >= caution ? "warn" : "" }, `${fmt(v, 2)} ${v >= critical ? "critical" : v >= caution ? "caution" : "normal"}`));
  };
  const quiet = Object.entries(s.limits).every(([k, [caution]]) => s.results[k] == null || s.results[k] < caution);
  return [
    el("p", {}, `Sampel ${day(s.sampled)}, ${s.component.toLowerCase()}: `, el("span", { class: cls[s.lab_status] }, s.lab_status), `. Lab ${s.lab_no}.`),
    quiet && s.lab_status !== "NORMAL" && el("p", { class: "warn" }, `Semua nilai di bawah ini normal, jadi penyebab status ${s.lab_status} ada di bagian lain laporan lab, misalnya cleanliness.`),
    Object.entries(s.limits).map(row), Object.keys(s.limits).length > 0 && el("p", { class: "muted" }, "Dua garis tegak adalah batas caution dan critical dari lab."),
    grid([["Sampel", (o) => day(o.sampled)], ["Diterima lab", (o) => day(o.received)], ["HM", (o) => fmt(o.hm, 1), 1], ["Status lab", (o) => el("span", { class: cls[o.lab_status] }, o.lab_status)]], [...samples].reverse()),
  ];
}

function bars(months) {
  const max = Math.max(...months.flatMap((m) => [m.actual || 0, m.budget || 0]), 1), W = 720, H = 170, y = (v) => (v / max) * 120;
  const g = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Realisasi dan budget per bulan" });
  months.forEach((m, i) => {
    const x = 6 + i * 60;
    g.append(svg("rect", { x, y: 145 - y(m.budget || 0), width: 22, height: y(m.budget || 0), fill: "#b8c4ce" }), svg("rect", { x: x + 23, y: 145 - y(m.actual || 0), width: 22, height: y(m.actual || 0), fill: (m.actual || 0) > (m.budget || 0) * 1.1 ? "#b3261e" : "#4a86bd" }),
      svg("text", { x: x + 22, y: 163, "text-anchor": "middle" }, MONTHS[i]));
    if (m.actual) g.append(svg("text", { x: x + 34, y: 140 - y(m.actual), "text-anchor": "middle" }, jt(m.actual)));
  });
  return [g, el("p", { class: "muted" }, "Rp juta. Abu-abu budget, biru realisasi, merah realisasi lebih dari 10% di atas budget.")];
}

// Hour meter: satu lembar untuk semua unit, diisi sekali seminggu

async function meters() {
  const list = await api("unit-status");
  const edit = can("mekanik", "foreman", "planner");
  const late = list.filter((u) => !u.hm_day || (Date.now() - new Date(u.hm_day)) / 864e5 > 7).length;
  const form = el("form", { class: "sheet", onsubmit: act(async () => {
    const date = form.elements.day.value;
    const filled = [...form.querySelectorAll("input[data-unit]")].filter((i) => i.value);
    if (!filled.length) throw new Error("Isi minimal satu hour meter.");
    let saved = 0;
    for (const i of filled) {
      const out = i.closest("tr").querySelector("output");
      try {
        const r = await api("hour-meters", { method: "POST", json: { unit: i.dataset.unit, day: date, hm: Number(i.value) } });
        out.className = r.valid ? "good" : "bad";
        out.textContent = r.valid ? "Tersimpan" : `Cek lagi: ${r.note}`;
        if (r.valid) { saved++; i.value = ""; }
      } catch (e) { out.className = "bad"; out.textContent = e.message; }
    }
    toast(`${saved} dari ${filled.length} hour meter tersimpan.`);
  }) },
    el("div", { class: "top" }, el("label", {}, "Tanggal baca", el("input", { name: "day", type: "date", value: today(), max: today(), required: true, style: "width:auto" })), edit && el("button", { class: "primary" }, "Simpan semua")),
    grid([["Unit", (u) => el("a", { href: `#unit/${u.code}` }, u.code)], ["Lokasi", (u) => u.location || "-"], ["HM terakhir", (u) => (u.hm == null ? "Belum ada" : `${fmt(u.hm, 1)} (${day(u.hm_day)})`), 1],
      ["HM baru", (u) => el("input", { type: "number", step: "0.1", min: 0, inputmode: "decimal", "data-unit": u.code, "aria-label": `Hour meter ${u.code}`, disabled: !edit, onkeydown: (e) => {
        if (e.key !== "Enter") return;
        e.preventDefault();
        const all = [...form.querySelectorAll("input[data-unit]")];
        all[all.indexOf(e.target) + 1]?.focus();
      } }), 1], ["Hasil", () => el("output")]], list));
  form.querySelectorAll("tr > :nth-child(2)").forEach((n) => n.classList.add("opt"));
  return [top("Hour meter", `${late} dari ${list.length} unit belum di-update dalam 7 hari. Tekan Enter untuk pindah ke unit berikutnya.`), can("mekanik", "foreman", "planner") && dailyReport(), form];
}

// Laporan harian: teks berformat tetap, diperiksa dulu lalu disimpan
function dailyReport() {
  const out = el("div", { role: "status" });
  const send = async (check_only) => {
    const f = form.elements;
    const r = await api("daily-reports", { method: "POST", json: { day: f.day.value, text: f.text.value, check_only } });
    if (r.duplicate) return out.replaceChildren(el("p", { class: "warn" }, "Laporan ini sudah pernah diterima, jadi tidak disimpan lagi."));
    const bad = r.lines.filter((x) => x.problem).length;
    out.replaceChildren(el("p", {}, check_only ? `${r.saved} dari ${r.lines.length} baris bisa disimpan.` : `${r.saved} dari ${r.lines.length} baris tersimpan.`, bad > 0 && ` ${bad} baris perlu dicek.`),
      grid([["Baris", (x) => x.text], ["Hasil", (x) => el("span", { class: x.problem ? "bad" : "good" }, x.problem || (check_only ? "Benar" : "Tersimpan"))]], r.lines));
    if (!check_only) f.text.value = r.lines.filter((x) => !x.saved).map((x) => x.text).join("\n");
  };
  const form = el("form", { class: "panel report", onsubmit: act(() => send(false)) },
    el("h3", {}, "Laporan harian"), el("p", { class: "muted" }, "Satu baris satu pekerjaan: UNIT | HM | PEKERJAAN | STATUS. Tulis - kalau HM tidak dibaca. Tekan Periksa untuk melihat hasil bacanya tanpa menyimpan."),
    el("label", {}, "Tanggal laporan", el("input", { name: "day", type: "date", value: today(), max: today(), required: true })),
    el("label", {}, "Isi laporan", el("textarea", { name: "text", rows: 5, required: true, maxlength: 10000, placeholder: "WL-82 | 4240 | Ganti hose lift cylinder | RFU" })),
    el("div", { class: "row" }, el("button", { type: "button", onclick: act(async () => form.reportValidity() && send(true)) }, "Periksa"), el("button", { class: "primary" }, "Simpan laporan")), out);
  return form;
}

// Biaya

async function costs() {
  const [year, yearField] = await pickYear("cost", "costyear");
  if (!year) return [top("Biaya"), el("p", { class: "empty" }, "Belum ada data biaya. Import budget dengan perintah pbmm import-budget.")];
  const [b, range] = await Promise.all([api(`budget?year=${year}`), api(`cost-range?year=${year}`)]);
  const last = b.cumulative.filter((m) => m.actual != null).at(-1);
  const over = b.units.filter((u) => u.over > 0).length;
  const max = Math.max(...b.units.flatMap((u) => [u.actual, u.budget]), 1);
  return [
    top(`Biaya ${year}`, last && `Realisasi sampai ${MONTHS[last.month - 1]} Rp ${jt(last.actual)} juta, ${last.budget ? `budget kumulatif termasuk biaya umum Rp ${jt(last.budget)} juta` : "budget total belum ada"}. ${over} dari ${b.units.length} unit di atas budget.`, yearField),
    el("section", { class: "panel" }, el("h3", {}, "Kumulatif semua unit, Rp juta"), chart(b.cumulative)),
    costRange(range),
    grid([["Unit", (r) => el("a", { href: `#unit/${r.unit}` }, r.unit)],
      ["Realisasi dan budget", (r) => el("span", { class: "pair" }, el("i", { class: r.over > 0.1 && "over", style: `width:${(r.actual / max) * 100}%` }), el("i", { style: `width:${(r.budget / max) * 100}%` }))],
      ["Realisasi (Rp juta)", (r) => jt(r.actual), 1], ["Budget (Rp juta)", (r) => jt(r.budget), 1], ["Selisih", (r) => el("span", { class: r.over > 0.1 ? "bad" : "" }, pct(r.over)), 1]], b.units),
  ];
}

// Monte Carlo: rentang biaya setahun, dibandingkan dengan budget
function costRange(r) {
  const title = el("h3", {}, "Cost range setahun (Monte Carlo)");
  if (!r.ready) return el("section", { class: "panel" }, title, el("p", { class: "muted" }, r.reason));
  const hi = Math.max(r.p90, r.budget || 0) * 1.08, lo = Math.min(r.p10, r.budget || r.p10) * 0.85, W = 900, x = (v) => 20 + ((v - lo) / (hi - lo)) * (W - 40);
  const g = svg("svg", { viewBox: `0 0 ${W} 96`, role: "img", "aria-label": `Rentang Rp ${jt(r.p10)} sampai ${jt(r.p90)} juta` });
  g.append(svg("rect", { x: x(r.p10), y: 36, width: x(r.p90) - x(r.p10), height: 22, fill: "#a9c8e4" }), svg("line", { x1: x(r.p50), x2: x(r.p50), y1: 32, y2: 62, stroke: "#173f6b", "stroke-width": 4 }));
  for (const [v, t] of [[r.p10, "P10"], [r.p50, "P50"], [r.p90, "P90"]]) g.append(svg("text", { x: x(v), y: 82, "text-anchor": "middle" }, `${t} ${jt(v)}`));
  if (r.budget) g.append(svg("line", { x1: x(r.budget), x2: x(r.budget), y1: 24, y2: 66, stroke: "#b3261e", "stroke-width": 2.5, "stroke-dasharray": "5 3" }), svg("text", { x: x(r.budget), y: 17, "text-anchor": "middle" }, `Budget ${jt(r.budget)}`));
  const good = r.checks.filter((c) => c.inside).length;
  return el("section", { class: "panel" }, title,
    el("p", {}, r.next_year ? `Kalau pola biaya ${r.year} terulang, biaya setahun berada di antara Rp ${jt(r.p10)} dan ${jt(r.p90)} juta.` : `Dengan biaya sampai ${MONTHS[r.months - 1]}, biaya ${r.year} berakhir di antara Rp ${jt(r.p10)} dan ${jt(r.p90)} juta.`,
      r.over_budget != null && ` Peluang melewati budget ${r.year} sebesar ${pct(r.over_budget)}.`), g,
    el("p", { class: "muted" }, `Rp juta. ${fmt(r.runs)} simulasi dari biaya ${r.months} bulan di ${r.year}. Rentang memuat 8 dari 10 hasil simulasi.`,
      r.checks.length > 0 && ` Uji mundur: realisasi masuk rentang di ${good} dari ${r.checks.length} titik, yaitu saat data baru sampai ${MONTHS[r.checks[0].month - 1]} hingga ${MONTHS[r.checks.at(-1).month - 1]}.`));
}

// Prioritas inspeksi: oli CRITICAL dulu, lalu risiko kehilangan jam kerja

async function priority() {
  const r = await api("priority"), t = r.test, on = t.status === "lolos";
  const why = { "belum cukup": `Peluang breakdown belum dihitung. Data sekarang ${t.breakdowns} breakdown dalam ${t.days} hari, minimal ${r.min_breakdowns} breakdown dan ${r.min_days} hari hour meter. Import dari SAP, lalu halaman ini terisi sendiri.`,
    "tidak lolos": "Peluang breakdown tidak ditampilkan, karena hasil ujinya belum lebih baik daripada rata-rata armada atau hitungan breakdown tiap unit." }[t.status];
  return [
    top("Prioritas inspeksi", on ? `Unit diurutkan dari perkiraan jam berhenti dalam ${r.horizon_hours} jam kerja ke depan. Unit dengan oli CRITICAL selalu di atas.` : "Unit dengan oli CRITICAL di atas, lalu menurut PS terdekat."),
    why && el("p", { class: "empty" }, why),
    r.units.length > 0 && grid([["Unit", (u) => el("a", { href: `#unit/${u.unit}` }, u.unit)], ["Oli terakhir", (u) => (u.oil ? el("span", { class: { NORMAL: "good", CAUTION: "warn", CRITICAL: "bad" }[u.oil] }, `${u.oil}, ${day(u.oil_day)}`) : "-")],
      ...(on ? [["Peluang breakdown", (u) => (u.chance == null ? "-" : `${pct(u.chance)} (${pct(u.low)} sampai ${pct(u.high)})`), 1], ["Jam berhenti", (u) => fmt(u.loss_hours, 1), 1]] : []),
      ...(on && r.loss_per_hour ? [["Kerugian (Rp juta)", (u) => (u.loss == null ? "-" : jt(u.loss)), 1]] : []),
      ["PS berikutnya", (u) => (u.next_ps ? `PS ${fmt(u.next_ps)}, ${MONTHS[Number(u.next_ps_month.slice(5, 7)) - 1]} ${u.next_ps_month.slice(0, 4)}` : "-")], ["Part", (u) => (u.next_ps ? (u.parts_ready ? el("span", { class: "good" }, "Siap") : "Belum siap") : "-")]], r.units),
    on && !r.loss_per_hour && el("p", { class: "muted", style: "margin-top:10px" }, "Kerugian per jam belum diisi di configs/maintenance.yaml, jadi risiko ditulis dalam jam, bukan rupiah."),
  ];
}

function chart(rows) {
  const max = Math.max(...rows.flatMap((r) => [r.actual || 0, r.budget || 0])), W = 900, H = 250, L = 60, R = 90;
  const x = (i) => L + (i * (W - L - R)) / 11, y = (v) => 215 - (v / max) * 195;
  const g = svg("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": "Realisasi dan budget kumulatif" });
  for (const f of [0, 0.5, 1]) g.append(svg("line", { x1: L, x2: W - R, y1: y(max * f), y2: y(max * f), stroke: "#d3dae0" }), svg("text", { x: L - 8, y: y(max * f) + 4, "text-anchor": "end" }, fmt((max * f) / 1e6)));
  MONTHS.forEach((m, i) => g.append(svg("text", { x: x(i), y: 240, "text-anchor": "middle" }, m)));
  const ends = [];
  for (const [key, color, name, dash] of [["budget", "#55636f", "Budget", "6 4"], ["actual", "#1d5a96", "Realisasi"]]) {
    const pts = rows.map((r, i) => [i, r[key]]).filter((p) => p[1] != null);
    if (!pts.length) continue;
    g.append(svg("polyline", { points: pts.map(([i, v]) => `${x(i)},${y(v)}`).join(" "), fill: "none", stroke: color, "stroke-width": 2.5, "stroke-dasharray": dash }));
    ends.push({ x: x(pts.at(-1)[0]) + 8, y: y(pts.at(-1)[1]) + 4, name });
  }
  if (ends.length === 2 && Math.abs(ends[0].y - ends[1].y) < 16) (ends[0].y > ends[1].y ? ends[0] : ends[1]).y += 16 - Math.abs(ends[0].y - ends[1].y);
  ends.forEach((e) => g.append(svg("text", { x: e.x, y: e.y }, e.name)));
  return g;
}

// KPI

async function kpis() {
  const rows = await api("kpi");
  const has = rows.some((r) => [r.pa, r.mtbf_hours, r.mttr_hours, r.pm_compliance].some((v) => v != null));
  return [
    top("KPI 30 hari terakhir", "PA, MTBF, MTTR, dan PM tepat waktu dihitung dari hour meter, breakdown, dan MO."),
    has ? grid([["Unit", (r) => el("a", { href: `#unit/${r.unit}` }, r.unit)], ["Lokasi", (r) => r.location || "-"], ["Jam operasi", (r) => fmt(r.run_hours, 1), 1], ["PA", (r) => pct(r.pa), 1], ["MTBF (jam)", (r) => fmt(r.mtbf_hours), 1],
      ["MTTR (jam)", (r) => fmt(r.mttr_hours, 1), 1], ["PM tepat waktu", (r) => pct(r.pm_compliance), 1]], rows)
      : el("p", { class: "empty" }, "KPI belum bisa dihitung. Import riwayat breakdown dan MO dari SAP, lalu isi hour meter mingguan."),
  ];
}
