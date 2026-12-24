const STATUS_LABELS = {
  ACCEPTED: "Hazırlanıyor",
  IN_TRANSIT: "Yolculukta",
  OUT_FOR_DELIVERY: "Dağıtımda",
  DELIVERED: "Teslim edildi",
  CANCELLED: "İptal edildi",
};

const NEXT_STATUSES = {
  ACCEPTED: ["IN_TRANSIT", "CANCELLED"],
  IN_TRANSIT: ["OUT_FOR_DELIVERY", "CANCELLED"],
  OUT_FOR_DELIVERY: ["DELIVERED"],
  DELIVERED: [],
  CANCELLED: [],
};

const state = { shipments: [], selectedCode: null };
const byId = (id) => document.getElementById(id);
const shipmentRows = byId("shipment-rows");
const emptyState = byId("empty-state");
const createDialog = byId("create-dialog");
const detailDialog = byId("detail-dialog");

function setApiStatus(connected) {
  const statusElement = document.querySelector(".system-status");
  statusElement.classList.toggle("offline", !connected);
  statusElement.lastChild.textContent = connected ? " Sistem aktif" : " Bağlantı yok";
}

function showToast(message, type = "error") {
  const toast = document.createElement("div");
  toast.className = `toast ${type}`;
  toast.textContent = message;
  byId("toast-region").append(toast);
  window.setTimeout(() => toast.remove(), 4400);
}

async function request(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    headers: {
      ...(options.body ? { "Content-Type": "application/json" } : {}),
      ...options.headers,
    },
  });

  if (!response.ok) {
    let message = `İstek başarısız oldu (${response.status}).`;
    try {
      const body = await response.json();
      const detail = body.detail;
      message = Array.isArray(detail)
        ? detail.map((item) => item.msg).join(", ")
        : detail || message;
    } catch (error) {
      if (!(error instanceof SyntaxError)) throw error;
    }
    throw new Error(message);
  }

  return response.status === 204 ? null : response.json();
}

function formatDate(value, includeTime = false) {
  if (!value) return "—";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "—";
  return new Intl.DateTimeFormat("tr-TR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
    ...(includeTime ? { hour: "2-digit", minute: "2-digit" } : {}),
  }).format(date);
}

function textElement(tag, className, value) {
  const element = document.createElement(tag);
  if (className) element.className = className;
  element.textContent = value;
  return element;
}

function statusBadge(status) {
  const badge = textElement(
    "span",
    `status-badge status-${status.toLowerCase()}`,
    STATUS_LABELS[status] || status,
  );
  return badge;
}

function renderMetrics() {
  const counts = state.shipments.reduce((result, shipment) => {
    result[shipment.status] = (result[shipment.status] || 0) + 1;
    return result;
  }, {});
  const total = state.shipments.length;

  byId("metric-total").textContent = total.toLocaleString("tr-TR");
  byId("metric-transit").textContent = (counts.IN_TRANSIT || 0).toLocaleString("tr-TR");
  byId("metric-delivery").textContent = (counts.OUT_FOR_DELIVERY || 0).toLocaleString("tr-TR");
  byId("metric-delivered").textContent = (counts.DELIVERED || 0).toLocaleString("tr-TR");
  byId("flow-accepted").textContent = (counts.ACCEPTED || 0).toLocaleString("tr-TR");
  byId("flow-transit").textContent = (counts.IN_TRANSIT || 0).toLocaleString("tr-TR");
  byId("flow-delivery").textContent = (counts.OUT_FOR_DELIVERY || 0).toLocaleString("tr-TR");
  byId("flow-delivered").textContent = (counts.DELIVERED || 0).toLocaleString("tr-TR");
  byId("nav-count").textContent = total > 99 ? "99+" : String(total);
}

function getVisibleShipments() {
  const query = byId("shipment-search").value.trim().toLocaleLowerCase("tr-TR");
  const status = byId("status-filter").value;
  return state.shipments.filter((shipment) => {
    const matchesStatus = !status || shipment.status === status;
    const searchable = [
      shipment.tracking_code,
      shipment.sender_name,
      shipment.receiver_name,
      shipment.receiver_address,
    ].join(" ").toLocaleLowerCase("tr-TR");
    return matchesStatus && (!query || searchable.includes(query));
  });
}

function renderShipments() {
  const shipments = getVisibleShipments();
  shipmentRows.replaceChildren();
  byId("table-count").textContent = String(shipments.length);
  byId("empty-title").textContent = state.shipments.length
    ? "Aramanızla eşleşen gönderi yok"
    : "Henüz gönderi yok";
  byId("empty-copy").textContent = state.shipments.length
    ? "Filtreleri temizleyip tekrar deneyebilirsiniz."
    : "İlk gönderinizi oluşturarak operasyon takibine başlayın.";
  byId("empty-create-button").hidden = state.shipments.length > 0;
  emptyState.hidden = shipments.length > 0;
  document.querySelector(".table-scroll").hidden = shipments.length === 0;

  for (const shipment of shipments) {
    const row = document.createElement("tr");
    const codeCell = document.createElement("td");
    codeCell.append(textElement("span", "tracking-id", shipment.tracking_code));

    const receiverCell = document.createElement("td");
    const receiverContent = document.createElement("div");
    receiverContent.className = "receiver-cell";
    receiverContent.append(
      textElement("strong", "", shipment.receiver_name),
      textElement("span", "", `Gönderen: ${shipment.sender_name}`),
    );
    receiverCell.append(receiverContent);

    const addressCell = document.createElement("td");
    addressCell.append(textElement("span", "address-cell", shipment.receiver_address));

    const weightCell = textElement("td", "", `${Number(shipment.weight_kg).toLocaleString("tr-TR")} kg`);
    const statusCell = document.createElement("td");
    statusCell.append(statusBadge(shipment.status));
    const dateCell = textElement("td", "", formatDate(shipment.created_at));
    const actionCell = document.createElement("td");
    const actionButton = textElement("button", "row-action", "⋯");
    actionButton.type = "button";
    actionButton.setAttribute("aria-label", `${shipment.tracking_code} detaylarını aç`);
    actionCell.append(actionButton);
    row.append(codeCell, receiverCell, addressCell, weightCell, statusCell, dateCell, actionCell);
    row.addEventListener("click", () => openDetails(shipment));
    row.addEventListener("keydown", (event) => {
      if (event.key === "Enter") openDetails(shipment);
    });
    actionButton.addEventListener("click", (event) => {
      event.stopPropagation();
      openDetails(shipment);
    });
    shipmentRows.append(row);
  }
}

function renderActivity(shipment) {
  const list = byId("history-list");
  const history = [...(shipment.history || [])].sort(
    (first, second) => new Date(second.timestamp) - new Date(first.timestamp),
  );
  byId("history-count").textContent = `${history.length} hareket`;
  list.replaceChildren();

  if (!history.length) {
    list.append(textElement("p", "muted-copy", "Henüz hareket kaydı bulunmuyor."));
    return;
  }

  for (const item of history) {
    const entry = document.createElement("div");
    entry.className = "history-item";
    const dot = document.createElement("span");
    dot.className = "history-dot";
    const content = document.createElement("div");
    content.className = "history-content";
    const description = document.createElement("div");
    description.append(
      textElement("strong", "", STATUS_LABELS[item.status] || item.status),
      textElement("span", "", item.location),
    );
    content.append(description, textElement("time", "", formatDate(item.timestamp, true)));
    entry.append(dot, content);
    list.append(entry);
  }
}

function openDetails(shipment) {
  state.selectedCode = shipment.tracking_code;
  byId("detail-title").textContent = shipment.receiver_name;
  byId("detail-code").textContent = shipment.tracking_code;
  byId("detail-created").textContent = `Oluşturulma: ${formatDate(shipment.created_at, true)}`;

  const summary = byId("detail-summary");
  summary.replaceChildren();
  const fields = [
    ["Gönderici", shipment.sender_name],
    ["Alıcı", shipment.receiver_name],
    ["Teslimat adresi", shipment.receiver_address],
    ["Ağırlık", `${Number(shipment.weight_kg).toLocaleString("tr-TR")} kg`],
    ["Güncel durum", STATUS_LABELS[shipment.status] || shipment.status],
  ];
  for (const [label, value] of fields) {
    const item = document.createElement("div");
    item.className = "detail-item";
    item.append(textElement("span", "", label), textElement("strong", "", value));
    summary.append(item);
  }

  renderActivity(shipment);
  const options = byId("next-status");
  options.replaceChildren();
  for (const status of NEXT_STATUSES[shipment.status] || []) {
    const option = document.createElement("option");
    option.value = status;
    option.textContent = STATUS_LABELS[status];
    options.append(option);
  }
  const canUpdate = options.options.length > 0;
  byId("update-form").hidden = !canUpdate;
  byId("cancel-shipment-button").hidden = !["ACCEPTED", "IN_TRANSIT"].includes(shipment.status);
  if (canUpdate) byId("next-location").value = "";

  if (!detailDialog.open) detailDialog.showModal();
}

async function fetchShipments({ notify = true } = {}) {
  const refreshButton = byId("refresh-button");
  refreshButton.classList.add("is-loading");
  try {
    state.shipments = await request("/shipments");
    setApiStatus(true);
    renderMetrics();
    renderShipments();
    if (state.selectedCode && detailDialog.open) {
      const selected = state.shipments.find((shipment) => shipment.tracking_code === state.selectedCode);
      if (selected) openDetails(selected);
      else detailDialog.close();
    }
    return true;
  } catch (error) {
    setApiStatus(false);
    if (notify) showToast(`Gönderiler alınamadı: ${error.message}`);
    return false;
  } finally {
    refreshButton.classList.remove("is-loading");
  }
}

async function handleCreateShipment(event) {
  event.preventDefault();
  const form = event.currentTarget;
  const button = byId("create-submit");
  button.disabled = true;
  try {
    const formData = new FormData(form);
    const created = await request("/shipments", {
      method: "POST",
      body: JSON.stringify({
        sender_name: formData.get("sender_name"),
        receiver_name: formData.get("receiver_name"),
        receiver_address: formData.get("receiver_address"),
        weight_kg: Number(formData.get("weight_kg")),
      }),
    });
    createDialog.close();
    form.reset();
    showToast(`Gönderi oluşturuldu. Takip kodu: ${created.tracking_code}`, "success");
    await fetchShipments();
    openDetails(created);
  } catch (error) {
    showToast(`Gönderi oluşturulamadı: ${error.message}`);
  } finally {
    button.disabled = false;
  }
}

async function handleStatusUpdate(event) {
  event.preventDefault();
  const button = byId("update-submit");
  button.disabled = true;
  try {
    await request(`/shipments/${encodeURIComponent(state.selectedCode)}/status`, {
      method: "PATCH",
      body: JSON.stringify({
        status: byId("next-status").value,
        location: byId("next-location").value,
      }),
    });
    showToast("Gönderi durumu güncellendi.", "success");
    await fetchShipments();
  } catch (error) {
    showToast(`Durum güncellenemedi: ${error.message}`);
  } finally {
    button.disabled = false;
  }
}

async function handleCancelShipment() {
  if (!state.selectedCode || !window.confirm("Bu gönderiyi iptal etmek istediğinizden emin misiniz?")) return;
  try {
    await request(`/shipments/${encodeURIComponent(state.selectedCode)}`, { method: "DELETE" });
    detailDialog.close();
    state.selectedCode = null;
    showToast("Gönderi iptal edildi.", "success");
    await fetchShipments();
  } catch (error) {
    showToast(`Gönderi iptal edilemedi: ${error.message}`);
  }
}

async function handleTracking(event) {
  event.preventDefault();
  const code = byId("tracking-code").value.trim();
  if (!code) return;
  try {
    const shipment = await request(`/shipments/${encodeURIComponent(code)}`);
    openDetails(shipment);
  } catch (error) {
    showToast(`Gönderi bulunamadı: ${error.message}`);
  }
}

byId("new-shipment-button").addEventListener("click", () => createDialog.showModal());
byId("empty-create-button").addEventListener("click", () => createDialog.showModal());
byId("create-form").addEventListener("submit", handleCreateShipment);
byId("update-form").addEventListener("submit", handleStatusUpdate);
byId("cancel-shipment-button").addEventListener("click", handleCancelShipment);
byId("tracking-form").addEventListener("submit", handleTracking);
byId("shipment-search").addEventListener("input", renderShipments);
byId("status-filter").addEventListener("change", renderShipments);
byId("refresh-button").addEventListener("click", () => fetchShipments());

document.querySelectorAll("[data-close-dialog]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});
document.querySelectorAll("dialog.app-dialog").forEach((dialog) => {
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
});
document.querySelectorAll(".side-nav .nav-link").forEach((link) => {
  link.addEventListener("click", () => {
    document.querySelectorAll(".side-nav .nav-link").forEach((item) => item.classList.remove("active"));
    link.classList.add("active");
  });
});

fetchShipments();
window.setInterval(() => fetchShipments({ notify: false }), 30000);
