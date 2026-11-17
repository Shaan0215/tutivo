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
      root.setAttribute("data-theme", input.value);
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

const reduceMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

function setupToasts() {
  document.querySelectorAll(".toast[data-autodismiss]").forEach((toast) => {
    setTimeout(() => {
      // Slip down and fade (app.css .toast-leaving), then leave the page.
      toast.classList.add("toast-leaving");
      setTimeout(() => toast.remove(), reduceMotion() ? 0 : 400);
    }, 4000);
  });
}

// Content that htmx swaps in (a confirmed session, a new message) rises
// gently into place, so the eye catches what changed.
function setupSwapMotion() {
  document.body.addEventListener("htmx:load", (event) => {
    const element = event.detail && event.detail.elt;
    if (!element || !element.animate || reduceMotion() || element === document.body) return;
    element.animate(
      [
        { opacity: 0, transform: "translateY(6px)" },
        { opacity: 1, transform: "none" },
      ],
      { duration: 320, easing: "cubic-bezier(0.23, 1, 0.32, 1)" },
    );
  });
}

// Totals count up once when the page opens ("$1,240.00" runs from $0.00).
// The final text is exactly what the server sent.
function setupCountUp() {
  if (reduceMotion()) return;
  document.querySelectorAll("[data-count-up]").forEach((element) => {
    const text = element.textContent.trim();
    const match = text.match(/^([^0-9]*)([0-9][0-9,]*)(\.[0-9]+)?(.*)$/);
    if (!match) return;
    const [, before, whole, fraction = "", after] = match;
    const target = Number(whole.replace(/,/g, "") + fraction);
    if (!Number.isFinite(target) || target === 0) return;
    const decimals = fraction ? fraction.length - 1 : 0;
    const format = new Intl.NumberFormat("en-US", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
      useGrouping: whole.includes(","),
    });
    const start = performance.now();
    const duration = 700;
    const step = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 4);
      element.textContent = t < 1 ? before + format.format(target * eased) + after : text;
      if (t < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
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
    const idle = button.querySelector("[data-copy-label]");
    const done = button.querySelector("[data-copied]");
    const show = (copied) => {
      if (idle && done) {
        idle.hidden = copied;
        done.hidden = !copied;
      } else {
        button.textContent = copied ? button.dataset.copiedLabel || "Copied" : label;
      }
    };
    button.addEventListener("click", async () => {
      try {
        // The field can show a shorter address; the full one is copied.
        await navigator.clipboard.writeText(field.dataset.copyValue || field.value);
        show(true);
        setTimeout(() => show(false), 2000);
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
setupSwapMotion();
setupCountUp();
