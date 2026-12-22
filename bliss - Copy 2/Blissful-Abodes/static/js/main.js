(function () {
  const checkIn = document.getElementById("check_in");
  const checkOut = document.getElementById("check_out");

  function addDays(iso, days) {
    const date = new Date(iso + "T00:00:00");
    date.setDate(date.getDate() + days);
    return date.toISOString().slice(0, 10);
  }

  function nightsBetween(start, end) {
    const a = new Date(start + "T00:00:00");
    const b = new Date(end + "T00:00:00");
    return Math.round((b - a) / 86400000);
  }

  if (checkIn && checkOut) {
    checkIn.addEventListener("change", function () {
      if (!checkIn.value) return;
      checkOut.min = addDays(checkIn.value, 1);
      if (!checkOut.value || checkOut.value <= checkIn.value) {
        checkOut.value = addDays(checkIn.value, 1);
      }
      updateSummary();
    });
    checkOut.addEventListener("change", updateSummary);
  }

  function updateSummary() {
    const card = document.querySelector(".summary-card");
    if (!card || !checkIn || !checkOut || !checkIn.value || !checkOut.value) return;
    const nights = Math.max(0, nightsBetween(checkIn.value, checkOut.value));
    const nightly = Number(card.dataset.nightly || 0);
    const total = (nights * nightly).toFixed(2);
    const nightsEl = document.getElementById("summary-nights");
    const totalEl = document.getElementById("summary-total");
    if (nightsEl) nightsEl.textContent = String(nights);
    if (totalEl) totalEl.textContent = "$" + total;
  }

  updateSummary();
})();
