(() => {
  if (window.__PARLEY_VISUALIZER_LOADED__) return;
  window.__PARLEY_VISUALIZER_LOADED__ = true;

  const qs = new URLSearchParams(window.location.search);
  if (qs.get("clean") === "1") return;

  const STORAGE_KEYS = {
    theme: "t3code:theme",
    followSystem: "t3code:theme-follow-system",
    appearanceMode: "t3code:theme-appearance-mode",
    envThemes: "t3code:environment-themes:v1",
  };

  function applyLocalSelection(themeId, appearance, autoMode) {
    localStorage.setItem(STORAGE_KEYS.theme, themeId);
    if (autoMode) {
      localStorage.setItem(STORAGE_KEYS.followSystem, "true");
      localStorage.setItem(STORAGE_KEYS.appearanceMode, "system");
    } else {
      localStorage.setItem(STORAGE_KEYS.followSystem, "false");
      localStorage.setItem(STORAGE_KEYS.appearanceMode, appearance);
    }
  }

  async function init() {
    const res = await fetch("/__parley/state");
    if (!res.ok) return;
    const data = await res.json();

    const host = document.createElement("div");
    host.id = "parley-visualizer-host";
    host.style.cssText = "position:fixed;bottom:14px;right:14px;z-index:2147483640;font-family:-apple-system,BlinkMacSystemFont,Inter,system-ui,sans-serif;";
    const shadow = host.attachShadow({ mode: "open" });

    shadow.innerHTML = `
      <style>
        * { box-sizing: border-box; }
        .pill {
          display: inline-flex; align-items: center; gap: 7px;
          padding: 6px 11px; border-radius: 999px;
          background: rgba(13, 17, 23, 0.88); color: #e6edf3;
          border: 1px solid rgba(255,255,255,0.16);
          backdrop-filter: blur(12px); -webkit-backdrop-filter: blur(12px);
          box-shadow: 0 8px 24px rgba(0,0,0,0.35);
          font-size: 12px; font-weight: 500; cursor: pointer; user-select: none;
        }
        .pill:hover { border-color: rgba(42,161,152,0.7); }
        .dot { width: 8px; height: 8px; border-radius: 50%; background: #2aa198; flex: none; }
        .panel {
          display: none; width: 292px; padding: 12px; margin-bottom: 8px;
          border-radius: 12px;
          background: rgba(13, 17, 23, 0.94); color: #e6edf3;
          border: 1px solid rgba(255,255,255,0.16);
          backdrop-filter: blur(16px); -webkit-backdrop-filter: blur(16px);
          box-shadow: 0 16px 40px rgba(0,0,0,0.48);
          font-size: 12px;
        }
        .panel.open { display: flex; flex-direction: column; gap: 10px; }
        .hdr { display: flex; align-items: center; justify-content: space-between; }
        .title { font-weight: 650; font-size: 12.5px; letter-spacing: -0.01em; }
        .ver { font-size: 10.5px; color: #8b949e; font-family: ui-monospace, monospace; }
        label { display: flex; flex-direction: column; gap: 4px; font-size: 11px; color: #9da7b3; }
        select, input[type="text"] {
          width: 100%; padding: 5px 8px; border-radius: 7px;
          background: rgba(255,255,255,0.06); color: #e6edf3;
          border: 1px solid rgba(255,255,255,0.14); font: inherit; font-size: 12px;
        }
        .row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
        .checks { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; padding-top: 2px; }
        .chk {
          display: flex; flex-direction: row; align-items: center; gap: 6px;
          font-size: 11.5px; color: #d0d7de; cursor: pointer;
        }
        .chk input { margin: 0; accent-color: #2aa198; }
        .threads { display: flex; flex-wrap: wrap; gap: 5px; }
        .tbtn {
          border: 1px solid rgba(255,255,255,0.14); background: rgba(255,255,255,0.05);
          color: #d0d7de; border-radius: 6px; padding: 4px 7px; font-size: 11px; cursor: pointer;
        }
        .tbtn:hover { border-color: #2aa198; color: #fff; }
        .status { font-size: 10.5px; color: #8b949e; }
      </style>
      <div class="panel" id="panel">
        <div class="hdr">
          <span class="title">Parley Visualizer</span>
          <span class="ver" id="ver"></span>
        </div>
        <label>
          Palette
          <select id="palette"></select>
        </label>
        <div class="row">
          <label>
            Accent
            <select id="accent"></select>
          </label>
          <label>
            Background
            <select id="texture"></select>
          </label>
        </div>
        <div class="checks">
          <label class="chk"><input type="checkbox" id="auto" /> Auto light/dark</label>
          <label class="chk"><input type="checkbox" id="messenger" /> Messenger (Juniper)</label>
          <label class="chk"><input type="checkbox" id="hoverActions" /> Hover actions</label>
          <label class="chk"><input type="checkbox" id="sidebarHover" /> Sidebar on hover</label>
        </div>
        <label>
          Quick jump
          <div class="threads" id="threads"></div>
        </label>
        <div class="status" id="status"></div>
      </div>
      <div style="display:flex;justify-content:flex-end;">
        <button class="pill" id="toggle" type="button">
          <span class="dot" id="dot"></span>
          <span id="pill-label">Parley</span>
        </button>
      </div>
    `;

    const $ = (id) => shadow.getElementById(id);
    const state = data.config;

    $("ver").textContent = data.appVersion || "nightly";
    for (const p of data.palettes) {
      const opt = document.createElement("option");
      opt.value = p.id;
      opt.textContent = `${p.name} (${p.appearance})`;
      $("palette").appendChild(opt);
    }
    const accents = ["default", "cyan", "magenta", "violet", "blue", "green", "orange", "yellow", "red"];
    for (const a of accents) {
      const opt = document.createElement("option");
      opt.value = a;
      opt.textContent = a === "default" ? "Palette default" : a[0].toUpperCase() + a.slice(1);
      $("accent").appendChild(opt);
    }
    for (const t of data.textures) {
      const opt = document.createElement("option");
      opt.value = t.id;
      opt.textContent = t.label;
      $("texture").appendChild(opt);
    }
    for (const th of data.threads) {
      const b = document.createElement("button");
      b.type = "button";
      b.className = "tbtn";
      b.textContent = th.label;
      b.addEventListener("click", () => {
        window.location.href = `/${encodeURIComponent(data.environmentId)}/${encodeURIComponent(th.id)}`;
      });
      $("threads").appendChild(b);
    }

    function syncControls(cfg) {
      $("palette").value = cfg.palette;
      $("accent").value = cfg.accent || "default";
      $("texture").value = cfg.texture;
      $("auto").checked = !!cfg.auto;
      $("messenger").checked = (cfg.projects || []).length > 0;
      $("hoverActions").checked = !!cfg.hover_actions;
      $("sidebarHover").checked = !!cfg.sidebar_hover;
      $("pill-label").textContent = cfg.themeName || "Parley";
      $("dot").style.background = cfg.accentHex || "#2aa198";
      $("status").textContent = `${cfg.cssLength.toLocaleString()} chars CSS · ${cfg.appearance}`;
    }

    syncControls(state);

    async function applyChange() {
      const next = {
        palette: $("palette").value,
        accent: $("accent").value === "default" ? null : $("accent").value,
        texture: $("texture").value,
        auto: $("auto").checked,
        projects: $("messenger").checked ? ["Juniper"] : [],
        hover_actions: $("hoverActions").checked,
        sidebar_hover: $("sidebarHover").checked,
      };
      $("status").textContent = "Building theme…";
      const resp = await fetch("/__parley/apply", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(next),
      });
      if (!resp.ok) {
        $("status").textContent = "Failed to build theme";
        return;
      }
      const updated = await resp.json();
      syncControls(updated.config);
      applyLocalSelection(updated.themeId, updated.config.appearance, updated.config.auto);
      // Reload cleanly so T3 Code re-evaluates freshly built CSS tokens and variants
      window.location.reload();
    }

    for (const id of ["palette", "accent", "texture", "auto", "messenger", "hoverActions", "sidebarHover"]) {
      $(id).addEventListener("change", applyChange);
    }

    $("toggle").addEventListener("click", () => {
      $("panel").classList.toggle("open");
    });

    document.body.appendChild(host);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
})();
