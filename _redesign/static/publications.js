for (const figure of document.querySelectorAll(".diagram")) {
  function play() {
    if (figure.classList.contains("is-playing")) return;
    figure.classList.add("is-playing");
    setTimeout(() => figure.classList.remove("is-playing"), 2070);
  }
  figure.addEventListener("pointerenter", event => { if (event.pointerType !== "touch") play(); });
  figure.addEventListener("click", play);
}

const fallback = document.getElementById("citation-dialog");
for (const button of document.querySelectorAll(".copy-citation")) {
  const label = button.querySelector("span");
  const source = button.parentElement.querySelector(".citation-source");
  const citation = source.querySelector("pre").textContent;
  let restore;
  source.hidden = true;
  button.hidden = false;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(citation);
      label.textContent = "Copied";
      clearTimeout(restore);
      restore = setTimeout(() => { label.textContent = "BibTeX"; }, 1800);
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
