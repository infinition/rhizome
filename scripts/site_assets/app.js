(() => {
  const root = document.documentElement;
  const norm = (s) =>
    String(s || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

  // 1. Theme toggle
  const savedTheme = localStorage.getItem("rhizome-theme");
  if (savedTheme === "light") root.setAttribute("data-theme", "light");
  const themeBtn = document.getElementById("theme-toggle");
  const syncThemeLabel = () => {
    if (!themeBtn) return;
    const isLight = root.getAttribute("data-theme") === "light";
    themeBtn.textContent = isLight ? "🌙 Sombre" : "☀️ Clair";
    themeBtn.setAttribute("aria-pressed", String(isLight));
  };
  if (themeBtn) {
    syncThemeLabel();
    themeBtn.addEventListener("click", () => {
      const next = root.getAttribute("data-theme") === "light" ? "dark" : "light";
      if (next === "light") root.setAttribute("data-theme", "light");
      else root.removeAttribute("data-theme");
      localStorage.setItem("rhizome-theme", next);
      syncThemeLabel();
    });
  }

  // 2. Mobile drawer
  const menuBtn = document.getElementById("mobile-menu-btn");
  const drawer = document.getElementById("mobile-drawer");
  if (menuBtn && drawer) {
    menuBtn.addEventListener("click", () => {
      const open = drawer.classList.toggle("open");
      menuBtn.setAttribute("aria-expanded", String(open));
    });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && drawer.classList.contains("open")) {
        drawer.classList.remove("open");
        menuBtn.setAttribute("aria-expanded", "false");
      }
    });
  }

  // 3. Copy direct anchor link
  document.addEventListener("click", (e) => {
    const btn = e.target.closest(".copy-link[data-copy-id]");
    if (!btn) return;
    const id = btn.getAttribute("data-copy-id");
    const url = new URL(window.location.href);
    url.hash = id;
    const str = url.toString();
    const finish = () => {
      btn.textContent = "✓";
      btn.classList.add("copied");
      setTimeout(() => {
        btn.textContent = "#";
        btn.classList.remove("copied");
      }, 1400);
    };
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(str).then(finish).catch(finish);
    } else {
      finish();
    }
  });

  // 4. Page-level filters with URL sync & clickable tags
  const filterRoot = document.querySelector("[data-filterable]");
  if (filterRoot) {
    const searchInput = filterRoot.querySelector("#search-input");
    const selects = Array.from(filterRoot.querySelectorAll("select[data-filter]"));
    const items = Array.from(filterRoot.querySelectorAll("[data-item]"));
    const counter = filterRoot.querySelector("#filter-count");
    const emptyState = filterRoot.querySelector("#empty-state");
    const activeTagWrap = filterRoot.querySelector("#active-tag-wrap");
    const resetBtn = filterRoot.querySelector("#reset-filters");

    let activeTag = "";

    // Restore from URL query params
    const params = new URLSearchParams(window.location.search);
    if (searchInput && params.get("q")) searchInput.value = params.get("q");
    for (const sel of selects) {
      const key = sel.dataset.filter;
      if (params.get(key)) sel.value = params.get(key);
    }
    if (params.get("tag")) activeTag = params.get("tag");

    const syncUrl = () => {
      const next = new URLSearchParams();
      if (searchInput && searchInput.value.trim()) next.set("q", searchInput.value.trim());
      for (const sel of selects) {
        if (sel.value) next.set(sel.dataset.filter, sel.value);
      }
      if (activeTag) next.set("tag", activeTag);
      const qs = next.toString();
      const target = window.location.pathname + (qs ? "?" + qs : "") + window.location.hash;
      history.replaceState(null, "", target);
    };

    const renderActiveTag = () => {
      if (!activeTagWrap) return;
      activeTagWrap.replaceChildren();
      if (activeTag) {
        const chip = document.createElement("button");
        chip.type = "button";
        chip.className = "active-tag-chip";
        chip.textContent = "Tag : " + activeTag + " ×";
        chip.setAttribute("aria-label", "Retirer le filtre tag " + activeTag);
        chip.addEventListener("click", () => {
          activeTag = "";
          applyFilters();
        });
        activeTagWrap.appendChild(chip);
      }
      filterRoot.querySelectorAll(".tag-btn[data-tag]").forEach((b) => {
        b.classList.toggle("active", activeTag && norm(b.dataset.tag) === norm(activeTag));
      });
    };

    const applyFilters = () => {
      const q = norm(searchInput ? searchInput.value : "").trim();
      const terms = q ? q.split(/\s+/).filter(Boolean) : [];
      const activeTagNorm = norm(activeTag);
      let visible = 0;

      for (const el of items) {
        let ok = true;
        if (terms.length) {
          const hay = norm(el.dataset.search || el.textContent);
          for (const t of terms) {
            if (!hay.includes(t)) {
              ok = false;
              break;
            }
          }
        }
        if (ok) {
          for (const sel of selects) {
            const val = sel.value;
            if (!val) continue;
            const field = sel.dataset.filter;
            if (norm(el.dataset[field] || "") !== norm(val)) {
              ok = false;
              break;
            }
          }
        }
        if (ok && activeTagNorm) {
          const tags = (el.dataset.tags || "").split("|").map(norm);
          if (!tags.includes(activeTagNorm)) ok = false;
        }
        el.style.display = ok ? "" : "none";
        if (ok) visible++;
      }

      if (counter) counter.textContent = visible + " / " + items.length + " affichés";
      if (emptyState) emptyState.style.display = visible === 0 ? "block" : "none";
      if (resetBtn) {
        const hasAny =
          Boolean(q) || Boolean(activeTag) || selects.some((s) => Boolean(s.value));
        resetBtn.style.display = hasAny ? "inline-flex" : "none";
      }
      renderActiveTag();
      syncUrl();
    };

    if (searchInput) searchInput.addEventListener("input", applyFilters);
    for (const sel of selects) sel.addEventListener("change", applyFilters);
    if (resetBtn) {
      resetBtn.addEventListener("click", () => {
        if (searchInput) searchInput.value = "";
        for (const sel of selects) sel.value = "";
        activeTag = "";
        applyFilters();
      });
    }
    filterRoot.addEventListener("click", (e) => {
      const btn = e.target.closest(".tag-btn[data-tag]");
      if (!btn) return;
      const clicked = btn.dataset.tag;
      activeTag = norm(activeTag) === norm(clicked) ? "" : clicked;
      applyFilters();
    });

    applyFilters();
  }

  // 5. Global full-text search modal (Cmd/Ctrl+K or /)
  const modal = document.getElementById("global-search-modal");
  const openBtn = document.getElementById("search-open-btn");
  const closeBtn = document.getElementById("search-close-btn");
  const gInput = document.getElementById("global-search-input");
  const gResults = document.getElementById("global-search-results");
  const gCount = document.getElementById("global-search-count");
  const gCats = document.getElementById("global-search-cats");

  if (modal && gInput && gResults) {
    const prefix = document.body.dataset.prefix || "";
    let indexData = null;
    let activeCat = "Tout";
    let selectedIdx = 0;

    const loadIndex = async () => {
      if (indexData) return indexData;
      try {
        const res = await fetch(prefix + "search-index.json");
        indexData = await res.json();
      } catch (_e) {
        indexData = [];
      }
      return indexData;
    };

    const openModal = async () => {
      modal.classList.add("open");
      modal.setAttribute("aria-hidden", "false");
      gInput.focus();
      gInput.select();
      await loadIndex();
      renderGlobal();
    };

    const closeModal = () => {
      modal.classList.remove("open");
      modal.setAttribute("aria-hidden", "true");
    };

    const renderGlobal = () => {
      if (!indexData) return;
      const q = norm(gInput.value).trim();
      const terms = q ? q.split(/\s+/).filter(Boolean) : [];
      const matches = [];

      for (const item of indexData) {
        if (activeCat !== "Tout" && item.category !== activeCat) continue;
        if (!terms.length) {
          matches.push({ item, score: 1 });
          continue;
        }
        const idN = norm(item.id);
        const titleN = norm(item.title);
        const tagsN = norm((item.tags || []).join(" "));
        const bodyN = item.search || norm(item.description);
        const full = idN + " " + titleN + " " + tagsN + " " + bodyN;
        if (!terms.every((t) => full.includes(t))) continue;

        let score = 0;
        for (const t of terms) {
          if (idN === t) score += 20;
          else if (idN.includes(t)) score += 10;
          if (titleN.includes(t)) score += 6;
          if (tagsN.includes(t)) score += 4;
          if (bodyN.includes(t)) score += 1;
        }
        matches.push({ item, score });
      }

      matches.sort((a, b) => b.score - a.score || a.item.id.localeCompare(b.item.id));
      const shown = matches.slice(0, 30);
      selectedIdx = 0;

      if (gCount) {
        gCount.textContent = matches.length + " résultat" + (matches.length > 1 ? "s" : "");
      }

      const isSafeRel = (u) => /^[\w\-.\/#]+$/.test(String(u || ""));
      gResults.replaceChildren();
      if (!shown.length) {
        const empty = document.createElement("div");
        empty.style.padding = "24px";
        empty.style.textAlign = "center";
        empty.style.color = "var(--muted)";
        empty.textContent = "Aucun résultat pour cette recherche.";
        gResults.appendChild(empty);
        return;
      }

      const frag = document.createDocumentFragment();
      shown.forEach(({ item }, i) => {
        const a = document.createElement("a");
        a.className = "search-hit" + (i === 0 ? " active" : "");
        a.href = isSafeRel(item.url) ? prefix + item.url : "#";

        const meta = document.createElement("div");
        meta.className = "meta-row";
        const idSpan = document.createElement("span");
        idSpan.className = "badge id";
        idSpan.textContent = item.id || "";
        meta.appendChild(idSpan);

        const catSpan = document.createElement("span");
        catSpan.className = "badge purple";
        catSpan.textContent = item.category || "";
        meta.appendChild(catSpan);

        for (const t of (item.tags || []).slice(0, 4)) {
          const ts = document.createElement("span");
          ts.className = "badge";
          ts.textContent = t;
          meta.appendChild(ts);
        }
        a.appendChild(meta);

        const titleDiv = document.createElement("div");
        titleDiv.className = "search-hit-title";
        titleDiv.textContent = item.title || "";
        a.appendChild(titleDiv);

        const descDiv = document.createElement("div");
        descDiv.className = "search-hit-desc";
        descDiv.textContent = item.description || "";
        a.appendChild(descDiv);

        frag.appendChild(a);
      });
      gResults.appendChild(frag);
    };

    const updateSelection = () => {
      const hits = gResults.querySelectorAll(".search-hit");
      hits.forEach((h, i) => {
        h.classList.toggle("active", i === selectedIdx);
        if (i === selectedIdx) h.scrollIntoView({ block: "nearest" });
      });
    };

    if (openBtn) openBtn.addEventListener("click", openModal);
    if (closeBtn) closeBtn.addEventListener("click", closeModal);
    modal.addEventListener("click", (e) => {
      if (e.target === modal) closeModal();
    });
    gInput.addEventListener("input", renderGlobal);
    if (gCats) {
      gCats.addEventListener("click", (e) => {
        const pill = e.target.closest(".cat-pill[data-cat]");
        if (!pill) return;
        activeCat = pill.dataset.cat;
        gCats.querySelectorAll(".cat-pill").forEach((p) => p.classList.toggle("active", p === pill));
        renderGlobal();
      });
    }

    document.addEventListener("keydown", (e) => {
      const inInput =
        document.activeElement &&
        ["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName);
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if (modal.classList.contains("open")) closeModal();
        else openModal();
        return;
      }
      if (e.key === "/" && !inInput && !modal.classList.contains("open")) {
        e.preventDefault();
        openModal();
        return;
      }
      if (!modal.classList.contains("open")) return;
      if (e.key === "Escape") {
        closeModal();
      } else if (e.key === "ArrowDown") {
        e.preventDefault();
        const count = gResults.querySelectorAll(".search-hit").length;
        if (count) {
          selectedIdx = (selectedIdx + 1) % count;
          updateSelection();
        }
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        const count = gResults.querySelectorAll(".search-hit").length;
        if (count) {
          selectedIdx = (selectedIdx - 1 + count) % count;
          updateSelection();
        }
      } else if (e.key === "Enter") {
        const active = gResults.querySelector(".search-hit.active");
        if (active) {
          e.preventDefault();
          window.location.href = active.getAttribute("href");
          closeModal();
        }
      }
    });
  }
})();
