"""Fresh native mm/s only; never derive speed from toolpaths or percentages."""
import math, threading, time
LOCK = threading.RLock()
SAMPLES = {}
TTL = 3_000


def number(value):
    return type(value) in (int, float) and math.isfinite(value) and 0 <= value <= 10000


def observe(pid, fields, stamp):
    value = fields.get('currentPrintSpeed')
    if not number(value) or not number_time(stamp):
        return
    with LOCK:
        if stamp >= SAMPLES.get(pid, {}).get('timestamp', 0):
            SAMPLES[pid] = dict(timestamp=stamp, value=value,
                filename=fields.get('printFileName'), source='printer-detail-lan')


def number_time(value):
    return type(value) in (int, float) and math.isfinite(value) and value > 0


def decorate(readings, fleet, now=None):
    import flashstudio_relay
    now = time.time()*1000 if now is None else now
    result = {pid:dict(r) for pid,r in readings.items()}
    with LOCK:
        samples = {k:dict(v) for k,v in SAMPLES.items()}
    for p in fleet:
        if p.get('protocol') == 'creality':
            r = result.get(p['id'])
            if r:
                observed = r.get('speedObservedAt'); age = now-observed if number_time(observed) else None
                valid = r.get('ok') and age is not None and 0 <= age <= 6000 and number(r.get('speedReported'))
                r.update(speed=r.get('speedReported') if valid else None, speedReported=r.get('speedReported') if valid else None, speedState='confirmed' if valid else 'expired', speedAgeMs=age)
            continue
        if p.get('protocol') != 'flashforge':
            continue
        r = result.get(p['id'])
        if not r:
            continue
        stamp = r.get('timestamp', 0)
        value = r.get('speedReported', r.get('speed'))
        source = 'printer-detail-poll'
        sample = samples.get(p['id'])
        if (r.get('ok') and sample and sample['timestamp'] > stamp and
                isinstance(sample.get('filename'), str) and r.get('filename') and
                flashstudio_relay.same_name(sample['filename'], r['filename'])):
            stamp, value, source = sample['timestamp'], sample['value'], sample['source']
        age = now-stamp if number_time(stamp) else None
        valid = r.get('ok') and age is not None and 0 <= age <= TTL and number(value)
        r.update(speed=None, speedState='expired' if not valid else 'native-zero',
                 speedObservedAt=stamp, speedAgeMs=age, speedSource=source)
        if valid:
            r['speedReported'] = value
            if value > 0 or r.get('status') not in ('printing', 'heating'):
                r.update(speed=value, speedState='confirmed')
    return result
