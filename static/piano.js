const audio = document.getElementById("piano-audio");
const template = document.getElementById("piano-controls");

function clock(seconds) {
  return Math.floor(seconds / 60) + ":" + String(seconds % 60).padStart(2, "0");
}

function enhancePlayer() {
  const player = template.content.firstElementChild.cloneNode(true);
  const toggle = player.querySelector("button");
  const track = player.querySelector("input");
  const elapsed = player.querySelector(".elapsed");
  const duration = player.querySelector(".duration");
  const interests = audio.closest("details");

  function update() {
    const playing = !audio.paused && !audio.ended;
    const length = Number.isFinite(audio.duration) && audio.duration > 0 ? audio.duration : Number(track.max);
    const current = audio.ended ? Math.round(length) : Math.floor(audio.currentTime);
    player.classList.toggle("playing", playing);
    toggle.setAttribute("aria-label", playing ? "Pause piano recording" : "Play piano recording");
    track.max = Math.round(length);
    track.value = current;
    elapsed.textContent = clock(current);
    duration.textContent = clock(Math.round(length));
    track.setAttribute("aria-valuetext", elapsed.textContent + " of " + duration.textContent);
    player.style.setProperty("--played", 100 * Math.min(1, audio.currentTime / length) + "%");
  }

  function useNativeControls() {
    audio.controls = true;
    player.remove();
  }

  function onDisclosure() {
    if (interests.open) audio.preload = "metadata";
    else audio.pause();
  }

  toggle.addEventListener("click", () => {
    if (audio.paused) audio.play().catch(error => {
      if (error.name !== "AbortError") useNativeControls();
    });
    else audio.pause();
  });
  track.addEventListener("input", () => {
    audio.currentTime = Number(track.value);
    update();
  });
  for (const event of ["play", "pause", "timeupdate", "ended", "durationchange"]) {
    audio.addEventListener(event, update);
  }
  audio.addEventListener("error", useNativeControls);
  interests.addEventListener("toggle", onDisclosure);
  onDisclosure();
  update();
  audio.after(player);
  audio.controls = false;
}

if (audio && template && !matchMedia("(forced-colors: active)").matches &&
    CSS.supports("mask-image", "url(piano-wave.svg)")) {
  enhancePlayer();
}
