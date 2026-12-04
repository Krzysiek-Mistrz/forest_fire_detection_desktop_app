import { api } from "./api.js";
import { createHexMap } from "./hex-map.js";

const $ = (id) => document.getElementById(id);
let mapView = null;
let currentGrid = [];

function setConnection(online, text) {
  $("statusDot").className = `status-dot ${online ? "online" : "offline"}`;
  $("statusText").textContent = text;
}

function formatArea(areaM2) {
  if (areaM2 >= 1_000_000) {
    return `${(areaM2 / 1_000_000).toLocaleString("en-GB", { maximumFractionDigits: 2 })} km²`;
  }
  return `${Math.round(areaM2).toLocaleString("en-GB")} m²`;
}

function renderSummary(summary, config) {
  $("coverageHeading").textContent = formatArea(summary.monitored_area_m2);
  $("coverageCaption").textContent = `${summary.monitored_zones} monitored zones · ${summary.no_equipment_zones} cells without equipment`;
  $("cellAreaLabel").textContent = formatArea(config.cell_area_m2);
  $("fireCount").textContent = summary.fire_zones;
  $("riskCount").textContent = summary.risk_zones;
  $("outageCount").textContent = summary.sensor_failure_zones;
  $("sensorCount").textContent = summary.sensor_zones;
  $("homeLat").textContent = Number(config.home.lat).toFixed(4);
  $("homeLon").textContent = Number(config.home.lon).toFixed(4);
  $("lastUpdated").textContent = new Date().toLocaleTimeString("en-GB", {
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  });
  $("gridCellCount").textContent = summary.grid_cells;
  $("mapZoneCount").textContent = summary.configured_zones;
  $("mapScaleLabel").textContent = `HEXAGON · ${formatArea(config.cell_area_m2)}`;
}

async function refresh() {
  try {
    const [health, config, zoneResponse, summary] = await Promise.all([
      api.health(), api.config(), api.zones(), api.summary(),
    ]);
    if (!health.ok) throw new Error("The API reported an issue.");

    currentGrid = zoneResponse.grid || [];
    if (!mapView) {
      mapView = createHexMap({
        elementId: "map",
        home: config.home,
        cellAreaM2: config.cell_area_m2,
      });
      $("resetViewBtn").addEventListener("click", () => mapView?.resetView());
      window.addEventListener("resize", () => mapView?.invalidateSize());
    }

    mapView.setGrid(currentGrid, !$("map").dataset.initialized);
    $("map").dataset.initialized = "true";
    $("mapEmpty").hidden = true;
    renderSummary(summary, config);
    setConnection(true, "API CONNECTED");
  } catch (error) {
    console.error(error);
    setConnection(false, "API DISCONNECTED");
    $("coverageCaption").textContent = error.message;
  }
}

refresh();
// Refresh map data and dashboard statistics every five seconds.
window.setInterval(refresh, 5000);
