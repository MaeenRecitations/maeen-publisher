"""Bahrain (Manama) prayer times, Gulf Region method (Aladhan method 8: Fajr 19.5 deg, Isha 90 min after Maghrib),
Asr standard (shadow 1x). Same method the weekly report uses for its prayer tags. Times are Bahrain local (UTC+3)."""
import math
from datetime import date, datetime, timedelta, timezone
LAT, LON, TZ = 26.2235, 50.5876, 3
BH = timezone(timedelta(hours=TZ))
d2r = math.radians; r2d = math.degrees

def _sun(jd):
    D = jd - 2451545.0
    g = (357.529 + 0.98560028 * D) % 360; q = (280.459 + 0.98564736 * D) % 360
    L = (q + 1.915 * math.sin(d2r(g)) + 0.020 * math.sin(d2r(2 * g))) % 360
    e = 23.439 - 0.00000036 * D
    RA = r2d(math.atan2(math.cos(d2r(e)) * math.sin(d2r(L)), math.cos(d2r(L)))) / 15
    decl = r2d(math.asin(math.sin(d2r(e)) * math.sin(d2r(L))))
    eqt = q / 15 - (RA % 24)
    eqt = (eqt + 12) % 24 - 12
    return decl, eqt

def _hour_angle(angle, decl):
    x = (-math.sin(d2r(angle)) - math.sin(d2r(decl)) * math.sin(d2r(LAT))) / (math.cos(d2r(decl)) * math.cos(d2r(LAT)))
    return r2d(math.acos(max(-1, min(1, x)))) / 15

def times(day):
    jd = date(day.year, day.month, day.day).toordinal() + 1721424.5 - LON / 360
    decl, eqt = _sun(jd + 0.5)
    noon = 12 + TZ - LON / 15 - eqt
    sunset = noon + _hour_angle(0.833, decl)
    asr_alt = r2d(math.atan(1 / (1 + math.tan(d2r(abs(LAT - decl))))))   # sun altitude when shadow = object + noon shadow
    out = {
        'fajr': noon - _hour_angle(19.5, decl),
        'dhuhr': noon + 1 / 60,
        'asr': noon + _hour_angle(-asr_alt, decl),
        'maghrib': sunset,
        'isha': sunset + 1.5,
    }
    base = datetime(day.year, day.month, day.day, tzinfo=BH)
    return {k: (base + timedelta(hours=v)).replace(second=0, microsecond=0) + timedelta(minutes=1 if (v * 60) % 1 >= .5 else 0) for k, v in out.items()}

if __name__ == '__main__':
    import sys
    d = date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else date.today()
    for k, v in times(d).items(): print(k, v.strftime('%H:%M'))
