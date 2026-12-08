/* SICOB — interfaz web (SPA sin dependencias). Toda regla se valida en el servidor; aquí solo se
   muestran u ocultan acciones según el rol para no ofrecer lo que el servidor va a denegar. */
"use strict";

// ------------------------------------------------------------------ estado y API
const S = { token: localStorage.getItem("sicob_token"), user: null, params: {} };

async function api(method, url, body) {
  const opt = { method, headers: { "Content-Type": "application/json" } };
  if (S.token) opt.headers.Authorization = "Bearer " + S.token;
  if (body !== undefined) opt.body = JSON.stringify(body);
  const r = await fetch(url, opt);
  if (r.status === 401 && !url.endsWith("/login")) { logout(true); throw { status: 401, detail: "Sesión vencida." }; }
  const ct = r.headers.get("content-type") || "";
  const data = ct.includes("json") ? await r.json() : await r.text();
  if (!r.ok) throw { status: r.status, detail: (data && data.detail) || "Error " + r.status, campos: data && data.campos };
  return data;
}
const GET = (u) => api("GET", u);
const POST = (u, b) => api("POST", u, b ?? {});

// ------------------------------------------------------------------ utilidades de DOM
function el(tag, attrs, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === null || v === undefined || v === false) continue;
    if (k === "class") n.className = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (k === "html") n.innerHTML = v;
    else n.setAttribute(k, v === true ? "" : v);
  }
  for (const k of kids.flat(Infinity)) {
    if (k === null || k === undefined || k === false) continue;
    n.append(k instanceof Node ? k : document.createTextNode(String(k)));
  }
  return n;
}
const $ = (s) => document.querySelector(s);
const view = () => $("#view");
const render = (...kids) => view().replaceChildren(...kids.flat().filter((k) => k !== null && k !== undefined && k !== false));

function kg(v, dec = 1) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  return n.toLocaleString("es-PE", { minimumFractionDigits: 0, maximumFractionDigits: dec }).replace(/,/g, " ");
}
const pct = (v) => (v === null || v === undefined ? "—" : `${Number(v).toLocaleString("es-PE")} %`);
const today = () => new Date().toISOString().slice(0, 10);

function toast(msg, err = false) {
  const t = el("div", { class: "toast" + (err ? " err" : ""), role: err ? "alert" : "status" }, msg);
  $("#toasts").append(t);
  setTimeout(() => t.remove(), err ? 7000 : 4000);
}
const fail = (e) => toast(e.detail || String(e), true);

// ------------------------------------------------------------------ vocabulario de estados
const ESTADOS = {
  BORRADOR: ["Borrador", ""], INCOMPLETO: ["Incompleta", "b-err"], NO_CUADRA: ["No cuadra", "b-err"],
  PENDIENTE_FIRMA: ["Por firmar", "b-amber"], COMPLETO_FIRMADO: ["Firmada", "b-ok"], CONSOLIDADO: ["Consolidada", "b-info"],
  ANULADO: ["Anulada", ""], A_TIEMPO: ["A tiempo", "b-ok"], FUERA_DE_PLAZO: ["Fuera de plazo", "b-warn"],
  RECIBIDO_PENDIENTE_DE_PARTE: ["Pendiente de parte", "b-warn"], RECIBIDO: ["Lista para confirmar", "b-amber"],
  DISPONIBLE: ["Disponible", "b-ok"], REGISTRADO: ["Registrado", ""], EN_PRODUCCION: ["En producción", "b-info"],
  DESPACHO_PARCIAL: ["Despacho parcial", "b-amber"], DESPACHADO: ["Despachado", "b-info"],
  ENTREGADO_CERRADO: ["Entregado y cerrado", "b-ok"], ABIERTA: ["Abierta", "b-info"], CERRADA: ["Cerrada", ""],
  NO_CONFORME: ["No conforme", "b-err"], REINGRESADO: ["Reingresado", "b-info"], CONFORME: ["Conforme", "b-ok"],
  LOTE_RECIBIDO: ["Recibido", ""], NETO_REGISTRADO: ["Neto registrado", "b-ok"], CON_DIFERENCIA: ["Con diferencia", "b-warn"],
  CERRADO: ["Cerrado", ""], COMPLETAS: ["Guías completas", "b-ok"], INCOMPLETAS: ["Guías incompletas", "b-warn"],
  OK: ["Permitido", "b-ok"], DENEGADO: ["Denegado", "b-err"], INGRESO: ["Ingreso", "b-ok"], SALIDA: ["Salida", "b-info"],
};
function badge(code) {
  if (!code) return "—";
  const [txt, cls] = ESTADOS[code] || [code, ""];
  return el("span", { class: "badge " + cls }, txt);
}

// ------------------------------------------------------------------ componentes
const WRAP = new Set(["motivo", "mensaje", "descripcion", "detalle", "decision_gerencia", "cliente", "proveedor", "valor_anterior", "estado_conciliacion", "accion", "referencia"]);
const TURNO = (v) => (v === "DIA" ? "Día" : v === "NOCHE" ? "Noche" : v || "—");
const ETAPA = (v) => (v === "BOBINAS" ? "Bobinas" : v === "PELETIZADO" ? "Peletizado" : v || "—");
function table(cols, rows, opts = {}) {
  if (!rows || !rows.length) return el("div", { class: "empty" }, opts.empty || "No hay registros.");
  return el("div", { class: "table-wrap" }, el("table", {},
    el("thead", {}, el("tr", {}, cols.map((c) => el("th", { class: c.n ? "n" : null }, c.label)))),
    el("tbody", {}, rows.map((r) => el("tr", { class: opts.onRow ? "click" : null, onclick: opts.onRow ? () => opts.onRow(r) : null },
      cols.map((c) => el("td", { class: c.n ? "n" : WRAP.has(c.k) ? "w" : null }, c.f ? c.f(r[c.k], r) : c.n ? kg(r[c.k]) : r[c.k] ?? "—")))))));
}

function panel(title, body, tools) {
  return el("section", { class: "panel" }, el("header", {}, el("h2", {}, title), tools || null),
    el("div", { class: "body", style: "padding:0" }, body));
}

function pageHead(title, desc, actions) {
  return el("div", { class: "page-head" }, el("div", {}, el("h1", {}, title), desc ? el("p", {}, desc) : null),
    el("div", { class: "actions" }, actions || []));
}

function tabs(items, current) {
  return el("nav", { class: "tabs", "aria-label": "Pestañas" },
    items.map(([k, label]) => el("a", { href: k, class: location.hash === k || current === k ? "active" : null }, label)));
}

async function resolveOptions(f) {
  const o = typeof f.options === "function" ? await f.options() : f.options;
  return o.map((x) => (typeof x === "object" ? x : { value: x, label: x }));
}

/* Formulario en ventana modal. fields: {name,label,type,required,options,step,hint,value,wide}.
   onSubmit(values) devuelve una promesa; si el servidor rechaza, se marcan los campos en error. */
async function openForm({ title, intro, fields, submit = "Guardar", onSubmit }) {
  const dlg = $("#modal");
  const form = el("form", { novalidate: true });
  const grid = el("div", { class: "form-grid" });
  const inputs = {};
  for (const f of fields) {
    let input;
    if (f.type === "select") {
      input = el("select", { name: f.name, required: f.required });
      if (!f.required) input.append(el("option", { value: "" }, f.placeholder || "—"));
      for (const o of await resolveOptions(f)) input.append(el("option", { value: o.value }, o.label));
      if (f.value !== undefined && f.value !== null) input.value = f.value;
    } else if (f.type === "checkbox") {
      input = el("input", { type: "checkbox", name: f.name });
      input.checked = !!f.value;
    } else if (f.type === "textarea") {
      input = el("textarea", { name: f.name, rows: 3 }, f.value ?? "");
    } else {
      input = el("input", { name: f.name, type: f.type || "text", step: f.step || (f.type === "number" ? "0.01" : null),
        min: f.type === "number" ? "0" : null, value: f.value ?? "", required: f.required, inputmode: f.type === "number" ? "decimal" : null });
    }
    inputs[f.name] = input;
    const err = el("span", { class: "field-error", id: "err-" + f.name });
    const wrap = f.type === "checkbox"
      ? el("label", { class: "check" + (f.wide ? " wide" : "") }, input, f.label)
      : el("label", { class: f.wide ? "wide" : null }, f.label + (f.required ? " *" : ""), input,
        f.hint ? el("span", { class: "hint" }, f.hint) : null, err);
    grid.append(wrap);
  }
  const formErr = el("p", { class: "form-error", role: "alert" });
  const btn = el("button", { class: "btn btn-primary", type: "submit" }, submit);
  form.append(grid, formErr, el("footer", {}, el("button", { class: "btn", type: "button", onclick: () => dlg.close() }, "Cancelar"), btn));
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    Object.values(inputs).forEach((i) => i.classList.remove("bad"));
    form.querySelectorAll(".field-error").forEach((e) => (e.textContent = ""));
    formErr.textContent = "";
    const vals = {};
    for (const f of fields) {
      const i = inputs[f.name];
      if (f.type === "checkbox") vals[f.name] = i.checked;
      else if (i.value === "") vals[f.name] = f.emptyAs !== undefined ? f.emptyAs : null;
      else if (f.type === "number" && !isNaN(Number(i.value))) vals[f.name] = Number(i.value);
      else if (f.int) vals[f.name] = Number(i.value);
      else vals[f.name] = i.value;
    }
    btn.disabled = true;
    try {
      await onSubmit(vals);
      dlg.close();
    } catch (e) {
      formErr.textContent = e.detail || String(e);
      (e.campos || []).forEach((c) => {
        const key = c.campo.split(".").pop();
        if (inputs[key]) { inputs[key].classList.add("bad"); const fe = form.querySelector("#err-" + key); if (fe) fe.textContent = c.error; }
      });
    } finally { btn.disabled = false; }
  });
  $("#modal-body").replaceChildren(el("header", {}, el("h2", {}, title), intro ? el("p", {}, intro) : null), form);
  dlg.showModal();
  const first = form.querySelector("input,select,textarea");
  if (first) first.focus();
}

function confirmBox(title, text, label, fn) {
  return openForm({ title, intro: text, fields: [], submit: label, onSubmit: fn });
}

// ------------------------------------------------------------------ catálogos (cache por sesión)
const cache = {};
async function cached(key, url) { return (cache[key] ??= await GET(url)); }
const optArticulos = (tipos) => async () => (await cached("art", "/api/articulos"))
  .filter((a) => !tipos || tipos.includes(a.tipo)).map((a) => ({ value: a.codigo, label: `${a.codigo} · ${a.descripcion}` }));
const optMaquinas = async () => (await cached("maq", "/api/maquinas")).map((m) => ({ value: m.codigo, label: `${m.codigo} · ${m.descripcion} (${m.etapa === "BOBINAS" ? "bobinas" : "peletizado"})` }));
const optResponsables = async () => (await cached("resp", "/api/usuarios/responsables")).map((u) => ({ value: u.id, label: u.alias }));
const optOrdenes = async () => (await GET("/api/ordenes?estado=ABIERTA")).map((o) => ({ value: o.id, label: `${o.codigo} · ${o.producto} · ${kg(o.cantidad_kg)} kg${o.pedido ? " · " + o.pedido : " · stock"}` }));

// ------------------------------------------------------------------ permisos de interfaz
const R = {
  planta: ["OPERARIO", "JEFATURA_PLANTA"],
  is: (...roles) => roles.flat().includes(S.user.rol),
};
function suplenteVigente() {
  const u = S.user; const d = today();
  return u.suplente_mp && u.suplente_desde <= d && d <= u.suplente_hasta;
}

const NAV = [
  ["Operación", [
    ["inicio", "Inicio", null],
    ["hojas", "Hojas de producción", null],
    ["ordenes", "Órdenes de trabajo", ["OPERARIO", "JEFATURA_PLANTA", "JEFE_PLANTA", "GERENTE", "COSTOS"]],
    ["calidad", "Calibración y calidad", ["JEFE_PLANTA", "JEFATURA_PLANTA", "GERENTE", "COSTOS"]],
  ]],
  ["Almacenes", [
    ["apt", "Producto terminado", ["ALMACEN", "JEFATURA_PLANTA", "GERENTE", "COSTOS", "CONTADOR"]],
    ["mp", "Materia prima", ["ALMACEN", "COMPRAS", "CONTADOR", "COSTOS", "GERENTE", "_SUPLENTE"]],
    ["peletizado", "Peletizado", ["ALMACEN_PELETIZADO", "JEFATURA_PLANTA", "JEFE_PLANTA", "GERENTE", "COSTOS"]],
  ]],
  ["Comercial", [
    ["ventas", "Pedidos y despacho", ["VENDEDOR", "ALMACEN", "GERENTE", "JEFATURA_PLANTA"]],
  ]],
  ["Gestión", [
    ["costos", "Consolidado para Costos", ["COSTOS", "GERENTE", "CONTADOR"]],
    ["kpi", "Indicadores", ["GERENTE", "COSTOS"]],
    ["auditoria", "Auditoría", ["ADMIN", "GERENTE"]],
    ["admin", "Administración", ["ADMIN", "GERENTE", "COSTOS"]],
  ]],
];
function allowed(roles) {
  if (!roles) return true;
  return roles.includes(S.user.rol) || (roles.includes("_SUPLENTE") && S.user.suplente_mp);
}

function renderNav() {
  const nav = $("#nav");
  nav.replaceChildren();
  for (const [group, items] of NAV) {
    const vis = items.filter(([, , r]) => allowed(r));
    if (!vis.length) continue;
    nav.append(el("div", { class: "nav-group" }, group));
    vis.forEach(([k, label]) => nav.append(el("a", { href: "#/" + k, "data-k": k }, label)));
  }
  nav.append(el("div", { class: "nav-group" }, "Mensajes"),
    el("a", { href: "#/avisos", "data-k": "avisos" }, "Avisos", el("span", { class: "count", id: "nav-count", hidden: true })));
  $("#who").replaceChildren(el("strong", {}, S.user.alias), el("small", {}, S.user.rol_nombre));
  $("#side-foot").textContent = "Datos sintéticos · v1.0 MVP";
}

async function refreshBell() {
  try {
    const n = (await GET("/api/avisos?solo_no_leidos=true")).length;
    for (const id of ["#bell-n", "#nav-count"]) { const b = $(id); if (b) { b.textContent = n; b.hidden = n === 0; } }
  } catch (_) { /* sin conexión: se reintenta en la próxima navegación */ }
}

// ------------------------------------------------------------------ enrutador
const ROUTES = {};
async function router() {
  if (!S.user) return;
  const [, k = "inicio", id, sub] = (location.hash || "#/inicio").split("?")[0].split("/");
  document.querySelectorAll("#nav a").forEach((a) => a.classList.toggle("active", a.dataset.k === (k === "hoja" ? "hojas" : k)));
  $("#side").classList.remove("open");
  const fn = ROUTES[k] || ROUTES.inicio;
  render(el("p", { class: "muted" }, "Cargando…"));
  try { await fn(id, sub); } catch (e) { render(el("div", { class: "callout warn" }, e.detail || String(e))); }
  view().focus();
  refreshBell();
}
const reload = () => router();
window.addEventListener("hashchange", router);

// ================================================================== VISTAS
// ------------------------------------------------------------------ inicio
ROUTES.inicio = async () => {
  const u = S.user;
  const quick = [];
  if (R.is(R.planta)) quick.push(el("a", { class: "btn btn-primary", href: "#/hojas/nueva" }, "Abrir hoja de producción"));
  if (R.is("ALMACEN")) quick.push(el("a", { class: "btn", href: "#/apt" }, "Recepciones del APT"), el("a", { class: "btn", href: "#/mp" }, "Ingresos de materia prima"));
  if (R.is("VENDEDOR")) quick.push(el("a", { class: "btn btn-primary", href: "#/ventas/disponibilidad" }, "Consultar disponibilidad"));
  if (R.is("COSTOS")) quick.push(el("a", { class: "btn btn-primary", href: "#/costos" }, "Preparar consolidado"));
  if (R.is("GERENTE")) quick.push(el("a", { class: "btn btn-primary", href: "#/kpi" }, "Ver indicadores"));
  if (R.is("JEFE_PLANTA")) quick.push(el("a", { class: "btn btn-primary", href: "#/calidad" }, "Registrar calibración"));
  if (R.is("ALMACEN_PELETIZADO")) quick.push(el("a", { class: "btn btn-primary", href: "#/peletizado" }, "Movimientos de peletizado"));
  if (R.is("COMPRAS")) quick.push(el("a", { class: "btn btn-primary", href: "#/mp/lotes" }, "Lotes con diferencia"));
  if (suplenteVigente()) quick.push(el("a", { class: "btn", href: "#/mp" }, "Registrar ingreso como suplente"));

  const [avisos, hojas] = await Promise.all([GET("/api/avisos"), GET("/api/hojas")]);
  const cuenta = {};
  hojas.forEach((h) => (cuenta[h.estado] = (cuenta[h.estado] || 0) + 1));
  const orden = ["BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA", "COMPLETO_FIRMADO", "CONSOLIDADO"];
  render(
    pageHead(`Hola, ${u.alias}`, `${u.rol_nombre}. Desde aquí accedes a lo que te corresponde registrar o revisar.`, quick),
    el("div", { class: "split" },
      panel("Avisos recientes", avisos.length
        ? el("div", {}, avisos.slice(0, 6).map(noticeRow))
        : el("div", { class: "empty" }, "No tienes avisos pendientes."), el("a", { href: "#/avisos" }, "Ver todos")),
      panel("Hojas de producción por estado", table(
        [{ k: "estado", label: "Estado", f: badge }, { k: "n", label: "Hojas", n: true }],
        orden.filter((e) => cuenta[e]).map((e) => ({ estado: e, n: cuenta[e] })),
        { empty: "Aún no hay hojas registradas.", onRow: (r) => (location.hash = "#/hojas?estado=" + r.estado) }))));
};

function noticeRow(a) {
  return el("div", { class: "notice" + (a.leido ? " read" : "") }, el("span", { class: "dot" }),
    el("p", {}, a.mensaje, el("small", {}, a.creado_en)),
    a.hoja_id ? el("a", { class: "btn btn-sm", href: "#/hoja/" + a.hoja_id }, "Abrir hoja") : null,
    !a.leido ? el("button", { class: "btn btn-sm btn-ghost", onclick: async () => { await POST(`/api/avisos/${a.id}/leido`); reload(); } }, "Marcar leído") : null);
}

// ------------------------------------------------------------------ hojas: lista
ROUTES.hojas = async (id) => {
  if (id && id.startsWith("nueva")) return nuevaHoja();
  const qs = new URLSearchParams(location.hash.split("?")[1] || "");
  const f = { estado: qs.get("estado") || "", etapa: "", turno: "", desde: "", hasta: "" };
  const box = el("div");
  const load = async () => {
    const p = new URLSearchParams(Object.entries(f).filter(([, v]) => v));
    const rows = await GET("/api/hojas?" + p);
    box.replaceChildren(table([
      { k: "codigo", label: "Hoja" }, { k: "fecha", label: "Fecha" }, { k: "turno", label: "Turno", f: (v) => v === "DIA" ? "Día" : v === "NOCHE" ? "Noche" : "—" },
      { k: "maquina", label: "Máquina" }, { k: "lote", label: "Lote" }, { k: "responsable", label: "Responsable" },
      { k: "estado", label: "Estado", f: badge }, { k: "plazo", label: "Plazo", f: badge },
      { k: "totales", label: "Ingreso kg", n: true, f: (t) => kg(t.ingreso_kg) },
      { k: "diferencia_kg", label: "Diferencia kg", n: true, f: (v) => (v === null ? "—" : kg(v, 2)) },
    ], rows, { onRow: (r) => (location.hash = "#/hoja/" + r.id), empty: "No hay hojas con esos filtros." }));
  };
  const sel = (name, opts) => el("label", {}, name[1], el("select", { onchange: (e) => { f[name[0]] = e.target.value; load(); } },
    el("option", { value: "" }, "Todos"), opts.map(([v, l]) => el("option", { value: v, selected: f[name[0]] === v }, l))));
  const date = (k, l) => el("label", {}, l, el("input", { type: "date", onchange: (e) => { f[k] = e.target.value; load(); } }));
  render(
    pageHead("Hojas de producción", "Partes por máquina y turno. Se registran durante el turno, se cierran con verificación de campos y cuadre de kilos, y las firma el responsable.",
      R.is(R.planta) ? [el("a", { class: "btn btn-primary", href: "#/hojas/nueva" }, "Nueva hoja")] : []),
    el("section", { class: "panel" },
      el("div", { class: "filters" },
        sel(["estado", "Estado"], Object.entries(ESTADOS).filter(([k]) => ["BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA", "COMPLETO_FIRMADO", "CONSOLIDADO", "ANULADO"].includes(k)).map(([k, v]) => [k, v[0]])),
        sel(["etapa", "Etapa"], [["BOBINAS", "Bobinas"], ["PELETIZADO", "Peletizado"]]),
        sel(["turno", "Turno"], [["DIA", "Día"], ["NOCHE", "Noche"]]),
        date("desde", "Desde"), date("hasta", "Hasta")),
      box));
  await load();
};

async function nuevaHoja() {
  history.replaceState(null, "", "#/hojas");
  await ROUTES.hojas();
  openForm({
    title: "Nueva hoja de producción",
    intro: "Puedes abrirla al empezar el turno y completar los datos durante el turno. Los campos marcados son obligatorios para cerrarla (R2).",
    fields: [
      { name: "fecha", label: "Fecha del turno", type: "date", value: today(), required: true },
      { name: "turno", label: "Turno", type: "select", options: [{ value: "DIA", label: "Día" }, { value: "NOCHE", label: "Noche" }] },
      { name: "maquina", label: "Máquina", type: "select", options: optMaquinas },
      { name: "orden_id", label: "Orden de trabajo", type: "select", options: optOrdenes, int: true },
      { name: "responsable_id", label: "Responsable del turno", type: "select", options: optResponsables, int: true },
      { name: "lote", label: "Lote", required: true, hint: "Identificador del lote producido" },
      { name: "saldo_inicial_kg", label: "Saldo inicial en máquina (kg)", type: "number", value: 0, emptyAs: 0 },
    ],
    submit: "Abrir hoja",
    onSubmit: async (v) => { const h = await POST("/api/hojas", v); toast(`Hoja ${h.codigo} abierta.`); location.hash = "#/hoja/" + h.id; },
  });
}

// ------------------------------------------------------------------ hoja: detalle
ROUTES.hoja = async (id) => {
  const [h, params] = await Promise.all([GET("/api/hojas/" + id), GET("/api/parametros")]);
  const tol = Number(params.find((p) => p.clave === "tolerancia_cuadre_pct").valor);
  const editable = ["BORRADOR", "INCOMPLETO", "NO_CUADRA", "PENDIENTE_FIRMA"].includes(h.estado) && R.is(R.planta);
  const t = h.totales;
  const acts = [];
  if (editable) {
    acts.push(el("button", { class: "btn", onclick: () => formConsumo(h) }, "Registrar consumo"),
      el("button", { class: "btn", onclick: () => formProduccion(h) }, "Registrar producción"),
      el("button", { class: "btn", onclick: () => formCabecera(h) }, "Editar datos"),
      el("button", { class: "btn btn-dark", onclick: () => cerrarHoja(h) }, "Cerrar y verificar"));
  }
  if (h.estado === "PENDIENTE_FIRMA" && R.is("JEFATURA_PLANTA") && h.responsable_id === S.user.id) {
    acts.push(el("button", { class: "btn btn-primary", onclick: () => firmarHoja(h) }, "Firmar V°B°"));
  }
  if (!["CONSOLIDADO", "ANULADO"].includes(h.estado) && R.is("JEFATURA_PLANTA")) {
    acts.push(el("button", { class: "btn btn-danger", onclick: () => anularHoja(h) }, "Anular"));
  }
  const meta = [
    ["Fecha", h.fecha], ["Turno", h.turno ? (h.turno === "DIA" ? "Día" : "Noche") : null], ["Máquina", h.maquina],
    ["Etapa", h.etapa ? (h.etapa === "BOBINAS" ? "Bobinas" : "Peletizado") : null], ["Orden de trabajo", h.orden],
    ["Responsable", h.responsable], ["Lote", h.lote], ["Operario", h.operario], ["Cierre del turno", h.cierre_turno],
    ["Firma V°B°", h.firmado_en ? `${h.firmante}, ${h.firmado_en}` : null],
  ];
  const miss = new Set((h.faltantes || "").split(", ").filter(Boolean));
  const cols = { c: [
    { k: "articulo", label: "Código" }, { k: "lote_mp", label: "Lote MP" }, { k: "kilos", label: "Kilos", n: true },
    { k: "registrado_en", label: "Registrado" },
    { k: "id", label: "", f: (cid, r) => editable ? el("span", { class: "actions" },
      el("button", { class: "btn btn-sm", onclick: (e) => { e.stopPropagation(); formConsumo(h, r); } }, "Corregir"),
      el("button", { class: "btn btn-sm btn-ghost", onclick: async (e) => { e.stopPropagation(); try { await api("DELETE", `/api/hojas/${h.id}/consumos/${cid}`); reload(); } catch (x) { fail(x); } } }, "Quitar")) : "" },
  ], p: [
    { k: "producto", label: "Producto" }, { k: "pt_kg", label: "Producto terminado", n: true }, { k: "merma_kg", label: "Merma", n: true },
    { k: "motivo_merma", label: "Motivo de merma" }, { k: "desperdicio_kg", label: "Desperdicio", n: true },
    { k: "evaporacion_kg", label: "Evaporación", n: true }, { k: "saldo_maquina_kg", label: "Saldo en máquina", n: true },
    { k: "id", label: "", f: (pid, r) => editable ? el("span", { class: "actions" },
      el("button", { class: "btn btn-sm", onclick: () => formProduccion(h, r) }, "Corregir"),
      el("button", { class: "btn btn-sm btn-ghost", onclick: async () => { try { await api("DELETE", `/api/hojas/${h.id}/producciones/${pid}`); reload(); } catch (x) { fail(x); } } }, "Quitar")) : "" },
  ] };
  render(
    pageHead(el("span", {}, `Hoja ${h.codigo} `, badge(h.estado), " ", h.plazo ? badge(h.plazo) : ""),
      h.estado === "ANULADO" ? `Anulada: ${h.motivo_anulacion}` : null, acts),
    h.faltantes ? el("div", { class: "callout warn" }, `Para cerrar la hoja falta: ${h.faltantes}.`) : null,
    el("section", { class: "panel" }, el("div", { class: "body" }, el("dl", { class: "sheet-meta" },
      meta.map(([k, v]) => el("div", {}, el("dt", {}, k),
        el("dd", { class: v ? null : "missing" }, v || (miss.has(k.toLowerCase()) || [...miss].some((m) => k.toLowerCase().startsWith(m)) ? "Falta" : "—"))))))),
    balance(t, h, tol),
    panel("Consumo de materia prima y pigmento", table(cols.c, h.consumos, { empty: "Aún no hay consumos registrados." }),
      editable ? el("button", { class: "btn btn-sm", onclick: () => formConsumo(h) }, "Agregar") : null),
    panel("Producción, mermas y saldo", table(cols.p, h.producciones, { empty: "Aún no hay producción registrada." }),
      editable ? el("button", { class: "btn btn-sm", onclick: () => formProduccion(h) }, "Agregar") : null),
  );
};

/* Balance de kilos (R8 / RF-24): ingreso frente a la suma de salidas, con la tolerancia configurada. */
function balance(t, h, tolPct) {
  const tolUse = h.tolerancia_aplicada ?? tolPct;
  const scale = Math.max(t.ingreso_kg, t.salidas_kg, 1) * 1.04;
  const w = (v) => `${(100 * v) / scale}%`;
  const segs = [["pt_kg", "seg-pt", "Producto terminado", "--c-pt"], ["merma_kg", "seg-merma", "Merma", "--c-merma"],
    ["desperdicio_kg", "seg-desp", "Desperdicio", "--c-desp"], ["evaporacion_kg", "seg-evap", "Evaporación", "--c-evap"],
    ["saldo_maquina_kg", "seg-saldo", "Saldo en máquina", "--c-saldo"]];
  const lim = (t.ingreso_kg * tolUse) / 100;
  const dentro = Math.abs(t.diferencia_kg) <= lim + 1e-9;
  let verdict, cls;
  if (h.cuadre_ok === true) { verdict = "Cuadra"; cls = "ok"; }
  else if (h.cuadre_ok === false) { verdict = `No cuadra: faltan explicar ${kg(t.diferencia_kg, 2)} kg`; cls = "bad"; }
  else { verdict = t.ingreso_kg === 0 ? "Sin registros todavía" : `Sin verificar · diferencia actual ${kg(t.diferencia_kg, 2)} kg`; cls = "na"; }
  const bar = (row) => el("div", { class: "bar", role: "img", "aria-label": row.aria }, row.parts,
    t.ingreso_kg ? el("span", { class: "tol lo", style: `left:${w(t.ingreso_kg - lim)}` }) : null,
    t.ingreso_kg ? el("span", { class: "tol", style: `left:${w(t.ingreso_kg + lim)}` }) : null);
  return el("section", { class: "panel" }, el("div", { class: "balance" },
    el("div", { class: "balance-head" }, el("h2", {}, "Cuadre de kilos"), el("span", { class: "verdict " + cls }, verdict)),
    el("p", { class: "muted", style: "margin:.3rem 0 0;font-size:.85rem" },
      `Ingreso = producto terminado + merma + desperdicio + evaporación + saldo en máquina. Tolerancia ${kg(tolUse, 2)} % (± ${kg(lim, 2)} kg), fijada por Costos.`,
      cls === "na" && t.ingreso_kg ? (dentro ? " Con los datos actuales cuadraría." : " Con los datos actuales no cuadraría.") : ""),
    el("div", { class: "bars" },
      el("div", { class: "bar-row" }, el("span", {}, "Ingresos"),
        bar({ aria: `Ingresos ${kg(t.ingreso_kg)} kg`, parts: [el("i", { class: "seg-ing", style: `width:${w(t.ingreso_kg)}` })] }),
        el("span", {}, `${kg(t.ingreso_kg)} kg`)),
      el("div", { class: "bar-row" }, el("span", {}, "Salidas"),
        bar({ aria: `Salidas ${kg(t.salidas_kg)} kg`, parts: segs.map(([k, c, l]) => el("i", { class: c, style: `width:${w(t[k])}`, title: `${l}: ${kg(t[k])} kg` })) }),
        el("span", {}, `${kg(t.salidas_kg)} kg`))),
    el("div", { class: "legend" }, segs.map(([k, , l, v]) => el("span", { style: `--c:var(${v})` }, `${l} ${kg(t[k])} kg`)))));
}

function formCabecera(h) {
  openForm({
    title: `Editar datos de ${h.codigo}`,
    fields: [
      { name: "turno", label: "Turno", type: "select", value: h.turno, options: [{ value: "DIA", label: "Día" }, { value: "NOCHE", label: "Noche" }] },
      { name: "maquina", label: "Máquina", type: "select", value: h.maquina, options: optMaquinas },
      { name: "orden_id", label: "Orden de trabajo", type: "select", value: h.orden_id, options: optOrdenes, int: true },
      { name: "responsable_id", label: "Responsable del turno", type: "select", value: h.responsable_id, options: optResponsables, int: true },
      { name: "saldo_inicial_kg", label: "Saldo inicial en máquina (kg)", type: "number", value: h.saldo_inicial_kg },
    ],
    onSubmit: async (v) => {
      const body = Object.fromEntries(Object.entries(v).filter(([, x]) => x !== null));
      await api("PATCH", "/api/hojas/" + h.id, body); toast("Datos actualizados."); reload();
    },
  });
}

function formConsumo(h, r) {
  openForm({
    title: r ? "Corregir consumo" : "Registrar consumo",
    intro: "Se guarda con tu usuario y la hora. Solo se aceptan códigos registrados en el catálogo.",
    fields: [
      { name: "articulo", label: "Materia prima o pigmento", type: "select", required: true, value: r?.articulo, options: optArticulos(["MP", "PIGMENTO", "PELETIZADO", "SCRAP"]), wide: true },
      { name: "kilos", label: "Kilos", type: "number", required: true, value: r?.kilos },
      { name: "lote_mp", label: "Lote de materia prima", value: r?.lote_mp, hint: "Opcional; permite conciliar por lote" },
    ],
    submit: r ? "Guardar corrección" : "Registrar consumo",
    onSubmit: async (v) => {
      v.unidad = "kg";
      if (r) await api("PUT", `/api/hojas/${h.id}/consumos/${r.id}`, v); else await POST(`/api/hojas/${h.id}/consumos`, v);
      toast(r ? "Consumo corregido." : "Consumo registrado."); reload();
    },
  });
}

function formProduccion(h, r) {
  const tipos = h.etapa === "BOBINAS" ? ["PT"] : h.etapa === "PELETIZADO" ? ["PELETIZADO"] : ["PT", "PELETIZADO"];
  openForm({
    title: r ? "Corregir producción" : "Registrar producción",
    intro: "Todo en kilogramos. Si hay merma, indica su motivo.",
    fields: [
      { name: "producto", label: "Producto", type: "select", required: true, value: r?.producto, options: optArticulos(tipos), wide: true },
      { name: "pt_kg", label: "Producto terminado (kg)", type: "number", required: true, value: r?.pt_kg },
      { name: "merma_kg", label: "Merma (kg)", type: "number", value: r?.merma_kg ?? 0, emptyAs: 0 },
      { name: "motivo_merma", label: "Motivo de la merma", value: r?.motivo_merma, wide: true },
      { name: "desperdicio_kg", label: "Desperdicio (kg)", type: "number", value: r?.desperdicio_kg ?? 0, emptyAs: 0 },
      { name: "evaporacion_kg", label: "Evaporación (kg)", type: "number", value: r?.evaporacion_kg ?? 0, emptyAs: 0 },
      { name: "saldo_maquina_kg", label: "Saldo en máquina (kg)", type: "number", value: r?.saldo_maquina_kg ?? 0, emptyAs: 0 },
    ],
    submit: r ? "Guardar corrección" : "Registrar producción",
    onSubmit: async (v) => {
      v.unidad = "kg";
      if (r) await api("PUT", `/api/hojas/${h.id}/producciones/${r.id}`, v); else await POST(`/api/hojas/${h.id}/producciones`, v);
      toast(r ? "Producción corregida." : "Producción registrada."); reload();
    },
  });
}

async function cerrarHoja(h) {
  try {
    const { resultado: r } = await POST(`/api/hojas/${h.id}/cerrar`);
    if (r.estado === "INCOMPLETO") toast(`La hoja sigue incompleta. Falta: ${r.faltantes.join(", ")}.`, true);
    else if (r.estado === "NO_CUADRA") toast(`La hoja no cuadra: diferencia de ${kg(r.diferencia_kg, 2)} kg (tolerancia ± ${kg(r.tolerancia_kg, 2)} kg). Corrige en origen.`, true);
    else toast("Hoja completa y cuadrada. Queda lista para el V°B° del responsable.");
    reload();
  } catch (e) { fail(e); }
}

function firmarHoja(h) {
  confirmBox(`Firmar V°B° de ${h.codigo}`, "Tu firma queda registrada con tu identidad, fecha y hora. La hoja se clasifica a tiempo o fuera de plazo según el cierre del turno.",
    "Firmar V°B°", async () => { const r = await POST(`/api/hojas/${h.id}/firmar`); toast(`Hoja firmada (${ESTADOS[r.plazo][0].toLowerCase()}).`); reload(); });
}

function anularHoja(h) {
  openForm({ title: `Anular ${h.codigo}`, intro: "La hoja anulada no se consolida ni cuenta en los indicadores. Queda registrada en auditoría.",
    fields: [{ name: "motivo", label: "Motivo de la anulación", required: true, wide: true }], submit: "Anular hoja",
    onSubmit: async (v) => { await POST(`/api/hojas/${h.id}/anular`, v); toast("Hoja anulada."); reload(); } });
}

// ------------------------------------------------------------------ APT y Kardex
ROUTES.apt = async (sub) => {
  sub = sub || "recepciones";
  const t = tabs([["#/apt/recepciones", "Recepciones"], ["#/apt/kardex", "Kardex"], ["#/apt/conteos", "Conteo físico"]], "#/apt/" + sub);
  if (sub === "kardex") return kardexView(t);
  if (sub === "conteos") return conteosView(t);
  const rows = await GET("/api/apt/recepciones");
  const esAlm = R.is("ALMACEN");
  render(
    pageHead("Almacén de producto terminado", "Lo recibido sin hoja firmada queda pendiente de parte y no se ofrece para la venta. Al confirmar los kilos verificados, el Kardex se actualiza.",
      esAlm ? [el("button", { class: "btn btn-primary", onclick: formRecepcion }, "Registrar recepción")] : []),
    t,
    panel("Recepciones de bobinas", table([
      { k: "hoja", label: "Hoja" }, { k: "estado_hoja", label: "Estado de la hoja", f: badge }, { k: "lote", label: "Lote" },
      { k: "producto", label: "Producto" }, { k: "kilos_recibidos", label: "Recibido kg", n: true },
      { k: "pt_hoja_kg", label: "Según hoja kg", n: true }, { k: "kilos_verificados", label: "Verificado kg", n: true },
      { k: "diferencia_kg", label: "Diferencia kg", n: true, f: (v) => (v === null ? "—" : kg(v, 2)) },
      { k: "estado", label: "Estado", f: badge },
      { k: "id", label: "", f: (id, r) => esAlm && r.estado !== "DISPONIBLE"
        ? el("button", { class: "btn btn-sm" + (r.estado === "RECIBIDO" ? " btn-primary" : ""), disabled: r.estado !== "RECIBIDO",
          title: r.estado !== "RECIBIDO" ? "Requiere el V°B° de la hoja" : null, onclick: () => formConfirmar(r) }, "Confirmar ingreso") : "" },
    ], rows, { empty: "No hay recepciones registradas." })));
};

async function formRecepcion() {
  const [hojas, recs] = await Promise.all([GET("/api/hojas?etapa=BOBINAS"), GET("/api/apt/recepciones")]);
  const usadas = new Set(recs.map((r) => r.hoja_id));
  const opts = hojas.filter((h) => h.estado !== "ANULADO" && !usadas.has(h.id))
    .map((h) => ({ value: h.id, label: `${h.codigo} · ${h.fecha} · lote ${h.lote} · ${ESTADOS[h.estado][0]}` }));
  openForm({ title: "Registrar recepción de bobinas", intro: "Si la hoja aún no tiene V°B°, la recepción queda pendiente de parte.",
    fields: [{ name: "hoja_id", label: "Hoja de producción", type: "select", required: true, options: opts, int: true, wide: true },
      { name: "kilos_recibidos", label: "Kilos recibidos", type: "number", required: true }],
    submit: "Registrar recepción",
    onSubmit: async (v) => { const r = await POST("/api/apt/recepciones", v); toast(`Recepción registrada: ${ESTADOS[r.estado][0].toLowerCase()}.`); reload(); } });
}

function formConfirmar(r) {
  openForm({ title: `Confirmar ingreso al APT · ${r.hoja}`, intro: `La hoja declara ${kg(r.pt_hoja_kg)} kg de producto terminado. Registra el peso real verificado.`,
    fields: [{ name: "kilos_verificados", label: "Kilos verificados", type: "number", required: true, value: r.kilos_recibidos }],
    submit: "Confirmar ingreso",
    onSubmit: async (v) => { const x = await POST(`/api/apt/recepciones/${r.id}/confirmar`, v); toast(`Ingreso confirmado. Diferencia frente a la hoja: ${kg(x.diferencia_kg, 2)} kg.`); reload(); } });
}

async function kardexView(t, almacen) {
  almacen = almacen || new URLSearchParams(location.hash.split("?")[1] || "").get("almacen") || "APT";
  const [saldos, movs] = await Promise.all([GET("/api/kardex/saldos?almacen=" + almacen), GET("/api/kardex?almacen=" + almacen)]);
  render(
    pageHead("Kardex", "Saldos y movimientos por artículo. El código de artículo y la cuenta de existencias acompañan cada movimiento."),
    t,
    el("div", { class: "filters", style: "padding:0 0 1rem;border:0" }, el("label", {}, "Almacén",
      el("select", { onchange: (e) => (location.hash = "#/apt/kardex?almacen=" + e.target.value) },
        [["APT", "Producto terminado"], ["MP", "Materia prima"], ["PELETIZADO", "Peletizado"]].map(([v, l]) => el("option", { value: v, selected: v === almacen }, l))))),
    el("div", { class: "split" },
      panel("Saldos", table([{ k: "articulo", label: "Código" }, { k: "descripcion", label: "Artículo" }, { k: "cuenta", label: "Cuenta" }, { k: "saldo_kg", label: "Saldo kg", n: true }], saldos)),
      panel("Movimientos", table([{ k: "creado_en", label: "Fecha" }, { k: "articulo", label: "Código" }, { k: "tipo", label: "Tipo", f: badge },
        { k: "kilos", label: "Kilos", n: true }, { k: "saldo_kg", label: "Saldo", n: true }, { k: "lote", label: "Lote" }, { k: "referencia", label: "Referencia" }], movs.slice(0, 60)))));
}

async function conteosView(t) {
  const rows = await GET("/api/inventario/conteos");
  const puede = R.is("ALMACEN", "ALMACEN_PELETIZADO");
  render(
    pageHead("Conteo físico", "Compara el conteo con el saldo del Kardex y deja la diferencia por artículo con fecha y responsable.",
      puede ? [el("button", { class: "btn btn-primary", onclick: () => openForm({ title: "Registrar conteo físico",
        fields: [{ name: "almacen", label: "Almacén", type: "select", required: true, options: R.is("ALMACEN") ? [{ value: "APT", label: "Producto terminado" }, { value: "MP", label: "Materia prima" }] : [{ value: "PELETIZADO", label: "Peletizado" }] },
          { name: "articulo", label: "Artículo", type: "select", required: true, options: optArticulos(), wide: true },
          { name: "conteo_kg", label: "Kilos contados", type: "number", required: true }],
        submit: "Registrar conteo",
        onSubmit: async (v) => { const c = await POST("/api/inventario/conteos", v); toast(`Diferencia frente al Kardex: ${kg(c.diferencia_kg, 2)} kg.`); reload(); } }) }, "Registrar conteo")] : []),
    t,
    panel("Conteos registrados", table([{ k: "fecha", label: "Fecha" }, { k: "almacen", label: "Almacén" }, { k: "articulo", label: "Artículo" },
      { k: "conteo_kg", label: "Conteo kg", n: true }, { k: "saldo_kardex_kg", label: "Kardex kg", n: true },
      { k: "diferencia_kg", label: "Diferencia kg", n: true, f: (v) => kg(v, 2) }, { k: "responsable", label: "Responsable" }], rows)));
}

// ------------------------------------------------------------------ materia prima
ROUTES.mp = async (sub) => {
  sub = (sub || "movimientos").split("?")[0];
  const t = tabs([["#/mp/movimientos", "Movimientos"], ["#/mp/lotes", "Lotes"], ["#/mp/pedidos", "Pedidos de MP"], ["#/mp/conciliacion", "Conciliación"]], "#/mp/" + sub);
  const acts = [];
  const ingresa = R.is("ALMACEN") || suplenteVigente();
  if (ingresa) acts.push(el("button", { class: "btn btn-primary", onclick: formIngresoMP }, "Registrar ingreso"),
    el("button", { class: "btn", onclick: formLoteImportado }, "Lote importado"));
  if (R.is("ALMACEN")) acts.push(el("button", { class: "btn", onclick: formSalidaMP }, "Registrar salida"));
  if (R.is("COMPRAS")) acts.push(el("button", { class: "btn btn-primary", onclick: formPedidoMP }, "Nuevo pedido de MP"));
  const head = pageHead("Materia prima", suplenteVigente() && !R.is("ALMACEN")
    ? `Estás designado como suplente para registrar ingresos hasta el ${S.user.suplente_hasta}. Se guardan las fechas de recepción y de registro.`
    : "Ingresos y salidas por lote con guía, parte y motivo; lotes importados con su peso neto; estado de guías por pedido.", acts);
  let body;
  if (sub === "lotes") {
    const rows = await GET("/api/mp/lotes");
    body = panel("Lotes", table([{ k: "codigo", label: "Lote" }, { k: "articulo", label: "Artículo" }, { k: "cubiculo", label: "Cubículo" },
      { k: "bruto_kg", label: "Bruto kg", n: true }, { k: "impurezas_kg", label: "Impurezas kg", n: true }, { k: "neto_kg", label: "Neto kg", n: true },
      { k: "esperado_kg", label: "Esperado kg", n: true }, { k: "diferencia_kg", label: "Diferencia kg", n: true, f: (v) => (v === null ? "—" : kg(v)) },
      { k: "estado", label: "Estado", f: badge }, { k: "decision_compras", label: "Decisión de Compras" },
      { k: "codigo", label: "", f: (c, r) => el("span", { class: "actions" },
        r.estado === "CON_DIFERENCIA" && R.is("COMPRAS") ? el("button", { class: "btn btn-sm btn-primary", onclick: () => formDecision(r) }, "Decidir") : null,
        !r.cerrado_en && R.is("ALMACEN") ? el("button", { class: "btn btn-sm", onclick: () => confirmBox(`Cerrar lote ${c}`, "Al cerrar el lote, la conciliación muestra la pérdida por humedad (lo recibido que no se entregó).", "Cerrar lote", async () => { await POST(`/api/mp/lotes/${c}/cerrar`); toast("Lote cerrado."); reload(); }) }, "Cerrar lote") : null) },
    ], rows));
  } else if (sub === "pedidos") {
    const rows = await GET("/api/mp/pedidos");
    body = panel("Pedidos de materia prima", table([{ k: "codigo", label: "Pedido" }, { k: "proveedor", label: "Proveedor" }, { k: "articulo", label: "Artículo" },
      { k: "origen", label: "Origen", f: (v) => (v === "IMPORTADO" ? "Importación" : "Nacional") }, { k: "cantidad_kg", label: "Pedido kg", n: true },
      { k: "acumulado_kg", label: "Con guía kg", n: true }, { k: "pendiente_kg", label: "Pendiente kg", n: true }, { k: "estado_guias", label: "Guías", f: badge }],
    rows, { onRow: verGuias, empty: "No hay pedidos de materia prima." }));
  } else if (sub === "conciliacion") {
    const rows = await GET("/api/mp/conciliacion");
    body = panel("Conciliación por lote", table([{ k: "lote", label: "Lote" }, { k: "articulo", label: "Artículo" },
      { k: "recibido_kg", label: "Recibido", n: true }, { k: "entregado_kg", label: "Entregado a producción", n: true },
      { k: "consumido_kg", label: "Consumido en hojas", n: true }, { k: "diferencia_entrega_consumo_kg", label: "Entregado − consumido", n: true },
      { k: "saldo_almacen_kg", label: "Saldo en almacén", n: true }, { k: "perdida_humedad_kg", label: "Humedad (lote cerrado)", n: true },
      { k: "estado_conciliacion", label: "Estado", f: (v) => el("span", { class: "badge " + (v === "CONCILIADO" ? "b-ok" : "b-warn") }, v === "CONCILIADO" ? "Conciliado" : v.replace("NO CONCILIABLE: ", "No conciliable: ")) }], rows));
  } else {
    const rows = await GET("/api/mp/movimientos");
    body = panel("Movimientos", table([{ k: "registrado_en", label: "Registro" }, { k: "fecha_recepcion", label: "Recepción" }, { k: "tipo", label: "Tipo", f: badge },
      { k: "articulo", label: "Artículo" }, { k: "lote", label: "Lote" }, { k: "guia", label: "Guía" }, { k: "parte", label: "Parte" },
      { k: "peso_kg", label: "Peso kg", n: true }, { k: "motivo", label: "Motivo" },
      { k: "registrado_por", label: "Registró", f: (v, r) => (r.por_suplente ? `${v} (suplente)` : v) }], rows));
  }
  render(head, t, body);
};

const optPedidosMP = (origen) => async () => (await GET("/api/mp/pedidos")).filter((p) => !origen || p.origen === origen)
  .map((p) => ({ value: p.id, label: `${p.codigo} · ${p.articulo} · ${kg(p.cantidad_kg)} kg · pendiente ${kg(p.pendiente_kg)}` }));

function formIngresoMP() {
  openForm({ title: "Registrar ingreso de materia prima", intro: "El peso se digita desde la balanza. El motivo es obligatorio (R1).",
    fields: [
      { name: "articulo", label: "Artículo", type: "select", required: true, options: optArticulos(["MP", "PIGMENTO", "PELETIZADO", "SCRAP"]), wide: true },
      { name: "pedido_mp_id", label: "Pedido de MP", type: "select", options: optPedidosMP(), int: true, wide: true },
      { name: "guia", label: "Guía de remisión", required: true }, { name: "parte", label: "Parte de ingreso", required: true },
      { name: "peso_kg", label: "Peso (kg)", type: "number", required: true }, { name: "lote", label: "Lote", required: true },
      { name: "fecha_recepcion", label: "Fecha de recepción", type: "date", required: true, value: today() },
      { name: "motivo", label: "Motivo", required: true, value: "Compra" },
    ], submit: "Registrar ingreso",
    onSubmit: async (v) => { await POST("/api/mp/ingresos", v); toast("Ingreso registrado."); reload(); } });
}

async function formSalidaMP() {
  const lotes = await GET("/api/mp/lotes");
  openForm({ title: "Registrar salida de materia prima", intro: "No se permite entregar más que el saldo del lote.",
    fields: [
      { name: "lote", label: "Lote", type: "select", required: true, options: lotes.filter((l) => !l.cerrado_en).map((l) => ({ value: l.codigo, label: `${l.codigo} · ${l.articulo}` })) },
      { name: "peso_kg", label: "Peso (kg)", type: "number", required: true },
      { name: "parte", label: "Parte de salida", required: true },
      { name: "orden_id", label: "Orden de trabajo", type: "select", options: optOrdenes, int: true },
      { name: "motivo", label: "Motivo", required: true, value: "Entrega a producción", wide: true },
    ], submit: "Registrar salida",
    onSubmit: async (v) => { v.articulo = lotes.find((l) => l.codigo === v.lote)?.articulo; await POST("/api/mp/salidas", v); toast("Salida registrada."); reload(); } });
}

function formLoteImportado() {
  openForm({ title: "Registrar lote importado", intro: "El neto es el bruto menos las impurezas separadas. Si el neto es menor que lo esperado, se avisa a Compras para que decida.",
    fields: [
      { name: "pedido_mp_id", label: "Pedido de importación", type: "select", required: true, options: optPedidosMP("IMPORTADO"), int: true, wide: true },
      { name: "codigo", label: "Código del lote", required: true }, { name: "cubiculo", label: "Cubículo", required: true },
      { name: "guia", label: "Guía de remisión", required: true }, { name: "fecha_recepcion", label: "Fecha de recepción", type: "date", required: true, value: today() },
      { name: "bruto_kg", label: "Peso bruto (kg)", type: "number", required: true }, { name: "impurezas_kg", label: "Impurezas separadas (kg)", type: "number", required: true },
      { name: "esperado_kg", label: "Kilos esperados del lote", type: "number", hint: "Si lo dejas vacío, se usa la cantidad del pedido" },
    ], submit: "Registrar lote",
    onSubmit: async (v) => { const l = await POST("/api/mp/lotes-importados", v); toast(`Neto ${kg(l.neto_kg)} kg · ${ESTADOS[l.estado][0].toLowerCase()}.`); location.hash = "#/mp/lotes"; reload(); } });
}

function formPedidoMP() {
  openForm({ title: "Nuevo pedido de materia prima", fields: [
    { name: "proveedor", label: "Proveedor", required: true, wide: true },
    { name: "articulo", label: "Artículo", type: "select", required: true, options: optArticulos(["MP", "PIGMENTO", "PELETIZADO"]), wide: true },
    { name: "cantidad_kg", label: "Cantidad (kg)", type: "number", required: true },
    { name: "origen", label: "Origen", type: "select", required: true, options: [{ value: "NACIONAL", label: "Nacional" }, { value: "IMPORTADO", label: "Importación" }] },
  ], submit: "Registrar pedido", onSubmit: async (v) => { await POST("/api/mp/pedidos", v); toast("Pedido registrado."); location.hash = "#/mp/pedidos"; reload(); } });
}

function formDecision(l) {
  openForm({ title: `Diferencia del lote ${l.codigo}`, intro: `Neto ${kg(l.neto_kg)} kg frente a ${kg(l.esperado_kg)} kg esperados (${kg(l.diferencia_kg)} kg). La decisión es de Compras; el sistema solo la registra.`,
    fields: [{ name: "decision", label: "Decisión", type: "select", required: true, options: [{ value: "REPOSICION", label: "Solicitar reposición" }, { value: "NOTA_CREDITO", label: "Solicitar nota de crédito" }, { value: "ACEPTAR_DIFERENCIA", label: "Aceptar la diferencia" }] },
      { name: "nota", label: "Nota", type: "textarea", wide: true }],
    submit: "Registrar decisión", onSubmit: async (v) => { await POST(`/api/compras/lotes/${l.codigo}/decision`, v); toast("Decisión registrada."); reload(); } });
}

function verGuias(p) {
  $("#modal-body").replaceChildren(el("header", {}, el("h2", {}, `Guías del pedido ${p.codigo}`), el("p", {}, p.mensaje)),
    el("div", { style: "padding:0 1.2rem 1.2rem" }, table([{ k: "guia", label: "Guía" }, { k: "fecha_recepcion", label: "Recepción" }, { k: "registrado_en", label: "Registro" }, { k: "peso_kg", label: "Peso kg", n: true }], p.guias, { empty: "Aún no hay guías registradas para este pedido." }),
      el("p", {}, `Pedido ${kg(p.cantidad_kg)} kg · con guía ${kg(p.acumulado_kg)} kg · pendiente ${kg(p.pendiente_kg)} kg`),
      el("footer", { style: "display:flex;justify-content:flex-end" }, el("button", { class: "btn", onclick: () => $("#modal").close() }, "Cerrar"))));
  $("#modal").showModal();
}

// ------------------------------------------------------------------ peletizado
ROUTES.peletizado = async () => {
  const [saldos, movs] = await Promise.all([GET("/api/peletizado/saldos"), GET("/api/peletizado/movimientos")]);
  render(
    pageHead("Almacén de peletizado", "Ingresos desde la planta de peletizado y entregas a extrusión, con su parte. No se entrega más que el saldo por tipo.",
      R.is("ALMACEN_PELETIZADO") ? [el("button", { class: "btn btn-primary", onclick: () => openForm({ title: "Registrar movimiento de peletizado", fields: [
        { name: "tipo", label: "Movimiento", type: "select", required: true, options: [{ value: "INGRESO", label: "Ingreso desde peletizado" }, { value: "SALIDA", label: "Entrega a extrusión" }] },
        { name: "articulo", label: "Tipo de peletizado", type: "select", required: true, options: optArticulos(["PELETIZADO"]) },
        { name: "kilos", label: "Kilos", type: "number", required: true }, { name: "parte", label: "Parte", required: true },
        { name: "origen", label: "Origen o destino", required: true, wide: true }, { name: "lote", label: "Lote" }],
        submit: "Registrar movimiento", onSubmit: async (v) => { const m = await POST("/api/peletizado/movimientos", v); toast(`Movimiento registrado. Saldo: ${kg(m.saldo_kg)} kg.`); reload(); } }) }, "Registrar movimiento")] : []),
    el("div", { class: "split" },
      panel("Saldo por tipo", table([{ k: "articulo", label: "Código" }, { k: "descripcion", label: "Tipo" }, { k: "saldo_kg", label: "Saldo kg", n: true }], saldos)),
      panel("Movimientos", table([{ k: "creado_en", label: "Fecha" }, { k: "tipo", label: "Tipo", f: badge }, { k: "articulo", label: "Código" },
        { k: "kilos", label: "Kilos", n: true }, { k: "referencia", label: "Parte" }, { k: "motivo", label: "Origen o destino" }], movs))));
};

// ------------------------------------------------------------------ calidad
ROUTES.calidad = async (sub) => {
  sub = sub || "calibraciones";
  const t = tabs([["#/calidad/calibraciones", "Calibraciones"], ["#/calidad/no-conformes", "No conformes"], ["#/calidad/reingresos", "Reciclaje interno"]], "#/calidad/" + sub);
  const jefe = R.is("JEFE_PLANTA");
  let body, acts = [];
  if (sub === "no-conformes") {
    const rows = await GET("/api/calidad/no-conformes");
    if (jefe) acts.push(el("button", { class: "btn btn-primary", onclick: () => openForm({ title: "Declarar producto no conforme", intro: "Si el lote ya está en el APT, sus kilos salen del disponible para la venta.", fields: [
      { name: "lote", label: "Lote", required: true }, { name: "orden_id", label: "Orden de trabajo", type: "select", options: async () => (await GET("/api/ordenes")).map((o) => ({ value: o.id, label: o.codigo })), int: true },
      { name: "producto", label: "Producto", type: "select", required: true, options: optArticulos(["PT", "PELETIZADO"]), wide: true },
      { name: "kilos", label: "Kilos", type: "number", required: true }, { name: "motivo", label: "Motivo", required: true, wide: true }],
      submit: "Registrar no conforme", onSubmit: async (v) => { await POST("/api/calidad/no-conformes", v); toast("Producto no conforme registrado."); reload(); } }) }, "Declarar no conforme"));
    body = panel("Producto no conforme", table([{ k: "registrado_en", label: "Fecha" }, { k: "lote", label: "Lote" }, { k: "producto", label: "Producto" },
      { k: "kilos", label: "Kilos", n: true }, { k: "motivo", label: "Motivo" }, { k: "en_apt", label: "Excluido del APT", f: (v) => (v ? "Sí" : "No") },
      { k: "estado", label: "Estado", f: badge },
      { k: "id", label: "", f: (id, r) => jefe && r.estado === "NO_CONFORME" ? el("button", { class: "btn btn-sm", onclick: () => formReingreso("NO_CONFORME", r) }, "Enviar a reciclaje") : "" }], rows));
  } else if (sub === "reingresos") {
    const rows = await GET("/api/calidad/reingresos");
    body = panel("Reingresos como scrap interno", table([{ k: "registrado_en", label: "Fecha" }, { k: "origen", label: "Origen", f: (v) => (v === "CALIBRACION" ? "Prueba de calibración" : "Producto no conforme") },
      { k: "orden", label: "Orden" }, { k: "lote_origen", label: "Lote de origen" }, { k: "kilos", label: "Kilos", n: true }], rows));
  } else {
    const rows = await GET("/api/calidad/calibraciones");
    if (jefe) acts.push(el("button", { class: "btn btn-primary", onclick: () => openForm({ title: "Registrar calibración y V°B°", intro: "Queda vinculada a la orden, la máquina y el lote, con tu V°B° de conformidad.", fields: [
      { name: "orden_id", label: "Orden de trabajo", type: "select", required: true, options: optOrdenes, int: true, wide: true },
      { name: "maquina", label: "Máquina", type: "select", required: true, options: optMaquinas }, { name: "lote", label: "Lote", required: true },
      { name: "medida_anterior", label: "Medida anterior" }, { name: "medida_calibrada", label: "Medida calibrada", required: true },
      { name: "kilos_prueba", label: "Kilos de prueba", type: "number", required: true },
      { name: "resultado", label: "Resultado", type: "select", required: true, options: [{ value: "CONFORME", label: "Conforme" }, { value: "NO_CONFORME", label: "No conforme" }] }],
      submit: "Registrar con V°B°", onSubmit: async (v) => { await POST("/api/calidad/calibraciones", v); toast("Calibración registrada."); reload(); } }) }, "Registrar calibración"));
    body = panel("Calibraciones", table([{ k: "vb_en", label: "V°B°" }, { k: "orden", label: "Orden" }, { k: "maquina", label: "Máquina" }, { k: "lote", label: "Lote" },
      { k: "medida_anterior", label: "Medida anterior" }, { k: "medida_calibrada", label: "Medida calibrada" }, { k: "kilos_prueba", label: "Prueba kg", n: true },
      { k: "resultado", label: "Resultado", f: badge },
      { k: "id", label: "", f: (id, r) => jefe && !r.reingresada ? el("button", { class: "btn btn-sm", onclick: () => formReingreso("CALIBRACION", r) }, "Enviar prueba a reciclaje") : (r.reingresada ? "Reciclada" : "") }], rows));
  }
  render(pageHead("Calibración y calidad", "La conformidad la decide el Jefe de Planta. La prueba de calibración y lo fallado vuelven como scrap interno vinculado a la orden.", acts), t, body);
};

function formReingreso(origen, r) {
  openForm({ title: "Enviar a reciclaje interno", intro: "Se registra un ingreso de scrap interno a materia prima, vinculado a la orden y al lote de origen.", fields: [
    { name: "orden_id", label: "Orden de trabajo", type: "select", required: true, value: r.orden_id, options: async () => (await GET("/api/ordenes")).map((o) => ({ value: o.id, label: o.codigo })), int: true },
    { name: "lote_origen", label: "Lote de origen", required: true, value: r.lote },
    { name: "kilos", label: "Kilos", type: "number", required: true, value: r.kilos_prueba ?? r.kilos }],
    submit: "Registrar reingreso",
    onSubmit: async (v) => { await POST("/api/calidad/reingresos", { ...v, origen, origen_id: r.id }); toast("Reingreso registrado como scrap interno."); location.hash = "#/calidad/reingresos"; reload(); } });
}

// ------------------------------------------------------------------ ventas
ROUTES.ventas = async (sub) => {
  sub = sub || "pedidos";
  const t = tabs([["#/ventas/pedidos", "Pedidos"], ["#/ventas/disponibilidad", "Disponibilidad"], ["#/ventas/despachos", "Despachos"]], "#/ventas/" + sub);
  const acts = R.is("VENDEDOR") ? [el("button", { class: "btn btn-primary", onclick: formPedido }, "Registrar pedido")] : [];
  let body;
  if (sub === "disponibilidad") {
    const rows = await GET("/api/disponibilidad");
    body = panel("Disponibilidad de producto terminado", table([{ k: "producto", label: "Código" }, { k: "descripcion", label: "Producto" },
      { k: "disponible_kg", label: "Disponible kg", n: true }, { k: "pendiente_de_parte_kg", label: "Pendiente de parte kg", n: true }], rows));
  } else if (sub === "despachos") {
    const rows = await GET("/api/despachos");
    body = panel("Despachos", table([{ k: "registrado_en", label: "Fecha" }, { k: "pedido", label: "Pedido" }, { k: "guia", label: "Guía" },
      { k: "parte_salida", label: "Parte de salida" }, { k: "kilos", label: "Kilos", n: true }, { k: "registrado_por", label: "Registró" }], rows));
  } else {
    const rows = await GET("/api/pedidos");
    body = panel("Pedidos", table([{ k: "codigo", label: "Pedido" }, { k: "cliente", label: "Cliente" }, { k: "producto", label: "Producto" },
      { k: "cantidad_kg", label: "Cantidad kg", n: true }, { k: "despachado_kg", label: "Despachado kg", n: true },
      { k: "fecha_comprometida", label: "Comprometida" }, { k: "fecha_entrega_real", label: "Entrega real" },
      { k: "cumplimiento", label: "Cumplimiento" }, { k: "estado", label: "Estado", f: badge }, { k: "vendedor", label: "Vendedor" },
      { k: "id", label: "", f: (id, r) => el("span", { class: "actions" },
        R.is("ALMACEN") && ["REGISTRADO", "EN_PRODUCCION", "DESPACHO_PARCIAL"].includes(r.estado) ? el("button", { class: "btn btn-sm", onclick: () => formDespacho(r) }, "Despachar") : null,
        R.is("VENDEDOR", "ALMACEN") && ["DESPACHADO", "DESPACHO_PARCIAL"].includes(r.estado) ? el("button", { class: "btn btn-sm btn-primary", onclick: () => formEntrega(r) }, "Registrar entrega") : null) }], rows));
  }
  render(pageHead("Pedidos y despacho", "Pedido del cliente, disponibilidad real del APT, salida con guía y fecha real de entrega.", acts), t, body);
};

function formPedido() {
  openForm({ title: "Registrar pedido", fields: [
    { name: "cliente", label: "Cliente", required: true, wide: true },
    { name: "producto", label: "Producto", type: "select", required: true, options: optArticulos(["PT"]), wide: true },
    { name: "medida", label: "Medida", required: true }, { name: "espesor", label: "Espesor", required: true },
    { name: "color", label: "Color", required: true }, { name: "cantidad_kg", label: "Cantidad (kg)", type: "number", required: true },
    { name: "fecha_solicitada", label: "Fecha solicitada", type: "date", required: true }, { name: "fecha_comprometida", label: "Fecha comprometida", type: "date", required: true }],
    submit: "Registrar pedido", onSubmit: async (v) => { const p = await POST("/api/pedidos", v); toast(`Pedido ${p.codigo} registrado.`); reload(); } });
}

async function formDespacho(p) {
  const d = (await GET("/api/disponibilidad?producto=" + p.producto))[0];
  openForm({ title: `Despachar ${p.codigo}`, intro: `${p.producto}: ${kg(d.disponible_kg)} kg disponibles en el APT. Pendiente del pedido: ${kg(p.cantidad_kg - p.despachado_kg)} kg.`, fields: [
    { name: "guia", label: "Guía de remisión", required: true }, { name: "parte_salida", label: "Parte de salida", required: true },
    { name: "kilos", label: "Kilos", type: "number", required: true, value: Math.min(p.cantidad_kg - p.despachado_kg, d.disponible_kg) }],
    submit: "Registrar despacho", onSubmit: async (v) => { await POST("/api/despachos", { ...v, pedido_id: p.id }); toast("Despacho registrado; el Kardex se descontó."); reload(); } });
}

function formEntrega(p) {
  openForm({ title: `Registrar entrega de ${p.codigo}`, intro: `Fecha comprometida: ${p.fecha_comprometida}. Al registrar la fecha real, el pedido se cierra.`, fields: [
    { name: "fecha_entrega_real", label: "Fecha real de entrega", type: "date", required: true, value: today() }],
    submit: "Registrar entrega", onSubmit: async (v) => { const r = await POST(`/api/pedidos/${p.id}/entrega`, v); toast(`Pedido cerrado: ${r.cumplimiento.toLowerCase()}.`); reload(); } });
}

// ------------------------------------------------------------------ órdenes
ROUTES.ordenes = async () => {
  const rows = await GET("/api/ordenes");
  const acts = [];
  if (R.is("JEFATURA_PLANTA")) acts.push(el("button", { class: "btn btn-primary", onclick: () => formOrden(false) }, "Orden para pedido"));
  if (R.is("GERENTE")) acts.push(el("button", { class: "btn btn-primary", onclick: () => formOrden(true) }, "Orden para stock"));
  render(pageHead("Órdenes de trabajo", "Cada orden se vincula a un pedido o a una decisión de la Gerencia de producir para stock.", acts),
    panel("Órdenes", table([{ k: "codigo", label: "Orden" }, { k: "tipo", label: "Tipo", f: (v) => (v === "STOCK" ? "Stock" : "Pedido") },
      { k: "pedido", label: "Pedido" }, { k: "producto", label: "Producto" }, { k: "medida", label: "Medida" }, { k: "color", label: "Color" },
      { k: "cantidad_kg", label: "Cantidad kg", n: true }, { k: "resina_virgen", label: "Resina virgen", f: (v) => (v ? "Sí" : "No") },
      { k: "decision_gerencia", label: "Decisión de Gerencia" }, { k: "estado", label: "Estado", f: badge },
      { k: "id", label: "", f: (id, r) => R.is("JEFATURA_PLANTA", "GERENTE") && r.estado === "ABIERTA"
        ? el("button", { class: "btn btn-sm", onclick: () => confirmBox(`Cerrar ${r.codigo}`, "Una orden cerrada ya no admite hojas nuevas.", "Cerrar orden", async () => { await POST(`/api/ordenes/${id}/cerrar`); reload(); }) }, "Cerrar") : "" }], rows)));
};

async function formOrden(stock) {
  const pedidos = stock ? [] : (await GET("/api/pedidos")).filter((p) => ["REGISTRADO", "EN_PRODUCCION"].includes(p.estado));
  openForm({ title: stock ? "Orden de producción para stock" : "Orden de trabajo para pedido", fields: [
    stock ? { name: "decision_gerencia", label: "Decisión de la Gerencia", required: true, wide: true }
      : { name: "pedido_id", label: "Pedido", type: "select", required: true, int: true, wide: true, options: pedidos.map((p) => ({ value: p.id, label: `${p.codigo} · ${p.cliente} · ${p.producto} · ${kg(p.cantidad_kg)} kg` })) },
    { name: "producto", label: "Producto", type: "select", required: true, options: optArticulos(["PT", "PELETIZADO"]), wide: true },
    { name: "medida", label: "Medida", required: true }, { name: "color", label: "Color", required: true },
    { name: "cantidad_kg", label: "Cantidad (kg)", type: "number", required: true },
    { name: "resina_virgen", label: "Requiere resina virgen", type: "checkbox" }],
    submit: "Registrar orden", onSubmit: async (v) => { if (stock) v.para_stock = true; const o = await POST("/api/ordenes", v); toast(`Orden ${o.codigo} registrada.`); reload(); } });
}

// ------------------------------------------------------------------ costos
function semanaActual() {
  const d = new Date(); const day = (d.getDay() + 6) % 7;
  const ini = new Date(d); ini.setDate(d.getDate() - day - 7);
  const fin = new Date(ini); fin.setDate(ini.getDate() + 6);
  return [ini.toISOString().slice(0, 10), fin.toISOString().slice(0, 10)];
}

ROUTES.costos = async () => {
  const esCostos = R.is("COSTOS");
  const lista = await GET("/api/costos/consolidados");
  const out = el("div");
  const [d0, h0] = semanaActual();
  const desde = el("input", { type: "date", value: d0 }); const hasta = el("input", { type: "date", value: h0 });
  const ver = async () => {
    try {
      const c = await GET(`/api/costos/consolidado?desde=${desde.value}&hasta=${hasta.value}`);
      out.replaceChildren(
        el("div", { class: "callout" }, `${c.total_hojas} hojas firmadas y cuadradas listas para consolidar; ${c.pendientes.length} pendientes que no se incluyen.`),
        panel("Totales por etapa", table([{ k: "etapa", label: "Etapa", f: ETAPA }, { k: "hojas", label: "Hojas", n: true }, { k: "ingreso_kg", label: "Ingreso", n: true },
          { k: "pt_kg", label: "Producto terminado", n: true }, { k: "merma_kg", label: "Merma", n: true }, { k: "desperdicio_kg", label: "Desperdicio", n: true },
          { k: "evaporacion_kg", label: "Evaporación", n: true }, { k: "saldo_maquina_kg", label: "Saldo en máquina", n: true }], c.por_etapa, { empty: "No hay hojas para consolidar en el período." }),
        esCostos && c.total_hojas ? el("button", { class: "btn btn-primary", onclick: () => confirmBox("Confirmar consolidado", `Se consolidan ${c.total_hojas} hojas del ${desde.value} al ${hasta.value}. Después ya no se pueden modificar.`, "Confirmar consolidado", async () => { await POST("/api/costos/consolidados", { desde: desde.value, hasta: hasta.value }); toast("Consolidado confirmado. Ya puedes descargar el archivo para Contasis."); reload(); }) }, "Confirmar consolidado") : null),
        panel("Por etapa, lote, turno y semana", table([{ k: "semana", label: "Semana" }, { k: "etapa", label: "Etapa", f: ETAPA }, { k: "lote", label: "Lote" }, { k: "turno", label: "Turno", f: TURNO },
          { k: "hojas", label: "Hojas", n: true }, { k: "pt_kg", label: "Producto terminado", n: true }, { k: "merma_kg", label: "Merma", n: true }, { k: "desperdicio_kg", label: "Desperdicio", n: true }], c.grupos)),
        panel("Hojas pendientes (no se exportan)", table([{ k: "codigo", label: "Hoja" }, { k: "fecha", label: "Fecha" }, { k: "turno", label: "Turno", f: TURNO }, { k: "etapa", label: "Etapa", f: ETAPA },
          { k: "estado", label: "Estado", f: badge }, { k: "responsable", label: "Responsable" }, { k: "motivo", label: "Motivo" }], c.pendientes, { empty: "Sin pendientes en el período.", onRow: (r) => (location.hash = "#/hojas?estado=" + r.estado) })),
        panel("Líneas del archivo para Contasis (formato provisional)", table([{ k: "semana", label: "Semana" }, { k: "etapa", label: "Etapa", f: ETAPA }, { k: "lote", label: "Lote" }, { k: "turno", label: "Turno", f: TURNO },
          { k: "concepto", label: "Concepto" }, { k: "codigo_articulo", label: "Código" }, { k: "kilos", label: "Kilos", n: true }], c.lineas)));
    } catch (e) { out.replaceChildren(el("div", { class: "callout warn" }, e.detail)); }
  };
  render(
    pageHead("Consolidado para Costos", "Solo entran hojas firmadas y cuadradas. El costo se calcula en Contasis; el SICOB entrega los kilos por etapa con el código de cada artículo."),
    panel("Consolidados confirmados", table([{ k: "codigo", label: "Consolidado" }, { k: "desde", label: "Desde" }, { k: "hasta", label: "Hasta" },
      { k: "total_hojas", label: "Hojas", n: true }, { k: "total_pt_kg", label: "Producto terminado kg", n: true }, { k: "confirmado_en", label: "Confirmado" },
      { k: "id", label: "", f: (id, r) => esCostos ? el("button", { class: "btn btn-sm", onclick: () => descargar(`/api/costos/consolidados/${id}/archivo`, `SICOB_${r.codigo}.csv`) }, "Descargar archivo") : "" }], lista, { empty: "Aún no hay consolidados confirmados." })),
    esCostos ? el("section", { class: "panel" }, el("div", { class: "filters" }, el("label", {}, "Desde", desde), el("label", {}, "Hasta", hasta),
      el("button", { class: "btn btn-dark", onclick: ver }, "Ver consolidado del período"))) : null,
    out);
  if (esCostos) await ver();
};

async function descargar(url, nombre) {
  const r = await fetch(url, { headers: { Authorization: "Bearer " + S.token } });
  if (!r.ok) return fail({ detail: "No se pudo generar el archivo." });
  const a = el("a", { href: URL.createObjectURL(await r.blob()), download: nombre });
  document.body.append(a); a.click(); a.remove();
}

// ------------------------------------------------------------------ indicadores
ROUTES.kpi = async () => {
  const mesIn = el("input", { type: "month", value: today().slice(0, 7) });
  const out = el("div");
  const ver = async () => {
    const k = await GET("/api/kpi?mes=" + mesIn.value);
    const tile = (v, label, sub) => el("div", { class: "kpi" }, el("b", {}, pct(v)), el("span", {}, label), el("div", { class: "meter" }, el("i", { style: `width:${v || 0}%` })), el("span", { class: "hint" }, sub));
    out.replaceChildren(
      el("div", { class: "kpis" },
        tile(k.total.kpi01_pct, "Hojas completas y firmadas a tiempo (KPI-01)", `${k.total.a_tiempo} de ${k.total.hojas} hojas`),
        tile(k.total.kpi10_pct, "Hojas que cuadran en kilos (KPI-10)", `${k.total.cuadradas} de ${k.total.hojas} hojas`)),
      panel("Detalle por turno y etapa", table([{ k: "turno", label: "Turno", f: TURNO }, { k: "etapa", label: "Etapa", f: ETAPA }, { k: "hojas", label: "Hojas", n: true },
        { k: "a_tiempo", label: "A tiempo", n: true }, { k: "kpi01_pct", label: "KPI-01", n: true, f: pct }, { k: "cuadradas", label: "Cuadradas", n: true },
        { k: "kpi10_pct", label: "KPI-10", n: true, f: pct }], k.detalle, { empty: "No hay hojas con producción en el mes." })),
      el("p", { class: "muted" }, k.nota));
  };
  mesIn.addEventListener("change", ver);
  render(pageHead("Indicadores", "Disciplina del parte por turno y etapa. Las metas las fija la Gerencia.", [el("label", {}, "Mes", mesIn)]), out);
  await ver();
};

// ------------------------------------------------------------------ avisos
ROUTES.avisos = async () => {
  const rows = await GET("/api/avisos");
  render(pageHead("Avisos", "Hojas que vencieron el plazo sin quedar firmadas y diferencias que requieren una decisión. El sistema avisa; la decisión es de las personas."),
    el("section", { class: "panel" }, rows.length ? rows.map(noticeRow) : el("div", { class: "empty" }, "No tienes avisos.")));
};

// ------------------------------------------------------------------ auditoría
ROUTES.auditoria = async () => {
  const f = { resultado: "", entidad: "" };
  const box = el("div");
  const load = async () => {
    const rows = await GET("/api/auditoria?" + new URLSearchParams(Object.entries(f).filter(([, v]) => v)));
    box.replaceChildren(table([{ k: "fecha", label: "Fecha" }, { k: "usuario", label: "Usuario" }, { k: "rol", label: "Rol" }, { k: "accion", label: "Acción" },
      { k: "entidad", label: "Entidad" }, { k: "entidad_id", label: "Id" }, { k: "resultado", label: "Resultado", f: badge },
      { k: "valor_anterior", label: "Valor anterior", f: (v) => (v ? el("span", { class: "mono" }, v.slice(0, 160)) : "—") },
      { k: "detalle", label: "Detalle" }], rows));
  };
  const sel = (k, label, opts) => el("label", {}, label, el("select", { onchange: (e) => { f[k] = e.target.value; load(); } }, el("option", { value: "" }, "Todos"), opts.map(([v, l]) => el("option", { value: v }, l))));
  render(pageHead("Auditoría", "Toda creación, modificación, firma y anulación, y todo intento denegado, con usuario, fecha y valor anterior."),
    el("section", { class: "panel" }, el("div", { class: "filters" },
      sel("resultado", "Resultado", [["OK", "Permitido"], ["DENEGADO", "Denegado"]]),
      sel("entidad", "Entidad", ["hoja", "recepcion_apt", "movimiento_mp", "lote_mp", "pedido", "orden_trabajo", "consolidado", "parametro", "usuario", "sesion"].map((x) => [x, x]))), box));
  await load();
};

// ------------------------------------------------------------------ administración
ROUTES.admin = async (sub) => {
  sub = sub || (R.is("COSTOS") ? "parametros" : "usuarios");
  const items = [];
  if (R.is("ADMIN", "GERENTE")) items.push(["#/admin/usuarios", "Usuarios y suplentes"]);
  items.push(["#/admin/parametros", "Parámetros"]);
  if (R.is("ADMIN")) items.push(["#/admin/catalogo", "Catálogo"]);
  const t = tabs(items, "#/admin/" + sub);
  let body, acts = [];
  if (sub === "parametros") {
    const ps = await GET("/api/parametros");
    const nombres = { tolerancia_cuadre_pct: "Tolerancia de cuadre (%)", plazo_parte_min: "Plazo para firmar el parte (minutos)",
      turno_DIA_inicio: "Inicio turno día", turno_DIA_fin: "Fin turno día", turno_NOCHE_inicio: "Inicio turno noche", turno_NOCHE_fin: "Fin turno noche" };
    body = panel("Parámetros de operación", table([{ k: "clave", label: "Parámetro", f: (v) => nombres[v] || v }, { k: "valor", label: "Valor" },
      { k: "edita", label: "Lo define", f: (v) => v.map((r) => (r === "COSTOS" ? "Costos" : "Gerencia")).join(", ") },
      { k: "actualizado_en", label: "Última modificación", f: (v, r) => (v ? `${v} (${r.actualizado_por})` : "Valor inicial") },
      { k: "clave", label: "", f: (k, r) => r.edita.includes(S.user.rol) ? el("button", { class: "btn btn-sm", onclick: () => openForm({ title: nombres[k], fields: [{ name: "valor", label: "Nuevo valor", required: true, value: r.valor, hint: k.startsWith("turno") ? "Formato HH:MM" : null }], onSubmit: async (v) => { await api("PUT", "/api/parametros/" + k, v); toast("Parámetro actualizado."); reload(); } }) }, "Cambiar") : "" }], ps));
  } else if (sub === "catalogo") {
    const [arts, maqs] = await Promise.all([GET("/api/articulos"), GET("/api/maquinas")]);
    acts.push(el("button", { class: "btn", onclick: () => openForm({ title: "Nuevo artículo", fields: [
      { name: "codigo", label: "Código", required: true, hint: "Mayúsculas, números y guiones" }, { name: "descripcion", label: "Descripción", required: true },
      { name: "tipo", label: "Tipo", type: "select", required: true, options: ["MP", "PIGMENTO", "PELETIZADO", "PT", "SCRAP"] },
      { name: "cuenta", label: "Cuenta de existencias", required: true }], onSubmit: async (v) => { await POST("/api/articulos", v); delete cache.art; toast("Artículo creado."); reload(); } }) }, "Nuevo artículo"),
    el("button", { class: "btn", onclick: () => openForm({ title: "Nueva máquina", fields: [
      { name: "codigo", label: "Código", required: true }, { name: "descripcion", label: "Descripción", required: true },
      { name: "etapa", label: "Etapa", type: "select", required: true, options: [{ value: "BOBINAS", label: "Bobinas" }, { value: "PELETIZADO", label: "Peletizado" }] }],
      onSubmit: async (v) => { await POST("/api/maquinas", v); delete cache.maq; toast("Máquina creada."); reload(); } }) }, "Nueva máquina"));
    body = el("div", { class: "split" },
      panel("Artículos", table([{ k: "codigo", label: "Código" }, { k: "descripcion", label: "Descripción" }, { k: "tipo", label: "Tipo" }, { k: "cuenta", label: "Cuenta" }], arts)),
      panel("Máquinas", table([{ k: "codigo", label: "Código" }, { k: "descripcion", label: "Descripción" }, { k: "etapa", label: "Etapa", f: ETAPA }], maqs)));
  } else {
    const us = await GET("/api/usuarios");
    const roles = await GET("/api/roles");
    if (R.is("ADMIN")) acts.push(el("button", { class: "btn btn-primary", onclick: () => openForm({ title: "Nuevo usuario", intro: "Usa un alias de rol; no registres nombres ni datos personales.", fields: [
      { name: "username", label: "Usuario", required: true, hint: "Minúsculas, números, punto o guion" }, { name: "alias", label: "Alias de rol", required: true },
      { name: "rol", label: "Rol", type: "select", required: true, options: roles.map((r) => ({ value: r.rol, label: r.nombre })), wide: true },
      { name: "password", label: "Contraseña inicial", type: "password", required: true, hint: "Mínimo 8 caracteres" }],
      onSubmit: async (v) => { await POST("/api/usuarios", v); toast("Usuario creado."); reload(); } }) }, "Nuevo usuario"));
    body = panel("Usuarios", table([{ k: "username", label: "Usuario" }, { k: "alias", label: "Alias" }, { k: "rol_nombre", label: "Rol" },
      { k: "activo", label: "Activo", f: (v) => (v ? "Sí" : "No") },
      { k: "suplente_mp", label: "Suplente de ingresos MP", f: (v, r) => (v ? `${r.suplente_desde} a ${r.suplente_hasta}` : "—") },
      { k: "id", label: "", f: (id, r) => el("span", { class: "actions" },
        R.is("ADMIN") ? el("button", { class: "btn btn-sm", onclick: async () => { try { await api("PATCH", "/api/usuarios/" + id, { activo: !r.activo }); reload(); } catch (e) { fail(e); } } }, r.activo ? "Desactivar" : "Activar") : null,
        R.is("GERENTE") && !r.suplente_mp ? el("button", { class: "btn btn-sm", onclick: () => openForm({ title: `Designar suplente: ${r.alias}`, intro: "Podrá registrar ingresos de materia prima cuando el encargado no esté disponible.", fields: [
          { name: "desde", label: "Desde", type: "date", required: true, value: today() }, { name: "hasta", label: "Hasta", type: "date", required: true }],
          submit: "Designar suplente", onSubmit: async (v) => { await POST("/api/suplentes", { ...v, usuario_id: id }); toast("Suplente designado."); reload(); } }) }, "Designar suplente") : null,
        R.is("GERENTE") && r.suplente_mp ? el("button", { class: "btn btn-sm btn-ghost", onclick: async () => { await api("DELETE", "/api/suplentes/" + id); toast("Designación revocada."); reload(); } }, "Revocar suplencia") : null) }], us));
  }
  render(pageHead("Administración", "Usuarios por rol, suplencias autorizadas por la Gerencia, parámetros de operación y catálogo.", acts), t, body);
};

// ------------------------------------------------------------------ sesión
async function login(ev) {
  ev.preventDefault();
  const fd = new FormData(ev.target);
  $("#login-error").textContent = "";
  try {
    const r = await api("POST", "/api/auth/login", { username: fd.get("username").trim().toLowerCase(), password: fd.get("password") });
    S.token = r.token; localStorage.setItem("sicob_token", r.token); S.user = r.usuario;
    start();
  } catch (e) { $("#login-error").textContent = e.detail; }
}

function logout(silent) {
  if (S.token && !silent) api("POST", "/api/auth/logout").catch(() => {});
  S.token = null; S.user = null; localStorage.removeItem("sicob_token");
  Object.keys(cache).forEach((k) => delete cache[k]);
  $("#app").hidden = true; $("#login").hidden = false;
}

function start() {
  $("#login").hidden = true; $("#app").hidden = false;
  renderNav();
  if (!location.hash || location.hash === "#/") location.hash = "#/inicio"; else router();
}

$("#login-form").addEventListener("submit", login);
$("#logout").addEventListener("click", () => logout(false));
$("#menu-btn").addEventListener("click", () => $("#side").classList.toggle("open"));
(async () => {
  if (S.token) {
    try { S.user = await GET("/api/auth/me"); return start(); } catch (_) { /* token vencido */ }
  }
  logout(true);
})();
