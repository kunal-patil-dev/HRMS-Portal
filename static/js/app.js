document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("form[data-confirm]").forEach(form => {
    form.addEventListener("submit", event => {
      if (!window.confirm(form.dataset.confirm)) event.preventDefault();
    });
  });

  const menuButton = document.querySelector(".mobile-menu");
  const sidebar = document.querySelector(".sidebar");
  if (menuButton && sidebar) {
    menuButton.addEventListener("click", () => sidebar.classList.toggle("open"));
  }
  document.querySelectorAll(".sidebar nav a").forEach(link => {
    link.addEventListener("click", () => sidebar && sidebar.classList.remove("open"));
  });

  const sidebarSearch = document.querySelector(".sidebar-search input");
  if (sidebarSearch) {
    sidebarSearch.addEventListener("input", () => {
      const query = sidebarSearch.value.toLowerCase().trim();
      document.querySelectorAll(".sidebar nav a").forEach(link => {
        link.hidden = Boolean(query) && !link.textContent.toLowerCase().includes(query);
      });
    });
  }

  const liveClock = document.querySelector("#live-clock");
  if (liveClock) {
    const tick = () => {
      liveClock.textContent = new Date().toLocaleTimeString([], {
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit"
      });
    };
    tick();
    window.setInterval(tick, 1000);
  }

  const clockCard = document.querySelector(".clock-card");
  if (clockCard && clockCard.dataset.clockActive === "true") {
    const workingTarget = document.querySelector("[data-working]");
    let minutes = Number(clockCard.dataset.workingMinutes || 0);
    let seconds = 0;
    window.setInterval(() => {
      seconds += 1;
      const elapsed = minutes + Math.floor(seconds / 60);
      const hours = Math.floor(elapsed / 60);
      const remainder = elapsed % 60;
      if (workingTarget) {
        workingTarget.textContent = `${String(hours).padStart(2, "0")}:${String(remainder).padStart(2, "0")} hrs`;
      }
    }, 1000);
  }

  document.querySelectorAll("[data-work-mode-option]").forEach(option => {
    option.addEventListener("click", () => {
      document.querySelectorAll("[data-work-mode-option]").forEach(item => item.classList.remove("selected"));
      option.classList.add("selected");
      const badge = document.querySelector("[data-work-mode]");
      if (badge) badge.textContent = option.dataset.workModeOption;
    });
  });

  document.querySelectorAll("[data-clock-action]").forEach(button => {
    button.addEventListener("click", async () => {
      if (button.disabled) return;
      let latitude = null;
      let longitude = null;
      if ((button.dataset.clockAction === "check-in" || button.dataset.clockAction === "check-out") && navigator.geolocation) {
        try {
          const position = await new Promise((resolve, reject) => {
            navigator.geolocation.getCurrentPosition(resolve, reject, {timeout: 7000});
          });
          latitude = position.coords.latitude;
          longitude = position.coords.longitude;
        } catch (error) {
          // Check-in/check-out remains available if browser location permission is denied.
        }
      }

      const form = new FormData();
      const selectedMode = document.querySelector("[data-work-mode-option].selected");
      if (selectedMode) form.append("work_mode", selectedMode.dataset.workModeOption);
      if (latitude !== null) {
        form.append("latitude", latitude);
        form.append("longitude", longitude);
        form.append("location", `${latitude.toFixed(5)}, ${longitude.toFixed(5)}`);
      }

      const csrfInput = document.querySelector("[name=csrfmiddlewaretoken]");
      const response = await fetch(`/clock/${button.dataset.clockAction}/`, {
        method: "POST",
        headers: {"X-CSRFToken": csrfInput ? csrfInput.value : ""},
        body: form
      });
      const data = await response.json();
      if (!response.ok || !data.success) {
        window.alert(data.message || "Unable to update attendance.");
        return;
      }
      window.location.reload();
    });
  });
});

(async function refreshDashboardData() {
  const root = document.querySelector("[data-live-dashboard-url]");
  if (!root) return;
  const url = root.dataset.liveDashboardUrl;
  const update = async () => {
    try {
      const response = await fetch(url, {
        method: "GET",
        headers: {"X-Requested-With": "XMLHttpRequest"},
        cache: "no-store"
      });
      if (!response.ok) return;
      const data = await response.json();
      Object.entries(data).forEach(([key, value]) => {
        const target = document.querySelector(`[data-live-kpi="${key}"]`);
        if (target) target.textContent = value;
      });
      const workModeBadge = document.querySelector("[data-work-mode]");
      if (workModeBadge && data.work_mode) workModeBadge.textContent = data.work_mode;
      const officeCount = document.querySelector("[data-office-count]");
      if (officeCount) officeCount.textContent = `${data.office_present} in office`;
      const outsideCount = document.querySelector("[data-outside-count]");
      if (outsideCount) outsideCount.textContent = `${data.outside_present} out of office`;
      const checkIn = document.querySelector("[data-check-in]");
      if (checkIn) checkIn.textContent = data.check_in_time || "--:--";
      const checkOut = document.querySelector("[data-check-out]");
      if (checkOut) checkOut.textContent = data.check_out_time || "--:--";
      const clockButtons = {
        "check-in": document.querySelector('[data-clock-action="check-in"]'),
        "break-start": document.querySelector('[data-clock-action="break-start"]'),
        "break-end": document.querySelector('[data-clock-action="break-end"]'),
        "check-out": document.querySelector('[data-clock-action="check-out"]')
      };
      if (clockButtons["check-in"]) clockButtons["check-in"].disabled = Boolean(data.active_clock);
      if (clockButtons["check-out"]) clockButtons["check-out"].disabled = !data.active_clock;
      if (clockButtons["break-start"]) clockButtons["break-start"].disabled = !data.active_clock || Boolean(data.break_running);
      if (clockButtons["break-end"]) clockButtons["break-end"].disabled = !data.break_running;
      const stamp = document.querySelector("[data-live-updated]");
      if (stamp) stamp.textContent = data.updated_at;
    } catch (error) {
      const stamp = document.querySelector("[data-live-updated]");
      if (stamp) stamp.textContent = "connection unavailable";
    }
  };
  await update();
  window.setInterval(update, 30000);
})();
