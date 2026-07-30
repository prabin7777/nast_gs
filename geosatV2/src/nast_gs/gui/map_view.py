from PyQt6 import QtWidgets, QtWebEngineWidgets
import json


class MapWindow(QtWidgets.QMainWindow):
    """
    Street + Satellite + Canvas 3D Earth map.

    This version avoids WebGL/Three.js for 3D mode.
    3D mode is drawn using normal HTML canvas, so it is much more stable inside QtWebEngine.

    Corrected:
    - Back-side orbit path is shown faintly instead of disappearing completely.
    - Front-side orbit path is shown clearly.
    - 3D globe is throttled to about 30 FPS for smoother overall performance.
    - Canvas resize is optimized to avoid unnecessary redraw/load.
    - Street view remains default.
    - Compatible with your current main_window.py calls:
        set_track("SAT NAME", points)
        set_satellite("SAT NAME", lat, lon)
        set_ground_station(lat, lon)
        set_satellite_name(name)
        set_theme("dark" / "light")
    """

    HTML_TEMPLATE = """
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1.0">

      <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
      <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
      <script src="https://cdn.jsdelivr.net/npm/leaflet-polylinedecorator@1.6.0/dist/leaflet.polylineDecorator.min.js"></script>

      <style>
        html, body {
            height: 100%;
            width: 100%;
            margin: 0;
            padding: 0;
            overflow: hidden;
            font-family: Segoe UI, Arial, sans-serif;
            font-size: 11px;
        }

        body.theme-dark {
            background: #1e1e1e;
            color: #ffffff;
        }

        body.theme-light {
            background: #ffffff;
            color: #111111;
        }

        #map,
        #globeContainer {
            position: absolute;
            left: 0;
            top: 0;
            height: 100%;
            width: 100%;
            margin: 0;
            padding: 0;
            overflow: hidden;
        }

        #map {
            display: block;
            z-index: 1;
            background: #dfe7ef;
        }

        #globeContainer {
            display: none;
            z-index: 2;
            background: #050505;
        }

        body.theme-light #globeContainer {
            background: #e8eef4;
        }

        #globeCanvas {
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            display: block;
        }

        #mapFallback {
            display: none;
            position: absolute;
            left: 12px;
            bottom: 12px;
            z-index: 20;
            padding: 6px 8px;
            font-size: 11px;
            background: #ffffff;
            color: #111111;
            border: 1px solid #bbbbbb;
        }

        #globeHint {
            position: absolute;
            left: 10px;
            bottom: 8px;
            z-index: 20;
            padding: 4px 6px;
            font-size: 10px;
            border-radius: 0;
            pointer-events: none;
        }

        body.theme-dark #globeHint {
            background: rgba(35, 35, 35, 0.88);
            color: #ffffff;
            border: 1px solid #555555;
        }

        body.theme-light #globeHint {
            background: rgba(255, 255, 255, 0.90);
            color: #111111;
            border: 1px solid #cfcfcf;
        }

        .leaflet-container {
            background: #dfe7ef;
        }

        .leaflet-control-zoom {
            box-shadow: none !important;
            border-radius: 0 !important;
        }

        .leaflet-control-zoom a {
            width: 24px !important;
            height: 24px !important;
            line-height: 24px !important;
            font-size: 16px !important;
            font-weight: bold;
            border-radius: 0 !important;
            box-shadow: none !important;
        }

        body.theme-dark .leaflet-control-zoom a {
            background: #2f2f2f !important;
            color: #ffffff !important;
            border: 1px solid #4d4d4d !important;
        }

        body.theme-light .leaflet-control-zoom a {
            background: #ffffff !important;
            color: #111111 !important;
            border: 1px solid #c8c8c8 !important;
        }

        .leaflet-control-attribution {
            font-size: 10px !important;
            box-shadow: none !important;
            border-radius: 0 !important;
            padding: 2px 4px !important;
        }

        body.theme-dark .leaflet-control-attribution {
            background: rgba(34, 34, 34, 0.88) !important;
            color: #dddddd !important;
        }

        body.theme-light .leaflet-control-attribution {
            background: rgba(255, 255, 255, 0.92) !important;
            color: #333333 !important;
        }

        body.theme-dark .leaflet-control-attribution a {
            color: #ffffff !important;
        }

        body.theme-light .leaflet-control-attribution a {
            color: #111111 !important;
        }

        #modePanel {
            position: absolute;
            right: 10px;
            top: 10px;
            z-index: 50;
            display: flex;
            flex-direction: column;
            gap: 3px;
            padding: 4px;
            border-radius: 0;
            box-shadow: none;
        }

        body.theme-dark #modePanel {
            background: #2d2d2d;
            border: 1px solid #555555;
        }

        body.theme-light #modePanel {
            background: #ffffff;
            border: 1px solid #cfcfcf;
        }

        #modePanel button {
            width: 82px;
            height: 23px;
            padding: 0 6px;
            border-radius: 0;
            box-shadow: none;
            font-size: 10px;
            font-weight: 600;
            cursor: pointer;
            text-align: left;
        }

        body.theme-dark #modePanel button {
            background: #3a3a3a;
            color: #ffffff;
            border: 1px solid #5a5a5a;
        }

        body.theme-light #modePanel button {
            background: #f3f3f3;
            color: #111111;
            border: 1px solid #cfcfcf;
        }

        body.theme-dark #modePanel button.active {
            background: #707070;
            color: #ffffff;
            border: 1px solid #707070;
        }

        body.theme-light #modePanel button.active {
            background: #d9d9d9;
            color: #111111;
            border: 1px solid #aaaaaa;
        }

        #satInfoBox {
            position: absolute;
            left: 14px;
            top: 76px;
            z-index: 50;
            min-width: 132px;
            max-width: 190px;
            padding: 5px 7px;
            border-radius: 0;
            box-shadow: none;
            line-height: 1.25;
        }

        body.theme-dark #satInfoBox {
            background: #2d2d2d;
            color: #ffffff;
            border: 1px solid #555555;
        }

        body.theme-light #satInfoBox {
            background: #ffffff;
            color: #111111;
            border: 1px solid #cfcfcf;
        }

        .sat-info-title {
            font-size: 9px;
            font-weight: 600;
            margin-bottom: 3px;
            opacity: 0.85;
        }

        .sat-info-name {
            font-size: 11px;
            font-weight: 700;
            word-break: break-word;
        }

        .sat-map-label {
            border-radius: 0 !important;
            padding: 2px 6px !important;
            font-size: 10px !important;
            font-weight: 600 !important;
            box-shadow: none !important;
        }

        body.theme-dark .sat-map-label {
            background: #2d2d2d !important;
            color: #ffffff !important;
            border: 1px solid #555555 !important;
        }

        body.theme-light .sat-map-label {
            background: #ffffff !important;
            color: #111111 !important;
            border: 1px solid #cfcfcf !important;
        }

        .point-label {
            border-radius: 0 !important;
            padding: 2px 5px !important;
            font-size: 10px !important;
            font-weight: 600 !important;
            box-shadow: none !important;
        }

        body.theme-dark .point-label {
            background: #2d2d2d !important;
            color: #ffffff !important;
            border: 1px solid #555555 !important;
        }

        body.theme-light .point-label {
            background: #ffffff !important;
            color: #111111 !important;
            border: 1px solid #cfcfcf !important;
        }

        .street-tile {
            filter: saturate(0.95) contrast(0.98);
        }
      </style>
    </head>

    <body class="theme-dark">
      <div id="map">
        <div id="mapFallback">Map library/tiles not loaded. Check internet connection.</div>
      </div>

      <div id="globeContainer">
        <canvas id="globeCanvas"></canvas>
        <div id="globeHint">3D Earth: drag to rotate, mouse wheel to zoom</div>
      </div>

      <div id="modePanel">
        <button id="streetBtn">Street</button>
        <button id="satelliteBtn">Satellite</button>
        <button id="globeBtn">3D Model</button>
      </div>

      <div id="satInfoBox">
        <div class="sat-info-title">ACTIVE SATELLITE</div>
        <div id="activeSatelliteName" class="sat-info-name">Satellite</div>
      </div>

      <script>
        var currentSoftwareTheme = "dark";
        var currentBaseMode = "street";

        var map = null;
        var streetLayer = null;
        var satelliteLayer = null;

        var activeSatelliteName = "Satellite";

        var currentTrackSegments = null;
        var currentTrackLayers = [];
        var currentTrackDecorators = [];
        var currentEndpointMarkers = [];

        var satelliteMarker = null;
        var satelliteLat = null;
        var satelliteLon = null;

        var gsMarker = null;
        var gsLat = null;
        var gsLon = null;

        var streetBtn = document.getElementById("streetBtn");
        var satelliteBtn = document.getElementById("satelliteBtn");
        var globeBtn = document.getElementById("globeBtn");

        var mapDiv = document.getElementById("map");
        var globeContainer = document.getElementById("globeContainer");
        var mapFallback = document.getElementById("mapFallback");

        function initLeafletMap() {
            if (map !== null) {
                return true;
            }

            if (typeof L === "undefined") {
                mapFallback.style.display = "block";
                return false;
            }

            streetLayer = L.tileLayer(
                'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
                {
                    maxZoom: 19,
                    className: 'street-tile',
                    attribution: '&copy; OpenStreetMap'
                }
            );

            satelliteLayer = L.tileLayer(
                'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
                {
                    maxZoom: 19,
                    attribution: 'Tiles &copy; Esri'
                }
            );

            map = L.map('map', {
                center: [20, 0],
                zoom: 2,
                layers: [streetLayer],
                zoomControl: true,
                worldCopyJump: true,
                preferCanvas: true
            });

            mapFallback.style.display = "none";

            redrawCurrent2DObjects();

            return true;
        }

        function getPalette() {
            if (currentSoftwareTheme === "light") {
                return {
                    path: "#d00000",
                    pathOutline: "#ffffff",
                    arrow: "#d00000",
                    endpointFill: "#d00000",
                    endpointBorder: "#ffffff",
                    gsFill: "#1f5fbf",
                    gsBorder: "#ffffff",
                    satBody: "#2f2f2f",
                    satFill: "#ffffff",
                    satAccent: "#d00000",
                    globeBg: "#e8eef4",
                    earthFill: "#b8d8e8",
                    earthStroke: "#6f94aa",
                    earthGrid: "#7ba3b8",
                    hiddenGrid: "#d4e2ea",
                    land: "#e8e6dd",
                    text: "#111111"
                };
            }

            return {
                path: "#ff3030",
                pathOutline: "#ffffff",
                arrow: "#ff3030",
                endpointFill: "#ff3030",
                endpointBorder: "#ffffff",
                gsFill: "#66a3ff",
                gsBorder: "#ffffff",
                satBody: "#f4f4f4",
                satFill: "#1f1f1f",
                satAccent: "#ff3030",
                globeBg: "#050505",
                earthFill: "#173d55",
                earthStroke: "#7db6d8",
                earthGrid: "#6da8c8",
                hiddenGrid: "#22465c",
                land: "#2c6377",
                text: "#ffffff"
            };
        }

        function updateInfoPanel(satName) {
            activeSatelliteName = satName || "Satellite";

            var el = document.getElementById("activeSatelliteName");

            if (el) {
                el.innerText = activeSatelliteName;
            }
        }

        function setButtons() {
            streetBtn.classList.remove("active");
            satelliteBtn.classList.remove("active");
            globeBtn.classList.remove("active");

            if (currentBaseMode === "street") {
                streetBtn.classList.add("active");
            } else if (currentBaseMode === "satellite") {
                satelliteBtn.classList.add("active");
            } else if (currentBaseMode === "3d") {
                globeBtn.classList.add("active");
            }
        }

        function markGlobeDirty() {
            globeNeedsRender = true;
        }

        function clearCurrentTrack() {
            if (map !== null) {
                currentTrackLayers.forEach(function(layer) {
                    try { map.removeLayer(layer); } catch(e) {}
                });

                currentTrackDecorators.forEach(function(layer) {
                    try { map.removeLayer(layer); } catch(e) {}
                });

                currentEndpointMarkers.forEach(function(layer) {
                    try { map.removeLayer(layer); } catch(e) {}
                });
            }

            currentTrackLayers = [];
            currentTrackDecorators = [];
            currentEndpointMarkers = [];
        }

        function clearSatelliteMarker() {
            if (map !== null && satelliteMarker) {
                try { map.removeLayer(satelliteMarker); } catch(e) {}
            }

            satelliteMarker = null;
            satelliteLat = null;
            satelliteLon = null;
        }

        function show2DMap() {
            mapDiv.style.display = "block";
            globeContainer.style.display = "none";

            initLeafletMap();

            setTimeout(function() {
                if (map !== null) {
                    map.invalidateSize();
                }
            }, 100);
        }

        function show3DGlobe() {
            mapDiv.style.display = "none";
            globeContainer.style.display = "block";

            resizeGlobeCanvas();
            markGlobeDirty();
            renderGlobe(true);
        }

        function setBaseLayer(mode) {
            if (mode === "3d") {
                currentBaseMode = "3d";
                show3DGlobe();
                setButtons();
                return;
            }

            currentBaseMode = mode === "satellite" ? "satellite" : "street";
            show2DMap();

            if (map === null) {
                setButtons();
                return;
            }

            if (streetLayer && map.hasLayer(streetLayer)) {
                map.removeLayer(streetLayer);
            }

            if (satelliteLayer && map.hasLayer(satelliteLayer)) {
                map.removeLayer(satelliteLayer);
            }

            if (currentBaseMode === "satellite") {
                map.addLayer(satelliteLayer);
            } else {
                map.addLayer(streetLayer);
            }

            setButtons();
        }

        streetBtn.onclick = function() {
            setBaseLayer("street");
        };

        satelliteBtn.onclick = function() {
            setBaseLayer("satellite");
        };

        globeBtn.onclick = function() {
            setBaseLayer("3d");
        };

        function setSoftwareTheme(themeName) {
            currentSoftwareTheme = themeName === "light" ? "light" : "dark";

            document.body.classList.remove("theme-dark", "theme-light");
            document.body.classList.add("theme-" + currentSoftwareTheme);

            redrawCurrent2DObjects();
            markGlobeDirty();
            renderGlobe(true);
        }

        function createSatelliteIcon() {
            var p = getPalette();

            return L.divIcon({
                className: 'custom-sat-icon',
                html: `
                    <svg width="26" height="26" viewBox="0 0 26 26" xmlns="http://www.w3.org/2000/svg">
                        <rect x="9" y="9" width="8" height="8" fill="${p.satBody}" stroke="${p.satFill}" stroke-width="1"/>
                        <rect x="2" y="10" width="5" height="6" fill="${p.satFill}" stroke="${p.satBody}" stroke-width="1"/>
                        <rect x="19" y="10" width="5" height="6" fill="${p.satFill}" stroke="${p.satBody}" stroke-width="1"/>
                        <line x1="7" y1="13" x2="9" y2="13" stroke="${p.satFill}" stroke-width="1"/>
                        <line x1="17" y1="13" x2="19" y2="13" stroke="${p.satFill}" stroke-width="1"/>
                        <circle cx="13" cy="13" r="1.5" fill="${p.satAccent}"/>
                    </svg>
                `,
                iconSize: [26, 26],
                iconAnchor: [13, 13]
            });
        }

        function createEndpointIcon() {
            var p = getPalette();

            return L.divIcon({
                className: 'endpoint-icon',
                html: `
                    <div style="
                        width: 8px;
                        height: 8px;
                        background: ${p.endpointFill};
                        border: 2px solid ${p.endpointBorder};
                        border-radius: 50%;
                    "></div>
                `,
                iconSize: [12, 12],
                iconAnchor: [6, 6]
            });
        }

        function draw2DTrackSegments(segments) {
            if (map === null || !segments) {
                return;
            }

            clearCurrentTrack();

            var p = getPalette();
            var allPoints = [];

            segments.forEach(function(seg) {
                if (!seg || seg.length < 2) {
                    return;
                }

                seg.forEach(function(pt) {
                    allPoints.push(pt);
                });

                var outlineLine = L.polyline(seg, {
                    color: p.pathOutline,
                    weight: 4,
                    opacity: 1.0,
                    lineCap: 'round',
                    lineJoin: 'round'
                }).addTo(map);

                var mainLine = L.polyline(seg, {
                    color: p.path,
                    weight: 2.5,
                    opacity: 1.0,
                    lineCap: 'round',
                    lineJoin: 'round'
                }).addTo(map);

                currentTrackLayers.push(outlineLine);
                currentTrackLayers.push(mainLine);

                if (typeof L.polylineDecorator !== "undefined") {
                    var decorator = L.polylineDecorator(mainLine, {
                        patterns: [
                            {
                                offset: '10%',
                                repeat: '18%',
                                symbol: L.Symbol.arrowHead({
                                    pixelSize: 6,
                                    headAngle: 45,
                                    pathOptions: {
                                        color: p.arrow,
                                        fillColor: p.arrow,
                                        fillOpacity: 1,
                                        weight: 1
                                    }
                                })
                            }
                        ]
                    }).addTo(map);

                    currentTrackDecorators.push(decorator);
                }
            });

            if (allPoints.length >= 2) {
                var start = allPoints[0];
                var end = allPoints[allPoints.length - 1];

                var startMarker = L.marker(start, { icon: createEndpointIcon() }).addTo(map);
                startMarker.bindTooltip("START", {
                    permanent: false,
                    direction: 'right',
                    className: 'point-label'
                });

                var endMarker = L.marker(end, { icon: createEndpointIcon() }).addTo(map);
                endMarker.bindTooltip("END", {
                    permanent: false,
                    direction: 'right',
                    className: 'point-label'
                });

                currentEndpointMarkers.push(startMarker);
                currentEndpointMarkers.push(endMarker);
            }
        }

        function setActiveSatelliteName(satName) {
            updateInfoPanel(satName);
        }

        function setTrack(satName, segments) {
            satName = satName || "Satellite";

            updateInfoPanel(satName);

            currentTrackSegments = segments;

            clearCurrentTrack();
            clearSatelliteMarker();

            draw2DTrackSegments(currentTrackSegments);
            rebuildGlobeTrackCache();

            markGlobeDirty();
            renderGlobe(true);
        }

        function setSatellite(satName, lat, lon, rxActive, txActive) {
            satName = satName || "Satellite";

            updateInfoPanel(satName);

            satelliteLat = lat;
            satelliteLon = lon;

            if (map !== null) {
                var icon = createSatelliteIcon();

                if (satelliteMarker) {
                    satelliteMarker.setLatLng([lat, lon]);
                    satelliteMarker.setIcon(icon);
                    satelliteMarker.setTooltipContent(satName);
                } else {
                    satelliteMarker = L.marker([lat, lon], {
                        icon: icon,
                        title: satName
                    }).addTo(map);

                    satelliteMarker.bindTooltip(satName, {
                        permanent: true,
                        direction: 'top',
                        className: 'sat-map-label',
                        offset: [0, -12]
                    });
                }
            }

            markGlobeDirty();
            renderGlobe(true);
        }

        function renderGroundStation2D() {
            if (map === null || gsLat === null || gsLon === null) {
                return;
            }

            var p = getPalette();

            if (gsMarker) {
                try { map.removeLayer(gsMarker); } catch(e) {}
            }

            gsMarker = L.circleMarker([gsLat, gsLon], {
                radius: 5,
                color: p.gsBorder,
                fillColor: p.gsFill,
                weight: 2,
                fillOpacity: 1.0
            }).addTo(map);

            gsMarker.bindPopup("<b>Ground Station</b>");
        }

        function setGroundStation(lat, lon) {
            gsLat = lat;
            gsLon = lon;

            renderGroundStation2D();

            markGlobeDirty();
            renderGlobe(true);

            if (map !== null && currentBaseMode !== "3d") {
                map.setView([lat, lon], 4);
            }
        }

        function redrawCurrent2DObjects() {
            if (map === null) {
                return;
            }

            if (currentTrackSegments) {
                draw2DTrackSegments(currentTrackSegments);
            }

            if (satelliteLat !== null && satelliteLon !== null && satelliteMarker) {
                satelliteMarker.setIcon(createSatelliteIcon());
            }

            renderGroundStation2D();
        }

        /* -------------------- CANVAS 3D GLOBE -------------------- */

        var globeCanvas = document.getElementById("globeCanvas");
        var globeCtx = globeCanvas.getContext("2d");

        var globeRotLon = 0.0;
        var globeRotLat = -0.20;
        var globeZoom = 1.0;

        var isDraggingGlobe = false;
        var lastMouseX = 0;
        var lastMouseY = 0;

        var globeTrackCache = [];
        var animationIndex = 0.0;
        var animationSpeed = 0.020;

        var globeNeedsRender = true;
        var lastGlobeFrameTime = 0;
        var globeFrameIntervalMs = 33;

        var canvasCssW = 0;
        var canvasCssH = 0;

        function resizeGlobeCanvas() {
            var rect = globeContainer.getBoundingClientRect();
            var dpr = window.devicePixelRatio || 1;

            var cssW = Math.max(1, Math.floor(rect.width));
            var cssH = Math.max(1, Math.floor(rect.height));

            if (cssW === canvasCssW && cssH === canvasCssH) {
                return;
            }

            canvasCssW = cssW;
            canvasCssH = cssH;

            globeCanvas.width = Math.max(1, Math.floor(cssW * dpr));
            globeCanvas.height = Math.max(1, Math.floor(cssH * dpr));

            globeCanvas.style.width = cssW + "px";
            globeCanvas.style.height = cssH + "px";

            globeCtx.setTransform(dpr, 0, 0, dpr, 0, 0);

            globeNeedsRender = true;
        }

        function degToRad(v) {
            return v * Math.PI / 180.0;
        }

        function latLonToVector(lat, lon) {
            var latR = degToRad(lat);
            var lonR = degToRad(lon);

            return {
                x: Math.cos(latR) * Math.sin(lonR),
                y: Math.sin(latR),
                z: Math.cos(latR) * Math.cos(lonR)
            };
        }

        function rotateVector(v) {
            var cosY = Math.cos(globeRotLon);
            var sinY = Math.sin(globeRotLon);

            var x1 = v.x * cosY + v.z * sinY;
            var z1 = -v.x * sinY + v.z * cosY;
            var y1 = v.y;

            var cosX = Math.cos(globeRotLat);
            var sinX = Math.sin(globeRotLat);

            var y2 = y1 * cosX - z1 * sinX;
            var z2 = y1 * sinX + z1 * cosX;

            return {
                x: x1,
                y: y2,
                z: z2
            };
        }

        function projectLatLon(lat, lon, altitude) {
            var rect = globeContainer.getBoundingClientRect();
            var w = rect.width;
            var h = rect.height;

            var radius = Math.min(w, h) * 0.34 * globeZoom;
            var cx = w / 2.0;
            var cy = h / 2.0;

            var v = latLonToVector(lat, lon);
            var r = 1.0 + (altitude || 0.0);

            v.x *= r;
            v.y *= r;
            v.z *= r;

            var rv = rotateVector(v);

            return {
                x: cx + rv.x * radius,
                y: cy - rv.y * radius,
                z: rv.z,
                radius: radius,
                cx: cx,
                cy: cy
            };
        }

        function drawProjectedLine(points, color, width, alpha, drawBackSide) {
            if (!points || points.length < 2) {
                return;
            }

            globeCtx.save();
            globeCtx.strokeStyle = color;
            globeCtx.lineWidth = width;
            globeCtx.globalAlpha = alpha;
            globeCtx.beginPath();

            var drawing = false;

            for (var i = 0; i < points.length; i++) {
                var p = projectLatLon(points[i][0], points[i][1], points[i][2] || 0.0);

                if (!drawBackSide && p.z < -0.08) {
                    drawing = false;
                    continue;
                }

                if (!drawing) {
                    globeCtx.moveTo(p.x, p.y);
                    drawing = true;
                } else {
                    globeCtx.lineTo(p.x, p.y);
                }
            }

            globeCtx.stroke();
            globeCtx.restore();
        }

        function drawGlobeGrid() {
            var p = getPalette();

            for (var lat = -60; lat <= 60; lat += 30) {
                var pts = [];

                for (var lon = -180; lon <= 180; lon += 4) {
                    pts.push([lat, lon, 0.002]);
                }

                drawProjectedLine(pts, p.earthGrid, 1, 0.65, false);
            }

            for (var lon2 = -180; lon2 < 180; lon2 += 30) {
                var pts2 = [];

                for (var lat2 = -90; lat2 <= 90; lat2 += 4) {
                    pts2.push([lat2, lon2, 0.002]);
                }

                drawProjectedLine(pts2, p.earthGrid, 1, 0.55, false);
            }

            var equator = [];

            for (var lon3 = -180; lon3 <= 180; lon3 += 3) {
                equator.push([0, lon3, 0.003]);
            }

            drawProjectedLine(equator, p.earthGrid, 1.4, 0.85, false);
        }

        function drawSimpleLandMasses() {
            var p = getPalette();

            var landLines = [
                [[70,-165,0.004],[60,-130,0.004],[48,-110,0.004],[35,-100,0.004],[20,-95,0.004],[8,-80,0.004],[-15,-70,0.004],[-45,-65,0.004]],
                [[72,-20,0.004],[55,5,0.004],[45,20,0.004],[30,35,0.004],[10,45,0.004],[-20,30,0.004],[-35,20,0.004]],
                [[65,45,0.004],[50,70,0.004],[35,90,0.004],[20,105,0.004],[5,115,0.004],[-10,125,0.004]],
                [[30,10,0.004],[10,20,0.004],[-10,25,0.004],[-30,20,0.004],[-35,10,0.004]],
                [[-10,110,0.004],[-25,125,0.004],[-38,145,0.004],[-30,155,0.004]]
            ];

            for (var i = 0; i < landLines.length; i++) {
                drawProjectedLine(landLines[i], p.land, 4, 0.45, false);
            }
        }

        function rebuildGlobeTrackCache() {
            globeTrackCache = [];

            if (!currentTrackSegments) {
                return;
            }

            currentTrackSegments.forEach(function(seg) {
                if (!seg || seg.length < 2) {
                    return;
                }

                seg.forEach(function(pt) {
                    globeTrackCache.push([pt[0], pt[1], 0.080]);
                });
            });

            animationIndex = 0.0;
            markGlobeDirty();
        }

        function drawGlobeTrack() {
            if (!globeTrackCache || globeTrackCache.length < 2) {
                return;
            }

            var p = getPalette();

            // Faint back-side orbit. This prevents the red path from looking broken or too far apart.
            drawProjectedLine(globeTrackCache, p.path, 1.2, 0.22, true);

            // Clear front-side orbit outline.
            drawProjectedLine(globeTrackCache, p.pathOutline, 4, 0.90, false);

            // Clear front-side red orbit.
            drawProjectedLine(globeTrackCache, p.path, 2, 1.00, false);
        }

        function drawGlobeMarker(lat, lon, color, border, size, label) {
            var pos = projectLatLon(lat, lon, 0.13);

            if (pos.z < -0.08) {
                return;
            }

            globeCtx.save();

            globeCtx.beginPath();
            globeCtx.arc(pos.x, pos.y, size, 0, Math.PI * 2);
            globeCtx.fillStyle = color;
            globeCtx.fill();

            globeCtx.lineWidth = 2;
            globeCtx.strokeStyle = border;
            globeCtx.stroke();

            if (label) {
                globeCtx.font = "bold 10px Segoe UI";
                globeCtx.fillStyle = getPalette().text;
                globeCtx.fillText(label, pos.x + size + 5, pos.y + 3);
            }

            globeCtx.restore();
        }

        function getAnimatedSatellitePoint() {
            if (satelliteLat !== null && satelliteLon !== null) {
                return [satelliteLat, satelliteLon];
            }

            if (!globeTrackCache || globeTrackCache.length < 2) {
                return null;
            }

            animationIndex += animationSpeed;

            if (animationIndex >= globeTrackCache.length - 1) {
                animationIndex = 0.0;
            }

            var i = Math.floor(animationIndex);
            var f = animationIndex - i;

            var a = globeTrackCache[i];
            var b = globeTrackCache[i + 1];

            return [
                a[0] + (b[0] - a[0]) * f,
                a[1] + (b[1] - a[1]) * f
            ];
        }

        function renderGlobe(forceRender) {
            if (currentBaseMode !== "3d") {
                return;
            }

            resizeGlobeCanvas();

            if (!forceRender && !globeNeedsRender) {
                return;
            }

            globeNeedsRender = false;

            var rect = globeContainer.getBoundingClientRect();
            var w = rect.width;
            var h = rect.height;
            var p = getPalette();

            globeCtx.clearRect(0, 0, w, h);
            globeCtx.fillStyle = p.globeBg;
            globeCtx.fillRect(0, 0, w, h);

            var radius = Math.min(w, h) * 0.34 * globeZoom;
            var cx = w / 2.0;
            var cy = h / 2.0;

            globeCtx.save();

            var gradient = globeCtx.createRadialGradient(
                cx - radius * 0.35,
                cy - radius * 0.45,
                radius * 0.1,
                cx,
                cy,
                radius
            );

            if (currentSoftwareTheme === "light") {
                gradient.addColorStop(0, "#d7f0ff");
                gradient.addColorStop(1, p.earthFill);
            } else {
                gradient.addColorStop(0, "#2d7595");
                gradient.addColorStop(1, p.earthFill);
            }

            globeCtx.beginPath();
            globeCtx.arc(cx, cy, radius, 0, Math.PI * 2);
            globeCtx.fillStyle = gradient;
            globeCtx.fill();

            globeCtx.lineWidth = 2;
            globeCtx.strokeStyle = p.earthStroke;
            globeCtx.stroke();

            globeCtx.beginPath();
            globeCtx.arc(cx, cy, radius, 0, Math.PI * 2);
            globeCtx.clip();

            drawSimpleLandMasses();
            drawGlobeGrid();
            drawGlobeTrack();

            if (gsLat !== null && gsLon !== null) {
                drawGlobeMarker(gsLat, gsLon, p.gsFill, p.gsBorder, 5, "GS");
            }

            var satPoint = getAnimatedSatellitePoint();

            if (satPoint) {
                drawGlobeMarker(satPoint[0], satPoint[1], p.satAccent, "#ffffff", 6, "SAT");
            }

            globeCtx.restore();

            globeCtx.save();
            globeCtx.font = "bold 12px Segoe UI";
            globeCtx.fillStyle = p.text;
            globeCtx.fillText("3D SATELLITE ORBIT MODEL", 14, 22);
            globeCtx.font = "10px Segoe UI";
            globeCtx.fillText(activeSatelliteName, 14, 38);
            globeCtx.restore();
        }

        globeContainer.addEventListener("mousedown", function(e) {
            isDraggingGlobe = true;
            lastMouseX = e.clientX;
            lastMouseY = e.clientY;
        });

        window.addEventListener("mouseup", function() {
            isDraggingGlobe = false;
        });

        window.addEventListener("mousemove", function(e) {
            if (!isDraggingGlobe || currentBaseMode !== "3d") {
                return;
            }

            var dx = e.clientX - lastMouseX;
            var dy = e.clientY - lastMouseY;

            lastMouseX = e.clientX;
            lastMouseY = e.clientY;

            globeRotLon += dx * 0.006;
            globeRotLat += dy * 0.006;

            globeRotLat = Math.max(-1.35, Math.min(1.35, globeRotLat));

            markGlobeDirty();
        });

        globeContainer.addEventListener("wheel", function(e) {
            if (currentBaseMode !== "3d") {
                return;
            }

            e.preventDefault();

            globeZoom -= e.deltaY * 0.001;
            globeZoom = Math.max(0.65, Math.min(1.55, globeZoom));

            markGlobeDirty();
        });

        window.addEventListener("resize", function() {
            if (map !== null) {
                map.invalidateSize();
            }

            resizeGlobeCanvas();
            markGlobeDirty();
            renderGlobe(true);
        });

        function globeAnimationLoop(timestamp) {
            if (currentBaseMode === "3d") {
                if (!lastGlobeFrameTime || timestamp - lastGlobeFrameTime >= globeFrameIntervalMs) {
                    lastGlobeFrameTime = timestamp;
                    globeNeedsRender = true;
                    renderGlobe(false);
                }
            }

            requestAnimationFrame(globeAnimationLoop);
        }

        initLeafletMap();
        setBaseLayer("street");
        setSoftwareTheme("dark");
        resizeGlobeCanvas();
        rebuildGlobeTrackCache();
        globeAnimationLoop();
      </script>
    </body>
    </html>
    """

    def __init__(self, title: str = "NAST Ground Station - Map"):
        super().__init__()

        self.setWindowTitle(title)
        self.resize(1200, 800)

        self.view = QtWebEngineWidgets.QWebEngineView()
        self.setCentralWidget(self.view)

        self._page_ready = False
        self._pending_js = []
        self._current_satellite_name = "Satellite"
        self._theme = "dark"

        self.view.page().loadFinished.connect(self._on_load_finished)
        self.view.setHtml(self.HTML_TEMPLATE)

    def _run_js(self, js: str):
        if self._page_ready:
            self.view.page().runJavaScript(js)
        else:
            self._pending_js.append(js)

    def _on_load_finished(self, ok: bool):
        self._page_ready = ok

        if self._page_ready:
            self.view.page().runJavaScript(
                f"setSoftwareTheme({json.dumps(self._theme)});"
            )

        while self._pending_js:
            js = self._pending_js.pop(0)
            self.view.page().runJavaScript(js)

    def set_theme(self, theme_name: str):
        theme_name = "light" if str(theme_name).lower() == "light" else "dark"
        self._theme = theme_name
        self._run_js(f"setSoftwareTheme({json.dumps(theme_name)});")

    def refresh_theme_from_app(self):
        app = QtWidgets.QApplication.instance()

        if app is None:
            self.set_theme("dark")
            return

        theme_name = str(app.property("theme_name") or "dark").lower()
        self.set_theme(theme_name)

    def set_satellite_name(self, sat_name: str):
        if not sat_name:
            sat_name = "Satellite"

        self._current_satellite_name = str(sat_name).strip() or "Satellite"
        safe_name = json.dumps(self._current_satellite_name)
        self._run_js(f"setActiveSatelliteName({safe_name});")

    def set_track(self, points_or_name, points_list=None):
        if isinstance(points_or_name, str):
            sat_name = points_or_name.strip() or "Satellite"
            points = points_list
        else:
            sat_name = self._current_satellite_name
            points = points_or_name

        if not points:
            return

        self._current_satellite_name = sat_name

        segs = []
        cur = [points[0]]

        for a, b in zip(points, points[1:]):
            lon1 = float(a[1])
            lon2 = float(b[1])
            raw = lon2 - lon1

            if raw > 180 or raw < -180:
                segs.append(cur)
                cur = [b]
            else:
                cur.append(b)

        if cur:
            segs.append(cur)

        js_segments = []

        for seg in segs:
            js_seg = []

            for lat, lon in seg:
                js_seg.append([float(lat), float(lon)])

            js_segments.append(js_seg)

        safe_name = json.dumps(sat_name)
        safe_segments = json.dumps(js_segments)

        self._run_js(f"setTrack({safe_name}, {safe_segments});")

    def set_ground_station(self, lat: float, lon: float):
        self._run_js(f"setGroundStation({float(lat)}, {float(lon)});")

    def set_satellite(self, arg1, arg2, arg3=None, rx_active=True, tx_active=False):
        if isinstance(arg1, str):
            sat_name = arg1.strip() or "Satellite"
            lat = arg2
            lon = arg3
        else:
            sat_name = self._current_satellite_name
            lat = arg1
            lon = arg2

            if arg3 is not None:
                rx_active = arg3

        self._current_satellite_name = sat_name

        safe_name = json.dumps(sat_name)
        js_rx = "true" if rx_active else "false"
        js_tx = "true" if tx_active else "false"

        self._run_js(
            f"setSatellite({safe_name}, {float(lat)}, {float(lon)}, {js_rx}, {js_tx});"
        )