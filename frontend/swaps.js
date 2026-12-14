/**
 * @fileoverview Behaviour for the shift swaps page (swaps.html).
 *
 * Tabs: Browse available swaps, My requests (sent by me) and Incoming requests (sent to me).
 * All data comes from the swaps API. Text is inserted with textContent, never innerHTML.
 */
'use strict';

// Tab names. Each matches a data-tab attribute on a button and a section id such as "browse-section".
const TABS = ['browse', 'requests', 'incoming'];
// Text for each swap status pill. "declined" is kept so older rows still display.
const STATUS_LABELS = {
  pending: 'Pending',
  approved: 'Approved',
  rejected: 'Rejected',
  declined: 'Rejected',
  cancelled: 'Cancelled',
};
// Seconds before a status message hides itself.
const MESSAGE_SECONDS = 6;

// Everything the page shows (as returned by the API), plus the active tab, selected shift and filters.
const state = {
  data: {my_shifts: [], available: [], outgoing: [], incoming: []},
  tab: 'browse',
  selectedShiftId: null,
  monthFilter: 'all',
  roleFilter: 'all',
};

/** DOM references, filled in by init(). */
const el = {};
let messageTimer = null;

/* ------------------------------ helpers ------------------------------ */

/**
 * Builds an element. Children are added as text, so nothing is parsed as HTML.
 * @param {string} tag
 * @param {!Object} props Attributes; `onclick` adds a click listener.
 * @param {...(Node|string|null|boolean)} children
 * @return {!HTMLElement}
 */
function h(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (value === null || value === undefined || value === false) {
      continue;
    }
    if (key === 'onclick') {
      node.addEventListener('click', value);
    } else {
      node.setAttribute(key, value === true ? '' : value);
    }
  }
  node.append(...children.filter(
      (child) => child !== null && child !== undefined && child !== false));
  return node;
}

/** @param {string} iso A YYYY-MM-DD date. @return {!Date} Local midnight. */
function parseISO(iso) {
  const [year, month, day] = iso.split('-').map(Number);
  return new Date(year, month - 1, day);
}

/** @param {string} iso @return {string} e.g. "Mon, Dec 14". */
function formatDay(iso) {
  return parseISO(iso).toLocaleDateString(
      'en-US', {weekday: 'short', month: 'short', day: 'numeric'});
}

/** @param {!Object} shift @return {string} e.g. "7:00 AM – 3:00 PM". */
function formatTimes(shift) {
  return shift.end ? `${shift.start} – ${shift.end}` : shift.start;
}

/** @param {?Object} shift @return {string} One-line description. */
function describeShift(shift) {
  if (!shift || !shift.date) {
    return 'Shift no longer available';
  }
  const parts = [formatDay(shift.date), formatTimes(shift)];
  if (shift.habitat) {
    parts.push(shift.habitat);
  }
  return parts.join(' · ');
}

/** @param {string} text A message for the empty list. */
function emptyState(text) {
  return h('p', {class: 'empty-state'}, text);
}

/**
 * Shows a status message above the tabs.
 * @param {string} text
 * @param {boolean=} isError
 */
function showMessage(text, isError = false) {
  clearTimeout(messageTimer);
  el.message.textContent = text;
  el.message.className = isError ? 'swap-message error' : 'swap-message';
  el.message.hidden = false;
  messageTimer = setTimeout(() => {
    el.message.hidden = true;
  }, MESSAGE_SECONDS * 1000);
}

/**
 * Calls the JSON API with the CSRF token attached.
 * @param {string} path
 * @param {!Object=} options fetch options (method, body).
 * @return {!Promise<*>} Parsed JSON.
 */
async function api(path, options = {}) {
  const token = document.querySelector('meta[name="csrf-token"]').content;
  const headers = {'Accept': 'application/json', 'X-CSRFToken': token};
  // Add the JSON content type only when there is a body to send.
  if (options.body) {
    headers['Content-Type'] = 'application/json';
  }
  const res = await fetch(
      path, {...options, headers, credentials: 'same-origin'});

  if (res.status === 401) {
    window.location.href = el.main.dataset.loginUrl;
    throw new Error('Please log in again.');
  }
  let payload = null;
  try {
    payload = await res.json();
  } catch (err) {
    payload = null;
  }
  if (!res.ok) {
    throw new Error((payload && payload.error) || `Request failed (${res.status})`);
  }
  return payload;
}

/* ------------------------------- state ------------------------------- */

/** @return {?Object} The shift the user is offering, if any. */
function selectedShift() {
  return state.data.my_shifts.find((s) => s.id === state.selectedShiftId) ||
      null;
}

/** Keeps the selection valid: falls back to the user's earliest shift. */
function ensureSelectedShift() {
  if (selectedShift()) {
    return;
  }
  const mine = state.data.my_shifts;
  state.selectedShiftId = mine.length ? mine[0].id : null;
}

/** @param {number} requestedId @return {boolean} Already asked for this one. */
function alreadyRequested(requestedId) {
  return state.data.outgoing.some(
      (swap) => swap.status === 'pending' && swap.offered && swap.requested &&
          swap.offered.id === state.selectedShiftId &&
          swap.requested.id === requestedId);
}

/** @return {!Array<!Object>} Available shifts that pass the filters. */
function filteredAvailable() {
  return state.data.available.filter((shift) => {
    const monthOk = state.monthFilter === 'all' ||
        shift.date.startsWith(state.monthFilter);
    const roleOk =
        state.roleFilter === 'all' || shift.role === state.roleFilter;
    return monthOk && roleOk;
  });
}

/** @param {!Array<!Object>} swaps @return {number} Pending count. */
function countPending(swaps) {
  return swaps.filter((swap) => swap.status === 'pending').length;
}

/* ------------------------------ rendering ---------------------------- */

/**
 * Shows the shift being offered and fills the picker for choosing a different one.
 */
function renderBanner() {
  const shift = selectedShift();
  const mine = state.data.my_shifts;

  if (shift) {
    el.shiftDatetime.textContent =
        `${formatDay(shift.date)} · ${formatTimes(shift)}`;
    el.shiftMeta.textContent = shift.habitat || '';
  } else {
    el.shiftDatetime.textContent = 'No upcoming shifts to swap';
    el.shiftMeta.textContent =
        'You need an upcoming shift before you can request a swap.';
  }

  // The picker lists all of the employee's upcoming shifts.
  el.picker.replaceChildren(...mine.map(
      (s) => h('option', {value: s.id}, describeShift(s))));
  if (shift) {
    el.picker.value = String(shift.id);
  }
  el.changeBtn.disabled = mine.length < 2;
  el.changeBtn.title =
      mine.length < 2 ? 'You only have one upcoming shift.' : '';
  if (mine.length < 2) {
    el.picker.hidden = true;
  }
}

/**
 * Rebuilds a <select>, keeping the current value if it still exists.
 * @param {!HTMLSelectElement} select
 * @param {string} allLabel
 * @param {!Array<!Array<string>>} entries [value, label] pairs.
 * @param {string} current
 * @return {string} The value now selected.
 */
function fillSelect(select, allLabel, entries, current) {
  select.replaceChildren(
      h('option', {value: 'all'}, allLabel),
      ...entries.map(([value, label]) => h('option', {value}, label)));
  select.value = entries.some(([value]) => value === current) ? current : 'all';
  return select.value;
}

/**
 * Rebuilds the month and role filters from the shifts currently available.
 */
function renderFilters() {
  const months = new Map();
  const roles = new Set();
  for (const shift of state.data.available) {
    months.set(shift.date.slice(0, 7), shift.date);
    if (shift.role) {
      roles.add(shift.role);
    }
  }
  const monthEntries = [...months.keys()].sort().map((key) => [
    key,
    parseISO(months.get(key))
        .toLocaleDateString('en-US', {month: 'long', year: 'numeric'}),
  ]);
  const roleEntries = [...roles].sort().map((role) => [role, role]);

  state.monthFilter = fillSelect(
      el.monthFilter, 'All months', monthEntries, state.monthFilter);
  state.roleFilter =
      fillSelect(el.roleFilter, 'All roles', roleEntries, state.roleFilter);
}

/**
 * @param {!Object} shift A coworker's shift.
 * @return {!HTMLElement}
 */
function availableCard(shift) {
  const hasMine = state.selectedShiftId !== null;
  // The button is disabled when there is no shift to offer or this one was already requested.
  const requested = hasMine && alreadyRequested(shift.id);
  const button = h(
      'button',
      {
        type: 'button',
        class: 'btn-primary',
        disabled: !hasMine || requested,
        title: hasMine ? null : 'You have no upcoming shift to offer.',
        onclick: () => requestSwap(shift, button),
      },
      requested ? 'Requested' : 'Request swap');

  return h(
      'div', {class: 'swap-card'},
      h('div', {},
        h('div', {class: 'swap-offerer'}, shift.employee,
          shift.role ? ` · ${shift.role}` : ''),
        h('div', {class: 'shift-secondary-text'},
          `${formatDay(shift.date)} · ${formatTimes(shift)}`)),
      h('div', {},
        h('div', {class: 'shift-primary-text'},
          shift.habitat || 'No habitat assigned')),
      h('div', {class: 'swap-actions'}, button));
}

/**
 * Draws the Browse tab: coworker shifts that pass the month and role filters.
 */
function renderAvailable() {
  const all = state.data.available;
  const shown = filteredAvailable();

  el.subtitle.textContent = all.length ?
      `Showing ${shown.length} of ${all.length} upcoming coworker shifts.` :
      'No coworker shifts are scheduled yet.';

  if (!shown.length) {
    el.swapsList.replaceChildren(emptyState(
        all.length ? 'No shifts match these filters.' :
                     'There are no coworker shifts to swap with right now.'));
    return;
  }
  el.swapsList.replaceChildren(...shown.map(availableCard));
}

/**
 * A button that runs a swap action (cancel / accept / decline).
 * @param {string} label
 * @param {string} className
 * @param {!Object} swap
 * @param {string} verb API action name.
 * @param {string} doneText Message shown on success.
 * @return {!HTMLElement}
 */
function actionButton(label, className, swap, verb, doneText) {
  const button = h(
      'button',
      {
        type: 'button',
        class: className,
        onclick: () => runSwapAction(button, swap, verb, doneText),
      },
      label);
  return button;
}

/**
 * @param {!Object} swap
 * @param {boolean} outgoing True for requests I sent.
 * @return {!HTMLElement}
 */
function swapCard(swap, outgoing) {
  const other = outgoing ? swap.recipient : swap.requester;
  const actions = [h('span', {class: `status-badge status-${swap.status}`},
                     STATUS_LABELS[swap.status] || swap.status)];

  // Only pending swaps can be acted on: the sender can cancel; the recipient can decline or accept.
  if (swap.status === 'pending') {
    if (outgoing) {
      actions.push(actionButton(
          'Cancel', 'btn-outline', swap, 'cancel', 'Request cancelled.'));
    } else {
      actions.push(actionButton(
          'Decline', 'btn-outline', swap, 'decline', 'Request declined.'));
      actions.push(actionButton(
          'Accept', 'btn-primary', swap, 'accept',
          'Swap accepted. The shifts have been exchanged.'));
    }
  }

  return h(
      'div', {class: 'swap-card'},
      h('div', {},
        h('div', {class: 'swap-offerer'}, `${outgoing ? 'To' : 'From'} ${other}`),
        h('div', {class: 'shift-secondary-text'},
          `${outgoing ? 'You give' : 'They give'}: ${describeShift(swap.offered)}`)),
      h('div', {},
        h('div', {class: 'shift-secondary-text'},
          `${outgoing ? 'You get' : 'You give'}: ${describeShift(swap.requested)}`)),
      h('div', {class: 'swap-actions'}, ...actions));
}

/**
 * Pending requests first, then the rest in the server's order.
 * @param {!Array<!Object>} swaps
 * @return {!Array<!Object>}
 */
function pendingFirst(swaps) {
  return [...swaps].sort(
      (a, b) => (b.status === 'pending') - (a.status === 'pending'));
}

/**
 * Draws the My requests tab (swaps I sent).
 */
function renderRequests() {
  const swaps = pendingFirst(state.data.outgoing);
  el.requestsList.replaceChildren(
      ...(swaps.length ?
              swaps.map((swap) => swapCard(swap, true)) :
              [emptyState(
                  'You have not requested any swaps yet. Use "Browse ' +
                  'available swaps" to ask a coworker.')]));
}

/**
 * Draws the Incoming requests tab (swaps sent to me).
 */
function renderIncoming() {
  const swaps = pendingFirst(state.data.incoming);
  el.incomingList.replaceChildren(
      ...(swaps.length ?
              swaps.map((swap) => swapCard(swap, false)) :
              [emptyState('No one has asked to swap shifts with you.')]));
}

/**
 * Updates the numbers on the tabs. Incoming gets an alert style when something is waiting.
 */
function renderCounts() {
  el.availableCount.textContent = state.data.available.length;
  el.requestsCount.textContent = countPending(state.data.outgoing);
  el.incomingCount.textContent = countPending(state.data.incoming);
  el.incomingCount.classList.toggle(
      'count-alert', countPending(state.data.incoming) > 0);
}

/**
 * Marks the active tab button and shows only that tab's section.
 */
function renderTabs() {
  for (const button of el.tabButtons) {
    const active = button.dataset.tab === state.tab;
    button.classList.toggle('active', active);
    button.setAttribute('aria-selected', String(active));
  }
  for (const name of TABS) {
    document.getElementById(`${name}-section`).hidden = name !== state.tab;
  }
}

/**
 * Redraws every part of the page from the current state.
 */
function renderAll() {
  renderBanner();
  renderFilters();
  renderAvailable();
  renderRequests();
  renderIncoming();
  renderCounts();
  renderTabs();
}

/* ------------------------------- actions ----------------------------- */

/**
 * Switches tab and keeps the URL hash in sync so tabs can be linked to.
 * @param {string} name One of TABS.
 */
function setTab(name) {
  state.tab = TABS.includes(name) ? name : 'browse';
  history.replaceState(null, '', `#${state.tab}`);
  renderTabs();
}

/** Loads everything from the server and redraws. */
async function load() {
  try {
    state.data = await api(el.main.dataset.apiUrl);
    ensureSelectedShift();
    renderAll();
  } catch (err) {
    showMessage(err.message, true);
    el.subtitle.textContent = 'Could not load shifts.';
  }
}

/**
 * @param {!Object} shift The coworker shift being requested.
 * @param {!HTMLElement} button The clicked button.
 */
async function requestSwap(shift, button) {
  button.disabled = true;
  try {
    await api(el.main.dataset.apiUrl, {
      method: 'POST',
      body: JSON.stringify({
        offered_shift_id: state.selectedShiftId,
        requested_shift_id: shift.id,
      }),
    });
    await load();
    setTab('requests');
    showMessage(`Request sent to ${shift.employee}.`);
  } catch (err) {
    showMessage(err.message, true);
    button.disabled = false;
  }
}

/**
 * @param {!HTMLElement} button
 * @param {!Object} swap
 * @param {string} verb cancel | accept | decline
 * @param {string} doneText
 */
async function runSwapAction(button, swap, verb, doneText) {
  button.disabled = true;
  try {
    await api(
        `${el.main.dataset.apiUrl}/${swap.id}/${verb}`, {method: 'POST'});
    await load();
    showMessage(doneText);
  } catch (err) {
    await load();  // The request may have changed; show the latest state.
    showMessage(err.message, true);
  }
}

/* -------------------------------- init ------------------------------- */

/**
 * Looks up the page elements, attaches the event listeners and loads the data.
 * Does nothing on pages that do not contain #swaps-main.
 */
function init() {
  el.main = document.getElementById('swaps-main');
  if (!el.main) {
    return;
  }
  el.message = document.getElementById('swap-message');
  el.tabButtons = document.querySelectorAll('.tab-btn[data-tab]');
  el.availableCount = document.getElementById('available-count');
  el.requestsCount = document.getElementById('requests-count');
  el.incomingCount = document.getElementById('incoming-count');
  el.shiftDatetime = document.getElementById('user-shift-datetime');
  el.shiftMeta = document.getElementById('user-shift-meta');
  el.changeBtn = document.getElementById('change-shift-btn');
  el.picker = document.getElementById('shift-picker');
  el.subtitle = document.getElementById('swaps-subtitle');
  el.monthFilter = document.getElementById('month-filter');
  el.roleFilter = document.getElementById('role-filter');
  el.swapsList = document.getElementById('swaps-list');
  el.requestsList = document.getElementById('requests-list');
  el.incomingList = document.getElementById('incoming-list');

  // A ?shift=ID in the page URL (from the calendar) preselects the shift to offer.
  const preselected = parseInt(el.main.dataset.selectedShift, 10);
  state.selectedShiftId = Number.isNaN(preselected) ? null : preselected;

  for (const button of el.tabButtons) {
    button.addEventListener('click', () => setTab(button.dataset.tab));
  }
  // Keep the tab in step with the URL hash, so the back button and shared links work.
  window.addEventListener('hashchange', () => {
    state.tab = location.hash.slice(1);
    setTab(state.tab);
  });

  el.monthFilter.addEventListener('change', () => {
    state.monthFilter = el.monthFilter.value;
    renderAvailable();
  });
  el.roleFilter.addEventListener('change', () => {
    state.roleFilter = el.roleFilter.value;
    renderAvailable();
  });
  el.changeBtn.addEventListener('click', () => {
    el.picker.hidden = !el.picker.hidden;
  });
  el.picker.addEventListener('change', () => {
    state.selectedShiftId = Number(el.picker.value);
    el.picker.hidden = true;
    renderBanner();
    renderAvailable();
  });

  // Open the tab named in the URL hash, defaulting to Browse.
  state.tab = TABS.includes(location.hash.slice(1)) ?
      location.hash.slice(1) :
      'browse';
  load();
}

document.addEventListener('DOMContentLoaded', init);
