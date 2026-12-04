const COLORS = {
  0: "#f4f7f9", // No equipment installed
  1: "#50cf91", // Sensor online, no fire risk detected
  2: "#eed75b",
  3: "#f1984c",
  4: "#df596e",
  5: "#4d9cf2",
};

const LABELS = {
  0: "No equipment installed",
  1: "Sensor online — no fire risk detected",
  2: "Moderate fire risk",
  3: "Elevated fire risk",
  4: "Fire detected",
  5: "Sensor/device failure",
};

const SQRT3 = Math.sqrt(3);
const METERS_PER_DEGREE = 111320;

function hexSideFromArea(areaM2) {
  // Area of a regular hexagon: A = (3 * sqrt(3) / 2) * side².
  return Math.sqrt((2 * areaM2) / (3 * SQRT3));
}

function axialToMeters(x, y, side) {
  return {
    east: SQRT3 * side * (x + y / 2),
    north: 1.5 * side * y,
  };
}

function metersToLatLng(east, north, home) {
  const lat = home.lat + north / METERS_PER_DEGREE;
  const lon = home.lon + east / (METERS_PER_DEGREE * Math.cos(home.lat * Math.PI / 180));
  return [lat, lon];
}

function hexCorners(x, y, side, home) {
  const center = axialToMeters(x, y, side);
  const corners = [];
  for (let i = 0; i < 6; i += 1) {
    const angle = (i * 60) * Math.PI / 180;
    corners.push(metersToLatLng(
      center.east + side * Math.sin(angle),
      center.north + side * Math.cos(angle),
      home,
    ));
  }
  return corners;
}

function escapeHtml(value) {
  return String(value).replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
  })[char]);
}

export function createHexMap({ elementId, home, cellAreaM2 }) {
  if (!window.L) throw new Error("Leaflet could not be loaded. Check your internet connection.");

  const side = hexSideFromArea(cellAreaM2);
  const map = L.map(elementId, {
    zoomControl: true,
    preferCanvas: true,
    minZoom: 8,
    maxZoom: 18,
  }).setView([home.lat, home.lon], 12);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  }).addTo(map);

  // One layer contains every grid cell, including locations without sensors.
  const gridLayer = L.featureGroup().addTo(map);

  const homeMarker = L.circleMarker([home.lat, home.lon], {
    radius: 5,
    color: "#e9fff4",
    weight: 2,
    fillColor: "#53d49b",
    fillOpacity: 1,
  }).bindTooltip("HOME · grid origin").addTo(map);

  function setGrid(cells, fit = true) {
    gridLayer.clearLayers();

    cells.forEach((cell) => {
      const level = Number(cell.z ?? 0);
      const hasSensor = level > 0;
      const color = COLORS[level] || COLORS[0];
      const polygon = L.polygon(hexCorners(Number(cell.x), Number(cell.y), side, home), {
        color: level === 0 ? "#b7c4ce" : color,
        weight: level === 5 ? 2 : 1,
        opacity: 0.96,
        fillColor: color,
        // White cells are nearly opaque to make missing equipment easy to identify.
        fillOpacity: level === 0 ? 0.94 : 0.84,
        lineJoin: "round",
      });

      const id = cell.id ? `<b>${escapeHtml(cell.id)}</b>` : "<b>No equipment</b>";
      const status = LABELS[level] || "Unknown status";
      const stateLine = hasSensor
        ? `<div>Level: <b>${level}</b> — ${status}</div>`
        : `<div>${status}</div>`;
      const extraLine = level === 5
        ? '<div class="popup-muted">Device failure — excluded from the monitored area.</div>'
        : (!hasSensor ? '<div class="popup-muted">White cells indicate that no equipment is installed.</div>' : "");

      polygon.bindPopup(`
        <div>${id}</div>
        <div class="popup-muted">x: ${cell.x} · y: ${cell.y}</div>
        ${stateLine}
        ${extraLine}
      `);
      polygon.addTo(gridLayer);
    });

    if (fit && cells.length) {
      const bounds = gridLayer.getBounds();
      if (bounds.isValid()) map.fitBounds(bounds.pad(0.06), { maxZoom: 14, animate: false });
    }
  }

  function resetView() {
    const bounds = gridLayer.getBounds();
    if (bounds.isValid()) {
      map.fitBounds(bounds.pad(0.06), { maxZoom: 14 });
    } else {
      map.setView([home.lat, home.lon], 12);
    }
  }

  return {
    setGrid,
    resetView,
    invalidateSize: () => map.invalidateSize(),
    homeMarker,
  };
}
