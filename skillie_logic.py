"""Pure, testable calculations for Skillie first-use member dashboard."""
from datetime import date
from collections import defaultdict

CATEGORIES = ('10 km', '21.1 km', '42.2 km', 'Ultra', 'Comrades', 'Buite Sport', 'Other')
FIXED_KM = {'10 km': 10.0, '21.1 km': 21.1, '42.2 km': 42.2}

def season_year(race_date):
    """A season is December 1 through November 30; labelled by ending year."""
    if isinstance(race_date, str):
        race_date = date.fromisoformat(race_date[:10])
    return race_date.year + (1 if race_date.month == 12 else 0)

def season_label(year):
    return f"1 Dec {year-1} – 30 Nov {year}"

def display_time(seconds):
    if seconds is None:
        return 'Not recorded'
    try:
        n = int(seconds)
    except (ValueError, TypeError):
        return 'Not recorded'
    if n <= 0:
        return 'Not recorded'
    hrs, remainder = divmod(n, 3600)
    mm, ss = divmod(remainder, 60)
    return f'{hrs:02d}:{mm:02d}:{ss:02d}'

def derive_category(row):
    cat = row.get('race_category')
    if cat in CATEGORIES:
        return cat
    name = str(row.get('race_name') or '').casefold()
    if 'comrades' in name: return 'Comrades'
    if str(row.get('discipline') or '').lower() in ('trail','cross-country'): return 'Buite Sport'
    try: km = float(row.get('distance_km'))
    except (TypeError, ValueError): return 'Other'
    for category, distance in FIXED_KM.items():
        if abs(km-distance) <= 0.05: return category
    return 'Ultra' if km > 42.2 else 'Other'

def metrics(rows, year):
    selected = [r for r in rows if int(r.get('season_year') or 0)==int(year)
                and (r.get('status')=='Approved' or (int(year)==2026 and r.get('status')=='Imported'))]
    totals = defaultdict(lambda: {'count':0,'seconds':0,'km':0.0,'timed_count':0})
    total_seconds=0
    timed_count=0
    km_total=0.0
    for r in selected:
        cat=derive_category(r)
        totals[cat]['count'] += 1
        try:
            km = float(r.get('distance_km') or 0)
        except (ValueError, TypeError):
            km=0
        km_total += km
        totals[cat]['km'] += km
        try: secs = int(r.get('finish_seconds') or 0)
        except (ValueError, TypeError): secs = 0
        if secs>0:
            total_seconds+=secs
            timed_count+=1
            totals[cat]['seconds']+=secs
            totals[cat]['timed_count']+=1
    return {'races':len(selected), 'km':km_total, 'seconds':total_seconds,
            'timed_races':timed_count, 'categories':dict(totals)}

# Four races named by the club for Club Champs; no runner-side checkbox.
# Participation can be shown immediately. Official Club Champs scoring still
# depends on the club confirming its per-event age/category rules.
CLUB_CHAMPS = ('Surrender Hill', 'MadMac', 'Mielie Maraton – Welkom', 'Ke Moja')


def club_champs_event(race_name):
    import re
    cleaned = re.sub(r'[^a-z0-9]+', '', str(race_name or '').casefold())
    if 'surrenderhill' in cleaned:
        return 'Surrender Hill'
    if 'madmac' in cleaned:
        return 'MadMac'
    if 'mielie' in cleaned and ('maraton' in cleaned or 'marathon' in cleaned) and 'welkom' in cleaned:
        return 'Mielie Maraton – Welkom'
    if 'kemoja' in cleaned:
        return 'Ke Moja'
    return None


def race_time_parts(seconds):
    """Hours, minutes, seconds for race-edit controls, including ultra times."""
    try:
        seconds = max(0, int(seconds or 0))
    except (TypeError, ValueError):
        seconds = 0
    h, rem = divmod(seconds, 3600)
    m, s = divmod(rem, 60)
    return h, m, s


def valid_comrades_finish_number(category, number):
    if category != 'Comrades':
        return number is None
    return number is None or (isinstance(number, int) and number >= 1 and number <= 200)
