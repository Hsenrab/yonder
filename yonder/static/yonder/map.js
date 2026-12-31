let mapLibre;
function loadMapLibre() {
  if (!mapLibre) {
    const stylesheet = document.createElement("link");
    stylesheet.rel = "stylesheet";
    stylesheet.href = new URL("./vendor/maplibre-gl-6.23.1/maplibre-gl.css", import.meta.url);
    const stylesheetLoaded = new Promise(resolve => {
      stylesheet.addEventListener("load", resolve, {once: true});
      stylesheet.addEventListener("error", resolve, {once: true});
    });
    document.head.append(stylesheet);
    mapLibre = Promise.all([
      import("./vendor/maplibre-gl-6.23.1/maplibre-gl.mjs"),
      stylesheetLoaded,
    ]).then(([module]) => module);
  }
  return mapLibre;
}

async function showPreview() {
  const preview = document.getElementById("place-preview");
  if (!preview || preview.dataset.initialized) return;
  preview.dataset.initialized = "true";
  let maplibre;
  try {
    maplibre = await loadMapLibre();
  } catch {
    document.getElementById("preview-message").hidden = false;
    return;
  }
  const {AttributionControl, Map, Marker} = maplibre;
  if (!preview.isConnected) return;
  const coordinates = [Number(preview.dataset.longitude), Number(preview.dataset.latitude)];
  const map = new Map({
    container: preview,
    style: "https://tiles.openfreemap.org/styles/liberty",
    center: coordinates,
    zoom: 12,
    attributionControl: false,
  });
  map.addControl(new AttributionControl({
    compact: false,
    customAttribution: '<a href="https://openfreemap.org">OpenFreeMap</a>',
  }), "bottom-right");
  new Marker({color: "#2c7a4b"}).setLngLat(coordinates).addTo(map);
  map.on("error", () => {
    const message = document.getElementById("preview-message");
    if (message) message.hidden = false;
  });
  let active = true;
  const removeMap = () => {
    if (active) map.remove();
    active = false;
  };
  preview.addEventListener("htmx:beforeCleanupElement", removeMap, {once: true});
  preview.parentElement.addEventListener("input", event => {
    if (!["latitude", "longitude"].includes(event.target.name)) return;
    removeMap();
    preview.remove();
    document.getElementById("preview-message")?.remove();
  });
}

document.body.addEventListener("htmx:afterSettle", showPreview);
showPreview();

const container = document.getElementById("map");

if (container) {
  const viewKey = "yonder-map-view";
  const filtersKey = "yonder-map-filters";
  const type = document.getElementById("map-type");
  const status = document.getElementById("map-status");
  const url = new URL(location.href);
  let restoring = false;
  const read = key => {
    try { return JSON.parse(localStorage.getItem(key)); } catch { return null; }
  };
  const write = (key, value) => {
    try { localStorage.setItem(key, JSON.stringify(value)); } catch { /* Storage is optional. */ }
  };

  if (url.searchParams.get("reset") === "1") {
    try {
      localStorage.removeItem(viewKey);
      localStorage.removeItem(filtersKey);
    } catch { /* Storage is optional. */ }
    url.searchParams.delete("reset");
    url.searchParams.set("type", "");
    url.searchParams.set("status", "");
    history.replaceState(null, "", url);
  } else if (url.searchParams.has("type") || url.searchParams.has("status")) {
    write(filtersKey, {type: type.value, status: status.value});
  } else {
    const filters = read(filtersKey);
    if (filters && [type, status].every(select =>
      [...select.options].some(option => option.value === filters[select.name])
    ) && (filters.type || filters.status)) {
      url.searchParams.set("type", filters.type);
      url.searchParams.set("status", filters.status);
      restoring = true;
      location.replace(url);
    }
  }

  if (!restoring) {
    showMap(container, viewKey, read, write).catch(() => {
      document.getElementById("map-message").hidden = false;
    });
  }
}

async function showMap(container, viewKey, read, write) {
  const { AttributionControl, LngLatBounds, Map, NavigationControl, Popup } =
    await loadMapLibre();
  const waypoints = JSON.parse(document.getElementById("map-data").textContent);
  const data = {
    type: "FeatureCollection",
    features: waypoints.map(({longitude, latitude, ...properties}) => ({
      type: "Feature",
      geometry: {type: "Point", coordinates: [longitude, latitude]},
      properties,
    })),
  };
  const bounds = waypoints.reduce(
    (box, point) => box.extend([point.longitude, point.latitude]),
    new LngLatBounds(),
  );
  const saved = read(viewKey);
  const validView = saved && Array.isArray(saved.center) && saved.center.length === 2 &&
    saved.center.every(Number.isFinite) && Math.abs(saved.center[0]) <= 180 &&
    Math.abs(saved.center[1]) <= 85.051129 && Number.isFinite(saved.zoom) &&
    saved.zoom >= 0 && saved.zoom <= 22;
  const map = new Map({
    container,
    style: "https://tiles.openfreemap.org/styles/liberty",
    center: validView ? saved.center : [-3, 54.5],
    zoom: validView ? saved.zoom : 4.5,
    attributionControl: false,
  });
  map.addControl(new AttributionControl({
    compact: false,
    customAttribution: '<a href="https://openfreemap.org">OpenFreeMap</a>',
  }), "bottom-right");
  map.addControl(new NavigationControl({showCompass: false}), "top-right");
  map.on("error", () => {
    document.getElementById("map-message").hidden = false;
  });

  let moved = Boolean(validView);
  const fit = () => {
    if (waypoints.length) map.fitBounds(bounds, {padding: 48, maxZoom: 12, duration: 0});
  };
  map.on("movestart", event => {
    if (event.originalEvent) moved = true;
  });
  new ResizeObserver(() => {
    map.resize();
    if (!moved) fit();
  }).observe(container);
  if (!moved) fit();
  map.on("moveend", () => {
    if (moved) {
      const center = map.getCenter().wrap();
      write(viewKey, {center: [center.lng, center.lat], zoom: map.getZoom()});
    }
  });

  map.on("load", () => {
    for (const status of ["done", "to do", "activity"]) {
      const canvas = document.createElement("canvas");
      canvas.width = canvas.height = 40;
      const context = canvas.getContext("2d");
      context.fillStyle = status === "to do" ? "#ffffff" : "#2c7a4b";
      context.strokeStyle = "#2c7a4b";
      context.lineWidth = 3;
      context.beginPath();
      if (status === "done") {
        context.arc(20, 20, 14, 0, Math.PI * 2);
      } else if (status === "to do") {
        context.moveTo(20, 4);
        context.lineTo(36, 20);
        context.lineTo(20, 36);
        context.lineTo(4, 20);
        context.closePath();
      } else {
        context.moveTo(20, 3);
        context.lineTo(37, 34);
        context.lineTo(3, 34);
        context.closePath();
      }
      context.fill();
      context.stroke();
      if (status === "done") {
        context.strokeStyle = "#ffffff";
        context.beginPath();
        context.moveTo(12, 20);
        context.lineTo(18, 26);
        context.lineTo(28, 14);
        context.stroke();
      }
      map.addImage(status, context.getImageData(0, 0, 40, 40), {pixelRatio: 2});
    }

    map.addSource("waypoints", {
      type: "geojson",
      data,
      cluster: true,
      clusterRadius: 50,
      clusterMaxZoom: 14,
    });
    map.addLayer({
      id: "clusters",
      type: "circle",
      source: "waypoints",
      filter: ["has", "point_count"],
      paint: {"circle-color": "#2c7a4b", "circle-radius": 20, "circle-stroke-width": 2, "circle-stroke-color": "#ffffff"},
    });
    map.addLayer({
      id: "cluster-count",
      type: "symbol",
      source: "waypoints",
      filter: ["has", "point_count"],
      layout: {"text-field": ["get", "point_count_abbreviated"], "text-size": 14, "text-allow-overlap": true},
      paint: {"text-color": "#ffffff"},
    });
    map.addLayer({
      id: "waypoint",
      type: "symbol",
      source: "waypoints",
      filter: ["!", ["has", "point_count"]],
      layout: {"icon-image": ["case", ["==", ["get", "type"], "activity"], "activity", ["get", "status"]], "icon-allow-overlap": true},
    });
    map.on("click", "clusters", async event => {
      moved = true;
      const feature = event.features[0];
      const zoom = await map.getSource("waypoints").getClusterExpansionZoom(feature.properties.cluster_id);
      map.easeTo({center: feature.geometry.coordinates, zoom});
    });
    map.on("click", "waypoint", event => {
      const feature = event.features[0];
      const content = document.createElement("div");
      const title = document.createElement("strong");
      title.textContent = feature.properties.title;
      const link = document.createElement("a");
      link.href = feature.properties.url;
      const isActivity = feature.properties.type === "activity";
      link.textContent = isActivity ? "View Activity" : "View Waypoint";
      content.append(title, document.createElement("br"));
      if (isActivity) {
        const date = document.createElement("span");
        date.textContent = feature.properties.start_date;
        if (feature.properties.end_date && feature.properties.end_date !== feature.properties.start_date) {
          date.textContent += ` – ${feature.properties.end_date}`;
        }
        content.append(date, document.createElement("br"));
      }
      content.append(link);
      new Popup().setLngLat(event.lngLat).setDOMContent(content).addTo(map);
    });
    for (const layer of ["clusters", "waypoint"]) {
      map.on("mouseenter", layer, () => { map.getCanvas().style.cursor = "pointer"; });
      map.on("mouseleave", layer, () => { map.getCanvas().style.cursor = ""; });
    }
  });
}
