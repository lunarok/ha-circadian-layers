/*
 * Circadian Layers card for Home Assistant dashboards.
 *
 * Served by the integration itself and loaded on every dashboard, so there is
 * no resource to add by hand. It finds the household and the rooms from the
 * entity registry (platform circadian_layers), so it needs no entity ids:
 *
 *   type: custom:circadian-layers-card
 *   title: Lighting          # optional
 *   rooms:                   # optional: area ids or room names, in this order
 *                            # (an area id shows every zone of the area)
 *     - living_room
 *   show_household: true     # optional: phase, bedtime, sleep mode, pause
 *
 * Plain custom element without dependencies; labels in the seven languages of
 * the integration (kept complete by tests/test_card.py).
 */

const CARD_TYPE = "circadian-layers-card";
const DOMAIN = "circadian_layers";
const DEVICE_NAME = "Circadian Layers";
const DOCS_URL = "https://github.com/lunarok/ha-circadian-layers/blob/main/docs/user-guide/en.md#dashboard-card";

/* STRINGS-BEGIN */
const STRINGS = {
  "en": {
    "card_name": "Circadian Layers",
    "card_description": "Circadian phase, light targets and controls of each room.",
    "no_rooms": "No Circadian Layers room found.",
    "bedtime": "Bedtime",
    "target": "Target",
    "presence_on": "Someone present",
    "presence_off": "Nobody present",
    "automation": "Automation",
    "motion": "Motion lighting",
    "intensity": "Intensity",
    "scene": "Scene",
    "sleep_mode": "Sleep mode",
    "absence_pause": "Pause while away"
  },
  "fr": {
    "card_name": "Circadian Layers",
    "card_description": "Phase circadienne, cibles de lumière et commandes de chaque pièce.",
    "no_rooms": "Aucune pièce Circadian Layers trouvée.",
    "bedtime": "Coucher",
    "target": "Cible",
    "presence_on": "Quelqu'un est là",
    "presence_off": "Personne",
    "automation": "Automatisation",
    "motion": "Allumage sur mouvement",
    "intensity": "Intensité",
    "scene": "Scène",
    "sleep_mode": "Mode sommeil",
    "absence_pause": "Pause en absence"
  },
  "de": {
    "card_name": "Circadian Layers",
    "card_description": "Zirkadiane Phase, Lichtziele und Steuerung jedes Raums.",
    "no_rooms": "Kein Circadian-Layers-Raum gefunden.",
    "bedtime": "Schlafenszeit",
    "target": "Ziel",
    "presence_on": "Jemand anwesend",
    "presence_off": "Niemand anwesend",
    "automation": "Automatik",
    "motion": "Licht bei Bewegung",
    "intensity": "Intensität",
    "scene": "Szene",
    "sleep_mode": "Schlafmodus",
    "absence_pause": "Pause bei Abwesenheit"
  },
  "es": {
    "card_name": "Circadian Layers",
    "card_description": "Fase circadiana, objetivos de luz y controles de cada estancia.",
    "no_rooms": "No se ha encontrado ninguna estancia de Circadian Layers.",
    "bedtime": "Hora de acostarse",
    "target": "Objetivo",
    "presence_on": "Hay alguien",
    "presence_off": "No hay nadie",
    "automation": "Automatización",
    "motion": "Encendido por movimiento",
    "intensity": "Intensidad",
    "scene": "Escena",
    "sleep_mode": "Modo sueño",
    "absence_pause": "Pausa en ausencia"
  },
  "pt": {
    "card_name": "Circadian Layers",
    "card_description": "Fase circadiana, alvos de luz e comandos de cada divisão.",
    "no_rooms": "Nenhuma divisão do Circadian Layers encontrada.",
    "bedtime": "Hora de deitar",
    "target": "Alvo",
    "presence_on": "Alguém presente",
    "presence_off": "Ninguém presente",
    "automation": "Automação",
    "motion": "Ligar por movimento",
    "intensity": "Intensidade",
    "scene": "Cena",
    "sleep_mode": "Modo de sono",
    "absence_pause": "Pausa na ausência"
  },
  "id": {
    "card_name": "Circadian Layers",
    "card_description": "Fase sirkadian, target cahaya, dan kontrol setiap ruangan.",
    "no_rooms": "Tidak ada ruangan Circadian Layers yang ditemukan.",
    "bedtime": "Waktu tidur",
    "target": "Target",
    "presence_on": "Ada orang",
    "presence_off": "Tidak ada orang",
    "automation": "Otomasi",
    "motion": "Nyala saat ada gerakan",
    "intensity": "Intensitas",
    "scene": "Adegan",
    "sleep_mode": "Mode tidur",
    "absence_pause": "Jeda saat tidak di rumah"
  },
  "eu": {
    "card_name": "Circadian Layers",
    "card_description": "Gela bakoitzaren fase zirkadianoa, argi-xedeak eta kontrolak.",
    "no_rooms": "Ez da Circadian Layers-eko gelarik aurkitu.",
    "bedtime": "Oheratzeko ordua",
    "target": "Xedea",
    "presence_on": "Norbait dago",
    "presence_off": "Ez dago inor",
    "automation": "Automatizazioa",
    "motion": "Mugimendu bidezko piztea",
    "intensity": "Intentsitatea",
    "scene": "Eszena",
    "sleep_mode": "Lo modua",
    "absence_pause": "Pausa kanpoan egotean"
  }
};
/* STRINGS-END */

// Decisions after which the room is lit by the integration.
const LIT_DECISIONS = new Set(["light_needed", "linked_room"]);

function strings(language) {
  const code = String(language || "en").toLowerCase();
  return STRINGS[code] || STRINGS[code.split("-")[0]] || STRINGS.en;
}

function escapeHtml(text) {
  return String(text ?? "").replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

/** Approximate sRGB colour of a white light at the given colour temperature. */
function kelvinToRgb(kelvin) {
  const t = Math.min(Math.max(kelvin, 1000), 40000) / 100;
  const clamp = (v) => Math.round(Math.min(Math.max(v, 0), 255));
  const red = t <= 66 ? 255 : 329.698727446 * Math.pow(t - 60, -0.1332047592);
  const green =
    t <= 66 ? 99.4708025861 * Math.log(t) - 161.1195681661 : 288.1221695283 * Math.pow(t - 60, -0.0755148492);
  const blue = t >= 66 ? 255 : t <= 19 ? 0 : 138.5177312231 * Math.log(t - 10) - 305.0447927307;
  return `rgb(${clamp(red)}, ${clamp(green)}, ${clamp(blue)})`;
}

/** Household and rooms of the integration, from the entity and device registries. */
function discover(hass) {
  const devices = new Map();
  for (const entity of Object.values(hass.entities || {})) {
    if (entity.platform !== DOMAIN || !entity.device_id || !entity.translation_key) continue;
    if (entity.translation_key === "detector") continue;
    if (!devices.has(entity.device_id)) devices.set(entity.device_id, {});
    devices.get(entity.device_id)[entity.translation_key] = entity.entity_id;
  }
  let household = null;
  const rooms = [];
  for (const [deviceId, entities] of devices) {
    const device = (hass.devices || {})[deviceId] || {};
    if (entities.phase) {
      household = { deviceId, entities };
    } else if (entities.automation) {
      const area = device.area_id ? (hass.areas || {})[device.area_id] : null;
      // The device of a zone has the zone's name, the others the integration's.
      const zone = area && device.name !== DEVICE_NAME ? device.name_by_user || device.name : null;
      const name = area
        ? [area.name, zone].filter(Boolean).join(" · ")
        : device.name_by_user || device.name || deviceId;
      rooms.push({ deviceId, areaId: device.area_id || null, name, entities });
    }
  }
  rooms.sort((a, b) => a.name.localeCompare(b.name));
  return { household, rooms };
}

function selectRooms(rooms, wanted) {
  if (!Array.isArray(wanted) || !wanted.length) return rooms;
  const picked = [];
  for (const item of wanted) {
    const key = String(item).toLowerCase();
    for (const room of rooms) {
      const wantedRoom =
        room.areaId === item || room.deviceId === item || room.name.toLowerCase() === key;
      if (wantedRoom && !picked.includes(room)) picked.push(room);
    }
  }
  return picked;
}

class CircadianLayersCard extends HTMLElement {
  static getStubConfig() {
    return {};
  }

  setConfig(config) {
    if (config && config.rooms !== undefined && !Array.isArray(config.rooms)) {
      throw new Error("rooms must be a list of area ids or room names");
    }
    this._config = { show_household: true, ...config };
    this._layout = null;
    if (this._hass) this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  getCardSize() {
    return 1 + 3 * (this._rooms ? this._rooms.length : 1);
  }

  _render() {
    if (!this._config || !this._hass) return;
    if (!this.shadowRoot) this.attachShadow({ mode: "open" });
    const { household, rooms } = discover(this._hass);
    this._household = this._config.show_household ? household : null;
    this._rooms = selectRooms(rooms, this._config.rooms);
    const layout = JSON.stringify([
      this._hass.language,
      this._config,
      this._household && this._household.entities,
      this._rooms.map((r) => [r.name, r.entities]),
    ]);
    if (layout !== this._layout) {
      this._layout = layout;
      this._build();
    }
    this._update();
  }

  _t(key) {
    return strings(this._hass.locale?.language || this._hass.language)[key];
  }

  _state(entityId) {
    return entityId ? this._hass.states[entityId] : undefined;
  }

  _format(entityId, state) {
    const stateObj = this._state(entityId);
    if (!stateObj) return "";
    if (typeof this._hass.formatEntityState === "function") {
      return state === undefined
        ? this._hass.formatEntityState(stateObj)
        : this._hass.formatEntityState(stateObj, state);
    }
    const value = state === undefined ? stateObj.state : state;
    const unit = state === undefined ? stateObj.attributes.unit_of_measurement : "";
    return unit ? `${value} ${unit}` : value;
  }

  _chip(entityId, label, icon) {
    if (!entityId) return "";
    return `<button class="chip" data-toggle="${escapeHtml(entityId)}" aria-pressed="false">
      <ha-icon icon="${icon}"></ha-icon><span>${escapeHtml(label)}</span></button>`;
  }

  _build() {
    const title = this._config.title;
    const head = this._household
      ? `<div class="household">
          <div class="phase">
            <ha-icon icon="mdi:sun-clock-outline"></ha-icon>
            <span class="phase-name" data-more="${escapeHtml(this._household.entities.phase)}"></span>
            <span class="bedtime"></span>
          </div>
          <div class="chips">
            ${this._chip(this._household.entities.sleep_mode, this._t("sleep_mode"), "mdi:sleep")}
            ${this._chip(this._household.entities.absence_pause, this._t("absence_pause"), "mdi:home-export-outline")}
          </div>
        </div>`
      : "";
    const rooms = this._rooms.length
      ? this._rooms.map((room, index) => this._roomHtml(room, index)).join("")
      : `<div class="empty">${escapeHtml(this._t("no_rooms"))}</div>`;
    this.shadowRoot.innerHTML = `<style>${STYLE}</style>
      <ha-card>
        ${title ? `<h1 class="card-header">${escapeHtml(title)}</h1>` : ""}
        <div class="content">${head}${rooms}</div>
      </ha-card>`;
    this._bind();
  }

  _roomHtml(room, index) {
    const e = room.entities;
    const intensity = e.intensity
      ? `<label class="slider">
          <span>${escapeHtml(this._t("intensity"))}</span>
          <input type="range" data-number="${escapeHtml(e.intensity)}" />
          <span class="value" data-number-value="${escapeHtml(e.intensity)}"></span>
        </label>`
      : "";
    const scene = e.scene
      ? `<label class="scene">
          <span>${escapeHtml(this._t("scene"))}</span>
          <select data-select="${escapeHtml(e.scene)}"></select>
        </label>`
      : "";
    return `<div class="room" data-room="${index}">
        <div class="room-head">
          <ha-icon class="lit" data-lit="${escapeHtml(e.decision || "")}" icon="mdi:lightbulb-outline"></ha-icon>
          <div class="room-title">
            <div class="name" data-more="${escapeHtml(e.decision || e.automation)}">${escapeHtml(room.name)}</div>
            <div class="decision" data-state="${escapeHtml(e.decision || "")}"></div>
          </div>
          <ha-icon class="presence" data-presence="${escapeHtml(e.presence || "")}" icon="mdi:account-outline"></ha-icon>
        </div>
        <div class="target" data-more="${escapeHtml(e.target_illuminance || "")}">
          <span>${escapeHtml(this._t("target"))}</span>
          <span data-state="${escapeHtml(e.target_illuminance || "")}"></span>
          <span class="swatch" data-swatch="${escapeHtml(e.target_color_temperature || "")}"></span>
          <span data-state="${escapeHtml(e.target_color_temperature || "")}"></span>
        </div>
        <div class="chips">
          ${this._chip(e.automation, this._t("automation"), "mdi:robot-outline")}
          ${this._chip(e.motion, this._t("motion"), "mdi:motion-sensor")}
        </div>
        ${intensity}${scene}
      </div>`;
  }

  _bind() {
    const root = this.shadowRoot;
    root.querySelectorAll("[data-toggle]").forEach((el) =>
      el.addEventListener("click", () => {
        const entityId = el.dataset.toggle;
        this._hass.callService("switch", "toggle", { entity_id: entityId });
      })
    );
    root.querySelectorAll("[data-number]").forEach((el) => {
      el.addEventListener("pointerdown", () => (el._dragging = true));
      el.addEventListener("input", () => {
        const label = root.querySelector(`[data-number-value="${el.dataset.number}"]`);
        if (label) label.textContent = `${el.value} %`;
      });
      el.addEventListener("change", () => {
        el._dragging = false;
        this._hass.callService("number", "set_value", {
          entity_id: el.dataset.number,
          value: Number(el.value),
        });
      });
    });
    root.querySelectorAll("[data-select]").forEach((el) =>
      el.addEventListener("change", () =>
        this._hass.callService("select", "select_option", {
          entity_id: el.dataset.select,
          option: el.value,
        })
      )
    );
    root.querySelectorAll("[data-more]").forEach((el) =>
      el.addEventListener("click", () => {
        if (!el.dataset.more) return;
        this.dispatchEvent(
          new CustomEvent("hass-more-info", {
            detail: { entityId: el.dataset.more },
            bubbles: true,
            composed: true,
          })
        );
      })
    );
  }

  _update() {
    const root = this.shadowRoot;
    if (!root) return;
    const available = (stateObj) => stateObj && !["unavailable", "unknown"].includes(stateObj.state);

    if (this._household) {
      const phase = this._household.entities.phase;
      const phaseEl = root.querySelector(".phase-name");
      if (phaseEl) phaseEl.textContent = this._format(phase);
      const bedtime = this._state(phase)?.attributes?.bedtime;
      const bedtimeEl = root.querySelector(".bedtime");
      if (bedtimeEl) bedtimeEl.textContent = bedtime ? `${this._t("bedtime")} ${String(bedtime).slice(0, 5)}` : "";
    }

    root.querySelectorAll("[data-state]").forEach((el) => {
      el.textContent = el.dataset.state ? this._format(el.dataset.state) : "";
    });
    root.querySelectorAll("[data-lit]").forEach((el) => {
      const lit = LIT_DECISIONS.has(this._state(el.dataset.lit)?.state);
      el.setAttribute("icon", lit ? "mdi:lightbulb-on" : "mdi:lightbulb-outline");
      el.classList.toggle("on", lit);
    });
    root.querySelectorAll("[data-presence]").forEach((el) => {
      const stateObj = this._state(el.dataset.presence);
      const present = stateObj?.state === "on";
      el.hidden = !stateObj;
      el.setAttribute("icon", present ? "mdi:account" : "mdi:account-outline");
      el.classList.toggle("on", present);
      el.setAttribute("title", this._t(present ? "presence_on" : "presence_off"));
    });
    root.querySelectorAll("[data-swatch]").forEach((el) => {
      const kelvin = Number(this._state(el.dataset.swatch)?.state);
      el.hidden = !Number.isFinite(kelvin) || kelvin <= 0;
      if (!el.hidden) el.style.background = kelvinToRgb(kelvin);
    });
    root.querySelectorAll("[data-toggle]").forEach((el) => {
      const stateObj = this._state(el.dataset.toggle);
      const on = stateObj?.state === "on";
      el.setAttribute("aria-pressed", String(on));
      el.classList.toggle("on", on);
      el.disabled = !available(stateObj);
    });
    root.querySelectorAll("[data-number]").forEach((el) => {
      const stateObj = this._state(el.dataset.number);
      el.disabled = !available(stateObj);
      if (!stateObj || el._dragging) return;
      el.min = stateObj.attributes.min ?? 10;
      el.max = stateObj.attributes.max ?? 200;
      el.step = stateObj.attributes.step ?? 5;
      el.value = stateObj.state;
      const label = root.querySelector(`[data-number-value="${el.dataset.number}"]`);
      if (label) label.textContent = available(stateObj) ? `${Math.round(Number(stateObj.state))} %` : "";
    });
    root.querySelectorAll("[data-select]").forEach((el) => {
      const stateObj = this._state(el.dataset.select);
      el.disabled = !available(stateObj);
      if (!stateObj || this.shadowRoot.activeElement === el) return;
      const options = stateObj.attributes.options || [];
      const signature = options.join("|");
      if (el.dataset.options !== signature) {
        el.dataset.options = signature;
        el.innerHTML = options
          .map((o) => `<option value="${escapeHtml(o)}">${escapeHtml(this._format(el.dataset.select, o))}</option>`)
          .join("");
      }
      el.value = stateObj.state;
    });
  }
}

const STYLE = `
  .content { padding: 8px 16px 16px; display: flex; flex-direction: column; gap: 12px; }
  .card-header { padding-bottom: 0; }
  .household { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 8px;
    padding-bottom: 8px; border-bottom: 1px solid var(--divider-color); }
  .phase { display: flex; align-items: center; gap: 8px; }
  .phase-name { font-weight: 500; cursor: pointer; }
  .bedtime { color: var(--secondary-text-color); }
  .room { display: flex; flex-direction: column; gap: 8px; padding-bottom: 12px;
    border-bottom: 1px solid var(--divider-color); }
  .room:last-child { border-bottom: none; padding-bottom: 0; }
  .room-head { display: flex; align-items: center; gap: 12px; }
  .room-title { flex: 1; min-width: 0; }
  .name { font-weight: 500; cursor: pointer; }
  .decision, .target { color: var(--secondary-text-color); font-size: 0.9em; }
  .target { display: flex; align-items: center; gap: 6px; cursor: pointer; }
  .swatch { width: 12px; height: 12px; border-radius: 50%; border: 1px solid var(--divider-color); }
  ha-icon { color: var(--state-icon-color, var(--secondary-text-color)); }
  ha-icon.lit.on { color: var(--state-light-active-color, #ffb74d); }
  ha-icon.presence.on { color: var(--primary-color); }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .chip { display: inline-flex; align-items: center; gap: 4px; padding: 4px 10px; border-radius: 16px;
    border: 1px solid var(--divider-color); background: none; color: var(--primary-text-color);
    font: inherit; font-size: 0.85em; cursor: pointer; --mdc-icon-size: 18px; }
  .chip.on { background: var(--primary-color); border-color: var(--primary-color);
    color: var(--text-primary-color, #fff); }
  .chip.on ha-icon { color: inherit; }
  .chip:disabled { opacity: 0.5; cursor: default; }
  .slider, .scene { display: flex; align-items: center; gap: 8px; font-size: 0.9em; }
  .slider input { flex: 1; accent-color: var(--primary-color); }
  .slider .value { min-width: 3.5em; text-align: right; }
  .scene select { flex: 1; font: inherit; padding: 4px; color: var(--primary-text-color);
    background: var(--card-background-color); border: 1px solid var(--divider-color); border-radius: 4px; }
  .empty { color: var(--secondary-text-color); }
`;

if (!customElements.get(CARD_TYPE)) {
  customElements.define(CARD_TYPE, CircadianLayersCard);
  const labels = strings(document.documentElement.lang || navigator.language);
  window.customCards = window.customCards || [];
  window.customCards.push({
    type: CARD_TYPE,
    name: labels.card_name,
    description: labels.card_description,
    preview: true,
    documentationURL: DOCS_URL,
  });
}
