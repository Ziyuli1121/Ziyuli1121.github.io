const root = document.documentElement;

const imageDialog = document.getElementById("image-dialog");
const expanded = document.getElementById("expanded-image");
document.addEventListener("click", event => {
  const link = event.target.closest("a[data-zoom]");
  if (!link || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
  event.preventDefault();
  expanded.src = link.href;
  expanded.alt = link.dataset.zoom;
  document.getElementById("image-caption").textContent = link.dataset.zoom;
  imageDialog.showModal();
});
document.querySelectorAll("dialog").forEach(dialog => {
  dialog.querySelector("[data-close]").addEventListener("click", () => dialog.close());
  dialog.addEventListener("click", event => {
    if (event.target !== dialog) return;
    const rect = dialog.getBoundingClientRect();
    if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) dialog.close();
  });
});
imageDialog.addEventListener("close", () => expanded.removeAttribute("src"));

const visitors = document.querySelector(".visitors");
if (visitors) {
  document.addEventListener("click", event => {
    if (visitors.open && !visitors.contains(event.target)) visitors.open = false;
  });
  visitors.addEventListener("keydown", event => {
    if (event.key === "Escape" && visitors.open) {
      visitors.open = false;
      visitors.querySelector("summary").focus();
    }
  });
}
const progress = document.querySelector(".reading-progress");
function updateProgress() {
  const length = root.scrollHeight - root.clientHeight;
  const fraction = length > 0 ? Math.min(1, Math.max(0, scrollY / length)) : 0;
  progress.style.transform = "scaleX(" + fraction + ")";
}
addEventListener("scroll", updateProgress, { passive: true });
new ResizeObserver(updateProgress).observe(document.body);
const years = document.getElementById("piano-years");
if (years) years.textContent = String(new Date().getFullYear() - 2009);
