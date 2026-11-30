"""Measure how far Orbital Grid's snapshot has drifted from reality.

For every object present in both the baseline snapshot (data.json, Orbital Grid's row format)
and a fresh CelesTrak GP download (CSV files), it propagates the OLD elements to the epoch of
the NEW elements and compares with the NEW elements evaluated at their own epoch (which is
accurate to roughly 1 km). Two predictions are scored:
  sgp4    - full SGP4 from the old elements (what the object card shows)
  display - the page's GPU approximation (J2 Kepler), what the icons show
Errors are split into along-track / cross-track / radial and grouped by orbit band, object
class and data age.

usage: python3 -I measure_drift.py BASELINE_data.json OUT_report.json fresh1.csv [fresh2.csv ...]
"""
import csv, json, math, sys, datetime, statistics
from sgp4.api import Satrec, WGS72

RE, MU, J2 = 6378.137, 398600.4418, 1.08262668e-3
XKE = math.sqrt(MU / RE**3)
TAU, D2R, DAY = 2 * math.pi, math.pi / 180, 86400.0
JD_UNIX = 2440587.5


def satrec(epoch_unix, n_rev, e, inc, raan, argp, ma, bstar, norad):
    s = Satrec()
    jd = epoch_unix / DAY + JD_UNIX
    s.sgp4init(WGS72, 'i', int(norad) % 100000, jd - 2433281.5, bstar, 0.0, 0.0, e,
               argp * D2R, inc * D2R, ma * D2R, n_rev * TAU / 1440.0, raan * D2R)
    return s


def at(s, unix):
    jd = unix / DAY + JD_UNIX
    err, r, v = s.sgp4(math.floor(jd), jd - math.floor(jd))
    return (r, v) if err == 0 else (None, None)


def display_pos(epoch_unix, n_rev, e, inc, raan, argp, ma, ndot, unix):
    """Python port of the page's derive()+posAt() (ECI km, TEME-like axes)."""
    e = min(max(e, 0.0), 0.995); i = inc * D2R; n = n_rev * TAU / DAY
    ak = (XKE / n) ** (2 / 3); ci = math.cos(i); b2 = 1 - e * e
    d1 = 0.75 * J2 * (3 * ci * ci - 1) / (math.sqrt(b2) * b2)
    de = d1 / (ak * ak); adel = ak * (1 - de * de - de * (1 / 3 + 134 * de * de / 81)); de = d1 / (adel * adel)
    a = (XKE / (n / (1 + de))) ** (2 / 3); p = a * b2; k = 1.5 * J2 * n / (p * p)
    dt = unix - epoch_unix
    O = raan * D2R - k * ci * dt; w = argp * D2R + k * (2 - 2.5 * (1 - ci * ci)) * dt
    M = (ma * D2R + n * dt + TAU * ndot / (DAY * DAY) * dt * dt) % TAU
    E = M if e < 0.8 else math.pi
    for _ in range(12):
        E -= (E - e * math.sin(E) - M) / (1 - e * math.cos(E))
    xp = a * (math.cos(E) - e); yp = a * math.sqrt(1 - e * e) * math.sin(E)
    cO, sO, cw, sw, si = math.cos(O), math.sin(O), math.cos(w), math.sin(w), math.sin(i)
    x = xp * (cO * cw - sO * sw * ci) + yp * (-cO * sw - sO * cw * ci)
    y = xp * (sO * cw + cO * sw * ci) + yp * (-sO * sw + cO * cw * ci)
    z = xp * sw * si + yp * cw * si
    return (x * RE, y * RE, z * RE)


def sub(a, b): return [a[0] - b[0], a[1] - b[1], a[2] - b[2]]
def dot(a, b): return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]
def cross(a, b): return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]
def unit(a):
    m = math.sqrt(dot(a, a)); return [a[0] / m, a[1] / m, a[2] / m]


def ric(d, r, v):
    rh = unit(r); ch = unit(cross(r, v)); ah = cross(ch, rh)
    return abs(dot(d, ah)), abs(dot(d, ch)), abs(dot(d, rh))


def band(alt, e, period_min):
    if e >= 0.25: return 'HEO / eccentric'
    if alt < 500: return 'LEO below 500 km'
    if alt < 1000: return 'LEO 500-1,000 km'
    if alt < 2000: return 'LEO 1,000-2,000 km'
    if 1300 < period_min < 1600: return 'GEO belt'
    return 'MEO'


def age_bin(d):
    for lo, hi in [(0, 2), (2, 5), (5, 10), (10, 20), (20, 40), (40, 1e9)]:
        if lo <= d < hi: return f'{lo}-{hi if hi < 1e9 else "+"} d'


def stats(v):
    v = sorted(v)
    q = lambda f: v[min(len(v) - 1, int(f * len(v)))]
    return {'n': len(v), 'median': round(q(.5), 1), 'p90': round(q(.9), 1), 'p99': round(q(.99), 1)} if v else {'n': 0}


def main():
    base_p, out_p, fresh_ps = sys.argv[1], sys.argv[2], sys.argv[3:]
    base = {r[0]: r for r in json.load(open(base_p))}
    fresh = {}
    for p in fresh_ps:
        for r in csv.DictReader(open(p)):
            fresh[int(r['NORAD_CAT_ID'])] = r
    groups = {}
    def add(key, rec):
        g = groups.setdefault(key, {'sgp4': [], 'display': [], 'along': [], 'cross': [], 'radial': [], 'age': []})
        for k, v in rec.items(): g[k].append(v)
    lost = [i for i in base if i not in fresh]
    new = [i for i in fresh if i not in base]
    n_used = 0
    for nid, b in base.items():
        f = fresh.get(nid)
        if not f: continue
        (_, name, intl, typ, _, _, ops, grp, _, ep, n_rev, e, inc, raan, argp, ma, bstar, ndot, _, _) = b
        if n_rev <= 0: continue
        f_ep = datetime.datetime.fromisoformat(f['EPOCH']).replace(tzinfo=datetime.timezone.utc).timestamp()
        age = (f_ep - ep) / DAY
        if age < 0.25: continue
        sf = satrec(f_ep, float(f['MEAN_MOTION']), float(f['ECCENTRICITY']), float(f['INCLINATION']), float(f['RA_OF_ASC_NODE']),
                    float(f['ARG_OF_PERICENTER']), float(f['MEAN_ANOMALY']), float(f['BSTAR'] or 0), nid)
        rt, vt = at(sf, f_ep)
        sb = satrec(ep, n_rev, e, inc, raan, argp, ma, bstar, nid)
        rp, _ = at(sb, f_ep)
        if rt is None or rp is None: continue
        d = sub(rp, rt); err = math.sqrt(dot(d, d)); al, cr, ra = ric(d, rt, vt)
        dd = sub(display_pos(ep, n_rev, e, inc, raan, argp, ma, ndot, f_ep), rt)
        n = n_rev * TAU / DAY; a = (MU / n / n) ** (1 / 3)
        rec = {'sgp4': err, 'display': math.sqrt(dot(dd, dd)), 'along': al, 'cross': cr, 'radial': ra, 'age': age}
        b_name = band(a - RE, e, TAU / n / 60)
        cls = 'Starlink' if grp == 0 else 'debris' if typ == 2 else 'rocket bodies' if typ == 1 else \
              'active payloads' if ops in ('+', 'P', 'B', 'S', 'X') else 'other payloads'
        add(('all', 'all'), rec); add(('band', b_name), rec); add(('class', cls), rec); add(('age', age_bin(age)), rec)
        add(('band x age', f'{b_name} | {age_bin(age)}'), rec)
        n_used += 1
    report = {'generated': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
              'baseline_objects': len(base), 'fresh_objects': len(fresh), 'compared': n_used,
              'missing_from_fresh': len(lost), 'new_in_fresh': len(new), 'groups': {}}
    for (kind, key), g in sorted(groups.items()):
        report['groups'].setdefault(kind, {})[key] = {
            'age_days_median': round(statistics.median(g['age']), 2),
            'sgp4_km': stats(g['sgp4']), 'display_km': stats(g['display']),
            'along_km_median': round(statistics.median(g['along']), 1), 'cross_km_median': round(statistics.median(g['cross']), 1),
            'radial_km_median': round(statistics.median(g['radial']), 1)}
    json.dump(report, open(out_p, 'w'), indent=1)
    print(f"compared {n_used} objects | missing from fresh data {len(lost)} | new {len(new)}")
    for kind in ['all', 'age', 'band', 'class']:
        print(f'\n== by {kind} ==  (median / p90 km;  age = median days since baseline elements)')
        for key, g in report['groups'].get(kind, {}).items():
            s, dsp = g['sgp4_km'], g['display_km']
            print(f"  {key:22s} n={s['n']:6d} age={g['age_days_median']:5.1f}d  SGP4 {s['median']:8.1f} / {s['p90']:8.1f}   "
                  f"display {dsp['median']:8.1f} / {dsp['p90']:8.1f}   along {g['along_km_median']:7.1f} cross {g['cross_km_median']:6.1f} radial {g['radial_km_median']:6.1f}")


if __name__ == '__main__':
    main()
