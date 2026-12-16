const formatAttendanceDuration = minutes => {
  const hours = Math.floor(minutes / 60);
  const remainder = minutes % 60;
  return `${String(hours).padStart(2, "0")}:${String(remainder).padStart(2, "0")}`;
};

document.addEventListener("DOMContentLoaded", () => {
  const availableThemes = ["cyan", "blue", "violet", "emerald"];
  const themeSelect = document.querySelector("[data-theme-select]");
  const savedTheme = localStorage.getItem("hrms-color-theme");
  const initialTheme = availableThemes.includes(savedTheme) ? savedTheme : "cyan";
  document.body.dataset.theme = initialTheme;
  if (themeSelect) {
    themeSelect.value = initialTheme;
    themeSelect.addEventListener("change", () => {
      if (!availableThemes.includes(themeSelect.value)) return;
      document.body.dataset.theme = themeSelect.value;
      localStorage.setItem("hrms-color-theme", themeSelect.value);
    });
  }

  document.querySelectorAll("[data-toggle-password]").forEach(button => {
    button.addEventListener("click", () => {
      const password = document.getElementById(button.getAttribute("aria-controls"));
      if (!password) return;
      const visible = password.type === "password";
      password.type = visible ? "text" : "password";
      button.textContent = visible ? "Hide" : "Show";
      button.setAttribute("aria-label", visible ? "Hide password" : "Show password");
      button.setAttribute("aria-pressed", String(visible));
    });
  });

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
  if (clockCard) {
    const workingTarget = document.querySelector("[data-working]");
    const targetMinutes = Number(clockCard.dataset.workTargetMinutes || 0);
    const targetLabel = document.querySelector("[data-working-target]");
    window.setInterval(() => {
      let seconds = Number(clockCard.dataset.workingSeconds || 0);
      if (clockCard.dataset.clockActive === "true" && clockCard.dataset.breakRunning !== "true") {
        seconds += 1;
        if (seconds >= 60) {
          clockCard.dataset.workingMinutes = String(Number(clockCard.dataset.workingMinutes || 0) + 1);
          seconds = 0;
        }
      } else {
        seconds = 0;
      }
      clockCard.dataset.workingSeconds = String(seconds);
      if (workingTarget) workingTarget.textContent = `${formatAttendanceDuration(Number(clockCard.dataset.workingMinutes || 0))} hrs`;
      if (targetLabel) targetLabel.textContent = `${formatAttendanceDuration(targetMinutes)} hrs`;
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
      button.disabled = true;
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

      try {
        const csrfInput = document.querySelector("[name=csrfmiddlewaretoken]");
        const response = await fetch(`/clock/${button.dataset.clockAction}/`, {
          method: "POST",
          headers: {"X-CSRFToken": csrfInput ? csrfInput.value : ""},
          body: form
        });
        const data = await response.json();
        if (!response.ok || !data.success) {
          window.alert(data.message || "Unable to update attendance.");
          window.location.reload();
          return;
        }
        window.location.reload();
      } catch (error) {
        button.disabled = false;
        window.alert("Attendance could not be saved. Check your connection or sign in again, then retry.");
      }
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
      const clockCard = document.querySelector(".clock-card");
      if (clockCard) {
        clockCard.dataset.clockActive = String(Boolean(data.active_clock));
        clockCard.dataset.breakRunning = String(Boolean(data.break_running));
        clockCard.dataset.workingMinutes = String(data.working_minutes || 0);
        clockCard.dataset.workingSeconds = "0";
      }
      const workingTarget = document.querySelector("[data-working]");
      if (workingTarget) workingTarget.textContent = `${formatAttendanceDuration(data.working_minutes || 0)} hrs`;
      const targetLabel = document.querySelector("[data-working-target]");
      if (targetLabel) targetLabel.textContent = `${formatAttendanceDuration(data.daily_target_minutes || 0)} hrs`;
      const checkInLocation = document.querySelector("[data-check-in-location]");
      if (checkInLocation) checkInLocation.textContent = data.check_in_location || "No location recorded";
      const checkOutLocation = document.querySelector("[data-check-out-location]");
      if (checkOutLocation) checkOutLocation.textContent = data.check_out_location || "No location recorded";
      const attendanceState = document.querySelector("[data-attendance-state]");
      if (attendanceState) {
        if (data.break_running) attendanceState.textContent = "On break";
        else if (data.is_early_checkout) attendanceState.textContent = "Early checkout recorded";
        else if (data.daily_target_reached) attendanceState.textContent = "Daily work target met";
        else if (data.active_clock) {
          attendanceState.textContent = data.is_late
            ? "Late check-in"
            : `${formatAttendanceDuration(Math.max(0, data.daily_target_minutes - data.working_minutes))} left in target`;
        } else if (data.check_out_time) {
          attendanceState.textContent = "Checked out — start another session if needed";
        } else if (data.is_late) attendanceState.textContent = "Late check-in";
        else attendanceState.textContent = "Ready to check in";
      }
      document.querySelectorAll("[data-work-mode-option]").forEach(option => {
        option.disabled = Boolean(data.active_clock);
      });
      const clockButtons = {
        "check-in": document.querySelector('[data-clock-action="check-in"]'),
        "break-start": document.querySelector('[data-clock-action="break-start"]'),
        "break-end": document.querySelector('[data-clock-action="break-end"]'),
        "check-out": document.querySelector('[data-clock-action="check-out"]')
      };
      if (clockButtons["check-in"]) clockButtons["check-in"].disabled = !data.has_employee || Boolean(data.active_clock);
      if (clockButtons["check-out"]) clockButtons["check-out"].disabled = !data.has_employee || !data.active_clock;
      if (clockButtons["break-start"]) clockButtons["break-start"].disabled = !data.has_employee || !data.active_clock || Boolean(data.break_running);
      if (clockButtons["break-end"]) clockButtons["break-end"].disabled = !data.has_employee || !data.break_running;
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
