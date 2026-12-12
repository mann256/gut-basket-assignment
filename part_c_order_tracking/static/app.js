const $ = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, (char) => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[char]));

function renderOrders(payload) {
  const host = $("orders");
  $("order-count").textContent = payload.orders.length;
  $("customer-label").textContent = payload.customer ? `${payload.customer.name} · ID ${payload.customer.customer_id}` : "No matching customer";
  if (!payload.orders.length) {
    host.className = "empty-state";
    host.innerHTML = '<span class="empty-icon">⌕</span><strong>No orders found</strong><span>Check the search value and try again.</span>';
    return;
  }
  host.className = "order-list";
  host.innerHTML = payload.orders.map((order) => `<article class="order-card" data-order="${escapeHtml(order.order_id)}"><div class="order-top"><span class="order-id">${escapeHtml(order.order_id)}</span><span class="badge ${escapeHtml(order.status)}">${escapeHtml(order.status)}</span></div><div class="order-meta"><span>${escapeHtml(order.items)}</span><span>₹${escapeHtml(order.total)}</span><span>${escapeHtml(order.created_at.replace("T", " "))}</span></div><div class="order-meta"><span>${escapeHtml(order.courier || "Courier pending")}</span><span>${escapeHtml(order.awb || "AWB pending")}</span><span>PIN ${escapeHtml(order.pincode)}</span></div><div class="detail" hidden></div></article>`).join("");
  host.querySelectorAll(".order-card").forEach((card) => card.addEventListener("click", async () => {
    const panel = card.querySelector(".detail");
    if (!panel.hidden) { panel.hidden = true; return; }
    const response = await fetch(`/api/orders/${encodeURIComponent(card.dataset.order)}`);
    const detail = await response.json();
    panel.innerHTML = `<b>Customer:</b> ${escapeHtml(detail.order.customer_name)} · ID ${escapeHtml(detail.order.customer_id)}<br><b>Ticket history:</b> ${detail.tickets.length ? detail.tickets.map((t) => `${escapeHtml(t.created_at)} — ${escapeHtml(t.status)} (${escapeHtml(t.channel)}): ${escapeHtml(t.message)}`).join("<br>") : "No tickets"}`;
    panel.hidden = false;
  }));
}

$("search-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  $("search-message").textContent = "";
  const query = $("query").value.trim();
  if (!query) { $("search-message").textContent = "Enter a value to search."; return; }
  try {
    const params = new URLSearchParams({query, by: $("search-by").value});
    const response = await fetch(`/api/search?${params}`);
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail || "Search failed");
    renderOrders(payload);
  } catch (error) { $("search-message").textContent = error.message; }
});

async function loadTickets() {
  const response = await fetch("/api/tickets");
  const payload = await response.json();
  $("ticket-count").textContent = payload.tickets.length;
  $("tickets").innerHTML = payload.tickets.length ? payload.tickets.map((ticket) => `<article class="ticket"><div class="ticket-head"><span>${escapeHtml(ticket.ticket_id)} · ${escapeHtml(ticket.channel)}</span><span>${escapeHtml(ticket.created_at)}</span></div><p class="ticket-message">${escapeHtml(ticket.message)}</p><div class="ticket-head"><span>Latest order: ${escapeHtml(ticket.latest_order?.order_id || "none")}</span><span class="badge ${escapeHtml(ticket.latest_order?.status || "packed")}">${escapeHtml(ticket.latest_order?.status || "no order")}</span></div><p class="draft-label">EDITABLE REPLY DRAFT · NOT SENT</p><textarea aria-label="Editable suggested reply for ${escapeHtml(ticket.ticket_id)}">${escapeHtml(ticket.suggested_reply)}</textarea></article>`).join("") : '<div class="no-alert">There are no open tickets.</div>';
}

async function loadAlerts() {
  const response = await fetch("/api/alerts");
  const alertData = await response.json();
  const delayed = alertData.delayed_shipments || [];
  const repeat = alertData.multiple_open_tickets || [];
  $("alert-count").textContent = delayed.length + repeat.length;
  $("alerts").innerHTML = `<div class="alert-group"><h3>Delayed shipments · ${delayed.length}</h3>${delayed.length ? delayed.map((order) => `<div class="alert-item"><strong>${escapeHtml(order.order_id)} · ${escapeHtml(order.customer_name)}</strong><span>Shipped ${escapeHtml(order.created_at.slice(0, 10))} · ${escapeHtml(order.courier)} · ${escapeHtml(order.awb)}</span></div>`).join("") : '<div class="no-alert">No delayed shipments.</div>'}</div><div class="alert-group"><h3>Multiple open tickets · ${repeat.length}</h3>${repeat.length ? repeat.map((customer) => `<div class="alert-item"><strong>${escapeHtml(customer.customer_phone)}</strong><span>${escapeHtml(customer.open_ticket_count)} open tickets</span></div>`).join("") : '<div class="no-alert">No customers with multiple open tickets.</div>'}</div>`;
}

$("today-label").textContent = new Intl.DateTimeFormat("en-IN", {weekday:"short", day:"numeric", month:"short", year:"numeric"}).format(new Date());
Promise.all([loadTickets(), loadAlerts()]).catch(() => { $("search-message").textContent = "Could not load dashboard data. Refresh and try again."; });
