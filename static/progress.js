/* Page progress for the lessons and Exploration.
 *
 * There are no logins and nothing about the student is saved on the
 * server. Which pages are finished is kept only in this browser
 * (localStorage).
 *
 * Rules:
 *  - Students can open any page with the page numbers at the top.
 *  - A page is finished (its number turns green) only when the student
 *    clicks Next on it. Next stays disabled until the page's activity is
 *    done (each page handles that itself).
 *  - Pages are finished in order: Next on a page works only if the page
 *    before it is finished. So a student who jumps ahead with the numbers
 *    can look at a page, but cannot finish it until they go back and finish
 *    the pages before it with Next. Green numbers are therefore always
 *    1, 2, 3... with no gaps.
 */
(function () {
  var KEY = "rlab-finished-pages";
  var FORWARD = "a.btn-next, a.btn-start, a.btn-continue";

  function load() {
    try { return JSON.parse(localStorage.getItem(KEY) || "[]") || []; }
    catch (e) { return []; }
  }
  function save(list) {
    try { localStorage.setItem(KEY, JSON.stringify(list)); } catch (e) {}
  }

  // The pages of this lesson (or of Exploration), in order, from the bar.
  function sectionPages() {
    return Array.prototype.map.call(
      document.querySelectorAll(".lesson-nav .ln-page[data-page-id]"),
      function (el) { return el.dataset.pageId; });
  }
  function currentId() {
    var nav = document.querySelector(".lesson-nav[data-current-id]");
    return nav ? nav.dataset.currentId : null;
  }
  // Finished pages of this section. A page counts only if every page
  // before it is finished too (older saved progress may have gaps).
  function finishedInOrder() {
    var saved = load(), out = [];
    var pages = sectionPages();
    for (var i = 0; i < pages.length; i++) {
      if (saved.indexOf(pages[i]) === -1) break;
      out.push(pages[i]);
    }
    return out;
  }
  // The page before this one, if it is not finished yet.
  function unfinishedPrevious() {
    var pages = sectionPages(), cur = currentId();
    var i = pages.indexOf(cur);
    if (i <= 0) return null;
    return finishedInOrder().indexOf(pages[i - 1]) === -1 ? i : null;
  }

  var LabProgress = {
    has: function (id) { return load().indexOf(id) !== -1; },
    mark: function (id) {
      if (!id) return;
      var list = load();
      if (list.indexOf(id) === -1) { list.push(id); save(list); }
      LabProgress.paint();
    },
    paint: function () {
      var done = finishedInOrder();
      document.querySelectorAll(".lesson-nav .ln-page[data-page-id]").forEach(function (el) {
        el.classList.toggle("done", done.indexOf(el.dataset.pageId) !== -1);
      });
      applyOrderLock();
    },
  };
  window.LabProgress = LabProgress;

  // If the page before this one is not finished, Next is disabled here and a
  // note links to the first page that still needs finishing.
  function applyOrderLock() {
    var locked = unfinishedPrevious() !== null;
    document.body.classList.toggle("order-locked", locked);
    var old = document.querySelectorAll(".order-hint");
    if (!locked) { old.forEach(function (h) { h.remove(); }); return; }
    if (old.length) return;
    var btn = document.querySelector(FORWARD);
    if (!btn || !btn.parentElement) return;
    var firstNum = finishedInOrder().length + 1;
    var first = document.querySelectorAll(".lesson-nav .ln-page[data-page-id]")[firstNum - 1];
    var hint = document.createElement("span");
    hint.className = "order-hint";
    hint.innerHTML = "You jumped ahead, so Next is off here. Pages are finished in order" +
      (first && first.getAttribute("href")
        ? ': <a href="' + first.getAttribute("href") + '">continue from page ' + firstNum + "</a>."
        : ".");
    btn.parentElement.insertBefore(hint, btn);
  }

  // Next (or Continue, Start...) finishes the page. A disabled one does not,
  // and Next does nothing while an earlier page is unfinished.
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest(FORWARD);
    if (!a) return;
    if (document.body.classList.contains("order-locked")) {
      e.preventDefault();
      e.stopPropagation();
      return;
    }
    if (a.classList.contains("locked") || a.getAttribute("aria-disabled") === "true") return;
    var href = a.getAttribute("href");
    if (!href || href === "#") return;
    LabProgress.mark(currentId());
  }, true);

  function start() {
    LabProgress.paint();
    // Pages that update in place swap the bar or the Next row; apply the
    // colours and the lock to the new ones too.
    if (window.MutationObserver) {
      var busy = false;
      new MutationObserver(function () {
        if (busy) return;
        busy = true;
        LabProgress.paint();
        busy = false;
      }).observe(document.body, { childList: true, subtree: true });
    }
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
