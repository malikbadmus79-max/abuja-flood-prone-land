// Web map for "Did Abuja Grow Onto Flood-Prone Land?" (Phase 6a). Static files only; no API keys.
(function () {
  "use strict";

  var map = L.map("map", { zoomSnap: 0.5, minZoom: 8, maxZoom: 14 });
  // No default basemap (no keys, no third-party requests). Optional OpenStreetMap reference map, shown in grey.
  var osm = L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19, className: "osm-grey",
    attribution: '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors (ODbL)'
  });
  map.attributionControl.addAttribution(
    "Flood-prone terrain: FABDEM-derived, CC BY-NC-SA 4.0 · GHSL © EU · WorldPop · GRID3 · geoBoundaries");

  function json(url) {
    return fetch(url).then(function (r) {
      if (!r.ok) { throw new Error(url + ": " + r.status); }
      return r.json();
    });
  }

  // numbers: modelled, so counts are rounded to the nearest 10 and shares to whole percent
  function n10(v) { return (Math.round(v / 10) * 10).toLocaleString("en-GB"); }
  function pct(v) { return Math.round(v * 100) + "%"; }
  function range(a, b, f) { var x = f(a), y = f(b); return x === y ? x : x + "–" + y; }

  map.createPane("overlays").style.zIndex = 350;
  map.createPane("outlines").style.zIndex = 420;

  json("data/overlays.json").then(function (ov) {
    var b = ov.bounds;
    map.fitBounds(b, { padding: [8, 8] });
    function img(f, op) { return L.imageOverlay("data/" + f, b, { opacity: op, pane: "overlays", interactive: false }); }
    var flood = img("flood_prone.png", 1).addTo(map);
    var heat = img("heat_hotspots.png", 1);
    var built = {};
    ["built_1986.png", "built_2025.png"].forEach(function (f) { built[f] = img(f, 1); });

    toggle("lyr-flood", flood);
    toggle("lyr-osm", osm);
    toggle("lyr-heat", heat);
    document.querySelectorAll('input[name="built"]').forEach(function (el) {
      el.addEventListener("change", function () {
        Object.keys(built).forEach(function (k) { map.removeLayer(built[k]); });
        if (el.value !== "off") { built[el.value].addTo(map); }
      });
    });
  });

  function toggle(id, layer) {
    var el = document.getElementById(id);
    el.addEventListener("change", function () {
      if (el.checked) { layer.addTo(map); } else { map.removeLayer(layer); }
    });
  }

  json("data/councils.geojson").then(function (gj) {
    var lyr = L.geoJSON(gj, {
      pane: "outlines", interactive: false,
      style: { color: "#6B7280", weight: 1.6, fill: false }
    }).addTo(map);
    gj.features.forEach(function (f) {
      var c = L.geoJSON(f).getBounds().getCenter();
      L.tooltip({ permanent: true, direction: "center", className: "council-label" })
        .setLatLng(c).setContent(f.properties.name).addTo(lyr);
    });
    toggle("lyr-councils", lyr);
  });

  json("data/wards.json").then(function (d) {
    var grp = L.layerGroup();
    d.wards.forEach(function (w) {
      var m = L.circleMarker([w.lat, w.lon], {
        radius: 6, color: "#14212B", weight: 1.5, fillColor: "#F6F2EA", fillOpacity: 1
      });
      m.bindPopup(popup(w), { maxWidth: 300 });
      m.bindTooltip(w.ward, { direction: "top", offset: [0, -6] });
      grp.addLayer(m);
    });
    grp.addTo(map);
    toggle("lyr-wards", grp);
  });

  function popup(w) {
    function row(name, p) {
      return "<tr><td>" + name + "</td><td>" + n10(p.n[1]) + "<br><span class='r'>" + range(p.n[0], p.n[2], n10) +
        "</span></td><td>" + pct(p.share[1]) + "<br><span class='r'>" + range(p.share[0], p.share[2], pct) +
        "</span></td></tr>";
    }
    return "<h3>" + esc(w.ward) + "</h3><div>" + esc(w.council) + " area council</div>" +
      "<table><tr><th>Residents on flood-prone terrain</th><th>People</th><th>Share</th></tr>" +
      row("GHS-POP 2025", w.ghs) + row("WorldPop 2025", w.wp) + "</table>" +
      "<div class='note'>Central flood variant; second line is the low–high range. Population is modelled. " +
      "The point marks the ward's label position, not its boundary.</div>";
  }

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  json("data/facilities.json").then(function (d) {
    var h = "<table><tr><th>Council</th><th>Schools</th><th>Health facilities</th></tr>";
    var rows = d.units.slice(1).concat([d.units[0]]); // councils first, FCT total last
    rows.forEach(function (u) {
      function cell(x) {
        return x.flood_prone[1] + " of " + x.total + "<br><span class='r'>(" + x.flood_prone[0] + "–" +
          x.flood_prone[2] + ")</span>";
      }
      h += "<tr" + (u.unit === "FCT" ? " class='total'" : "") + "><td>" + esc(u.unit) + "</td><td>" +
        cell(u.schools) + "</td><td>" + cell(u.health) + "</td></tr>";
    });
    document.getElementById("fac").innerHTML = h + "</table>";
  });
})();
