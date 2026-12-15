// One drop from 霏, with the name's underline as the water surface.
const fei = document.querySelector(".jingfei .fei");
const reducedMotion = matchMedia("(prefers-reduced-motion: reduce), (forced-colors: active)");

if (fei) {
  const link = fei.closest("a");
  const canvas = document.createElement("canvas");
  canvas.setAttribute("aria-hidden", "true");
  const ctx = canvas.getContext("2d");

  function rain() {
    if (!ctx || canvas.isConnected || reducedMotion.matches) return;
    const bounds = link.getBoundingClientRect();
    const letter = fei.getBoundingClientRect();
    const center = letter.left + letter.width / 2 - bounds.left;
    const style = getComputedStyle(link);
    const em = parseFloat(style.fontSize);
    const scale = devicePixelRatio || 1;
    canvas.width = Math.ceil(bounds.width * scale);
    canvas.height = Math.ceil(2 * em * scale);
    // Align the center of the stroke with the bottom pixel of the resting underline.
    ctx.setTransform(scale, 0, 0, scale, 0, (canvas.height - scale) / 2);
    ctx.fillStyle = ctx.strokeStyle = style.color;
    link.append(canvas);

    const start = performance.now();
    function draw(now) {
      const elapsed = Math.max(0, now - start);
      if (elapsed >= 1500 || reducedMotion.matches || !link.getClientRects().length) {
        canvas.remove();
        return;
      }
      ctx.clearRect(0, -em, bounds.width, 2 * em + 1);
      const fall = Math.min(1, elapsed / 480);
      const wave = Math.max(0, (elapsed - 480) / 1020);
      if (fall < 1) {
        ctx.save();
        ctx.globalAlpha = 1;
        ctx.translate(center, -8 * (1 - fall ** 3));
        const size = Math.min(1, fall * 2);
        ctx.scale(size, size);
        ctx.beginPath();
        ctx.moveTo(0, -3);
        ctx.bezierCurveTo(6, 4, -6, 4, 0, -3);
        ctx.fill();
        ctx.restore();
      }

      // Two wave fronts spread out along the underline and fade.
      ctx.globalAlpha = link.matches(":hover, :focus-visible") ? 1 : .43 + .47 * Math.sin(elapsed / 1500 * Math.PI);
      const amplitude = 3 * Math.min(1, 4 * wave) * (1 - wave) ** 2;
      ctx.beginPath();
      ctx.moveTo(0, 0);
      for (let x = 1; x < bounds.width; x++) {
        const d = (Math.abs(center - x) - 92 * wave) / (6 + 10 * wave);
        const offset = amplitude * Math.exp(-d * d) * Math.cos(Math.PI * d);
        ctx.lineTo(x, offset);
      }
      ctx.lineTo(bounds.width, 0);
      ctx.stroke();
      for (const delay of [0, .15]) {
        const t = (wave - delay) / .85;
        if (t <= 0 || t >= 1) continue;
        const radius = 17 * (1 - (1 - t) ** 3);
        ctx.globalAlpha = (1 - t) * .85;
        ctx.beginPath();
        ctx.ellipse(center, 0, radius, radius / 4, 0, 0, 2 * Math.PI);
        ctx.stroke();
      }
      requestAnimationFrame(draw);
    }
    draw(start);
  }

  link.addEventListener("pointerenter", event => { if (event.pointerType !== "touch") rain(); });
  link.addEventListener("focus", () => { if (link.matches(":focus-visible")) rain(); });
  // Touch visitors can see the detail without delaying the link or requiring a second tap.
  if (matchMedia("(hover: none)").matches) {
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.intersectionRatio < .95) return;
      observer.disconnect();
      rain();
    }, { threshold: .95 });
    observer.observe(link);
  }
}
