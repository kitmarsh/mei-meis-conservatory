'use strict';

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
];
const HABITAT_COLOR_COUNT = 6;

const today = new Date();
const state = {year: today.getFullYear(), month: today.getMonth()};

/** DOM references, filled in by init(). */
const el = {};

/**
 * Creates a muted filler cell for days outside the current month.
 * @param {number} dayNumber
 * @return {!HTMLElement}
 */
function createMutedCell(dayNumber) {
  const cell = document.createElement('div');
  cell.className = 'day-cell muted';
  cell.textContent = dayNumber;
  return cell;
}

/**
 * Creates a cell for a day in the displayed month.
 * @param {number} day
 * @param {boolean} isToday
 * @return {!HTMLElement}
 */
function createDayCell(day, isToday) {
  const cell = document.createElement('div');
  cell.className = 'day-cell';
  cell.dataset.day = day;

  const num = document.createElement('span');
  num.className = 'day-num';
  num.textContent = day;

  if (isToday) {
    cell.classList.add('selected');
    num.classList.add('day-badge');
  }

  cell.appendChild(num);
  return cell;
}

/**
 * Draws the month grid, then loads shifts for it.
 * @param {number} year
 * @param {number} month Zero-based (0 = January).
 */
function renderCalendar(year, month) {
  el.monthYearLabel.textContent = `${MONTH_NAMES[month]} ${year}`;
  el.daysGrid.innerHTML = '';

  const panel = document.getElementById('shift-detail');
  if (panel) {
    panel.hidden = true;
  }

  if (el.todayBtn) {
    el.todayBtn.disabled =
        year === today.getFullYear() && month === today.getMonth();
  }

  // Monday-first offset (0 = Mon ... 6 = Sun).
  const startOffset = (new Date(year, month, 1).getDay() + 6) % 7;
  const daysInMonth = new Date(year, month + 1, 0).getDate();
  const daysInPrevMonth = new Date(year, month, 0).getDate();

  for (let i = startOffset - 1; i >= 0; i--) {
    el.daysGrid.appendChild(createMutedCell(daysInPrevMonth - i));
  }

  for (let day = 1; day <= daysInMonth; day++) {
    const isToday = day === today.getDate() &&
        month === today.getMonth() &&
        year === today.getFullYear();
    el.daysGrid.appendChild(createDayCell(day, isToday));
  }

  const totalCells = startOffset + daysInMonth;
  const trailingDays = (totalCells <= 35 ? 35 : 42) - totalCells;
  for (let day = 1; day <= trailingDays; day++) {
    el.daysGrid.appendChild(createMutedCell(day));
  }

  loadShifts(year, month);
}

/**
 * Fetches the employee's shifts for a month and draws them.
 * @param {number} year
 * @param {number} month Zero-based.
 * @return {!Promise<void>}
 */
async function loadShifts(year, month) {
  const url = el.daysGrid.dataset.shiftsUrl;
  if (!url) {
    console.warn('days-grid is missing data-shifts-url; no shifts loaded.');
    return;
  }

  try {
    const res = await fetch(`${url}?year=${year}&month=${month + 1}`);
    if (res.status === 401 || res.redirected) {
      window.location.href = '/login';
      return;
    }
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }
    const shifts = await res.json();

    // Ignore stale responses if the user already moved to another month.
    if (year !== state.year || month !== state.month) {
      return;
    }
    shifts.forEach(addShiftToCell);
  } catch (err) {
    console.error('Could not load shifts:', err);
  }
}

/**
 * Adds a clickable shift chip to its day cell.
 * @param {!Object} shift
 */
function addShiftToCell(shift) {
  const day = Number(shift.date.slice(8, 10));
  const cell = el.daysGrid.querySelector(`.day-cell[data-day="${day}"]`);
  if (!cell) {
    return;
  }

  const time = document.createElement('span');
  time.className = 'chip-time';
  time.textContent = shift.start.replace(' AM', 'a').replace(' PM', 'p');

  const place = document.createElement('span');
  place.className = 'chip-place';
  place.textContent = shift.habitat ?? '';

  const chip = document.createElement('button');
  chip.type = 'button';
  chip.className =
      `shift-chip habitat-${(shift.habitat_id ?? 0) % HABITAT_COLOR_COUNT}`;
  chip.setAttribute(
      'aria-label',
      `Shift on ${shift.date}, ${shift.start} to ${shift.end ?? '?'}, ` +
          `${shift.habitat ?? 'no habitat'}`);
  chip.append(time, place);
  chip.addEventListener('click', () => showShiftDetail(shift));

  if (new Date(`${shift.date}T23:59:59`) < today) {
    chip.classList.add('past');
  }
  cell.classList.add('has-shift');
  cell.appendChild(chip);
}

/**
 * Fills and shows the shift detail panel.
 * @param {!Object} shift
 */
function showShiftDetail(shift) {
  const panel = document.getElementById('shift-detail');
  if (!panel) {
    return;
  }

  const swapLink = document.getElementById('detail-swap');
  const swapsUrl = el.daysGrid.dataset.swapsUrl;
  if (swapLink && swapsUrl) {
    swapLink.href = `${swapsUrl}?shift=${shift.id}`;
  }

  const date = new Date(`${shift.date}T00:00:00`);
  document.getElementById('detail-title').textContent =
      date.toLocaleDateString(
          undefined, {weekday: 'long', month: 'long', day: 'numeric'});
  document.getElementById('detail-time').textContent =
      shift.end ? `${shift.start} – ${shift.end}` : shift.start;
  document.getElementById('detail-habitat').textContent = shift.habitat ?? '';

  const list = document.getElementById('detail-animals');
  list.innerHTML = '';
  (shift.animals ?? []).forEach((name) => {
    const item = document.createElement('li');
    item.textContent = name;
    list.appendChild(item);
  });

  panel.hidden = false;
  panel.scrollIntoView({behavior: 'smooth', block: 'nearest'});
}

/**
 * Moves the calendar by a number of months (negative = backwards).
 * Date handles year rollover, so no manual month/year math is needed.
 * @param {number} delta
 */
function changeMonth(delta) {
  const next = new Date(state.year, state.month + delta, 1);
  state.year = next.getFullYear();
  state.month = next.getMonth();
  renderCalendar(state.year, state.month);
}

/** Looks up elements, wires up buttons, and draws the first month. */
function init() {
  el.monthYearLabel = document.getElementById('month-year-label');
  el.daysGrid = document.getElementById('days-grid');
  el.todayBtn = document.getElementById('today-btn');

  if (!el.monthYearLabel || !el.daysGrid) {
    console.warn(
        'Calendar not started: #month-year-label or #days-grid not found.');
    return;
  }

  document.getElementById('prev-month-btn')
      ?.addEventListener('click', () => changeMonth(-1));
  document.getElementById('next-month-btn')
      ?.addEventListener('click', () => changeMonth(1));
  el.todayBtn?.addEventListener('click', () => {
    state.year = today.getFullYear();
    state.month = today.getMonth();
    renderCalendar(state.year, state.month);
  });

  renderCalendar(state.year, state.month);
}

document.addEventListener('DOMContentLoaded', init);