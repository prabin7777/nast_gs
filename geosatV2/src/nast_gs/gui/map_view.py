from PyQt6 import QtWidgets, QtWebEngineWidgets, QtWebEngineCore, QtCore
import base64
import json
import os
import sys
from pathlib import Path


_MAP_PROFILE = None


def software_render_enabled() -> bool:
    """True when the launcher put the app in software-rendering safe mode."""
    return str(os.environ.get("NAST_GS_SOFTWARE_RENDER", "")).strip().lower() in ("1", "true", "yes", "on")


_EARTH_TEXTURE_FILE = "earth_bluemarble_4096.jpg"
_EARTH_TEXTURE_JS = None


def _earth_texture_js():
    """JS call that hands the bundled NASA Blue Marble image to the globe."""
    global _EARTH_TEXTURE_JS

    if _EARTH_TEXTURE_JS is not None:
        return _EARTH_TEXTURE_JS

    candidates = [Path(__file__).resolve().parent.parent / "assets" / _EARTH_TEXTURE_FILE]
    if hasattr(sys, "_MEIPASS"):
        candidates.insert(0, Path(sys._MEIPASS) / "nast_gs" / "assets" / _EARTH_TEXTURE_FILE)

    _EARTH_TEXTURE_JS = ""
    for path in candidates:
        try:
            data = base64.b64encode(path.read_bytes()).decode("ascii")
            _EARTH_TEXTURE_JS = f'setEarthTexture("data:image/jpeg;base64,{data}");'
            break
        except Exception:
            continue

    return _EARTH_TEXTURE_JS


def _map_profile():
    """Shared persistent web profile so map tiles and Leaflet are cached on disk.

    The default QtWebEngine profile is off-the-record (memory only), which meant
    every launch re-downloaded Leaflet and every tile, and zooming back to an
    area always waited on the network. The cache is capped to stay small.
    """
    global _MAP_PROFILE

    if _MAP_PROFILE is not None:
        return _MAP_PROFILE

    try:
        base = QtCore.QStandardPaths.writableLocation(
            QtCore.QStandardPaths.StandardLocation.AppLocalDataLocation
        ) or os.path.join(os.path.expanduser("~"), ".nast_gs")
        root = os.path.join(base, "nast_gs_map")
        os.makedirs(root, exist_ok=True)

        profile = QtWebEngineCore.QWebEngineProfile("nast_gs_map", QtWidgets.QApplication.instance())
        profile.setPersistentStoragePath(os.path.join(root, "storage"))
        profile.setCachePath(os.path.join(root, "cache"))
        profile.setHttpCacheType(QtWebEngineCore.QWebEngineProfile.HttpCacheType.DiskHttpCache)
        profile.setHttpCacheMaximumSize(150 * 1024 * 1024)
        _MAP_PROFILE = profile
    except Exception:
        _MAP_PROFILE = None

    return _MAP_PROFILE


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
      <meta name="referrer" content="no-referrer">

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

        #globeCanvas,
        #globeGL {
            position: absolute;
            left: 0;
            top: 0;
            width: 100%;
            height: 100%;
            display: block;
        }

        #globeGL {
            z-index: 0;
        }

        #globeCanvas {
            z-index: 1;
        }

        #globeFollowBtn {
            position: absolute;
            left: 10px;
            bottom: 34px;
            z-index: 21;
            height: 23px;
            padding: 0 9px;
            border-radius: 7px;
            font-size: 10px;
            font-weight: 600;
            cursor: pointer;
        }

        body.theme-dark #globeFollowBtn {
            background: #3a3a3a;
            color: #ffffff;
            border: 1px solid #5a5a5a;
        }

        body.theme-light #globeFollowBtn {
            background: #f3f3f3;
            color: #111111;
            border: 1px solid #cfcfcf;
        }

        #globeFollowBtn.active {
            background: #ADD8E6 !important;
            color: #111111 !important;
            border: 1px solid #6CA6C1 !important;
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
        <canvas id="globeGL"></canvas>
        <canvas id="globeCanvas"></canvas>
        <button id="globeFollowBtn" title="Keep the satellite in the centre of the globe">Follow satellite</button>
        <div id="globeHint">3D Earth: drag to rotate, wheel to zoom, double-click to centre on the satellite</div>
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
        var satelliteIconCache = null;
        var satelliteIconTheme = "";
        var satelliteMarkerName = "";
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
        var globeZoomTarget = 1.0;
        var GLOBE_ZOOM_MIN = 0.65;
        var GLOBE_ZOOM_MAX = 3.2;

        // Spin inertia after a drag, and eased "fly to" for centring.
        var globeVelLon = 0.0;
        var globeVelLat = 0.0;
        var globeFlyTarget = null;
        var globeFollowSat = false;

        var isDraggingGlobe = false;
        var lastMouseX = 0;
        var lastMouseY = 0;

        var globeTrackCache = [];
        var animationIndex = 0.0;
        var animationSpeed = 0.020;

        var globeNeedsRender = true;
        var lastGlobeFrameTime = 0;
        var globeFrameIntervalMs = (typeof window.NAST_SMOOTH_ZOOM === "undefined" || window.NAST_SMOOTH_ZOOM) ? 16 : 33;
        var globeAnimationRunning = false;

        var canvasCssW = 0;
        var canvasCssH = 0;

        // Real Earth model texture for 3D mode.
        // It is embedded directly, so the 3D globe does not need a network download.
        var earthTextureDataUrl = 'data:image/png;base64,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';
        var earthTextureImage = new Image();
        var earthTextureReady = false;
        var earthTextureSampleCanvas = document.createElement("canvas");
        var earthTextureSampleCtx = earthTextureSampleCanvas.getContext("2d", { willReadFrequently: true });
        var earthTexturePixels = null;
        var earthTextureWidth = 0;
        var earthTextureHeight = 0;

        var earthSphereCacheCanvas = document.createElement("canvas");
        var earthSphereCacheCtx = earthSphereCacheCanvas.getContext("2d");
        var earthSphereCacheKey = "";

        // Performance cache:
        // The Earth, grid, track, and ground-station marker do not change every animation frame.
        // They are drawn once into this static canvas, then reused while only the satellite marker moves.
        var globeStaticLayerCanvas = document.createElement("canvas");
        var globeStaticLayerCtx = globeStaticLayerCanvas.getContext("2d");
        var globeStaticLayerKey = "";
        var globeTrackRevision = 0;
        var globeSceneRevision = 0;
        var globeLastDragTime = 0;

        earthTextureImage.onload = function() {
            // The CPU fallback samples at most 2048 px wide; the GPU path uses the full image.
            earthTextureWidth = Math.min(2048, earthTextureImage.width);
            earthTextureHeight = Math.max(1, Math.round(earthTextureImage.height * earthTextureWidth / earthTextureImage.width));

            earthTextureSampleCanvas.width = earthTextureWidth;
            earthTextureSampleCanvas.height = earthTextureHeight;
            earthTextureSampleCtx.drawImage(earthTextureImage, 0, 0, earthTextureWidth, earthTextureHeight);

            try {
                earthTexturePixels = earthTextureSampleCtx.getImageData(
                    0,
                    0,
                    earthTextureWidth,
                    earthTextureHeight
                ).data;

                earthTextureReady = true;
                uploadEarthTextureGL();
                earthSphereCacheKey = "";
                markGlobeDirty();
                renderGlobe(true);
            } catch(e) {
                earthTextureReady = false;
            }
        };

        earthTextureImage.src = earthTextureDataUrl;

        // Called from Python with the bundled high-resolution NASA Blue Marble
        // image. The small built-in texture above is shown until it arrives.
        function setEarthTexture(dataUrl) {
            if (!dataUrl) {
                return;
            }
            earthTextureImage.src = dataUrl;
        }

        // ------------------------------------------------------------------
        // GPU globe (WebGL). The Earth is drawn per pixel by a fragment shader:
        // smooth texture filtering, real day/night from the current sun
        // position, ocean sun-glint, atmosphere glow and stars. The 2D canvas
        // on top still draws the grid, track, ground station and satellite.
        // Falls back to the old canvas renderer when WebGL is unavailable.
        // ------------------------------------------------------------------
        var glCanvas = document.getElementById("globeGL");
        var gl = null;
        var glProg = null;
        var glTex = null;
        var glReady = false;
        var glTexReady = false;
        var glDerivatives = false;
        var glLoc = {};
        var glLastKey = "";
        var glScale = (typeof window.NAST_SMOOTH_ZOOM === "undefined" || window.NAST_SMOOTH_ZOOM) ? 1.0 : 0.6;
        var sunEcef = [1.0, 0.0, 0.0];
        var sunUpdatedAt = 0;

        function computeSunEcef(date) {
            // Low-precision solar position (good to a fraction of a degree),
            // returned in the same earth-fixed frame as latLonToVector().
            var d = date.getTime() / 86400000.0 - 10957.5;  // days since J2000.0
            var g = (357.529 + 0.98560028 * d) * Math.PI / 180.0;
            var q = 280.459 + 0.98564736 * d;
            var L = (q + 1.915 * Math.sin(g) + 0.020 * Math.sin(2.0 * g)) * Math.PI / 180.0;
            var e = (23.439 - 0.00000036 * d) * Math.PI / 180.0;
            var ra = Math.atan2(Math.cos(e) * Math.sin(L), Math.cos(L));
            var dec = Math.asin(Math.sin(e) * Math.sin(L));
            var gmstDeg = (280.46061837 + 360.98564736629 * d) % 360.0;
            var lon = ra * 180.0 / Math.PI - gmstDeg;
            lon = ((lon + 540.0) % 360.0) - 180.0;
            var v = latLonToVector(dec * 180.0 / Math.PI, lon);
            return [v.x, v.y, v.z];
        }

        function updateSun(force) {
            var now = Date.now();
            if (force || now - sunUpdatedAt > 30000) {
                sunEcef = computeSunEcef(new Date(now));
                sunUpdatedAt = now;
                return true;
            }
            return false;
        }

        var GLOBE_VS = "attribute vec2 aPos; void main() { gl_Position = vec4(aPos, 0.0, 1.0); }";

        function globeFragmentSource(withDerivatives) {
            return (withDerivatives ? "#extension GL_OES_standard_derivatives : enable\n" : "") + [
                "#ifdef GL_FRAGMENT_PRECISION_HIGH",
                "precision highp float;",
                "#else",
                "precision mediump float;",
                "#endif",
                "uniform vec2 uCenter;",
                "uniform float uRadius;",
                "uniform mat3 uInv;",
                "uniform mat3 uRot;",
                "uniform vec3 uSun;",
                "uniform sampler2D uTex;",
                "uniform float uHasTex;",
                "uniform vec3 uBg;",
                "uniform float uDark;",
                "const float PI = 3.14159265;",
                "const vec3 ATM = vec3(0.42, 0.66, 1.0);",
                "float hash(vec2 p) { return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453); }",
                "void main() {",
                "  vec2 p = (gl_FragCoord.xy - uCenter) / uRadius;",
                "  float r = length(p);",
                "  vec3 sunV = uRot * uSun;",
                "  vec3 outside = uBg;",
                "  if (uDark > 0.5) {",
                "    vec2 cell = floor(gl_FragCoord.xy / 2.0);",
                "    float h = hash(cell);",
                "    if (h > 0.9982) { outside += vec3(0.35 + 0.55 * hash(cell + 7.0)); }",
                "  }",
                "  float glow = clamp(1.0 - (r - 1.0) / 0.11, 0.0, 1.0);",
                "  glow = glow * glow * glow;",
                "  float facing = 0.35 + 0.65 * clamp(dot(normalize(p + 1e-5), normalize(sunV.xy + 1e-5)) * 0.5 + 0.5, 0.0, 1.0);",
                "  outside = mix(outside, ATM, glow * 0.7 * facing);",
                "  if (r > 1.0) { gl_FragColor = vec4(outside, 1.0); return; }",
                "  float z = sqrt(max(0.0, 1.0 - r * r));",
                "  vec3 n = vec3(p, z);",
                "  vec3 o = uInv * n;",
                "  float lat = asin(clamp(o.y, -1.0, 1.0));",
                "  float lon = atan(o.x, o.z);",
                "  float u = lon / (2.0 * PI) + 0.5;",
                "  float v = 0.5 - lat / PI;",
                "  vec2 uv = vec2(u, v);",
                withDerivatives
                    ? "  vec2 uvB = vec2(fract(u + 0.5) - 0.5, v); if (fwidth(uvB.x) < fwidth(uv.x)) { uv = uvB; }"
                    : "",
                "  vec3 tex = uHasTex > 0.5 ? texture2D(uTex, uv).rgb : vec3(0.18, 0.36, 0.55);",
                "  float sd = dot(o, uSun);",
                "  float day = smoothstep(-0.10, 0.12, sd);",
                "  vec3 dayCol = tex * (0.50 + 0.70 * clamp(sd, 0.0, 1.0)) * (0.82 + 0.18 * z);",
                "  vec3 nightCol = tex * vec3(0.16, 0.19, 0.30) + vec3(0.006, 0.010, 0.028);",
                "  vec3 col = mix(nightCol, dayCol, day);",
                "  float twilight = smoothstep(-0.10, 0.0, sd) * (1.0 - smoothstep(0.0, 0.14, sd));",
                "  col += vec3(0.16, 0.07, 0.03) * twilight * 0.3;",
                "  float water = clamp((tex.b - max(tex.r, tex.g)) * 4.0, 0.0, 1.0);",
                "  vec3 hv = normalize(sunV + vec3(0.0, 0.0, 1.0));",
                "  float spec = pow(max(dot(n, hv), 0.0), 70.0) * water * day;",
                "  col += vec3(1.0, 0.93, 0.80) * spec * 0.55;",
                "  float rim = pow(1.0 - z, 2.4);",
                "  col = mix(col, ATM, rim * 0.6 * (0.25 + 0.75 * day));",
                "  float edge = 1.0 - smoothstep(1.0 - 1.5 / uRadius, 1.0, r);",
                "  gl_FragColor = vec4(mix(outside, col, edge), 1.0);",
                "}"
            ].join("\n");
        }

        function compileShader(type, src) {
            var sh = gl.createShader(type);
            gl.shaderSource(sh, src);
            gl.compileShader(sh);
            if (!gl.getShaderParameter(sh, gl.COMPILE_STATUS)) {
                var log = gl.getShaderInfoLog(sh);
                gl.deleteShader(sh);
                throw new Error("globe shader: " + log);
            }
            return sh;
        }

        function initGlobeGL() {
            if (glReady || gl === "failed") {
                return glReady;
            }

            try {
                gl = glCanvas.getContext("webgl", { antialias: false, alpha: false, depth: false, stencil: false, preserveDrawingBuffer: false })
                    || glCanvas.getContext("experimental-webgl");

                if (!gl) {
                    gl = "failed";
                    return false;
                }

                glDerivatives = !!gl.getExtension("OES_standard_derivatives");

                var prog = gl.createProgram();
                gl.attachShader(prog, compileShader(gl.VERTEX_SHADER, GLOBE_VS));
                gl.attachShader(prog, compileShader(gl.FRAGMENT_SHADER, globeFragmentSource(glDerivatives)));
                gl.linkProgram(prog);

                if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) {
                    throw new Error("globe link: " + gl.getProgramInfoLog(prog));
                }

                glProg = prog;
                gl.useProgram(prog);

                var buf = gl.createBuffer();
                gl.bindBuffer(gl.ARRAY_BUFFER, buf);
                gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
                var aPos = gl.getAttribLocation(prog, "aPos");
                gl.enableVertexAttribArray(aPos);
                gl.vertexAttribPointer(aPos, 2, gl.FLOAT, false, 0, 0);

                ["uCenter", "uRadius", "uInv", "uRot", "uSun", "uTex", "uHasTex", "uBg", "uDark"].forEach(function(name) {
                    glLoc[name] = gl.getUniformLocation(prog, name);
                });

                glCanvas.addEventListener("webglcontextlost", function(ev) {
                    ev.preventDefault();
                    glReady = false;
                    glTexReady = false;
                    gl = null;
                    globeStaticLayerKey = "";
                    markGlobeDirty();
                }, false);

                glCanvas.addEventListener("webglcontextrestored", function() {
                    initGlobeGL();
                    uploadEarthTextureGL();
                    globeStaticLayerKey = "";
                    markGlobeDirty();
                }, false);

                glReady = true;
                uploadEarthTextureGL();
            } catch (err) {
                glReady = false;
                gl = "failed";
                try { console.warn(String(err)); } catch (e2) {}
            }

            return glReady;
        }

        function uploadEarthTextureGL() {
            if (!glReady || !earthTextureImage.complete || !earthTextureImage.naturalWidth) {
                return;
            }

            try {
                if (glTex) {
                    gl.deleteTexture(glTex);
                    glTex = null;
                }

                // Use the full image if the GPU supports its size, else the 2048 px copy.
                var source = earthTextureImage;
                var w = earthTextureImage.naturalWidth;
                var h = earthTextureImage.naturalHeight;
                var maxTex = gl.getParameter(gl.MAX_TEXTURE_SIZE) || 2048;

                if (w > maxTex || h > maxTex) {
                    source = earthTextureSampleCanvas;
                    w = earthTextureSampleCanvas.width;
                    h = earthTextureSampleCanvas.height;
                }

                glTex = gl.createTexture();
                gl.bindTexture(gl.TEXTURE_2D, glTex);
                gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
                gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, gl.RGB, gl.UNSIGNED_BYTE, source);

                var pot = (w & (w - 1)) === 0 && (h & (h - 1)) === 0;

                if (pot) {
                    gl.generateMipmap(gl.TEXTURE_2D);
                    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
                    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, glDerivatives ? gl.LINEAR_MIPMAP_LINEAR : gl.LINEAR);
                } else {
                    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
                    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
                }

                gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
                gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);

                var aniso = gl.getExtension("EXT_texture_filter_anisotropic");
                if (aniso && pot) {
                    gl.texParameterf(gl.TEXTURE_2D, aniso.TEXTURE_MAX_ANISOTROPY_EXT, 4);
                }

                glTexReady = true;
                glLastKey = "";
                markGlobeDirty();
            } catch (err) {
                glTexReady = false;
            }
        }

        function resizeGlobeGL(cssW, cssH) {
            var dpr = (window.devicePixelRatio || 1) * glScale;
            glCanvas.width = Math.max(1, Math.floor(cssW * dpr));
            glCanvas.height = Math.max(1, Math.floor(cssH * dpr));
            glCanvas.style.width = cssW + "px";
            glCanvas.style.height = cssH + "px";
            glLastKey = "";
        }

        function hexToRgb01(hex) {
            var v = parseInt(String(hex).replace("#", ""), 16);
            return [((v >> 16) & 255) / 255.0, ((v >> 8) & 255) / 255.0, (v & 255) / 255.0];
        }

        function drawGlobeGL(cx, cy, radius, w, h) {
            if (!glReady) {
                return false;
            }

            var sunChanged = updateSun(false);
            var key = [glCanvas.width, glCanvas.height, Math.round(radius * 100), Math.round(globeRotLon * 100000),
                Math.round(globeRotLat * 100000), currentSoftwareTheme, glTexReady, sunUpdatedAt].join(":");

            if (key === glLastKey && !sunChanged) {
                return true;  // nothing changed: keep the last frame on screen
            }

            glLastKey = key;

            var sx = glCanvas.width / Math.max(1, w);
            var sy = glCanvas.height / Math.max(1, h);

            var cY = Math.cos(globeRotLon), sY = Math.sin(globeRotLon);
            var cX = Math.cos(globeRotLat), sX = Math.sin(globeRotLat);

            // rotateVector(): R = Rx(lat) * Ry(lon). Uniform matrices are column-major.
            var r00 = cY,       r01 = 0.0, r02 = sY;
            var r10 = sX * sY,  r11 = cX,  r12 = -sX * cY;
            var r20 = -cX * sY, r21 = sX,  r22 = cX * cY;

            var rot = [r00, r10, r20, r01, r11, r21, r02, r12, r22];
            var inv = [r00, r01, r02, r10, r11, r12, r20, r21, r22];

            var bg = hexToRgb01(getPalette().globeBg);

            gl.viewport(0, 0, glCanvas.width, glCanvas.height);
            gl.useProgram(glProg);
            gl.uniform2f(glLoc.uCenter, cx * sx, (h - cy) * sy);
            gl.uniform1f(glLoc.uRadius, radius * sx);
            gl.uniformMatrix3fv(glLoc.uRot, false, new Float32Array(rot));
            gl.uniformMatrix3fv(glLoc.uInv, false, new Float32Array(inv));
            gl.uniform3f(glLoc.uSun, sunEcef[0], sunEcef[1], sunEcef[2]);
            gl.uniform1f(glLoc.uHasTex, glTexReady ? 1.0 : 0.0);
            gl.uniform3f(glLoc.uBg, bg[0], bg[1], bg[2]);
            gl.uniform1f(glLoc.uDark, currentSoftwareTheme === "dark" ? 1.0 : 0.0);

            if (glTexReady) {
                gl.activeTexture(gl.TEXTURE0);
                gl.bindTexture(gl.TEXTURE_2D, glTex);
                gl.uniform1i(glLoc.uTex, 0);
            }

            gl.drawArrays(gl.TRIANGLES, 0, 3);
            return true;
        }

        function wrapAngle(a) {
            while (a > Math.PI) { a -= 2.0 * Math.PI; }
            while (a < -Math.PI) { a += 2.0 * Math.PI; }
            return a;
        }

        function flyGlobeTo(lat, lon) {
            globeFlyTarget = {
                lon: -degToRad(lon),
                lat: Math.max(-1.35, Math.min(1.35, degToRad(lat)))
            };
            globeVelLon = 0.0;
            globeVelLat = 0.0;
        }

        function currentFocusPoint() {
            var sp = (satelliteLat !== null && satelliteLon !== null) ? [satelliteLat, satelliteLon] : null;
            if (!sp && globeTrackCache && globeTrackCache.length > 1) {
                var i = Math.floor(animationIndex) % globeTrackCache.length;
                sp = [globeTrackCache[i][0], globeTrackCache[i][1]];
            }
            if (!sp && gsLat !== null && gsLon !== null) {
                sp = [gsLat, gsLon];
            }
            return sp;
        }

        // Called every animation frame in 3D mode: eased zoom, inertia,
        // fly-to and satellite follow. Returns true if the view moved.
        function stepGlobeMotion() {
            var moved = false;

            if (Math.abs(globeZoomTarget - globeZoom) > 0.0005) {
                globeZoom += (globeZoomTarget - globeZoom) * 0.22;
                moved = true;
            } else if (globeZoom !== globeZoomTarget) {
                globeZoom = globeZoomTarget;
                moved = true;
            }

            if (globeFollowSat && !isDraggingGlobe) {
                var fp = currentFocusPoint();
                if (fp) {
                    flyGlobeTo(fp[0], fp[1]);
                }
            }

            if (globeFlyTarget && !isDraggingGlobe) {
                var dLon = wrapAngle(globeFlyTarget.lon - globeRotLon);
                var dLat = globeFlyTarget.lat - globeRotLat;
                if (Math.abs(dLon) < 0.0004 && Math.abs(dLat) < 0.0004) {
                    globeRotLon = globeFlyTarget.lon;
                    globeRotLat = globeFlyTarget.lat;
                    if (!globeFollowSat) {
                        globeFlyTarget = null;
                    }
                } else {
                    globeRotLon += dLon * 0.12;
                    globeRotLat += dLat * 0.12;
                }
                moved = true;
            } else if (!isDraggingGlobe && (Math.abs(globeVelLon) > 0.00005 || Math.abs(globeVelLat) > 0.00005)) {
                globeRotLon += globeVelLon;
                globeRotLat = Math.max(-1.35, Math.min(1.35, globeRotLat + globeVelLat));
                globeVelLon *= 0.93;
                globeVelLat *= 0.93;
                moved = true;
            }

            if (moved) {
                globeLastDragTime = performance.now();
                globeStaticLayerKey = "";
                globeNeedsRender = true;
            }

            return moved;
        }

        function showFallback(text) {
            mapFallback.style.display = "block";
            mapFallback.innerText = text;
        }

        function hideFallback() {
            mapFallback.style.display = "none";
        }

        // Set by Python: false when the app runs in software-rendering safe mode,
        // where CSS zoom animation costs more CPU than it saves.
        var smoothZoom = (typeof window.NAST_SMOOTH_ZOOM === "undefined") ? true : !!window.NAST_SMOOTH_ZOOM;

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
                    keepBuffer: 2,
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
                    keepBuffer: 2,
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
                zoomAnimation: smoothZoom,
                fadeAnimation: false,
                markerZoomAnimation: smoothZoom,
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

        function clearEarthModelCache() {
            earthSphereCacheKey = "";
            globeStaticLayerKey = "";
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

            if (initGlobeGL()) {
                canvasCssW = 0;  // force both canvases to resize together
                updateSun(true);
            }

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

            if (currentBaseMode === "3d") {
                renderGlobe(true);
            }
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

            if (currentBaseMode === "3d") {
                renderGlobe(true);
            }
        }

        function setSatellite(satName, lat, lon, rxActive, txActive) {
            satName = satName || "Satellite";

            updateInfoPanel(satName);

            satelliteLat = lat;
            satelliteLon = lon;

            if (map !== null) {
                var iconChanged = false;

                if (satelliteIconCache === null || satelliteIconTheme !== currentSoftwareTheme) {
                    satelliteIconCache = createSatelliteIcon();
                    satelliteIconTheme = currentSoftwareTheme;
                    iconChanged = true;
                }

                var icon = satelliteIconCache;

                if (satelliteMarker) {
                    satelliteMarker.setLatLng([lat, lon]);

                    if (iconChanged) {
                        satelliteMarker.setIcon(icon);
                    }

                    if (satelliteMarkerName !== satName) {
                        satelliteMarker.setTooltipContent(satName);
                        satelliteMarkerName = satName;
                    }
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
                    satelliteMarkerName = satName;
                }
            }

            markGlobeDirty();

            if (currentBaseMode === "3d") {
                renderGlobe(true);
            }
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
            globeSceneRevision += 1;
            globeStaticLayerKey = "";

            renderGroundStation2D();

            markGlobeDirty();

            if (currentBaseMode === "3d") {
                renderGlobe(true);
            }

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
            clearEarthModelCache();

            globeCanvas.width = Math.max(1, Math.floor(cssW * dpr));
            globeCanvas.height = Math.max(1, Math.floor(cssH * dpr));

            globeCanvas.style.width = cssW + "px";
            globeCanvas.style.height = cssH + "px";

            if (glReady) {
                resizeGlobeGL(cssW, cssH);
            }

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

                drawProjectedLine(pts, p.earthGrid, 1, glReady ? 0.28 : 0.65, false);
            }

            for (var lon2 = -180; lon2 < 180; lon2 += 30) {
                var pts2 = [];

                for (var lat2 = -90; lat2 <= 90; lat2 += 6) {
                    pts2.push([lat2, lon2, 0.002]);
                }

                drawProjectedLine(pts2, p.earthGrid, 1, glReady ? 0.24 : 0.55, false);
            }
        }


        function sampleEarthTexture(lon, lat) {
            if (!earthTextureReady || !earthTexturePixels) {
                return [120, 150, 100, 255];
            }

            var u = (lon + 180.0) / 360.0;
            var v = (90.0 - lat) / 180.0;

            u = u - Math.floor(u);
            v = Math.max(0.0, Math.min(1.0, v));

            var x = Math.floor(u * (earthTextureWidth - 1));
            var y = Math.floor(v * (earthTextureHeight - 1));
            var idx = (y * earthTextureWidth + x) * 4;

            return [
                earthTexturePixels[idx],
                earthTexturePixels[idx + 1],
                earthTexturePixels[idx + 2],
                earthTexturePixels[idx + 3]
            ];
        }

        function inverseRotateVector(rv) {
            var cosX = Math.cos(globeRotLat);
            var sinX = Math.sin(globeRotLat);

            // Inverse of rotate around X.
            var y1 = rv.y * cosX + rv.z * sinX;
            var z1 = -rv.y * sinX + rv.z * cosX;
            var x1 = rv.x;

            var cosY = Math.cos(globeRotLon);
            var sinY = Math.sin(globeRotLon);

            // Inverse of rotate around Y.
            var x0 = x1 * cosY - z1 * sinY;
            var z0 = x1 * sinY + z1 * cosY;
            var y0 = y1;

            return {
                x: x0,
                y: y0,
                z: z0
            };
        }

        function renderEarthTextureCache(size, p) {
            if (!earthTextureReady) {
                return false;
            }

            earthSphereCacheCanvas.width = size;
            earthSphereCacheCanvas.height = size;

            var imgData = earthSphereCacheCtx.createImageData(size, size);
            var data = imgData.data;
            var radius = size / 2.0;
            var cx = radius;
            var cy = radius;

            for (var py = 0; py < size; py++) {
                for (var px = 0; px < size; px++) {
                    var nx = (px + 0.5 - cx) / radius;
                    var ny = (py + 0.5 - cy) / radius;
                    var rr = nx * nx + ny * ny;
                    var idx = (py * size + px) * 4;

                    if (rr > 1.0) {
                        data[idx + 3] = 0;
                        continue;
                    }

                    var rz = Math.sqrt(Math.max(0.0, 1.0 - rr));

                    var original = inverseRotateVector({
                        x: nx,
                        y: -ny,
                        z: rz
                    });

                    var lat = Math.asin(Math.max(-1.0, Math.min(1.0, original.y))) * 180.0 / Math.PI;
                    var lon = Math.atan2(original.x, original.z) * 180.0 / Math.PI;

                    var tex = sampleEarthTexture(lon, lat);

                    // Directional light from upper-left-front.
                    var light = 0.56 + 0.44 * Math.max(
                        0.0,
                        (nx * -0.32) + (-ny * -0.48) + (rz * 0.82)
                    );

                    // Soft limb darkening makes the sphere look 3D.
                    var limb = 0.72 + 0.28 * rz;
                    var shade = light * limb;

                    if (currentSoftwareTheme === "dark") {
                        shade *= 0.86;
                    }

                    data[idx] = Math.max(0, Math.min(255, Math.floor(tex[0] * shade)));
                    data[idx + 1] = Math.max(0, Math.min(255, Math.floor(tex[1] * shade)));
                    data[idx + 2] = Math.max(0, Math.min(255, Math.floor(tex[2] * shade)));
                    data[idx + 3] = 255;
                }
            }

            earthSphereCacheCtx.putImageData(imgData, 0, 0);
            return true;
        }

        function drawRealEarthModel(cx, cy, radius, p) {
            if (!earthTextureReady) {
                drawSimpleLandMasses();
                return;
            }

            var now = performance.now();

            // Adaptive render size:
            // - while dragging/zooming, render lower-cost Earth texture for smooth movement
            // - after interaction stops, automatically redraw a sharper cached Earth
            var interactionActive = isDraggingGlobe || (now - globeLastDragTime < 350);
            var maxTextureSize = interactionActive ? 260 : 380;
            var minTextureSize = interactionActive ? 140 : 180;
            // Size from the un-zoomed radius so wheel zoom only rescales the cached
            // texture instead of re-projecting every pixel on each wheel tick.
            var baseRadius = radius / Math.max(0.01, globeZoom);
            var size = Math.max(minTextureSize, Math.min(maxTextureSize, Math.floor(baseRadius * 1.9)));
            var key = [
                size,
                Math.round(globeRotLon * 10000),
                Math.round(globeRotLat * 10000),
                currentSoftwareTheme
            ].join(":");

            if (earthSphereCacheKey !== key) {
                if (renderEarthTextureCache(size, p)) {
                    earthSphereCacheKey = key;
                }
            }

            globeCtx.drawImage(
                earthSphereCacheCanvas,
                cx - radius,
                cy - radius,
                radius * 2,
                radius * 2
            );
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
            globeTrackRevision += 1;
            globeStaticLayerKey = "";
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

        function _drawGlobeStaticLayer(w, h, cx, cy, radius, p) {
            globeStaticLayerCanvas.width = Math.max(1, Math.floor(w));
            globeStaticLayerCanvas.height = Math.max(1, Math.floor(h));

            var oldCtx = globeCtx;
            globeCtx = globeStaticLayerCtx;

            globeCtx.clearRect(0, 0, w, h);

            if (glReady) {
                // Earth, background and atmosphere come from the GPU layer;
                // this transparent layer only carries grid, track and GS marker.
                globeCtx.save();
                globeCtx.beginPath();
                globeCtx.arc(cx, cy, radius * 1.2, 0, Math.PI * 2);
                globeCtx.clip();
                drawGlobeGrid();
                drawGlobeTrack();

                if (gsLat !== null && gsLon !== null) {
                    drawGlobeMarker(gsLat, gsLon, p.gsFill, p.gsBorder, 5, "GS");
                }

                globeCtx.restore();
                globeCtx = oldCtx;
                return;
            }

            globeCtx.fillStyle = p.globeBg;
            globeCtx.fillRect(0, 0, w, h);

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

            globeCtx.save();
            globeCtx.beginPath();
            globeCtx.arc(cx, cy, radius, 0, Math.PI * 2);
            globeCtx.clip();

            drawRealEarthModel(cx, cy, radius, p);
            drawGlobeGrid();
            drawGlobeTrack();

            if (gsLat !== null && gsLon !== null) {
                drawGlobeMarker(gsLat, gsLon, p.gsFill, p.gsBorder, 5, "GS");
            }

            globeCtx.restore();
            globeCtx = oldCtx;
        }

        function _staticGlobeKey(w, h, radius) {
            return [
                Math.round(w),
                Math.round(h),
                Math.round(radius),
                Math.round(globeRotLon * 10000),
                Math.round(globeRotLat * 10000),
                Math.round(globeZoom * 1000),
                currentSoftwareTheme,
                globeTrackRevision,
                globeSceneRevision,
                gsLat === null ? "no-gs-lat" : Math.round(gsLat * 10000),
                gsLon === null ? "no-gs-lon" : Math.round(gsLon * 10000)
            ].join(":");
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

            var radius = Math.min(w, h) * 0.34 * globeZoom;
            var cx = w / 2.0;
            var cy = h / 2.0;

            if (glReady) {
                drawGlobeGL(cx, cy, radius, w, h);
            }

            var staticKey = _staticGlobeKey(w, h, radius);

            if (globeStaticLayerKey !== staticKey) {
                _drawGlobeStaticLayer(w, h, cx, cy, radius, p);
                globeStaticLayerKey = staticKey;
            }

            // Fast path: copy cached static layer, then draw only the moving satellite marker.
            globeCtx.clearRect(0, 0, w, h);
            globeCtx.drawImage(globeStaticLayerCanvas, 0, 0, w, h);

            globeCtx.save();
            globeCtx.beginPath();
            globeCtx.arc(cx, cy, radius, 0, Math.PI * 2);
            globeCtx.clip();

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
                "3D EARTH ORBIT MODEL",
                w - 14,
                h - 30
            );

            globeCtx.font = "10px Segoe UI";
            globeCtx.fillText(
                activeSatelliteName,
                w - 14,
                h - 14
            );

            globeCtx.restore();
        }

        var globeFollowBtn = document.getElementById("globeFollowBtn");

        function setGlobeFollow(on) {
            globeFollowSat = !!on;
            globeFollowBtn.classList.toggle("active", globeFollowSat);
            if (globeFollowSat) {
                var fp = currentFocusPoint();
                if (fp) { flyGlobeTo(fp[0], fp[1]); }
            } else {
                globeFlyTarget = null;
            }
        }

        globeFollowBtn.addEventListener("mousedown", function(e) { e.stopPropagation(); });
        globeFollowBtn.addEventListener("click", function(e) {
            e.stopPropagation();
            setGlobeFollow(!globeFollowSat);
        });

        globeContainer.addEventListener("dblclick", function(e) {
            if (currentBaseMode !== "3d") { return; }
            var fp = currentFocusPoint();
            if (fp) { flyGlobeTo(fp[0], fp[1]); }
        });

        var globeDragSamples = [];

        globeContainer.addEventListener("mousedown", function(e) {
            if (globeFollowSat) { setGlobeFollow(false); }
            globeFlyTarget = null;
            globeVelLon = 0.0;
            globeVelLat = 0.0;
            globeDragSamples = [];
            isDraggingGlobe = true;
            globeLastDragTime = performance.now();
            globeStaticLayerKey = "";
            lastMouseX = e.clientX;
            lastMouseY = e.clientY;
        });

        var globeSharpenTimer = null;

        function scheduleGlobeSharpen() {
            if (globeSharpenTimer !== null) {
                clearTimeout(globeSharpenTimer);
            }

            globeSharpenTimer = setTimeout(function() {
                globeSharpenTimer = null;
                globeStaticLayerKey = "";
                markGlobeDirty();
                renderGlobe(true);
            }, 380);
        }

        window.addEventListener("mouseup", function() {
            if (!isDraggingGlobe) {
                return;
            }

            isDraggingGlobe = false;
            globeLastDragTime = performance.now();
            globeStaticLayerKey = "";

            // Inertia: keep spinning with the speed of the last ~80 ms of drag.
            var now = performance.now();
            var recent = globeDragSamples.filter(function(sm) { return now - sm.t < 80; });
            if (recent.length >= 2) {
                var dt = Math.max(8, recent[recent.length - 1].t - recent[0].t);
                var frame = 1000.0 / 60.0;
                var sumLon = 0, sumLat = 0;
                for (var k = 1; k < recent.length; k++) { sumLon += recent[k].dLon; sumLat += recent[k].dLat; }
                globeVelLon = Math.max(-0.08, Math.min(0.08, sumLon / dt * frame));
                globeVelLat = Math.max(-0.05, Math.min(0.05, sumLat / dt * frame));
            }

            markGlobeDirty();
            scheduleGlobeSharpen();
        });

        window.addEventListener("mousemove", function(e) {
            if (!isDraggingGlobe || currentBaseMode !== "3d") {
                return;
            }

            var dx = e.clientX - lastMouseX;
            var dy = e.clientY - lastMouseY;

            lastMouseX = e.clientX;
            lastMouseY = e.clientY;

            // Drag speed scales with zoom so the surface follows the cursor.
            var dragK = 0.006 / Math.max(0.65, globeZoom);
            globeRotLon += dx * dragK;
            globeRotLat += dy * dragK;
            globeDragSamples.push({ t: performance.now(), dLon: dx * dragK, dLat: dy * dragK });
            if (globeDragSamples.length > 12) { globeDragSamples.shift(); }

            globeRotLat = Math.max(-1.35, Math.min(1.35, globeRotLat));
            globeLastDragTime = performance.now();
            globeStaticLayerKey = "";

            markGlobeDirty();
            renderGlobe(false);
        });

        globeContainer.addEventListener("wheel", function(e) {
            if (currentBaseMode !== "3d") {
                return;
            }

            e.preventDefault();

            // Eased, multiplicative zoom: each wheel notch scales the same amount.
            var factor = Math.exp(-e.deltaY * 0.0012);
            // The CPU fallback renderer keeps the old, lighter zoom range.
            var zoomMax = glReady ? GLOBE_ZOOM_MAX : 1.55;
            globeZoomTarget = Math.max(GLOBE_ZOOM_MIN, Math.min(zoomMax, globeZoomTarget * factor));
            globeLastDragTime = performance.now();
            markGlobeDirty();
            scheduleGlobeSharpen();
        }, { passive: false });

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

        var responsiveResizeFrame = null;

        function forceResponsiveResize() {
            // Coalesce bursts (ResizeObserver, Qt resize events) into one resize on
            // the next frame plus one settle pass after layout has finished.
            if (responsiveResizeFrame === null) {
                responsiveResizeFrame = requestAnimationFrame(function() {
                    responsiveResizeFrame = null;
                    responsiveResizeNow();
                });
            }

            if (responsiveResizeTimer !== null) {
                clearTimeout(responsiveResizeTimer);
            }

            responsiveResizeTimer = setTimeout(function() {
                responsiveResizeTimer = null;
                responsiveResizeNow();
            }, 300);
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
                stepGlobeMotion();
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
            globeStaticLayerKey = "";
            markGlobeDirty();
            renderGlobe(true);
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

        profile = _map_profile()
        if profile is not None:
            self.view.setPage(QtWebEngineCore.QWebEnginePage(profile, self.view))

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
        smooth = "false" if software_render_enabled() else "true"
        html = self.HTML_TEMPLATE.replace(
            "window.onerror = function",
            f"window.NAST_SMOOTH_ZOOM = {smooth}; window.onerror = function",
            1,
        )
        # A real https base URL lets the disk cache and tile servers treat the
        # page like a normal site (setHtml defaults to an opaque data: origin, which is never cached).
        self.view.setHtml(html, QtCore.QUrl("https://nast-gs.local/map.html"))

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

        if self._page_ready:
            QtCore.QTimer.singleShot(0, self._send_earth_texture)

        self._schedule_responsive_resize(200)

    def _send_earth_texture(self):
        js = _earth_texture_js()
        if js and self._page_ready:
            self.view.page().runJavaScript(js)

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