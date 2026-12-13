const monthYearLabel = document.getElementById("month-year-label");
const daysGrid = document.getElementById("days-grid");
const prevBtn = document.getElementById("prev-month-btn");
const todayBtn = document.getElementById("today-btn");
const nextBtn = document.getElementById("next-month-btn");

if (daysGrid && monthYearLabel) {
  const today = new Date();
  let currentYear = today.getFullYear();
  let currentMonth = today.getMonth(); // 0 = Jan, 11 = Dec

  const monthNames = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December"
  ];

  function renderCalendar(year, month) {
    monthYearLabel.textContent = `${monthNames[month]} ${year}`;
    daysGrid.innerHTML = "";

    // Disable "Today" button when already on the current month & year
    const isCurrentMonth =
      year === today.getFullYear() && month === today.getMonth();
    if (todayBtn) {
      todayBtn.disabled = isCurrentMonth;
    }

    // Monday-first starting index (0 = Mon ... 6 = Sun)
    const firstDayOfMonth = new Date(year, month, 1).getDay();
    const startOffset = (firstDayOfMonth + 6) % 7;

    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const daysInPrevMonth = new Date(year, month, 0).getDate();

    // Leading muted days from previous month
    for (let i = startOffset - 1; i >= 0; i--) {
      const cell = document.createElement("div");
      cell.className = "day-cell muted";
      cell.textContent = daysInPrevMonth - i;
      daysGrid.appendChild(cell);
    }

    // Active days of the current month
    for (let day = 1; day <= daysInMonth; day++) {
      const cell = document.createElement("div");
      cell.className = "day-cell";

      const isToday =
        day === today.getDate() &&
        month === today.getMonth() &&
        year === today.getFullYear();

      if (isToday) {
        cell.classList.add("selected");
        const badge = document.createElement("span");
        badge.className = "day-badge";
        badge.textContent = day;
        cell.appendChild(badge);
      } else {
        cell.textContent = day;
      }

      daysGrid.appendChild(cell);
    }

    // Trailing muted days to complete the grid
    const totalCells = startOffset + daysInMonth;
    const trailingDays = (totalCells <= 35 ? 35 : 42) - totalCells;

    for (let day = 1; day <= trailingDays; day++) {
      const cell = document.createElement("div");
      cell.className = "day-cell muted";
      cell.textContent = day;
      daysGrid.appendChild(cell);
    }
  }

  prevBtn?.addEventListener("click", () => {
    currentMonth--;
    if (currentMonth < 0) {
      currentMonth = 11;
      currentYear--;
    }
    renderCalendar(currentYear, currentMonth);
  });

  todayBtn?.addEventListener("click", () => {
    const now = new Date();
    currentYear = now.getFullYear();
    currentMonth = now.getMonth();
    renderCalendar(currentYear, currentMonth);
  });

  nextBtn?.addEventListener("click", () => {
    currentMonth++;
    if (currentMonth > 11) {
      currentMonth = 0;
      currentYear++;
    }
    renderCalendar(currentYear, currentMonth);
  });

  // Initial render
  renderCalendar(currentYear, currentMonth);
}