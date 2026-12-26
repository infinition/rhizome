(() => {
  const canvas = document.getElementById("rhizome-graph-canvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const panel = document.getElementById("graph-detail-panel");
  const statsEl = document.getElementById("graph-stats");
  const searchEl = document.getElementById("graph-search");
  const domainEl = document.getElementById("graph-domain");
  const confEl = document.getElementById("graph-conf");
  const linkEl = document.getElementById("graph-link");
  const kindBoxes = Array.from(document.querySelectorAll("input[data-kind]"));
  const prefix = document.body.dataset.prefix || "../";

  const norm = (s) =>
    String(s || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

  const esc = (s) =>
    String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  const KIND_COLORS = {
    discovery: "#38bdf8",
    phenomenon: "#a78bfa",
    hypothesis: "#34d399",
    question: "#fbbf24",
    other: "#94a3b8",
  };

  const CONF_COLORS = {
    elevee: "#34d399",
    moyenne: "#fbbf24",
    faible: "#94a3b8",
  };

  let allNodes = [];
  let allEdges = [];
  let nodes = [];
  let edges = [];
  let nodeById = new Map();

  let cam = { x: 0, y: 0, k: 1 };
  let paused = false;
  let alpha = 1;
  let hoveredNode = null;
  let selectedNode = null;
  let draggingNode = null;
  let panning = false;
  let dragStart = { x: 0, y: 0 };

  function resize() {
    const rect = canvas.parentElement.getBoundingClientRect();
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    canvas.width = Math.max(300, Math.floor(rect.width * dpr));
    canvas.height = Math.max(300, Math.floor(rect.height * dpr));
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function screenToWorld(sx, sy) {
    const rect = canvas.getBoundingClientRect();
    return {
      x: (sx - rect.width / 2) / cam.k + cam.x,
      y: (sy - rect.height / 2) / cam.k + cam.y,
    };
  }

  function initPositions(list) {
    const n = Math.max(1, list.length);
    list.forEach((node, i) => {
      if (typeof node.x !== "number" || typeof node.y !== "number") {
        const angle = (2 * Math.PI * i) / n;
        const r = 130 + (i % 5) * 35;
        node.x = Math.cos(angle) * r;
        node.y = Math.sin(angle) * r;
      }
      node.vx = 0;
      node.vy = 0;
    });
  }

  function applyFilters() {
    const allowedKinds = new Set(kindBoxes.filter((b) => b.checked).map((b) => b.dataset.kind));
    const domain = norm(domainEl ? domainEl.value : "");
    const conf = norm(confEl ? confEl.value : "");
    const linkType = norm(linkEl ? linkEl.value : "");

    const filteredEdges = allEdges.filter((e) => {
      if (conf && norm(e.confidence) !== conf) return false;
      if (linkType && norm(e.link_type) !== linkType) return false;
      return true;
    });

    const connectedIds = new Set();
    for (const e of filteredEdges) {
      connectedIds.add(e.source);
      connectedIds.add(e.target);
    }

    nodes = allNodes.filter((n) => {
      if (!allowedKinds.has(n.kind)) return false;
      if (!connectedIds.has(n.id)) return false;
      if (domain && n.domain && norm(n.domain) !== domain) return false;
      if (domain && !n.domain) return false;
      return true;
    });

    const activeIds = new Set(nodes.map((n) => n.id));
    edges = filteredEdges.filter((e) => activeIds.has(e.source) && activeIds.has(e.target));
    nodeById = new Map(nodes.map((n) => [n.id, n]));

    // Recompute visible degree
    nodes.forEach((n) => (n.vdeg = 0));
    edges.forEach((e) => {
      const a = nodeById.get(e.source);
      const b = nodeById.get(e.target);
      if (a) a.vdeg++;
      if (b) b.vdeg++;
    });

    initPositions(nodes);
    alpha = 1;

    if (statsEl) {
      statsEl.textContent = nodes.length + " nœuds · " + edges.length + " corrélations";
    }
    if (selectedNode && !nodeById.has(selectedNode.id)) {
      selectedNode = null;
      renderEmptyPanel();
    }
  }

  function stepSimulation() {
    if (paused || alpha < 0.015 || nodes.length === 0) return;
    const repulsion = 2400;
    const springLen = 88;
    const springK = 0.025;
    const gravity = 0.012;

    for (let i = 0; i < nodes.length; i++) {
      const a = nodes[i];
      for (let j = i + 1; j < nodes.length; j++) {
        const b = nodes[j];
        let dx = b.x - a.x;
        let dy = b.y - a.y;
        let dist2 = dx * dx + dy * dy + 16;
        let force = repulsion / dist2;
        let dist = Math.sqrt(dist2);
        let fx = (force * dx) / dist;
        let fy = (force * dy) / dist;
        a.vx -= fx * alpha;
        a.vy -= fy * alpha;
        b.vx += fx * alpha;
        b.vy += fy * alpha;
      }
    }

    for (const e of edges) {
      const a = nodeById.get(e.source);
      const b = nodeById.get(e.target);
      if (!a || !b) continue;
      const dx = b.x - a.x;
      const dy = b.y - a.y;
      const dist = Math.sqrt(dx * dx + dy * dy) || 1;
      const diff = (dist - springLen) * springK * alpha;
      const fx = (diff * dx) / dist;
      const fy = (diff * dy) / dist;
      a.vx += fx;
      a.vy += fy;
      b.vx -= fx;
      b.vy -= fy;
    }

    for (const n of nodes) {
      if (n === draggingNode) {
        n.vx = 0;
        n.vy = 0;
        continue;
      }
      n.vx -= n.x * gravity * alpha;
      n.vy -= n.y * gravity * alpha;
      n.vx *= 0.82;
      n.vy *= 0.82;
      n.x += Math.max(-18, Math.min(18, n.vx));
      n.y += Math.max(-18, Math.min(18, n.vy));
    }

    alpha *= 0.988;
  }

  function getNeighbors(node) {
    const set = new Set([node.id]);
    for (const e of edges) {
      if (e.source === node.id) set.add(e.target);
      else if (e.target === node.id) set.add(e.source);
    }
    return set;
  }

  function draw() {
    const rect = canvas.getBoundingClientRect();
    const isLight = document.documentElement.getAttribute("data-theme") === "light";
    ctx.clearRect(0, 0, rect.width, rect.height);

    ctx.save();
    ctx.translate(rect.width / 2, rect.height / 2);
    ctx.scale(cam.k, cam.k);
    ctx.translate(-cam.x, -cam.y);

    const focus = selectedNode || hoveredNode;
    const neighbors = focus ? getNeighbors(focus) : null;
    const searchQ = norm(searchEl ? searchEl.value : "").trim();

    // Draw edges
    for (const e of edges) {
      const a = nodeById.get(e.source);
      const b = nodeById.get(e.target);
      if (!a || !b) continue;
      const isHighlight = focus && (e.source === focus.id || e.target === focus.id);
      const cKey = norm(e.confidence);
      const baseColor = CONF_COLORS[cKey] || "#64748b";
      ctx.beginPath();
      ctx.moveTo(a.x, a.y);
      ctx.lineTo(b.x, b.y);
      ctx.strokeStyle = baseColor;
      ctx.globalAlpha = focus ? (isHighlight ? 0.9 : 0.1) : 0.35;
      ctx.lineWidth = isHighlight ? 2.2 / cam.k : 1.1 / cam.k;
      ctx.stroke();
    }

    // Draw nodes
    for (const n of nodes) {
      const r = Math.max(5.5, Math.min(16, 5 + Math.sqrt(n.vdeg || 1) * 2.4));
      n._r = r;
      const isMatch =
        searchQ &&
        (norm(n.id).includes(searchQ) ||
          norm(n.label).includes(searchQ) ||
          norm(n.domain).includes(searchQ));
      const isFocused = focus && focus.id === n.id;
      const isNeighbor = neighbors && neighbors.has(n.id);

      ctx.globalAlpha = focus ? (isNeighbor ? 1 : 0.16) : searchQ ? (isMatch ? 1 : 0.22) : 0.95;

      ctx.beginPath();
      ctx.arc(n.x, n.y, r, 0, Math.PI * 2);
      ctx.fillStyle = KIND_COLORS[n.kind] || KIND_COLORS.other;
      ctx.fill();

      if (isFocused || isMatch) {
        ctx.lineWidth = 2.6 / cam.k;
        ctx.strokeStyle = isLight ? "#0f172a" : "#ffffff";
        ctx.stroke();
      }

      if (cam.k >= 0.85 || isFocused || isNeighbor || isMatch || (n.vdeg || 0) >= 5) {
        ctx.font = (isFocused ? "700 " : "600 ") + Math.max(9, 11 / Math.sqrt(cam.k)) + "px ui-monospace, monospace";
        ctx.fillStyle = isLight ? "#0f172a" : "#e6edf7";
        ctx.fillText(n.id, n.x + r + 4, n.y + 3.5);
      }
    }

    ctx.restore();
    ctx.globalAlpha = 1;
  }

  function loop() {
    stepSimulation();
    draw();
    requestAnimationFrame(loop);
  }

  function hitNode(wx, wy) {
    for (let i = nodes.length - 1; i >= 0; i--) {
      const n = nodes[i];
      const r = (n._r || 7) + 4 / cam.k;
      const dx = wx - n.x;
      const dy = wy - n.y;
      if (dx * dx + dy * dy <= r * r) return n;
    }
    return null;
  }

  const isSafeRel = (u) => /^[\w\-.\/#]+$/.test(String(u || ""));
  function mkEl(tag, text, cls) {
    const e = document.createElement(tag);
    if (text !== undefined && text !== null) e.textContent = String(text);
    if (cls) e.className = cls;
    return e;
  }

  function renderEmptyPanel() {
    if (!panel) return;
    panel.replaceChildren();
    panel.appendChild(mkEl("div", "Inspecteur", "eyebrow"));
    panel.appendChild(mkEl("h2", "Sélectionnez un nœud"));
    const p1 = mkEl("p", "Cliquez sur une découverte (D), un phénomène (P), une hypothèse (H) ou une question (Q) dans le graphe pour afficher sa description, ses tags et toutes ses corrélations (C-xxxx).");
    p1.style.color = "var(--muted)";
    p1.style.fontSize = "0.88rem";
    const p2 = mkEl("p", "Astuce : utilisez la molette pour zoomer, glissez le fond pour déplacer la vue, ou glissez un nœud pour réorganiser le voisinage.");
    p2.style.color = "var(--muted)";
    p2.style.fontSize = "0.82rem";
    panel.appendChild(p1);
    panel.appendChild(p2);
  }

  function renderNodePanel(node) {
    if (!panel) return;
    panel.replaceChildren();
    const relEdges = edges.filter((e) => e.source === node.id || e.target === node.id);

    const meta = mkEl("div", "", "meta-row");
    meta.appendChild(mkEl("span", node.id, "badge id"));
    meta.appendChild(mkEl("span", node.category, "badge purple"));
    if (node.status) meta.appendChild(mkEl("span", node.status, "badge"));
    if (node.verification_status) {
      meta.appendChild(mkEl("span", node.verification_status, node.verification_status === "vérifiée" ? "badge good" : "badge warn"));
    }
    panel.appendChild(meta);

    panel.appendChild(mkEl("h2", node.label || ""));
    const desc = mkEl("p", node.description || "");
    desc.style.fontSize = "0.88rem";
    desc.style.color = "var(--text-soft)";
    panel.appendChild(desc);

    if ((node.tags || []).length) {
      const trow = mkEl("div", "", "meta-row");
      trow.style.margin = "10px 0";
      for (const t of node.tags) trow.appendChild(mkEl("span", t, "badge"));
      panel.appendChild(trow);
    }

    const linkWrap = mkEl("div", "");
    linkWrap.style.margin = "12px 0";
    const openLink = mkEl("a", "Ouvrir la fiche complète →", "btn primary sm");
    openLink.href = isSafeRel(node.url) ? prefix + node.url : "#";
    linkWrap.appendChild(openLink);
    panel.appendChild(linkWrap);

    const ey = mkEl("div", "Corrélations liées (" + relEdges.length + ")", "eyebrow");
    ey.style.marginTop = "16px";
    panel.appendChild(ey);

    const list = mkEl("div", "", "graph-edge-list");
    for (const e of relEdges) {
      const otherId = e.source === node.id ? e.target : e.source;
      const other = nodeById.get(otherId);
      const item = mkEl("div", "", "graph-edge-item");
      const em = mkEl("div", "", "meta-row");
      const ea = mkEl("a", e.id, "badge id id-link");
      ea.href = isSafeRel(e.url) ? prefix + e.url : "#";
      em.appendChild(ea);
      em.appendChild(mkEl("span", e.link_type || "", "badge"));
      em.appendChild(mkEl("span", e.confidence || "", "badge"));
      item.appendChild(em);

      const who = mkEl("div", "");
      who.style.marginTop = "5px";
      who.appendChild(mkEl("strong", "↔ " + otherId));
      if (other) who.appendChild(document.createTextNode(" — " + String(other.label || "").slice(0, 80)));
      item.appendChild(who);

      const reas = mkEl("div", String(e.reasoning || "").slice(0, 180) + ((e.reasoning || "").length > 180 ? "…" : ""));
      reas.style.marginTop = "4px";
      reas.style.color = "var(--muted)";
      item.appendChild(reas);
      list.appendChild(item);
    }
    panel.appendChild(list);
  }

  // Pointer interactions
  canvas.addEventListener("mousemove", (e) => {
    const rect = canvas.getBoundingClientRect();
    const sx = e.clientX - rect.left;
    const sy = e.clientY - rect.top;
    const w = screenToWorld(sx, sy);

    if (draggingNode) {
      draggingNode.x = w.x;
      draggingNode.y = w.y;
      alpha = Math.max(alpha, 0.25);
      return;
    }
    if (panning) {
      cam.x -= (e.clientX - dragStart.x) / cam.k;
      cam.y -= (e.clientY - dragStart.y) / cam.k;
      dragStart = { x: e.clientX, y: e.clientY };
      return;
    }
    const hit = hitNode(w.x, w.y);
    hoveredNode = hit;
    canvas.style.cursor = hit ? "pointer" : "grab";
  });

  canvas.addEventListener("mousedown", (e) => {
    const rect = canvas.getBoundingClientRect();
    const w = screenToWorld(e.clientX - rect.left, e.clientY - rect.top);
    const hit = hitNode(w.x, w.y);
    if (hit) {
      draggingNode = hit;
      selectedNode = hit;
      renderNodePanel(hit);
    } else {
      panning = true;
      dragStart = { x: e.clientX, y: e.clientY };
    }
  });

  window.addEventListener("mouseup", () => {
    draggingNode = null;
    panning = false;
  });

  canvas.addEventListener(
    "wheel",
    (e) => {
      e.preventDefault();
      const factor = e.deltaY < 0 ? 1.14 : 0.88;
      cam.k = Math.max(0.25, Math.min(4, cam.k * factor));
    },
    { passive: false }
  );

  // HUD controls
  const btnIn = document.getElementById("graph-zoom-in");
  const btnOut = document.getElementById("graph-zoom-out");
  const btnReset = document.getElementById("graph-reset");
  const btnPause = document.getElementById("graph-pause");

  if (btnIn) btnIn.addEventListener("click", () => (cam.k = Math.min(4, cam.k * 1.25)));
  if (btnOut) btnOut.addEventListener("click", () => (cam.k = Math.max(0.25, cam.k * 0.8)));
  if (btnReset)
    btnReset.addEventListener("click", () => {
      cam = { x: 0, y: 0, k: 1 };
      alpha = 0.8;
    });
  if (btnPause)
    btnPause.addEventListener("click", () => {
      paused = !paused;
      btnPause.textContent = paused ? "▶ Reprendre" : "⏸ Pause";
    });

  if (searchEl) {
    searchEl.addEventListener("input", () => {
      const q = norm(searchEl.value).trim();
      if (!q) return;
      const hit = nodes.find(
        (n) => norm(n.id) === q || norm(n.id).includes(q) || norm(n.label).includes(q)
      );
      if (hit) {
        selectedNode = hit;
        cam.x = hit.x;
        cam.y = hit.y;
        cam.k = Math.max(cam.k, 1.35);
        renderNodePanel(hit);
      }
    });
  }

  for (const el of [domainEl, confEl, linkEl, ...kindBoxes]) {
    if (el) el.addEventListener("change", applyFilters);
  }

  window.addEventListener("resize", resize);
  resize();
  renderEmptyPanel();

  fetch(prefix + "data/graph-data.json")
    .then((r) => r.json())
    .then((data) => {
      allNodes = data.nodes || [];
      allEdges = data.edges || [];
      applyFilters();
      loop();
    })
    .catch(() => {
      if (statsEl) statsEl.textContent = "Erreur de chargement du graphe.";
    });
})();
