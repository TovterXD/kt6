const $ = (id) => document.getElementById(id);
const pageSize = 12;
const dateFormat = new Intl.DateTimeFormat("ru", { dateStyle: "medium", timeStyle: "short" });
const statusNames = { open: "Открыта", in_progress: "В работе", resolved: "Решена" };
const headings = {
  tickets: ["Мои заявки", "Создавайте обращения и следите за их статусом."],
  admin: ["Очередь поддержки", "Просматривайте все обращения и меняйте их статус."],
  notifications: ["Уведомления", "Подтверждения о приёме ваших заявок."],
};

const state = {
  token: sessionStorage.getItem("helpdesk_token"),
  user: null,
  authMode: "login",
  tab: "tickets",
  ticketOffset: 0,
  notificationOffset: 0,
  selectedTicket: null,
  ticketsRequest: 0,
  notificationsRequest: 0,
  notificationSignature: null,
};

function element(tag, className, value) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (value !== undefined) node.textContent = value;
  return node;
}

function statusLabel(status) {
  const label = element("span", `status-label ${status}`);
  const dot = element("i", "status-dot");
  dot.setAttribute("aria-hidden", "true");
  label.append(dot, document.createTextNode(statusNames[status]));
  return label;
}

function dateLabel(value) {
  const time = element("time", "date", dateFormat.format(new Date(value)));
  time.dateTime = value;
  return time;
}

function showText(node, message) {
  node.textContent = message;
  node.hidden = !message;
}

function errorMessage(detail) {
  if (Array.isArray(detail)) {
    const field = detail[0]?.loc?.at(-1);
    const messages = {
      name: "Укажите имя длиной от 2 до 80 символов.",
      email: "Проверьте адрес электронной почты.",
      password: "Проверьте пароль. При регистрации нужно от 10 до 128 символов.",
      title: "Тема должна содержать от 4 до 120 символов.",
      description: "Описание должно содержать от 10 до 4000 символов.",
    };
    return messages[field] || "Проверьте поля и попробуйте ещё раз.";
  }
  return typeof detail === "string" ? detail : "Не удалось выполнить запрос. Попробуйте ещё раз.";
}

async function api(path, { method = "GET", data, form } = {}) {
  const token = state.token;
  const headers = token ? { Authorization: `Bearer ${token}` } : {};
  if (data) headers["Content-Type"] = "application/json";
  let response;
  try {
    response = await fetch(path, { method, headers, body: data ? JSON.stringify(data) : form });
  } catch {
    throw new Error("Сервис недоступен. Проверьте подключение и повторите попытку.");
  }
  const payload = await response.json().catch(() => ({}));
  if (!response.ok) {
    if (response.status === 401 && token && token === state.token) {
      signOut("Войдите снова, чтобы продолжить.");
    }
    const error = new Error(errorMessage(payload.detail));
    error.status = response.status;
    throw error;
  }
  return payload;
}

function authMode(mode, email = "") {
  const register = mode === "register";
  state.authMode = mode;
  const form = $("auth-form");
  form.reset();
  form.elements.email.value = email;
  form.elements.name.required = register;
  form.elements.password.minLength = register ? 10 : 1;
  form.elements.password.autocomplete = register ? "new-password" : "current-password";
  $("name-field").hidden = !register;
  $("auth-title").textContent = register ? "Создание аккаунта" : "Вход в HelpDesk";
  $("auth-subtitle").textContent = register ? "Задайте пароль длиной от 10 символов." : "Войдите, чтобы просматривать свои заявки.";
  $("auth-submit").textContent = register ? "Создать аккаунт" : "Войти";
  $("auth-switch-copy").textContent = register ? "Уже есть аккаунт?" : "Нет аккаунта?";
  $("auth-switch").textContent = register ? "Войти" : "Зарегистрироваться";
  showText($("auth-error"), "");
}

function signOut(message = "") {
  sessionStorage.removeItem("helpdesk_token");
  state.token = null;
  state.user = null;
  state.ticketsRequest++;
  state.notificationsRequest++;
  state.selectedTicket = null;
  $("create-dialog").close();
  $("ticket-dialog").close();
  $("workspace").hidden = true;
  $("auth-view").hidden = false;
  $("ticket-list").replaceChildren();
  $("notification-list").replaceChildren();
  $("unread").hidden = true;
  authMode("login");
  showText($("auth-error"), message);
}

function showWorkspace(user) {
  state.user = user;
  $("auth-view").hidden = true;
  $("workspace").hidden = false;
  $("admin-tab").hidden = user.role !== "admin";
  $("profile-name").textContent = user.name;
  $("profile-role").textContent = user.role === "admin" ? "Администратор" : "Пользователь";
  $("avatar").textContent = Array.from(user.name).slice(0, 1).join("").toUpperCase();
  switchTab("tickets");
  loadNotifications();
}

function switchTab(tab, focus = false) {
  state.tab = tab;
  state.ticketOffset = 0;
  state.notificationOffset = 0;
  state.notificationSignature = null;
  $("ticket-search").value = "";
  $("ticket-filter").value = "";
  const [title, description] = headings[tab];
  $("page-title").textContent = title;
  $("page-description").textContent = description;
  for (const button of document.querySelectorAll("[data-tab]")) {
    if (button.dataset.tab === tab) button.setAttribute("aria-current", "page");
    else button.removeAttribute("aria-current");
  }
  $("ticket-view").hidden = tab === "notifications";
  $("notification-view").hidden = tab !== "notifications";
  $("create-button").hidden = tab !== "tickets";
  showText($("page-error"), "");
  showText($("notice"), "");
  if (focus) $("page-title").focus();
  if (tab === "notifications") {
    $("notification-pages").hidden = true;
    $("notification-list").replaceChildren(empty("Загружаем уведомления…"));
    loadNotifications(true);
    return;
  }
  for (const status of Object.keys(statusNames)) $(`count-${status}`).textContent = "—";
  $("ticket-pages").hidden = true;
  $("ticket-list").replaceChildren(empty("Загружаем заявки…"));
  loadTickets();
}

function empty(title, detail, action, handler) {
  const box = element("div", "empty");
  box.append(element("strong", null, title));
  if (detail) box.append(element("p", null, detail));
  if (action) {
    const button = element("button", "quiet", action);
    button.type = "button";
    button.addEventListener("click", handler);
    box.append(button);
  }
  return box;
}

function setPagination(kind, offset, total) {
  const prefix = kind === "tickets" ? "ticket" : "notification";
  $(`${prefix}-pages`).hidden = total <= pageSize && offset === 0;
  $(`${prefix}-range`).textContent = `${offset + 1}–${Math.min(offset + pageSize, total)} из ${total}`;
  $(`${kind}-prev`).disabled = offset === 0;
  $(`${kind}-next`).disabled = offset + pageSize >= total;
}

function renderTicket(ticket) {
  const row = element("button", "ticket-row ticket-grid");
  row.type = "button";
  const name = element("span");
  name.append(element("span", "ticket-title", ticket.title), element("span", "ticket-id", shortId(ticket)));
  const arrow = element("span", "row-arrow", "›");
  arrow.setAttribute("aria-hidden", "true");
  row.append(name, statusLabel(ticket.status), dateLabel(ticket.updated_at), arrow);
  row.addEventListener("click", () => openTicket(ticket));
  return row;
}

function shortId(ticket) {
  return `#${ticket.id.slice(0, 8)}`;
}

async function loadTickets() {
  const requestId = ++state.ticketsRequest;
  const tab = state.tab;
  const path = tab === "admin" ? "/admin/tickets" : "/tickets";
  const status = $("ticket-filter").value;
  const q = $("ticket-search").value.trim();
  const offset = state.ticketOffset;
  const query = new URLSearchParams({ offset, limit: pageSize, q });
  if (status) query.set("status", status);
  for (const button of document.querySelectorAll("[data-filter]")) {
    button.setAttribute("aria-pressed", String(button.dataset.filter === status));
  }
  showText($("page-error"), "");
  try {
    const { items, total, counts } = await api(`${path}?${query}`);
    if (requestId !== state.ticketsRequest || tab !== state.tab) return;
    if (total <= offset && offset > 0) {
      state.ticketOffset = Math.max(0, Math.ceil(total / pageSize) * pageSize - pageSize);
      return loadTickets();
    }
    for (const [key, count] of Object.entries(counts)) $(`count-${key}`).textContent = count;
    if (items.length) $("ticket-list").replaceChildren(...items.map(renderTicket));
    else if (status || q) $("ticket-list").replaceChildren(empty("Заявки не найдены", "Попробуйте другой запрос или сбросьте фильтр.", "Сбросить фильтр", resetFilters));
    else if (tab === "admin") $("ticket-list").replaceChildren(empty("Очередь пока пуста"));
    else $("ticket-list").replaceChildren(empty("У вас пока нет заявок", "Создайте заявку, и она появится в этом списке.", "Создать заявку", openCreate));
    setPagination("tickets", offset, total);
  } catch (error) {
    if (requestId !== state.ticketsRequest || tab !== state.tab) return;
    $("ticket-list").replaceChildren(empty("Не удалось загрузить заявки", error.message, "Повторить", loadTickets));
    $("ticket-pages").hidden = true;
  }
}

function resetFilters() {
  $("ticket-filter").value = "";
  $("ticket-search").value = "";
  state.ticketOffset = 0;
  loadTickets();
}

function openCreate() {
  $("ticket-form").reset();
  showText($("create-error"), "");
  $("create-dialog").showModal();
}

function openTicket(ticket) {
  state.selectedTicket = ticket;
  $("detail-title").textContent = ticket.title;
  $("detail-id").textContent = shortId(ticket);
  $("detail-description").textContent = ticket.description;
  $("detail-status").replaceChildren(statusLabel(ticket.status));
  $("detail-date").dateTime = ticket.updated_at;
  $("detail-date").textContent = dateFormat.format(new Date(ticket.updated_at));
  $("detail-date").className = "date";
  $("status-form").hidden = state.tab !== "admin";
  $("status-form").elements.status.value = ticket.status;
  showText($("status-error"), "");
  $("ticket-dialog").showModal();
}

function renderNotification(item) {
  const row = element("article", "notification-row");
  const unread = !item.read_at;
  row.setAttribute("aria-label", unread ? "Новое уведомление" : "Прочитанное уведомление");
  const dot = element("i", `status-dot ${unread ? "resolved" : "muted"}`);
  dot.setAttribute("aria-hidden", "true");
  const body = element("div", "notification-content");
  body.append(element("p", null, item.message), dateLabel(item.delivered_at));
  row.append(dot, body);
  if (unread) {
    const button = element("button", "quiet", "Прочитано");
    button.setAttribute("aria-label", "Отметить уведомление прочитанным");
    button.type = "button";
    button.addEventListener("click", async () => {
      button.disabled = true;
      showText($("page-error"), "");
      try {
        await api(`/notifications/${item.id}/read`, { method: "PATCH" });
        await loadNotifications(true);
        $("page-title").focus();
      } catch (error) {
        showText($("page-error"), error.message);
      } finally {
        button.disabled = false;
      }
    });
    row.append(button);
  }
  return row;
}

async function loadNotifications(showErrors = false) {
  if (!state.user) return;
  const requestId = ++state.notificationsRequest;
  const offset = state.notificationOffset;
  try {
    const { unread, total, items } = await api(`/notifications?limit=${pageSize}&offset=${offset}`);
    if (requestId !== state.notificationsRequest) return;
    const badge = $("unread");
    badge.hidden = unread === 0;
    badge.textContent = unread > 99 ? "99+" : String(unread);
    badge.setAttribute("aria-label", `Непрочитанных: ${unread}`);
    if (state.tab !== "notifications") return;
    const signature = JSON.stringify([offset, total, items]);
    if (signature !== state.notificationSignature) {
      state.notificationSignature = signature;
      $("notification-list").replaceChildren(...(items.length
        ? items.map(renderNotification)
        : [empty("Уведомлений пока нет", "После отправки заявки здесь появится подтверждение.")]));
      setPagination("notifications", offset, total);
    }
  } catch (error) {
    if (showErrors && requestId === state.notificationsRequest && state.tab === "notifications") {
      state.notificationSignature = null;
      $("notification-list").replaceChildren(empty("Не удалось загрузить уведомления", error.message, "Повторить", () => loadNotifications(true)));
      $("notification-pages").hidden = true;
    }
  }
}

$("auth-switch").addEventListener("click", () => {
  const form = $("auth-form");
  authMode(state.authMode === "login" ? "register" : "login", form.elements.email.value);
  const target = state.authMode === "register" ? form.elements.name : form.elements.email;
  target.focus();
});

$("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const fields = new FormData(event.currentTarget);
  $("auth-submit").disabled = true;
  $("auth-switch").disabled = true;
  showText($("auth-error"), "");
  try {
    const email = fields.get("email").trim();
    const password = fields.get("password");
    if (state.authMode === "register") {
      await api("/auth/register", {
        method: "POST",
        data: { name: fields.get("name"), email, password },
      });
      authMode("login", email);
    }
    const { access_token } = await api("/auth/login", {
      method: "POST",
      form: new URLSearchParams({ grant_type: "password", username: email, password }),
    });
    state.token = access_token;
    sessionStorage.setItem("helpdesk_token", access_token);
    showWorkspace(await api("/auth/me"));
  } catch (error) {
    showText($("auth-error"), error.message);
  } finally {
    $("auth-submit").disabled = false;
    $("auth-switch").disabled = false;
  }
});

$("logout").addEventListener("click", () => {
  signOut();
  $("auth-form").elements.email.focus();
});
$("create-button").addEventListener("click", openCreate);
for (const button of document.querySelectorAll(".close")) {
  button.addEventListener("click", () => button.closest("dialog").close());
}
for (const button of document.querySelectorAll("[data-tab]")) {
  button.addEventListener("click", () => switchTab(button.dataset.tab, true));
}
for (const button of document.querySelectorAll("[data-filter]")) {
  button.addEventListener("click", () => {
    const select = $("ticket-filter");
    select.value = select.value === button.dataset.filter ? "" : button.dataset.filter;
    state.ticketOffset = 0;
    loadTickets();
  });
}

let searchTimer;
$("ticket-search").addEventListener("input", () => {
  clearTimeout(searchTimer);
  const tab = state.tab;
  searchTimer = setTimeout(() => {
    if (!state.user || tab !== state.tab) return;
    state.ticketOffset = 0;
    loadTickets();
  }, 230);
});
$("ticket-filter").addEventListener("change", () => {
  state.ticketOffset = 0;
  loadTickets();
});

$("ticket-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.submitter;
  button.disabled = true;
  showText($("create-error"), "");
  try {
    const fields = new FormData(event.currentTarget);
    await api("/tickets", { method: "POST", data: Object.fromEntries(fields.entries()) });
    $("create-dialog").close();
    showText($("notice"), "Заявка отправлена. Подтверждение появится в уведомлениях.");
    resetFilters();
    loadNotifications();
  } catch (error) {
    showText($("create-error"), error.message);
  } finally {
    button.disabled = false;
  }
});

$("status-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const button = event.submitter;
  const status = event.currentTarget.elements.status.value;
  button.disabled = true;
  showText($("status-error"), "");
  try {
    await api(`/admin/tickets/${state.selectedTicket.id}`, { method: "PATCH", data: { status } });
    $("ticket-dialog").close();
    showText($("notice"), "Статус заявки обновлён.");
    loadTickets();
  } catch (error) {
    showText($("status-error"), error.message);
  } finally {
    button.disabled = false;
  }
});

for (const [kind, offsetKey, load] of [
  ["tickets", "ticketOffset", loadTickets],
  ["notifications", "notificationOffset", () => loadNotifications(true)],
]) {
  for (const [direction, delta] of [["prev", -pageSize], ["next", pageSize]]) {
    $(`${kind}-${direction}`).addEventListener("click", () => {
      state[offsetKey] += delta;
      load();
    });
  }
}

setInterval(() => {
  if (!document.hidden && state.user) loadNotifications();
}, 6000);

if (state.token) {
  api("/auth/me").then(showWorkspace).catch((error) => signOut(error.message));
} else {
  signOut();
}
