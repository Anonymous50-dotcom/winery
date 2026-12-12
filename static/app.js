const API = "/api";

const state = {
    token: localStorage.getItem("access") || null,
    username: localStorage.getItem("user") || null,
    selectedBatch: null,
    selectedCard: null,
    cards: [],
};

/* ---------- утилиты ---------- */

async function api(path, options = {}) {
    const headers = { "Content-Type": "application/json", ...(options.headers || {}) };
    if (state.token) headers.Authorization = `Bearer ${state.token}`;

    const res = await fetch(`${API}${path}`, { ...options, headers });
    if (res.status === 401 && !path.includes("/auth/")) {
        logout();
        throw new Error("Сессия истекла, войдите снова.");
    }
    const text = await res.text();
    const data = text ? JSON.parse(text) : null;
    if (!res.ok) {
        const msg = data && (data.detail || JSON.stringify(data));
        throw new Error(msg || `Ошибка ${res.status}`);
    }
    return data;
}

const $ = (sel) => document.querySelector(sel);
const clearNode = (node) => { while (node.firstChild) node.removeChild(node.firstChild); };

function cell(text) {
    const td = document.createElement("td");
    td.textContent = text == null ? "—" : String(text);
    return td;
}

function fmtDate(iso) {
    if (!iso) return "—";
    return new Date(iso).toLocaleString("ru-RU", { dateStyle: "short", timeStyle: "short" });
}

/* ---------- авторизация ---------- */

async function login(username, password) {
    const res = await fetch(`${API}/auth/token/`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ username, password }),
    });
    if (!res.ok) throw new Error("Неверный логин или пароль.");
    const data = await res.json();
    state.token = data.access;
    state.username = username;
    localStorage.setItem("access", data.access);
    localStorage.setItem("refresh", data.refresh);
    localStorage.setItem("user", username);
    renderAuth();
    await loadAll();
}

function logout() {
    state.token = null;
    state.username = null;
    state.selectedBatch = null;
    state.selectedCard = null;
    localStorage.removeItem("access");
    localStorage.removeItem("refresh");
    localStorage.removeItem("user");
    renderAuth();
}

function renderAuth() {
    const logged = Boolean(state.token);
    $("#login-panel").hidden = logged;
    $("#work-panel").hidden = !logged;
    $("#user-label").textContent = logged ? state.username : "не авторизован";
    $("#logout-btn").hidden = !logged;
}

/* ---------- вкладки ---------- */

function initTabs() {
    document.querySelectorAll(".tab").forEach((btn) => {
        btn.addEventListener("click", () => {
            document.querySelectorAll(".tab").forEach((b) => b.classList.remove("active"));
            btn.classList.add("active");
            document.querySelectorAll(".tab-content").forEach((c) => { c.hidden = true; });
            $(`#tab-${btn.dataset.tab}`).hidden = false;
        });
    });
}

/* ---------- партии ---------- */

async function loadBatches() {
    const data = await api("/batches/?ordering=-created_at");
    const rows = data.results || data;
    const tbody = $("#batch-table tbody");
    clearNode(tbody);

    rows.forEach((b) => {
        const tr = document.createElement("tr");
        tr.append(cell(b.batch_no), cell(b.item_name), cell(b.quantity), cell(b.status));
        const actionTd = document.createElement("td");
        const btn = document.createElement("button");
        btn.textContent = "Прослеживаемость";
        btn.addEventListener("click", (e) => { e.stopPropagation(); showTrace(b.id); });
        actionTd.appendChild(btn);
        tr.appendChild(actionTd);
        tr.addEventListener("click", () => {
            tbody.querySelectorAll("tr").forEach((r) => r.classList.remove("selected"));
            tr.classList.add("selected");
            state.selectedBatch = b;
        });
        tbody.appendChild(tr);
    });
}

async function showTrace(batchId) {
    const data = await api(`/batches/${batchId}/trace/`);
    const lines = [];
    if (data.up.length) {
        lines.push("ОТКУДА ПРИШЛА:");
        data.up.forEach((row) => lines.push(
            `  ${fmtDate(row.date)} — ${row.operation}: ${row.from} → ${row.to} (${row.quantity})`
        ));
    }
    if (data.down.length) {
        lines.push("ЧТО ПОЛУЧИЛОСЬ:");
        data.down.forEach((row) => lines.push(
            `  ${fmtDate(row.date)} — ${row.operation}: ${row.from} → ${row.to} (${row.quantity})`
        ));
    }
    $("#trace-output").textContent = lines.length ? lines.join("\n") : "Связей нет.";
}

/* ---------- карточки переработки ---------- */

async function loadCards() {
    const data = await api("/cards/?ordering=-created_at");
    const rows = data.results || data;
    state.cards = rows;
    const tbody = $("#card-table tbody");
    clearNode(tbody);

    rows.forEach((c) => {
        const tr = document.createElement("tr");
        tr.append(cell(c.card_no), cell(c.grape_batch_no), cell(c.tech_card_label), cell(c.status));
        tr.appendChild(cell(fmtDate(c.created_at)));
        tr.addEventListener("click", () => {
            tbody.querySelectorAll("tr").forEach((r) => r.classList.remove("selected"));
            tr.classList.add("selected");
            state.selectedCard = c;
            updateCardButtons();
        });
        tbody.appendChild(tr);
    });
    updateCardButtons();
}

function updateCardButtons() {
    const c = state.selectedCard;
    $("#btn-crushing").disabled = !c;
    $("#btn-allow-press").disabled = !c;
    $("#btn-pressing").disabled = !c;
}

async function registerCrushing() {
    const c = state.selectedCard;
    if (!c) return;
    const now = new Date();
    const started = new Date(now.getTime() - 60 * 60 * 1000).toISOString();
    try {
        const res = await api(`/cards/${c.id}/crushing/`, {
            method: "POST",
            body: JSON.stringify({
                equipment: c.tank,
                started_at: started,
                finished_at: now.toISOString(),
                                 must_quantity: "1000.000",
            }),
        });
        $("#card-message").textContent = `Создана партия мезги: ${res.must_batch}`;
        $("#card-message").className = "ok";
        await Promise.all([loadBatches(), loadCards()]);
    } catch (err) {
        $("#card-message").textContent = err.message;
        $("#card-message").className = "error";
    }
}

async function allowPressing() {
    const c = state.selectedCard;
    if (!c) return;
    try {
        const res = await api(`/cards/${c.id}/allow_pressing/`, { method: "POST", body: "{}" });
        $("#card-message").textContent = res.open_nonconformities
        ? "Разрешено, но есть открытые несоответствия!"
        : "Прессование разрешено.";
        $("#card-message").className = res.open_nonconformities ? "error" : "ok";
        await loadCards();
    } catch (err) {
        $("#card-message").textContent = err.message;
        $("#card-message").className = "error";
    }
}

async function registerPressing() {
    const c = state.selectedCard;
    if (!c) return;
    // выбор партии мезги по этой карточке
    const batches = await api(`/batches/?search=&ordering=-created_at`);
    const list = batches.results || batches;
    const must = list.find((b) => b.item_code === "mezga");
    if (!must) {
        $("#card-message").textContent = "Нет партии мезги для прессования.";
        $("#card-message").className = "error";
        return;
    }
    const now = new Date();
    try {
        const res = await api(`/cards/${c.id}/pressing/`, {
            method: "POST",
            body: JSON.stringify({
                must_batch: must.id,
                equipment: c.tank,
                started_at: new Date(now.getTime() - 2 * 60 * 60 * 1000).toISOString(),
                                 finished_at: now.toISOString(),
                                 wine_quantity: "600.000",
                                 pomace_quantity: "280.000",
                                 act_no: `PR-${Date.now()}`,
            }),
        });
        $("#card-message").textContent =
        `Виноматериал: ${res.outputs.wine_material.batch_no}, выжимка: ${res.outputs.pomace.batch_no}`;
        $("#card-message").className = "ok";
        await Promise.all([loadBatches(), loadCards()]);
    } catch (err) {
        $("#card-message").textContent = err.message;
        $("#card-message").className = "error";
    }
}

/* ---------- замеры ---------- */

async function loadMeasurementSelects() {
    const [batches, indicators] = await Promise.all([
        api("/batches/?ordering=-created_at"),
                                                    api("/indicators/"),
    ]);
    const batchSel = $("#ms-batch");
    const indSel = $("#ms-indicator");
    clearNode(batchSel);
    clearNode(indSel);

    (batches.results || batches).forEach((b) => {
        const opt = document.createElement("option");
        opt.value = b.id;
        opt.textContent = b.batch_no;
        batchSel.appendChild(opt);
    });
    (Array.isArray(indicators) ? indicators : indicators.results).forEach((i) => {
        const opt = document.createElement("option");
        opt.value = i.id;
        opt.textContent = `${i.name}, ${i.unit}`;
        indSel.appendChild(opt);
    });
}

async function loadMeasurements() {
    const data = await api("/measurements/?ordering=-measured_at");
    const tbody = $("#measurement-table tbody");
    clearNode(tbody);
    (data.results || data).forEach((m) => {
        const tr = document.createElement("tr");
        tr.append(
            cell(m.batch), cell(m.indicator_name), cell(`${m.value_num} ${m.indicator_unit || ""}`),
                  cell(fmtDate(m.measured_at)),
                  cell(m.is_compliant === null ? "нет норматива" : m.is_compliant ? "в норме" : "отклонение"),
        );
        tbody.appendChild(tr);
    });
}

/* ---------- несоответствия ---------- */

async function loadNonconformities() {
    const data = await api("/nonconformities/?ordering=-detected_at");
    const tbody = $("#nc-table tbody");
    clearNode(tbody);
    (data.results || data).forEach((nc) => {
        const tr = document.createElement("tr");
        tr.append(cell(nc.nc_no), cell(fmtDate(nc.detected_at)), cell(nc.description), cell(nc.status));
        tbody.appendChild(tr);
    });
}

/* ---------- запуск ---------- */

async function loadAll() {
    await Promise.all([
        loadBatches(),
                      loadCards(),
                      loadMeasurementSelects(),
                      loadMeasurements(),
                      loadNonconformities(),
    ]);
}

document.addEventListener("DOMContentLoaded", () => {
    initTabs();
    renderAuth();

    $("#login-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
            await login(fd.get("username"), fd.get("password"));
            $("#login-error").textContent = "";
        } catch (err) {
            $("#login-error").textContent = err.message;
        }
    });

    $("#logout-btn").addEventListener("click", logout);
    $("#btn-crushing").addEventListener("click", registerCrushing);
    $("#btn-allow-press").addEventListener("click", allowPress);
    $("#btn-pressing").addEventListener("click", registerPressing);

    $("#measurement-form").addEventListener("submit", async (e) => {
        e.preventDefault();
        const fd = new FormData(e.target);
        try {
            await api("/measurements/", {
                method: "POST",
                body: JSON.stringify({
                    batch: Number(fd.get("batch")),
                                     indicator: Number(fd.get("indicator")),
                                     value_num: fd.get("value_num"),
                                     measured_at: new Date(fd.get("measured_at")).toISOString(),
                }),
            });
            e.target.reset();
            await Promise.all([loadMeasurements(), loadNonconformities()]);
        } catch (err) {
            alert(err.message);
        }
    });

    if (state.token) loadAll().catch(() => logout());
});
