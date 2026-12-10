(() => {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Mobile menu
  const body = document.body, toggle = document.querySelector(".menu-toggle");
  if (!toggle) return;
  const links = [...document.querySelectorAll(".mobile-menu a")];
  const setMenu = open => {
    body.classList.toggle("menu-open", open);
    toggle.setAttribute("aria-expanded", String(open));
    toggle.setAttribute("aria-label", open ? toggle.dataset.close : toggle.dataset.open);
    links.forEach((a, i) => { a.style.transitionDelay = open ? `${Math.min(i * 60, 400)}ms` : "0ms"; });
  };
  toggle.addEventListener("click", () => setMenu(!body.classList.contains("menu-open")));
  links.forEach(a => a.addEventListener("click", () => setMenu(false)));
  addEventListener("keydown", e => { if (e.key === "Escape") setMenu(false); });

  // Terminal tabs
  const tabs = [...document.querySelectorAll('.terminal [role="tab"]')];
  // (no tabs on the documentation page)
  const select = tab => tabs.forEach(t => {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
  });
  tabs.forEach((t, i) => {
    t.addEventListener("click", () => select(t));
    t.addEventListener("keydown", e => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (d) { const n = tabs[(i + d + tabs.length) % tabs.length]; select(n); n.focus(); }
    });
  });

  // Current section in the nav
  const navLinks = [...document.querySelectorAll(".nav-links a")];
  const spy = new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) navLinks.forEach(a => a.setAttribute("aria-current", String(a.hash === "#" + e.target.id)));
  }), { rootMargin: "-45% 0px -50% 0px" });
  navLinks.forEach(a => { if (!a.hash) return; const s = document.querySelector(a.hash); if (s && a.pathname === location.pathname) spy.observe(s); });

  // Scroll reveals, once
  const io = new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
  }), { threshold: 0.15 });
  document.querySelectorAll(".reveal").forEach(el => reduce ? el.classList.add("in") : io.observe(el));

  // Table of contents (documentation)
  const tocLinks = [...document.querySelectorAll(".toc a")];
  if (tocLinks.length) {
    const tocSpy = new IntersectionObserver(entries => entries.forEach(e => {
      if (e.isIntersecting) tocLinks.forEach(a => a.setAttribute("aria-current", String(a.hash === "#" + e.target.id)));
    }), { rootMargin: "-20% 0px -70% 0px" });
    tocLinks.forEach(a => { const s = document.querySelector(a.hash); if (s) tocSpy.observe(s); });
  }

  // Tagline: words light up one by one as they cross the trigger line
  const tag = document.querySelector("[data-words]");
  if (!tag) return;
  const text = tag.textContent.trim();
  tag.textContent = "";
  text.split(/\s+/).forEach((word, i) => {
    if (i) tag.append(" ");
    const span = document.createElement("span");
    span.className = "w";
    span.textContent = word;
    tag.append(span);
  });
  const words = [...tag.querySelectorAll(".w")];
  if (reduce) { words.forEach(w => w.classList.add("on")); return; }
  let ticking = false;
  const update = () => {
    const line = innerHeight * 0.62;
    words.forEach(w => w.classList.toggle("on", w.getBoundingClientRect().top < line));
    ticking = false;
  };
  addEventListener("scroll", () => { if (!ticking) { ticking = true; requestAnimationFrame(update); } }, { passive: true });
  update();
})();

// Install box: tabs and copy buttons
(() => {
  const itabs = [...document.querySelectorAll(".itab")];
  const pick = tab => itabs.forEach(t => {
    const on = t === tab;
    t.setAttribute("aria-selected", String(on));
    t.tabIndex = on ? 0 : -1;
    document.getElementById(t.getAttribute("aria-controls")).hidden = !on;
  });
  itabs.forEach((t, i) => {
    t.addEventListener("click", () => pick(t));
    t.addEventListener("keydown", e => {
      const d = e.key === "ArrowRight" ? 1 : e.key === "ArrowLeft" ? -1 : 0;
      if (d) { const n = itabs[(i + d + itabs.length) % itabs.length]; pick(n); n.focus(); }
    });
  });
  document.querySelectorAll(".copy").forEach(btn => {
    const label = btn.querySelector("span"), original = label.textContent;
    btn.addEventListener("click", async () => {
      try {
        await navigator.clipboard.writeText(btn.dataset.copy);
        btn.classList.add("done"); label.textContent = btn.dataset.copied;
      } catch {
        const code = btn.parentElement.querySelector("code");
        const range = document.createRange(); range.selectNodeContents(code);
        const sel = getSelection(); sel.removeAllRanges(); sel.addRange(range);
      }
      setTimeout(() => { btn.classList.remove("done"); label.textContent = original; }, 2000);
    });
  });
})();
