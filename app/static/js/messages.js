// Live messages: sends without reloading, and checks for new messages every
// 3 seconds while the page is visible. New messages are asked for by id
// ("everything after #41"), so messages sent in the same second are never
// skipped. Message text is always inserted with textContent, never as HTML.

const thread = document.getElementById("thread");
const form = document.getElementById("send-form");
const POLL_MS = 3000;

if (thread) {
  let lastId = Number(thread.dataset.lastId || 0);
  const seen = new Set(
    Array.from(thread.querySelectorAll("li[data-id]"), (li) => Number(li.dataset.id)),
  );
  const csrf = form ? form.querySelector('input[name="csrf_token"]').value : "";
  let timer = null;

  const scrollToEnd = () => window.scrollTo({ top: document.body.scrollHeight });

  function add(message) {
    if (seen.has(message.id)) return;
    seen.add(message.id);
    lastId = Math.max(lastId, message.id);
    const empty = thread.querySelector("[data-empty]");
    if (empty) empty.remove();

    const item = document.createElement("li");
    item.id = `m${message.id}`;
    item.dataset.id = String(message.id);
    item.className = `message ${message.mine ? "message-mine" : "message-theirs"}`;
    const body = document.createElement("p");
    body.className = "message-body";
    body.textContent = message.body;
    const meta = document.createElement("p");
    meta.className = "message-meta";
    meta.textContent = message.time;
    if (!message.mine) {
      meta.append(" · ");
      const report = document.createElement("a");
      report.href = `${thread.dataset.reportBase}${message.id}`;
      report.textContent = "Report";
      meta.append(report);
    }
    item.append(body, meta);
    thread.append(item);
  }

  async function poll() {
    try {
      const response = await fetch(`${thread.dataset.pollUrl}?after=${lastId}`, {
        headers: { Accept: "application/json" },
        credentials: "same-origin",
      });
      if (response.ok) {
        const data = await response.json();
        const before = lastId;
        data.messages.forEach(add);
        if (lastId !== before) scrollToEnd();
      }
    } catch (error) {
      // Offline for a moment: try again on the next tick.
    }
  }

  function start() {
    if (timer === null) timer = setInterval(poll, POLL_MS);
  }

  function stop() {
    clearInterval(timer);
    timer = null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stop();
    } else {
      poll();
      start();
    }
  });
  if (!document.hidden) start();
  scrollToEnd();

  if (form) {
    const box = form.querySelector("textarea");
    const error = document.getElementById("send-error");
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const text = box.value.trim();
      if (!text) return;
      const button = event.submitter;
      error.hidden = true;
      try {
        const response = await fetch(form.action, {
          method: "POST",
          headers: { Accept: "application/json", "X-CSRFToken": csrf },
          body: new FormData(form),
          credentials: "same-origin",
        });
        const data = await response.json();
        if (!response.ok) {
          error.textContent = data.error || "That didn't send. Try again.";
          error.hidden = false;
          return;
        }
        add(data);
        box.value = "";
        scrollToEnd();
      } catch (failure) {
        error.textContent = "That didn't send. Check your connection and try again.";
        error.hidden = false;
      } finally {
        if (button) {
          button.removeAttribute("aria-busy");
          const spinner = button.querySelector(".spinner");
          if (spinner) spinner.hidden = true;
        }
        box.focus();
      }
    });
  }
}
