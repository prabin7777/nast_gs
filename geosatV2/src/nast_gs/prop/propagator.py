"""Basic TLE import and propagation using skyfield."""
from skyfield.api import EarthSatellite, load, wgs84
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from typing import List, Dict, Optional
import numpy as np

_TS = None


def _timescale():
    """Load the Skyfield timescale once; it is slow to build and never changes."""
    global _TS
    if _TS is None:
        _TS = load.timescale()
    return _TS


@lru_cache(maxsize=32)
def _satellite(name: str, line1: str, line2: str) -> EarthSatellite:
    """Parse a TLE once and reuse it (tracking calls this every second)."""
    return EarthSatellite(line1, line2, name, _timescale())


def _sat_from_tle(tle) -> EarthSatellite:
    name, line1, line2 = tle[0], tle[1], tle[2]
    return _satellite(str(name), str(line1), str(line2))


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _naive_utc(dt: datetime) -> datetime:
    return _as_utc(dt).replace(tzinfo=None)


def _range_rate(pos, vel):
    pos = np.asarray(pos, dtype=float)
    vel = np.asarray(vel, dtype=float)
    norm = np.sqrt(np.sum(pos * pos, axis=0))
    dot = np.sum(pos * vel, axis=0)
    with np.errstate(divide="ignore", invalid="ignore"):
        rr = np.where(norm != 0.0, dot / np.where(norm == 0.0, 1.0, norm), 0.0)
    return rr


def load_tle(path: str) -> List[str]:
    """Load TLE file containing two-line elements. Returns list [name, line1, line2]."""
    with open(path, "r") as f:
        lines = [l.strip() for l in f if l.strip()]
    if len(lines) >= 3:
        return [lines[0], lines[1], lines[2]]
    raise ValueError("TLE file must contain at least 3 non-empty lines (name, line1, line2)")


def propagate_tle(tle: List[str], start_dt: datetime, minutes: int, step_s: int, gs_lat: float, gs_lon: float, gs_alt_m: float = 0.0) -> List[Dict]:
    """Propagate TLE for a time range and return positions and az/el for a ground station.

    Returns a list of dicts with keys: time (datetime), sublat, sublon, subalt_m, azdeg, eldeg, range_km

    All time steps are computed in one vectorised Skyfield call instead of one
    call per step, which is many times faster on long windows.
    """
    ts = _timescale()
    sat = _sat_from_tle(tle)

    steps = int((minutes * 60) / step_s)
    times = [start_dt + timedelta(seconds=i * step_s) for i in range(steps + 1)]
    tt = ts.from_datetimes([_as_utc(t) for t in times])

    geocentric = sat.at(tt)
    subpoint = wgs84.subpoint(geocentric)
    observer = wgs84.latlon(gs_lat, gs_lon, elevation_m=gs_alt_m)
    topocentric = geocentric - observer.at(tt)
    alt, az, distance = topocentric.altaz()
    rr = _range_rate(topocentric.position.km, topocentric.velocity.km_per_s)

    lat = subpoint.latitude.degrees
    lon = subpoint.longitude.degrees
    elev_m = subpoint.elevation.m
    azd = az.degrees
    eld = alt.degrees
    rng = distance.km

    results = []
    for i, t in enumerate(times):
        results.append({
            "time": t,
            "sublat": float(lat[i]),
            "sublon": float(lon[i]),
            "subalt_m": float(elev_m[i]),
            "azdeg": float(azd[i]),
            "eldeg": float(eld[i]),
            "range_km": float(rng[i]),
            "range_rate_km_s": float(rr[i]),
        })

    return results


def current_state(tle: List[str], dt: datetime, gs_lat: float, gs_lon: float, gs_alt_m: float = 0.0) -> Dict:
    """Compute instantaneous satellite state relative to a ground station at a given datetime.

    Returns dict with keys: time, sublat, sublon, subalt_m, azdeg, eldeg, range_km, range_rate_km_s
    """
    ts = _timescale()
    sat = _sat_from_tle(tle)
    tt = ts.utc(dt.year, dt.month, dt.day, dt.hour, dt.minute, dt.second + dt.microsecond / 1e6)
    geocentric = sat.at(tt)
    subpoint = wgs84.subpoint(geocentric)

    observer = wgs84.latlon(gs_lat, gs_lon, elevation_m=gs_alt_m)
    observer_at = observer.at(tt)
    topocentric = geocentric - observer_at
    alt, az, distance = topocentric.altaz()

    pos = topocentric.position.km
    vel = topocentric.velocity.km_per_s
    from math import sqrt

    pos_norm = sqrt(pos[0] ** 2 + pos[1] ** 2 + pos[2] ** 2)
    range_rate_km_s = 0.0
    if pos_norm != 0.0:
        range_rate_km_s = (pos[0] * vel[0] + pos[1] * vel[1] + pos[2] * vel[2]) / pos_norm

    return {
        "time": dt,
        "sublat": subpoint.latitude.degrees,
        "sublon": subpoint.longitude.degrees,
        "subalt_m": subpoint.elevation.m,
        "azdeg": az.degrees,
        "eldeg": alt.degrees,
        "range_km": distance.km,
        "range_rate_km_s": range_rate_km_s,
    }


from datetime import timezone, timedelta

NEPAL_TZ = timezone(timedelta(hours=5, minutes=45), name="NPT")

def to_npt(dt):
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(NEPAL_TZ)

def compute_passes(
    tle: List[str],
    start_dt: datetime,
    hours: int,
    gs_lat: float,
    gs_lon: float,
    gs_alt_m: float = 0.0,
    step_s: int = 30
):
    """
    Compute passes in UTC. Also attach Nepal-time display fields (NPT).
    """
    minutes = hours * 60
    pts = propagate_tle(
        tle, start_dt,
        minutes=minutes, step_s=step_s,
        gs_lat=gs_lat, gs_lon=gs_lon, gs_alt_m=gs_alt_m
    )

    passes = []
    in_pass = False
    current_pass_pts = []

    def _append_pass(pass_pts):
        aos = pass_pts[0]["time"]
        los = pass_pts[-1]["time"]
        max_pt = max(pass_pts, key=lambda x: x.get("eldeg", 0.0))
        tca = max_pt["time"]
        max_el = float(max_pt.get("eldeg", 0.0))
        duration_s = int((los - aos).total_seconds())

        passes.append({
            # UTC (for logic / export)
            "aos": aos,
            "los": los,
            "tca": tca,

            # Nepal time (for UI display)
            "aos_npt": to_npt(aos),
            "los_npt": to_npt(los),
            "tca_npt": to_npt(tca),

            "max_el_deg": max_el,
            "duration_s": duration_s,
        })

    for p in pts:
        el = float(p.get("eldeg", 0.0))
        if el > 0.0:
            in_pass = True
            current_pass_pts.append(p)
        else:
            if in_pass and current_pass_pts:
                _append_pass(current_pass_pts)
                current_pass_pts = []
            in_pass = False

    if current_pass_pts:
        _append_pass(current_pass_pts)

    return passes


def find_passes(
    tle: List[str],
    start_dt: Optional[datetime] = None,
    hours: float = 24,
    gs_lat: float = 0.0,
    gs_lon: float = 0.0,
    gs_alt_m: float = 0.0,
    max_passes: int = 10,
    profile_step_s: int = 30,
    min_el_deg: float = 0.0,
) -> List[Dict]:
    """Find visible passes with Skyfield's event search (fast and exact).

    Replaces the old loop that rebuilt the satellite and stepped every 120 s,
    which took over a second per 24 h and could put AOS/LOS up to 2 minutes off
    or miss short passes entirely.

    Returns dicts with naive-UTC datetimes: aos, los, tca, max_el,
    duration_s, start_az, end_az, profile [(datetime, el_deg), ...].
    A pass already in progress at start_dt starts at start_dt (as before);
    a pass that has not ended by the end of the window is left out (as before).
    """
    ts = _timescale()
    sat = _sat_from_tle(tle)
    observer = wgs84.latlon(gs_lat, gs_lon, elevation_m=gs_alt_m)

    if start_dt is None:
        start_dt = datetime.now(timezone.utc)
    start_utc = _as_utc(start_dt)
    end_utc = start_utc + timedelta(hours=float(hours))

    t0 = ts.from_datetime(start_utc)
    t1 = ts.from_datetime(end_utc)

    times, events = sat.find_events(observer, t0, t1, altitude_degrees=float(min_el_deg))

    diff = sat - observer

    def _altaz(t):
        alt, az, _ = diff.at(t).altaz()
        return alt.degrees, az.degrees

    # Build (aos, los) windows from the event list.
    windows = []
    aos_t = None
    if len(events) == 0 or events[0] != 0:
        el0, _ = _altaz(t0)
        if float(el0) > min_el_deg:
            aos_t = t0

    for t, ev in zip(times, events):
        if ev == 0:
            aos_t = t
        elif ev == 2 and aos_t is not None:
            windows.append((aos_t, t))
            aos_t = None
            if len(windows) >= max_passes:
                break

    passes = []
    step_days = max(1, int(profile_step_s)) / 86400.0

    for aos_t, los_t in windows:
        n = max(2, int(np.ceil((los_t.tt - aos_t.tt) / step_days)) + 1)
        tt = ts.tt_jd(np.linspace(aos_t.tt, los_t.tt, n))
        els, azs = _altaz(tt)
        els = np.asarray(els, dtype=float)
        azs = np.asarray(azs, dtype=float)

        # Exact culmination from the event search when available.
        tca_t = None
        max_el = float(np.max(els))
        for t, ev in zip(times, events):
            if ev == 1 and aos_t.tt <= t.tt <= los_t.tt:
                el_c, _ = _altaz(t)
                if tca_t is None or float(el_c) >= max_el:
                    tca_t = t
                    max_el = max(max_el, float(el_c))
        if tca_t is None:
            tca_t = tt[int(np.argmax(els))]

        aos = _naive_utc(aos_t.utc_datetime())
        los = _naive_utc(los_t.utc_datetime())
        tca = _naive_utc(tca_t.utc_datetime())
        prof_times = [_naive_utc(d) for d in tt.utc_datetime()]

        passes.append({
            "aos": aos,
            "los": los,
            "tca": tca,
            "max_el": max_el,
            "duration_s": max(0, int((los - aos).total_seconds())),
            "start_az": float(azs[0]),
            "end_az": float(azs[-1]),
            "profile": list(zip(prof_times, [float(e) for e in els])),
        })

    return passes
