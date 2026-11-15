// Runs before the page is drawn, so the chosen theme shows with no flash.
// Signed-in pages carry the account's choice in data-theme-pref; otherwise
// the last choice saved on this device is used. Light is the default;
// "system" follows the device's light or dark setting.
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
    // Storage can be blocked (private browsing). Light still works.
  }
  if (pref === "dark" || pref === "system") {
    root.setAttribute("data-theme", pref);
  } else {
    root.setAttribute("data-theme", "light");
  }
})();

// Page transitions (app.css): mark Back navigations so the page slides the
// other way. This must be registered before the first frame, so it lives in
// this early script. Browsers without these features skip it.
window.addEventListener("pagereveal", function (event) {
  try {
    var activation = window.navigation && window.navigation.activation;
    if (!event.viewTransition || !activation || !activation.from || !activation.entry) return;
    if (
      activation.navigationType === "traverse" &&
      activation.entry.index < activation.from.index
    ) {
      event.viewTransition.types.add("back");
    }
  } catch (error) {
    // A plain forward slide is fine.
  }
});
