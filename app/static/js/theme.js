// Runs before the page is drawn, so the chosen theme shows with no flash.
// Signed-in pages carry the account's choice in data-theme-pref; otherwise
// the last choice saved on this device is used. "system" follows the device.
(function () {
  var root = document.documentElement;
  var pref = root.getAttribute("data-theme-pref");
  try {
    if (pref) {
      localStorage.setItem("theme", pref);
    } else {
      pref = localStorage.getItem("theme");
    }
  } catch (error) {
    // Storage can be blocked (private browsing). The system theme still works.
  }
  if (pref === "light" || pref === "dark") {
    root.setAttribute("data-theme", pref);
  } else {
    root.removeAttribute("data-theme");
  }
})();
