const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)");
for (const figure of document.querySelectorAll(".publication .diagram")) {
  const title = figure.closest(".publication").querySelector("h3 a");
  function play() {
    if (figure.classList.contains("is-playing")) return;
    figure.classList.add("is-playing");
    setTimeout(() => figure.classList.remove("is-playing"), 2070);
  }
  function preview(event) {
    if (reducedMotion.matches || event.pointerType === "touch") return;
    if (event.type === "focus" && !event.target.matches(":focus-visible")) return;
    play();
  }
  title?.addEventListener("pointerenter", preview);
  title?.addEventListener("focus", preview);
  figure.addEventListener("pointerenter", preview);
  figure.addEventListener("click", play);
}

const fallback = document.getElementById("citation-dialog");
for (const button of document.querySelectorAll(".copy-citation")) {
  const status = button.parentElement.querySelector('[role="status"]');
  const source = button.parentElement.querySelector(".citation-source");
  const citation = source.querySelector("pre").textContent;
  let restore;
  source.hidden = true;
  button.hidden = false;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(citation);
      button.classList.add("is-copied");
      status.textContent = "Copied";
      clearTimeout(restore);
      restore = setTimeout(() => {
        button.classList.remove("is-copied");
        status.textContent = "";
      }, 1800);
    } catch {
      // Clipboard writes may be disabled, including on non-HTTPS previews.
      const text = fallback.querySelector("textarea");
      text.value = citation;
      fallback.showModal();
      text.focus();
      text.select();
    }
  });
}
