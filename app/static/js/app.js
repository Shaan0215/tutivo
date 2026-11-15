// Small behaviors shared by every page. Everything works without this file;
// it only makes things quicker and smoother. User text is never inserted as
// HTML here (TRUST_AND_SAFETY.md §2).

function detectTimeZone() {
  let zone = "";
  try {
    zone = Intl.DateTimeFormat().resolvedOptions().timeZone || "";
  } catch (error) {
    return;
  }
  document.querySelectorAll('input[type="hidden"][name="timezone"]').forEach((input) => {
    if (!input.value) input.value = zone;
  });
}

function setupThemeControl() {
  document.querySelectorAll('input[name="theme"]').forEach((input) => {
    input.addEventListener("change", () => {
      const root = document.documentElement;
      if (input.value === "light" || input.value === "dark") {
        root.setAttribute("data-theme", input.value);
      } else {
        root.removeAttribute("data-theme");
      }
      try {
        localStorage.setItem("theme", input.value);
      } catch (error) {
        // Ignore blocked storage.
      }
      const form = input.closest("form");
      if (form && form.closest("[data-auto-submit], form[data-auto-submit]")) {
        form.requestSubmit();
      }
    });
  });
}

function setupToggles() {
  document.querySelectorAll("button.toggle[data-toggle-for]").forEach((toggle) => {
    toggle.addEventListener("click", () => {
      const on = toggle.getAttribute("aria-checked") !== "true";
      toggle.setAttribute("aria-checked", on ? "true" : "false");
      const field = toggle.parentElement.querySelector(
        `input[type="hidden"][name="${toggle.dataset.toggleFor}"]`,
      );
      if (field) field.value = on ? "on" : "off";
    });
  });
}

function setupDialogs() {
  document.querySelectorAll("[data-dialog-open]").forEach((trigger) => {
    const dialog = document.getElementById(trigger.dataset.dialogOpen);
    if (!dialog) return;
    trigger.addEventListener("click", () => {
      dialog.showModal();
      dialog.addEventListener("close", () => trigger.focus(), { once: true });
    });
  });
  document.querySelectorAll("[data-dialog-close]").forEach((button) => {
    button.addEventListener("click", () => button.closest("dialog").close());
  });
}

function setupToasts() {
  document.querySelectorAll(".toast[data-autodismiss]").forEach((toast) => {
    setTimeout(() => toast.remove(), 4000);
  });
}

function setupLoadingButtons() {
  document.querySelectorAll("form").forEach((form) => {
    form.addEventListener("submit", (event) => {
      const button = event.submitter;
      if (!button || !button.classList.contains("btn")) return;
      button.setAttribute("aria-busy", "true");
      const spinner = button.querySelector(".spinner");
      if (spinner) spinner.hidden = false;
    });
  });
  // Coming back with the browser's Back button shows the form ready again.
  window.addEventListener("pageshow", () => {
    document.querySelectorAll('.btn[aria-busy="true"]').forEach((button) => {
      button.removeAttribute("aria-busy");
      const spinner = button.querySelector(".spinner");
      if (spinner) spinner.hidden = true;
    });
  });
}

function setupCopyButtons() {
  document.querySelectorAll("[data-copy]").forEach((button) => {
    const field = document.getElementById(button.dataset.copy);
    if (!field || !navigator.clipboard) return;
    const label = button.textContent;
    button.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(field.value);
        button.textContent = button.dataset.copiedLabel || "Copied";
        setTimeout(() => {
          button.textContent = label;
        }, 2000);
      } catch (error) {
        field.select();
      }
    });
  });
}

function setupCookieNotice() {
  const notice = document.getElementById("cookie-notice");
  if (!notice) return;
  let seen = false;
  try {
    seen = localStorage.getItem("cookie_notice_seen") === "1";
  } catch (error) {
    seen = false;
  }
  if (seen) return;
  notice.hidden = false;
  notice.querySelector("[data-dismiss-cookie-notice]").addEventListener("click", () => {
    notice.hidden = true;
    try {
      localStorage.setItem("cookie_notice_seen", "1");
    } catch (error) {
      // Storage blocked: the notice shows again next time, which is fine.
    }
  });
}

detectTimeZone();
setupCookieNotice();
setupCopyButtons();
setupThemeControl();
setupToggles();
setupDialogs();
setupToasts();
setupLoadingButtons();
