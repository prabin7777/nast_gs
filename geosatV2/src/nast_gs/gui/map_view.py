from PyQt6 import QtWidgets, QtWebEngineWidgets, QtCore
import json


class MapWindow(QtWidgets.QMainWindow):
    """
    Stable optimized map_view.py

    Keeps same UI:
    - Street
    - Satellite
    - 3D Model

    No added buttons.
    No Fast 2D.
    No GS territory circle.

    Performance changes:
    - Removed heavy polyline arrow decorator.
    - Reduced track points before sending to JavaScript.
    - Leaflet animations disabled.
    - Track lines are non-interactive.
    - 3D animation runs only in 3D mode.
    - Map recenters only once after ground station is set.
    """

    HTML_TEMPLATE = r"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="utf-8" />
      <meta name="viewport" content="width=device-width, initial-scale=1.0">

      <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
      <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>

      <style>
        html, body {
            width: 100%;
            height: 100%;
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

        #map {
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            z-index: 1;
            background: #dfe7ef;
        }

        #globeContainer {
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            z-index: 2;
            display: none;
            background: #050505;
            overflow: hidden;
        }

        body.theme-light #globeContainer {
            background: #e8eef4;
        }

        #globeCanvas {
            width: 100%;
            height: 100%;
            display: block;
        }

        #mapFallback {
            display: none;
            position: absolute;
            left: 12px;
            bottom: 12px;
            z-index: 100;
            padding: 7px 9px;
            font-size: 11px;
            background: #ffffff;
            color: #111111;
            border: 1px solid #bbbbbb;
            max-width: 520px;
        }

        #modePanel {
            position: absolute;
            right: 10px;
            top: 10px;
            z-index: 90;
            display: flex;
            flex-direction: column;
            gap: 3px;
            padding: 4px;
            border-radius: 7px;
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
            border-radius: 7px;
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

        body.theme-dark #modePanel button.active,
        body.theme-light #modePanel button.active {
            background: #ADD8E6;
            color: #111111;
            border: 1px solid #6CA6C1;
        }

        body.theme-dark #modePanel button.active:hover,
        body.theme-light #modePanel button.active:hover {
            background: #BFEAF7;
            color: #111111;
            border: 1px solid #5C9BB8;
        }

        body.theme-dark #modePanel button.active:active,
        body.theme-light #modePanel button.active:active {
            background: #9CCFE0;
            color: #111111;
            border: 1px solid #4F8DAA;
        }

        #satInfoBox {
            position: absolute;
            left: 12px;
            top: 10px;
            z-index: 80;
            min-width: 132px;
            max-width: 210px;
            padding: 6px 8px;
            border-radius: 7px;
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

        #globeHint {
            position: absolute;
            left: 10px;
            bottom: 8px;
            z-index: 20;
            padding: 4px 6px;
            font-size: 10px;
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


        .leaflet-bar,
        .leaflet-control-zoom {
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
            background: transparent !important;
        }

        .leaflet-control-zoom a {
            margin: 0 0 3px 0 !important;
        }

        .leaflet-control-zoom a:last-child {
            margin-bottom: 0 !important;
        }

        .leaflet-control-zoom {
            border: none !important;
            outline: none !important;
            box-shadow: none !important;
            background: transparent !important;
            border-radius: 0 !important;
        }

        .leaflet-bottom.leaflet-left {
            left: 8px !important;
            bottom: 18px !important;
        }

        .leaflet-bottom.leaflet-left .leaflet-control {
            margin-left: 0 !important;
            margin-bottom: 0 !important;
        }

        .leaflet-control-zoom a {
            width: 24px !important;
            height: 24px !important;
            line-height: 24px !important;
            font-size: 16px !important;
            font-weight: bold;
            border-radius: 5px !important;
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
            border-radius: 5px !important;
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

        .sat-map-label {
            border-radius: 5px !important;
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

        .street-tile {
            filter: saturate(0.95) contrast(0.98);
        }

        @media (max-width: 760px) {
            #modePanel {
                right: 6px;
                top: 6px;
                gap: 2px;
                padding: 3px;
            }

            #modePanel button {
                width: 76px;
                height: 21px;
                font-size: 9px;
                padding: 0 5px;
            }

            #satInfoBox {
                left: 8px;
                top: 8px;
                min-width: 118px;
                max-width: 170px;
                padding: 4px 6px;
            }

            .sat-info-title {
                font-size: 8px;
            }

            .sat-info-name {
                font-size: 10px;
            }
        }
      </style>
    </head>

    <body class="theme-dark">
      <div id="map">
        <div id="mapFallback">Map is loading...</div>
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
        window.onerror = function(message, source, lineno, colno, error) {
            var fb = document.getElementById("mapFallback");
            if (fb) {
                fb.style.display = "block";
                fb.innerText = "Map JavaScript error: " + message + " at line " + lineno;
            }
            return false;
        };

        var currentSoftwareTheme = "dark";
        var currentBaseMode = "street";

        var map = null;
        var streetLayer = null;
        var satelliteLayer = null;

        var activeSatelliteName = "Satellite";

        var currentTrackSegments = null;
        var currentTrackLayers = [];
        var currentEndpointMarkers = [];

        var satelliteMarker = null;
        var satelliteLat = null;
        var satelliteLon = null;

        var gsMarker = null;
        var gsLat = null;
        var gsLon = null;

        var mapUserMoved = false;
        var firstGroundStationSet = true;

        var streetBtn = document.getElementById("streetBtn");
        var satelliteBtn = document.getElementById("satelliteBtn");
        var globeBtn = document.getElementById("globeBtn");

        var mapDiv = document.getElementById("map");
        var globeContainer = document.getElementById("globeContainer");
        var mapFallback = document.getElementById("mapFallback");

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
        var globeAnimationRunning = false;

        var canvasCssW = 0;
        var canvasCssH = 0;

        function showFallback(text) {
            mapFallback.style.display = "block";
            mapFallback.innerText = text;
        }

        function hideFallback() {
            mapFallback.style.display = "none";
        }

        function initLeafletMap() {
            if (map !== null) {
                return true;
            }

            if (typeof L === "undefined") {
                showFallback("Leaflet did not load. Check internet connection or firewall.");
                return false;
            }

            streetLayer = L.tileLayer(
                "https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
                {
                    maxZoom: 19,
                    className: "street-tile",
                    attribution: "&copy; OpenStreetMap",
                    updateWhenIdle: true,
                    updateWhenZooming: false,
                    keepBuffer: 1,
                    detectRetina: false
                }
            );

            satelliteLayer = L.tileLayer(
                "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
                {
                    maxZoom: 19,
                    attribution: "Tiles &copy; Esri",
                    updateWhenIdle: true,
                    updateWhenZooming: false,
                    keepBuffer: 1,
                    detectRetina: false
                }
            );

            map = L.map("map", {
                center: [20, 0],
                zoom: 2,
                layers: [streetLayer],
                zoomControl: false,
                worldCopyJump: true,
                preferCanvas: true,
                zoomAnimation: false,
                fadeAnimation: false,
                markerZoomAnimation: false,
                inertia: false,
                wheelPxPerZoomLevel: 120
            });

            L.control.zoom({
                position: "bottomleft"
            }).addTo(map);

            map.on("dragstart zoomstart", function() {
                mapUserMoved = true;
            });

            hideFallback();
            redrawCurrent2DObjects();

            return true;
        }

        function getPalette() {
            if (currentSoftwareTheme === "light") {
                return {
                    path: "#d00000",
                    pathOutline: "#ffffff",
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
                    land: "#e8e6dd",
                    text: "#111111"
                };
            }

            return {
                path: "#ff3030",
                pathOutline: "#ffffff",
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
                land: "#2c6377",
                text: "#ffffff"
            };
        }

        function updateInfoPanel(satName) {
            activeSatelliteName = satName || "Satellite";
            document.getElementById("activeSatelliteName").innerText = activeSatelliteName;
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
                for (var i = 0; i < currentTrackLayers.length; i++) {
                    try {
                        map.removeLayer(currentTrackLayers[i]);
                    } catch(e) {}
                }

                for (var j = 0; j < currentEndpointMarkers.length; j++) {
                    try {
                        map.removeLayer(currentEndpointMarkers[j]);
                    } catch(e) {}
                }
            }

            currentTrackLayers = [];
            currentEndpointMarkers = [];
        }

        function clearSatelliteMarker() {
            if (map !== null && satelliteMarker) {
                try {
                    map.removeLayer(satelliteMarker);
                } catch(e) {}
            }

            satelliteMarker = null;
            satelliteLat = null;
            satelliteLon = null;
        }

        function show2DMap() {
            mapDiv.style.display = "block";
            globeContainer.style.display = "none";
            stopGlobeAnimation();

            initLeafletMap();
            forceResponsiveResize();
        }

        function show3DGlobe() {
            mapDiv.style.display = "none";
            globeContainer.style.display = "block";

            forceResponsiveResize();
            startGlobeAnimation();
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

            document.body.classList.remove("theme-dark");
            document.body.classList.remove("theme-light");
            document.body.classList.add("theme-" + currentSoftwareTheme);

            redrawCurrent2DObjects();
            markGlobeDirty();
            renderGlobe(true);
        }

        function createSatelliteIcon() {
            var p = getPalette();

            var html = "";
            html += '<svg width="26" height="26" viewBox="0 0 26 26" xmlns="http://www.w3.org/2000/svg">';
            html += '<rect x="9" y="9" width="8" height="8" fill="' + p.satBody + '" stroke="' + p.satFill + '" stroke-width="1"/>';
            html += '<rect x="2" y="10" width="5" height="6" fill="' + p.satFill + '" stroke="' + p.satBody + '" stroke-width="1"/>';
            html += '<rect x="19" y="10" width="5" height="6" fill="' + p.satFill + '" stroke="' + p.satBody + '" stroke-width="1"/>';
            html += '<line x1="7" y1="13" x2="9" y2="13" stroke="' + p.satFill + '" stroke-width="1"/>';
            html += '<line x1="17" y1="13" x2="19" y2="13" stroke="' + p.satFill + '" stroke-width="1"/>';
            html += '<circle cx="13" cy="13" r="1.5" fill="' + p.satAccent + '"/>';
            html += '</svg>';

            return L.divIcon({
                className: "custom-sat-icon",
                html: html,
                iconSize: [26, 26],
                iconAnchor: [13, 13]
            });
        }

        function createEndpointIcon() {
            var p = getPalette();

            var html = "";
            html += '<div style="';
            html += 'width:8px;';
            html += 'height:8px;';
            html += 'background:' + p.endpointFill + ';';
            html += 'border:2px solid ' + p.endpointBorder + ';';
            html += 'border-radius:50%;';
            html += '"></div>';

            return L.divIcon({
                className: "endpoint-icon",
                html: html,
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

            for (var i = 0; i < segments.length; i++) {
                var seg = segments[i];

                if (!seg || seg.length < 2) {
                    continue;
                }

                for (var k = 0; k < seg.length; k++) {
                    allPoints.push(seg[k]);
                }

                var outlineLine = L.polyline(seg, {
                    color: p.pathOutline,
                    weight: 4,
                    opacity: 0.95,
                    lineCap: "round",
                    lineJoin: "round",
                    interactive: false,
                    bubblingMouseEvents: false
                }).addTo(map);

                var mainLine = L.polyline(seg, {
                    color: p.path,
                    weight: 2.2,
                    opacity: 1.0,
                    lineCap: "round",
                    lineJoin: "round",
                    interactive: false,
                    bubblingMouseEvents: false
                }).addTo(map);

                currentTrackLayers.push(outlineLine);
                currentTrackLayers.push(mainLine);
            }

            if (allPoints.length >= 2) {
                var start = allPoints[0];
                var end = allPoints[allPoints.length - 1];

                var startMarker = L.marker(start, {
                    icon: createEndpointIcon(),
                    interactive: false,
                    keyboard: false
                }).addTo(map);

                var endMarker = L.marker(end, {
                    icon: createEndpointIcon(),
                    interactive: false,
                    keyboard: false
                }).addTo(map);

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
                        title: satName,
                        interactive: false,
                        keyboard: false
                    }).addTo(map);

                    satelliteMarker.bindTooltip(satName, {
                        permanent: true,
                        direction: "top",
                        className: "sat-map-label",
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
                try {
                    map.removeLayer(gsMarker);
                } catch(e) {}
            }

            gsMarker = L.circleMarker([gsLat, gsLon], {
                radius: 5,
                color: p.gsBorder,
                fillColor: p.gsFill,
                weight: 2,
                fillOpacity: 1.0,
                interactive: true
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
                if (firstGroundStationSet && !mapUserMoved) {
                    map.setView([lat, lon], 4, { animate: false });
                    firstGroundStationSet = false;
                }
            }
        }

        function redrawCurrent2DObjects() {
            if (map === null) {
                return;
            }

            if (currentTrackSegments) {
                draw2DTrackSegments(currentTrackSegments);
            }

            if (satelliteLat !== null && satelliteLon !== null) {
                setSatellite(activeSatelliteName, satelliteLat, satelliteLon, true, false);
            }

            renderGroundStation2D();
        }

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
                z: rv.z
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

                for (var lon = -180; lon <= 180; lon += 6) {
                    pts.push([lat, lon, 0.002]);
                }

                drawProjectedLine(pts, p.earthGrid, 1, 0.65, false);
            }

            for (var lon2 = -180; lon2 < 180; lon2 += 30) {
                var pts2 = [];

                for (var lat2 = -90; lat2 <= 90; lat2 += 6) {
                    pts2.push([lat2, lon2, 0.002]);
                }

                drawProjectedLine(pts2, p.earthGrid, 1, 0.55, false);
            }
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

            for (var i = 0; i < currentTrackSegments.length; i++) {
                var seg = currentTrackSegments[i];

                if (!seg || seg.length < 2) {
                    continue;
                }

                for (var j = 0; j < seg.length; j++) {
                    globeTrackCache.push([seg[j][0], seg[j][1], 0.080]);
                }
            }

            animationIndex = 0.0;
            markGlobeDirty();
        }

        function drawGlobeTrack() {
            if (!globeTrackCache || globeTrackCache.length < 2) {
                return;
            }

            var p = getPalette();

            drawProjectedLine(globeTrackCache, p.path, 1.2, 0.22, true);
            drawProjectedLine(globeTrackCache, p.pathOutline, 4, 0.90, false);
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
            globeCtx.fillStyle = p.text;
            globeCtx.textAlign = "right";
            globeCtx.textBaseline = "bottom";

            globeCtx.font = "bold 12px Segoe UI";
            globeCtx.fillText(
                "3D SATELLITE ORBIT MODEL",
                globeCanvas.width - 14,
                globeCanvas.height - 30
            );

            globeCtx.font = "10px Segoe UI";
            globeCtx.fillText(
                activeSatelliteName,
                globeCanvas.width - 14,
                globeCanvas.height - 14
            );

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

        var responsiveResizeTimer = null;

        function responsiveResizeNow() {
            try {
                if (map !== null) {
                    map.invalidateSize(false);
                }
            } catch(e) {}

            try {
                resizeGlobeCanvas();
                markGlobeDirty();
                renderGlobe(true);
            } catch(e) {}
        }

        function forceResponsiveResize() {
            responsiveResizeNow();

            if (responsiveResizeTimer !== null) {
                clearTimeout(responsiveResizeTimer);
            }

            responsiveResizeTimer = setTimeout(function() {
                responsiveResizeNow();
            }, 90);

            setTimeout(function() {
                responsiveResizeNow();
            }, 260);

            setTimeout(function() {
                responsiveResizeNow();
            }, 650);
        }

        window.addEventListener("resize", forceResponsiveResize);
        window.addEventListener("orientationchange", forceResponsiveResize);
        document.addEventListener("visibilitychange", forceResponsiveResize);

        if (window.ResizeObserver) {
            try {
                var responsiveObserver = new ResizeObserver(function() {
                    forceResponsiveResize();
                });

                responsiveObserver.observe(document.body);
                responsiveObserver.observe(mapDiv);
                responsiveObserver.observe(globeContainer);
            } catch(e) {}
        }

        function globeAnimationLoop(timestamp) {
            if (!globeAnimationRunning) {
                return;
            }

            if (currentBaseMode !== "3d") {
                globeAnimationRunning = false;
                return;
            }

            if (!timestamp) {
                timestamp = performance.now();
            }

            if (!lastGlobeFrameTime || timestamp - lastGlobeFrameTime >= globeFrameIntervalMs) {
                lastGlobeFrameTime = timestamp;
                globeNeedsRender = true;
                renderGlobe(false);
            }

            requestAnimationFrame(globeAnimationLoop);
        }

        function startGlobeAnimation() {
            if (globeAnimationRunning) {
                return;
            }

            globeAnimationRunning = true;
            lastGlobeFrameTime = 0;
            requestAnimationFrame(globeAnimationLoop);
        }

        function stopGlobeAnimation() {
            globeAnimationRunning = false;
        }

        setButtons();
        initLeafletMap();
        setBaseLayer("street");
        setSoftwareTheme("dark");
        resizeGlobeCanvas();
        rebuildGlobeTrackCache();
        stopGlobeAnimation();
        forceResponsiveResize();
        setTimeout(forceResponsiveResize, 500);
        setTimeout(forceResponsiveResize, 1200);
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

        self._resize_refresh_timer = QtCore.QTimer(self)
        self._resize_refresh_timer.setSingleShot(True)
        self._resize_refresh_timer.setInterval(120)
        self._resize_refresh_timer.timeout.connect(self._force_responsive_resize)

        self.view.installEventFilter(self)
        self.view.page().loadFinished.connect(self._on_load_finished)
        self.view.setHtml(self.HTML_TEMPLATE)

    def eventFilter(self, obj, event):
        if obj is self.view and event.type() in (
            QtCore.QEvent.Type.Resize,
            QtCore.QEvent.Type.Show,
            QtCore.QEvent.Type.Move,
            QtCore.QEvent.Type.LayoutRequest,
            QtCore.QEvent.Type.PolishRequest,
        ):
            self._schedule_responsive_resize()

        return super().eventFilter(obj, event)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._schedule_responsive_resize()

    def showEvent(self, event):
        super().showEvent(event)
        self._schedule_responsive_resize(250)

    def moveEvent(self, event):
        super().moveEvent(event)
        self._schedule_responsive_resize(250)

    def _schedule_responsive_resize(self, delay_ms: int = 120):
        try:
            self._resize_refresh_timer.start(max(30, int(delay_ms)))
        except Exception:
            pass

    def _force_responsive_resize(self):
        self._run_js("forceResponsiveResize();")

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

        self._schedule_responsive_resize(200)

    def set_theme(self, theme_name: str):
        theme_name = "light" if str(theme_name).lower() == "light" else "dark"
        self._theme = theme_name
        self._run_js(f"setSoftwareTheme({json.dumps(theme_name)});")
        self._schedule_responsive_resize(120)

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

    def _reduce_points(self, points, max_points: int = 360):
        try:
            points = list(points or [])
        except Exception:
            return []

        cleaned = []

        for p in points:
            try:
                lat = float(p[0])
                lon = float(p[1])
                cleaned.append((lat, lon))
            except Exception:
                pass

        if len(cleaned) <= max_points:
            return cleaned

        reduced = []
        total = len(cleaned)

        for i in range(max_points):
            idx = int(round(i * (total - 1) / max(1, max_points - 1)))
            reduced.append(cleaned[idx])

        return reduced

    def set_track(self, points_or_name, points_list=None):
        if isinstance(points_or_name, str):
            sat_name = points_or_name.strip() or "Satellite"
            points = points_list
        else:
            sat_name = self._current_satellite_name
            points = points_or_name

        points = self._reduce_points(points, max_points=360)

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
                if len(cur) >= 2:
                    segs.append(cur)
                cur = [b]
            else:
                cur.append(b)

        if len(cur) >= 2:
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
        self._schedule_responsive_resize(120)

    def set_ground_station(self, lat: float, lon: float):
        self._run_js(f"setGroundStation({float(lat)}, {float(lon)});")
        self._schedule_responsive_resize(120)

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
        self._schedule_responsive_resize(120)