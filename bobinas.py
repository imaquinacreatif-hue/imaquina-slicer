# © 2026 Imaquina Creatif — Alebrije Slicer. Licencia AGPL-3.0-or-later.
# Autor: Imaquina Creatif <imaquinacreatif@gmail.com>. Licencia comercial disponible.
"""036 y 037: inventario de bobinas y consumo, para cualquier marca e impresora registrada.

Cada bobina tiene un peso de partida (el que se pesó o el que trae) y un apunte por impresión y ranura. Lo que queda = peso de
partida − apuntes posteriores. El apunte de una impresión se recalcula mientras dura, así que nunca se descuenta dos veces.
Los gramos son los medidos por la impresora cuando son fiables; si no, los del laminado según el avance (se marca «estimado»).

037: las bobinas puestas se leen de cada impresora. Al ver un cambio, la anterior vuelve al inventario con lo que le quede, se toma
la del inventario que mejor coincide (o se apunta una nueva) y se pregunta. La respuesta corrige también lo ya descontado."""
import json
import math
import os
import re
import threading
import time
import uuid
from pathlib import Path

DENSITY = {'PLA': 1.24, 'PETG': 1.27, 'ABS': 1.04, 'ASA': 1.07, 'TPU': 1.21, 'PC': 1.2, 'PA': 1.14, 'PVA': 1.23, 'HIPS': 1.04}
LOW = 100.
TEXTS = dict(finish=30, brand=60, name=80, material=30, location=60, notes=400)
NUMBERS = dict(initial=(1, 20000), tare=(0, 5000), price=(0, 100000), low=(0, 5000))


def number(v):
    return float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) else None


def to_grams(meters, material, density=None, diameter=1.75):
    base = re.split(r'[\s\-_+]', str(material or '').upper())[0]
    return meters * 1000 * math.pi * (diameter / 2) ** 2 / 1000 * (density or DENSITY.get(base, 1.24))


KINDS = ('PLA', 'SILK', 'MATTE', 'FIBRA', 'PETG', 'ABS', 'ASA', 'TPU', 'PC', 'PA', 'PVA', 'HIPS')
# 038: material (familia) y tipo (acabado o mezcla) por separado, con un solo nombre para cada cosa.
FINISHES = (('CF', r'CF\d*|CARBON|CARBONO'), ('GF', r'GF\d*|GLASS|VIDRIO'), ('Silk', r'SILK|SEDA'), ('Matte', r'MATTE?|MATE'), ('Plus', r'PLUS|\+|PRO'), ('HF', r'HF|HS|HIGH ?(?:SPEED|FLOW)|RAPIDO?|SNAPSPEED|HYPER'),
            ('Translucent', r'TRANSLUCENT|TRANSPARENT|TRANSLÚCIDO'), ('Wood', r'WOOD|MADERA'), ('Marble', r'MARBLE|MÁRMOL'), ('Metal', r'METAL(?:LIC)?'), ('Sparkle', r'SPARKLE|GLITTER|GALAXY'),
            ('Glow', r'GLOW'), ('Multicolor', r'RAINBOW|MULTI ?COLOU?R|GRADIENT|DUAL|TRI'), ('LW', r'LW|AERO|FOAM'), ('95A', r'95A'), ('Basic', r'BASIC'))
STABLE = 15.; EMPTY = 60.


def base(material):
    m = re.match(r'[A-Z]+', str(material or '').strip().upper()); m = m[0] if m else ''
    return {'SILK': 'PLA', 'NYLON': 'PA', 'PAHT': 'PA', 'PCTG': 'PETG', 'PET': 'PETG'}.get(m, m)


def unify(material, finish=''):
    """('PLA', 'Silk') a partir de lo que diga la impresora o la persona: «SILK», «PLA Silk», «PLA-CF», «PETG HF»…"""
    raw = str(material or '').strip(); text = raw.upper(); given = str(finish or '').strip()
    family = re.match(r'[A-Z]*', text)[0]; family = {'SILK': 'PLA', 'SEDA': 'PLA', 'NYLON': 'PA', 'PAHT': 'PA'}.get(family, family); tail = text[len(re.match(r'[A-Z]*', text)[0]):]
    if text.startswith(('SILK', 'SEDA')):
        tail = 'SILK'
    if family == 'PA' and text.startswith('PAHT') and not given:
        tail = tail or 'HT'
    def named(v):
        for label, pattern in FINISHES:
            if re.search(r'(?<![A-Z])(?:%s)(?![A-Z])' % pattern, v.upper()):
                return label
        return ''
    return (family or raw[:30]), (named(given) or given[:30] or named(tail))


def category(material, finish=''):
    family, kind = unify(material, finish)
    if kind in ('CF', 'GF'):
        return 'FIBRA'
    if kind in ('Silk', 'Matte') and family == 'PLA':
        return kind.upper()
    return base(family) if base(family) in KINDS else 'OTROS'


def plain(finish):
    return '' if finish in (None, '', 'Basic') else str(finish).lower()


def distance(a, b):
    """Diferencia de color como la ve una persona (ΔE76); 0 si falta alguno."""
    def lab(c):
        v = [int(c[i:i + 2], 16) / 255 for i in (1, 3, 5)]; v = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v]
        xyz = [(.4124 * v[0] + .3576 * v[1] + .1805 * v[2]) / .9505, .2126 * v[0] + .7152 * v[1] + .0722 * v[2], (.0193 * v[0] + .1192 * v[1] + .9505 * v[2]) / 1.089]
        f = [x ** (1 / 3) if x > .008856 else 7.787 * x + 16 / 116 for x in xyz]
        return 116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])
    ok = lambda c: re.fullmatch(r'#[0-9a-fA-F]{6}', str(c or ''))
    return math.dist(lab(a), lab(b)) if ok(a) and ok(b) else 0.


def usage(run, jobs=()):
    """{ranura: (gramos, estimado)} de una impresión."""
    status = run.get('status'); progress = number(run.get('progress')); done = status == 'completed'
    part = 1. if done else min(1., max(0., (progress or 0) / 100))
    planned = {}
    found = re.match(r'Imaquina_([0-9a-f]{12})', str(run.get('name') or ''))
    job = next((j for j in jobs if found and str(j.get('id', '')).startswith(found[1])), None)
    for i, g in enumerate(((job or {}).get('stats') or {}).get('filamentG') or []):
        if (number(g) or 0) > .004:
            planned[i + 1] = float(g)
    if not planned:
        for row in run.get('planned') or []:
            g = number(row.get('grams')); slot = row.get('slot') or (row['tool'] + 1 if isinstance(row.get('tool'), int) else None)
            if g and slot:
                planned[int(slot)] = planned.get(int(slot), 0) + g
    measured = {int(s['slot']): float(s['grams']) for s in run.get('slots') or [] if (number(s.get('grams')) or 0) > 0}
    if not measured and run.get('counterObserved'):
        names = {int(s['slot']): s for s in run.get('slots') or [] if s.get('slot')}
        for key, head in (run.get('heads') or {}).items():
            meters = number(head.get('meters')) or 0
            if meters > .05 and str(key).isdigit():
                slot = int(key) + 1; measured[slot] = measured.get(slot, 0) + to_grams(meters, (names.get(slot) or {}).get('material'))
        loose = number(run.get('unassignedMeters')) or 0
        if not measured and loose > .05:
            used = [int(v) for v in run.get('usedSlots') or [] if isinstance(v, int)] or list(planned)
            if len(used) == 1:
                measured[used[0]] = to_grams(loose, (names.get(used[0]) or {}).get('material'))
    # 064 (render CC): con MultiACE+ la impresora mide por cabezal; lo de cada cabezal se reparte entre las ranuras
    # (cabezal y ACE) que lo alimentaron, en la proporción del plan del G-code.
    ma = (((job or {}).get('accessories') or {}).get('multiace') or {})
    if ma.get('on') and measured and planned and any(s > 4 for s in planned) and all(s <= 4 for s in measured):
        heads = (ma.get('heads') or [1, 2, 3, 4]) + [1, 2, 3, 4]
        head = lambda s: s if s <= 4 else (heads[(s - 5) // 4] if ma.get('mode') == 'head' else (s - 5) % 4 + 1)
        split = {}
        for h, g in measured.items():
            group = {s: p for s, p in planned.items() if head(s) == h}; total = sum(group.values())
            for s, p in (group.items() if total > 0 else [(h, 1.)]):
                split[s] = split.get(s, 0) + g * (p / total if total > 0 else 1.)
        measured = split; run = dict(run, partial=True)   # repartido: es una estimación
    reliable = measured and not run.get('partial')
    if done and planned:
        return {s: (g, False) for s, g in planned.items()}
    if reliable or measured and not planned:
        return {s: (g, not reliable) for s, g in measured.items()}
    return {s: (g * part, True) for s, g in planned.items()}


class Store:
    def __init__(self, path):
        self.path = Path(path); self.lock = threading.RLock(); self.data = dict(spools={}, slots={}, ledger={}, next=1)
        try:
            saved = json.loads(self.path.read_text(encoding='utf8'))
            if isinstance(saved, dict) and isinstance(saved.get('spools'), dict):
                self.data.update(saved)
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            try:      # un archivo dañado se conserva aparte: nunca se pisa
                os.replace(self.path, self.path.with_suffix('.danado-%d.json' % time.time()))
            except OSError:
                pass

    def _write(self):
        tmp = self.path.with_suffix('.tmp'); tmp.write_text(json.dumps(self.data, ensure_ascii=False), encoding='utf8'); os.replace(tmp, self.path)

    # ---- cuentas
    def spent(self, sid):
        spool = self.data['spools'][sid]; seen = spool.get('seen') or {}; total = 0.
        for key, row in self.data['ledger'].items():
            if row['spool'] == sid:
                total += max(0., row['grams'] - seen.get(key, 0))
        return total

    def remaining(self, sid):
        return round(max(0., self.data['spools'][sid]['base'] - self.spent(sid)), 1)

    def view(self):
        with self.lock:
            rows = []
            for sid, s in self.data['spools'].items():
                left = self.remaining(sid)
                rows.append({**{k: v for k, v in s.items() if k not in ('seen', 'told')}, 'id': sid, 'remaining': left, 'low_now': not s.get('unknown') and left <= s.get('low', LOW), 'category': category(s.get('material'), s.get('finish')),
                             'loaded': [k for k, v in self.data['slots'].items() if v == sid]})
            ledger = sorted(({**row, 'key': key} for key, row in self.data['ledger'].items()), key=lambda r: -r['at'])[:300]
            return dict(ok=True, spools=sorted(rows, key=lambda r: -r['number']), slots=dict(self.data['slots']), ledger=ledger, asks=self.asks(), twins=self.twins())

    # ---- cambios hechos por la persona
    def _fields(self, payload, spool):
        for key, size in TEXTS.items():
            if key in payload:
                spool[key] = str(payload[key] or '').strip()[:size]
        if 'color' in payload:
            if not re.fullmatch(r'#[0-9a-fA-F]{6}', str(payload['color'])):
                raise ValueError('Elige un color válido')
            spool['color'] = payload['color'].lower()
        for key, (low, high) in NUMBERS.items():
            if key in payload and payload[key] not in (None, ''):
                v = number(payload[key])
                if v is None or not low <= v <= high:
                    raise ValueError('Revisa los números de la bobina')
                spool[key] = v

    def save(self, payload):
        with self.lock:
            sid = payload.get('id'); spool = dict(self.data['spools'].get(sid) or {}) if sid else None
            if sid and not spool:
                raise ValueError('Esa bobina ya no existe')
            fresh = spool is None
            if fresh:
                sid = uuid.uuid4().hex[:12]; spool = dict(number=self.data['next'], color='#888888', initial=1000., low=LOW, created=int(time.time() * 1000), archived=False)
            self._fields(payload, spool)
            if not spool.get('material'):
                raise ValueError('Indica el material de la bobina')
            spool['material'], spool['finish'] = unify(spool['material'], spool.get('finish'))
            if not fresh and set(payload) - {'id', 'remaining', 'action'}:
                spool['edited'] = True
            if fresh and not payload.get('separate'):
                same = self._same(spool)
                if same:
                    return dict(ok=True, duplicate=same)
            weight = payload.get('remaining')
            if fresh or weight not in (None, ''):
                v = number(weight) if weight not in (None, '') else spool['initial']
                if v is None or not 0 <= v <= 20000:
                    raise ValueError('Revisa los números de la bobina')
                if fresh or spool.get('unknown') or abs(v - self.remaining(sid)) > .05:
                    spool.pop('unknown', None); spool['base'] = v; spool['weighed'] = int(time.time() * 1000)
                    spool['seen'] = {k: r['grams'] for k, r in self.data['ledger'].items() if r['spool'] == sid}
            if fresh:
                self.data['next'] += 1
            self.data['spools'][sid] = spool; self._write()
            return dict(ok=True, id=sid, number=spool['number'])

    def _same(self, spool):
        """Bobina ya dada de alta que es igual: mismo material, tipo, marca y color."""
        for sid, s in self.data['spools'].items():
            if not s.get('archived') and unify(s.get('material'), s.get('finish'))[0] == spool['material'] and plain(unify(s.get('material'), s.get('finish'))[1]) == plain(spool['finish']) \
                    and str(s.get('brand') or '').strip().lower() == str(spool.get('brand') or '').strip().lower() and distance(s.get('color'), spool.get('color')) < 6:
                return sid
        return None

    def _learn(self, key, row):
        """Completa con lo que dice la impresora los datos que falten de una bobina leída (nunca lo que escribió la persona)."""
        s = self.data['spools'].get(self.data['slots'].get(key)); changed = False
        if not s or not s.get('auto') or s.get('edited') or key in self.data.get('asks', {}):
            return False
        family, finish = unify(row.get('material'), row.get('subType')); vendor = str(row.get('vendor') or '').strip()[:60]
        if family and family == base(s.get('material')):
            for field, value in (('material', family), ('finish', finish), ('brand', vendor)):
                if not value or s.get(field) == value or s.get(field) and field != 'material' and s[field] != (s.get('told') or {}).get(field):
                    continue      # vacío, igual, o escrito por la persona
                s[field] = value; s.setdefault('told', {})[field] = value; changed = True
        return changed

    def weigh(self, payload):
        """Pesar la bobina entera en una báscula: se le quita el peso del carrete vacío."""
        with self.lock:
            spool = self.data['spools'].get(payload.get('id')); v = number(payload.get('gross'))
            if not spool or v is None or v < spool.get('tare', 0):
                raise ValueError('El peso debe ser mayor que el del carrete vacío')
            return self.save(dict(id=payload['id'], remaining=v - spool.get('tare', 0)))

    def archive(self, payload):
        with self.lock:
            spool = self.data['spools'].get(payload.get('id'))
            if not spool:
                raise ValueError('Esa bobina ya no existe')
            spool['archived'] = bool(payload.get('archived', True))
            if spool['archived']:
                for k in [k for k, v in self.data['slots'].items() if v == payload['id']]:
                    self._off(k)
            self._write()
            return dict(ok=True)

    def load(self, payload, printers):
        """Dice qué bobina está puesta en una ranura (o ninguna). Una bobina solo puede estar en un sitio."""
        printer, slot, sid = payload.get('printer'), payload.get('slot'), payload.get('spool') or None
        if printer not in {p['id'] for p in printers} or isinstance(slot, bool) or not isinstance(slot, int) or not 1 <= slot <= 32:
            raise ValueError('Elige la impresora y la ranura')
        with self.lock:
            if sid and (sid not in self.data['spools'] or self.data['spools'][sid].get('archived')):
                raise ValueError('Esa bobina ya no existe')
            key = '%s|%d' % (printer, slot)
            if self.data['slots'].get(key) == sid:
                self.data.setdefault('asks', {}).pop(key, None); self._write(); return dict(ok=True)
            for k in [k for k, v in self.data['slots'].items() if sid and v == sid]:
                self._off(k)
            self._discard(key, sid)
            if sid:
                self._put(key, sid); self._sure(key)
            else:
                self._off(key)
            self._write()
            return dict(ok=True)

    # ---- lo que dice cada impresora
    def asks(self):
        with self.lock:
            return [dict(a, key=k) for k, a in self.data.get('asks', {}).items() if a['spool'] in self.data['spools'] and self.data['slots'].get(k) == a['spool']]

    def _put(self, key, sid):
        self.data['slots'][key] = sid; self.data.setdefault('since', {})[key] = int(time.time() * 1000)
        self.data.setdefault('asks', {}).pop(key, None); self.data.setdefault('off', {}).pop(key, None)

    def _off(self, key):
        """Se quitó a mano: no se vuelve a poner sola hasta que la impresora diga otra cosa."""
        self.data['slots'].pop(key, None); self.data.setdefault('asks', {}).pop(key, None); self.data.setdefault('off', {})[key] = True
        self.data.setdefault('since', {})[key] = int(time.time() * 1000)

    def _discard(self, key, new=None):
        """La bobina que se apuntó sola y resultó no ser: si nadie la ha usado ni tocado, no se queda en el inventario."""
        sid = self.data['slots'].pop(key, None); s = self.data['spools'].get(sid)
        if s and sid != new and s.get('auto') and s.get('unknown') and not any(r['spool'] == sid for r in self.data['ledger'].values()):
            del self.data['spools'][sid]

    def _new(self, row):
        sid = uuid.uuid4().hex[:12]; color = str(row.get('color') or '').lower(); vendor = str(row.get('vendor') or '').strip(); family, finish = unify(row.get('material') or 'PLA', row.get('subType'))
        self.data['spools'][sid] = dict(number=self.data['next'], material=family, finish=finish, brand='' if vendor.lower() in ('none', 'na') else vendor[:60], name='',
                                        color=color if re.fullmatch(r'#[0-9a-f]{6}', color) else '#888888', initial=1000., base=1000., low=LOW, created=int(time.time() * 1000), archived=False, auto=True, unknown=True)
        self.data['next'] += 1
        return sid

    @staticmethod
    def _other_kind(s, row):
        a = unify(s.get('material'), s.get('finish'))[1]; b = unify(row.get('material'), row.get('subType'))[1]
        return bool(a and b and plain(a) != plain(b))

    def _pick(self, key, row):
        """La del inventario que mejor coincide con lo que dice la impresora, o None."""
        used = set(self.data['slots'].values()); found = []
        for sid, s in self.data['spools'].items():
            d = distance(s.get('color'), row.get('color'))
            if sid in used or s.get('archived') or base(s.get('material')) != base(row.get('material')) or d > 15 or self._other_kind(s, row) or not s.get('unknown') and self.remaining(sid) <= 0:
                continue
            found.append((round(d / 4), s.get('last') != key, str(s.get('brand', '')).lower() != str(row.get('vendor') or '').lower(), self.remaining(sid), sid))
        return min(found)[-1] if found else None

    def observe(self, printer, rows, printing=False, now=None):
        """Compara lo que dice la impresora con lo apuntado. Un cambio tiene que mantenerse unos segundos para creerlo."""
        now = now or time.time(); changed = False
        with self.lock:
            seen = self.data.setdefault('seen', {}); wait = self.__dict__.setdefault('wait', {}); said = {}
            for row in rows or []:
                slot = row.get('slot')
                if isinstance(slot, int) and not isinstance(slot, bool) and 1 <= slot <= 32:
                    said['%s|%d' % (printer, slot)] = None if row.get('present') is False or not (row.get('material') or row.get('color')) else row
            if not said:
                return False      # sin lectura de bobinas no se toca nada
            known = [k for k in seen if k.startswith(printer + '|')]
            for key in list(said) + [k for k in known if k not in said and not printing]:
                row = said.get(key); old = seen.get(key)
                if row is None:
                    if not old or old.get('empty'):
                        wait.pop(key, None); continue
                    if wait.setdefault(key, ('empty', now))[0] != 'empty':
                        wait[key] = ('empty', now)
                    if now - wait[key][1] >= EMPTY:      # quitada: vuelve al inventario con lo que le quede
                        wait.pop(key); sid = self.data['slots'].pop(key, None); seen[key] = dict(empty=True); self.data.setdefault('asks', {}).pop(key, None); changed = True
                        if sid in self.data['spools']:
                            self.data['spools'][sid]['last'] = key
                    continue
                sig = dict(material=str(row.get('material') or ''), color=str(row.get('color') or '').lower(), finish=unify(row.get('material'), row.get('subType'))[1])
                if old and not old.get('empty') and base(old['material']) == base(sig['material']) and distance(old['color'], sig['color']) < 6 and (not old.get('finish') or not sig['finish'] or plain(old['finish']) == plain(sig['finish'])):
                    if sig['finish'] and not old.get('finish'):
                        old['finish'] = sig['finish']; changed = True
                    changed = self._learn(key, row) or changed
                    if key in self.data['slots'] or key in self.data.get('off', {}):
                        wait.pop(key, None); continue
                first = old is None
                if first and key in self.data['slots']:      # ya la había puesto la persona
                    seen[key] = sig; changed = True; continue
                mark = (sig['material'], sig['color'], sig['finish'])
                if wait.setdefault(key, (mark, now))[0] != mark:
                    wait[key] = (mark, now)
                if not first and now - wait[key][1] < STABLE:
                    continue
                wait.pop(key, None); previous = self.data['slots'].pop(key, None)
                if previous in self.data['spools']:
                    self.data['spools'][previous]['last'] = key
                sid = self._pick(key, row) if previous is None else self._pick_other(key, row, previous); made = sid is None
                if made:
                    sid = self._new(row)
                self._put(key, sid); seen[key] = sig; changed = True
                if not (first and made):
                    self.data['asks'][key] = dict(spool=sid, previous=previous if previous in self.data['spools'] else None, at=int(now * 1000), made=made)
            if changed:
                self._write()
        return changed

    def _pick_other(self, key, row, previous):
        self.data['slots'][key] = previous      # la que se acaba de quitar no puede ser la nueva
        try:
            return self._pick(key, row)
        finally:
            self.data['slots'].pop(key, None)

    def answer(self, payload, printers=()):
        """Respuesta a «¿es esta la bobina?»: sí, otra del inventario o una nueva. Lo ya descontado pasa a la correcta."""
        with self.lock:
            key = payload.get('key'); ask = self.data.get('asks', {}).get(key); sid = payload.get('spool')
            if not ask:
                raise ValueError('Esa pregunta ya se respondió')
            wrong = ask['spool']
            if sid and sid != wrong:
                if sid == 'new':
                    s = self.data['spools'][wrong]; seen = self.data['seen'].get(key) or {}; sid = self._new(dict(seen, vendor=s.get('brand'), subType=seen.get('finish')))
                elif sid == 'other':      # 058: «Es otra bobina»: la persona dice material, marca y color
                    sid = self.save(dict(payload.get('data') or {}, separate=True))['id']
                elif sid not in self.data['spools'] or self.data['spools'][sid].get('archived') or sid in [v for k, v in self.data['slots'].items() if k != key]:
                    raise ValueError('Esa bobina ya no existe')
                stamp = self.data.get('since', {}).get(key)
                for row in self.data['ledger'].values():
                    if row['spool'] == wrong and row.get('load') == stamp:
                        row['spool'] = sid
                self._discard(key, sid); self.data['slots'][key] = sid
                if wrong in self.data['spools']:
                    self.data['spools'][wrong]['last'] = None
            self.data['asks'].pop(key, None); self._sure(key); self._write()
            return dict(ok=True, spool=self.data['slots'].get(key))

    # ---- 058: lo que la persona confirmó vale para el Laminador hasta el siguiente cambio de bobina
    def _sure(self, key):
        if key in self.data['slots']:
            self.data.setdefault('sure', {})[key] = self.data.get('since', {}).get(key, 0)

    def told(self, printer):
        """Ranuras de una impresora con la bobina que la persona confirmó (y que no se ha cambiado desde entonces)."""
        with self.lock:
            out = {}
            for key, stamp in (self.data.get('sure') or {}).items():
                p, _, slot = key.rpartition('|'); sid = self.data['slots'].get(key); s = self.data['spools'].get(sid)
                if p == printer and s and stamp == self.data.get('since', {}).get(key, 0) and slot.isdigit():
                    out[int(slot)] = dict(color=s.get('color'), material=s.get('material') or '', subType=s.get('finish') or '', vendor=s.get('brand') or '', spool=sid, number=s.get('number'), name=s.get('name') or '')
            return out

    # ---- 058: eliminar y unificar
    def delete(self, payload):
        """Quita la bobina del inventario. Su consumo se queda en el historial (Costos y Consumo) con su nombre."""
        with self.lock:
            sid = payload.get('id'); s = self.data['spools'].get(sid)
            if not s:
                raise ValueError('Esa bobina ya no existe')
            label = ' '.join(v for v in (s.get('material'), s.get('brand'), s.get('name')) if v) or s.get('material') or ''
            for row in self.data['ledger'].values():
                if row['spool'] == sid:
                    row['gone'] = dict(number=s.get('number'), label=label, color=s.get('color'))
            for key in [k for k, v in self.data['slots'].items() if v == sid]:
                self._off(key)
            del self.data['spools'][sid]; self._write()
            return dict(ok=True)

    def merge(self, payload):
        """Une varias bobinas que son la misma: lo gastado por las otras pasa a la que se queda."""
        with self.lock:
            keep = payload.get('keep'); others = [x for x in payload.get('others') or [] if x != keep]
            if keep not in self.data['spools'] or not others or any(x not in self.data['spools'] for x in others):
                raise ValueError('Elige las bobinas que vas a unificar')
            left = self.remaining(keep); s = self.data['spools'][keep]
            for x in others:
                for row in self.data['ledger'].values():
                    if row['spool'] == x:
                        row['spool'] = keep
                for key in [k for k, v in self.data['slots'].items() if v == x]:
                    if keep in self.data['slots'].values():
                        self._off(key)
                    else:
                        self.data['slots'][key] = keep
                for key, a in list(self.data.get('asks', {}).items()):
                    if a.get('spool') == x:
                        a['spool'] = keep
                o = self.data['spools'].pop(x)
                for k in ('price', 'brand', 'location', 'notes', 'name'):
                    if not s.get(k) and o.get(k):
                        s[k] = o[k]
            weight = payload.get('remaining'); v = number(weight) if weight not in (None, '') else left
            if v is None or not 0 <= v <= 20000:
                raise ValueError('Revisa los números de la bobina')
            # el peso que queda es el que se indica (o el que tenía la que se queda); el consumo nuevo ya no le resta
            s.pop('unknown', None); s['base'] = v; s['weighed'] = int(time.time() * 1000); s['edited'] = True
            s['seen'] = {k: r['grams'] for k, r in self.data['ledger'].items() if r['spool'] == keep}
            self._write()
            return dict(ok=True, id=keep)

    def apart(self, payload):
        """«No son la misma»: no volver a proponer unir estas bobinas."""
        with self.lock:
            ids = sorted(x for x in payload.get('ids') or [] if x in self.data['spools'])
            if len(ids) < 2:
                raise ValueError('Elige las bobinas')
            group = self.data.setdefault('apart', [])
            if ids not in group:
                group.append(ids)
            self._write()
            return dict(ok=True)

    @staticmethod
    def _alike(s, t):
        if plain(s.get('material', '')) != plain(t.get('material', '')) or plain(s.get('finish') or '') != plain(t.get('finish') or ''):
            return False
        if plain(s.get('brand') or '') != plain(t.get('brand') or '') or distance(s.get('color') or '', t.get('color') or '') >= 6:
            return False
        return not (s.get('name') and t.get('name') and plain(s['name']) != plain(t['name']))

    def twins(self):
        """Grupos de bobinas activas que parecen la misma: mismo material, acabado, marca y color casi igual, sin nombre distinto."""
        rows = [(sid, s) for sid, s in self.data['spools'].items() if not s.get('archived')]
        apart = [set(g) for g in self.data.get('apart') or []]; out = []; used = set()
        for i, (a, s) in enumerate(rows):
            if a in used:
                continue
            group = [a]; spools = self.data['spools']
            for b, t in rows[i + 1:]:
                if b not in used and all(self._alike(spools[g], t) for g in group):      # cada una igual a todas las del grupo
                    group.append(b)
            if len(group) > 1 and not any(set(group) <= g for g in apart):
                used.update(group); out.append(group)
        return out

    def correct(self, payload):
        """Corregir los gramos de un apunte (queda fijado)."""
        with self.lock:
            row = self.data['ledger'].get(payload.get('key')); v = number(payload.get('grams'))
            if not row or v is None or not 0 <= v <= 20000:
                raise ValueError('Revisa los números de la bobina')
            row.update(grams=v, fixed=True, estimated=False); self._write()
            return dict(ok=True)

    # ---- consumo
    def sync(self, runs, jobs, live_now=None):
        """Apunta el consumo. Devuelve las bobinas que acaban de bajar de su mínimo."""
        with self.lock:
            before = {sid: self.remaining(sid) for sid in self.data['spools']}; changed = False; live = self.data['slots']; since = self.data.get('since', {})
            for run in runs:
                now = (live_now or {}).get(run.get('id')) if run.get('status') != 'completed' else None      # 039: medido en el G-code, no estimado
                for slot, (grams, estimated) in {**usage(run, jobs), **{s: (g, False) for s, g in (now or {}).items()}}.items():
                    place = '%s|%d' % (run.get('printer'), slot); first = key = '%s|%d' % (run.get('id'), slot); part = 1
                    while '%s|%d' % (first, part + 1) in self.data['ledger']:
                        part += 1; key = '%s|%d' % (first, part)
                    row = self.data['ledger'].get(key); stamp = since.get(place, 0); alive = (run.get('finished') or run.get('lastSeen') or 0) >= stamp
                    # 037: cambiaron la bobina a mitad de la impresión: desde aquí se descuenta de la nueva.
                    swapped = row is not None and place in live and live[place] != row['spool'] and alive and row.get('load') != stamp
                    if row is None or swapped:
                        # Solo impresiones en las que la bobina ya estaba puesta: lo anterior no se toca.
                        if place not in live or not alive:
                            continue
                        if swapped:
                            key = '%s|%d' % (first, part + 1)
                        row = self.data['ledger'][key] = dict(spool=live[place], printer=run.get('printer'), slot=slot, name=str(run.get('name') or '')[:160], at=run.get('firstSeen') or int(time.time() * 1000), grams=0., load=stamp)
                        if swapped or (run.get('firstSeen') or 0) < stamp:     # puesta a mitad de impresión: solo cuenta desde ahora
                            row['skip'] = grams
                        changed = True
                    if row.get('fixed'):
                        continue
                    value = round(max(0., grams - row.get('skip', 0)), 2); state = run.get('status')
                    if now and slot in now:
                        row['live'] = True
                    elif row.get('live') and state != 'completed':
                        value, estimated = row['grams'], False      # cancelada o sin lectura: vale lo último que se midió
                    if abs(value - row['grams']) >= .05 or row.get('status') != state or row.get('estimated') != estimated:
                        row.update(grams=value, status=state, estimated=estimated); changed = True
            if len(self.data['ledger']) > 6000:
                self._fold()
            if changed:
                self._write()
            return [dict(self.data['spools'][sid], id=sid, remaining=self.remaining(sid)) for sid, old in before.items()
                    if not self.data['spools'][sid].get('unknown') and old > self.data['spools'][sid].get('low', LOW) >= self.remaining(sid)]

    def _fold(self):
        """Los apuntes más viejos pasan al peso de partida para que el archivo no crezca sin fin."""
        for key, row in sorted(self.data['ledger'].items(), key=lambda kv: kv[1]['at'])[:2000]:
            spool = self.data['spools'].get(row['spool'])
            if spool:
                spool['base'] = max(0., spool['base'] - max(0., row['grams'] - (spool.get('seen') or {}).pop(key, 0)))
            del self.data['ledger'][key]

    def check(self, printer, job):
        """Antes de imprimir: por cada ranura que se va a usar, si la bobina alcanza."""
        with self.lock:
            out = []
            for i, g in enumerate((job.get('stats') or {}).get('filamentG') or []):
                need = number(g) or 0; sid = self.data['slots'].get('%s|%d' % (printer, i + 1))
                if need <= .004 or sid not in self.data['spools'] or self.data['spools'][sid].get('unknown'):
                    continue
                s = self.data['spools'][sid]; left = self.remaining(sid)
                out.append(dict(slot=i + 1, spool=sid, number=s['number'], material=s['material'], brand=s.get('brand', ''), need=round(need, 1), remaining=left, enough=left >= need))
            return dict(ok=True, rows=out)


def with_told(palette, told):
    """058: en la paleta del Laminador, las ranuras confirmadas por la persona llevan el color y material de su bobina."""
    if not told:
        return palette
    palette = dict(palette); slots = {r.get('slot'): dict(r) for r in palette.get('slots') or [] if isinstance(r, dict)}
    for slot, s in told.items():
        if not re.fullmatch(r'#[0-9a-f]{6}', str(s.get('color') or '').lower()):
            continue
        row = slots.get(slot) or dict(slot=slot, present=True)
        row.update(color=s['color'].lower(), material=s['material'], subType=s.get('subType', ''), vendor=s.get('vendor', ''), selectable=True, state='configured', source='bobina', spool=s.get('spool'))
        slots[slot] = row
    palette['slots'] = [slots[k] for k in sorted(slots)]
    if not palette.get('available'):
        palette.update(available=True, source='Bobinas que indicaste', timestamp=int(time.time() * 1000))
    else:
        palette['source'] = str(palette.get('source') or '') + ' · con las bobinas que indicaste'
    return palette


STORE = None


def open_store(data):
    global STORE
    if STORE is None or STORE.path != Path(data) / 'bobinas.json':
        STORE = Store(Path(data) / 'bobinas.json')
    return STORE


def runs(b):
    with b.LOCK, b.connect() as c:
        rows = [json.loads(d) for (d,) in c.execute("SELECT data FROM records WHERE kind='run'")]
        rows += [r for (d,) in c.execute("SELECT data FROM records WHERE kind='monitor'") for r in [json.loads(d).get('run')] if r]
    return list({r['id']: r for r in rows if r.get('id')}.values())


def bambu_detail(native, rows):
    """Marca y tipo exactos que informa el AMS de Bambu Lab («PLA Matte»), que la lectura normal no conserva."""
    try:
        found = {}
        for box in (native.get('ams') or {}).get('ams') or []:
            for tray in box.get('tray') or []:
                kind = str(tray.get('tray_type') or ''); sub = str(tray.get('tray_sub_brands') or '')
                if sub:
                    found[int(box['id']) * 4 + int(tray['id']) + 1] = (sub[len(kind):] if kind and sub.startswith(kind) else sub).strip(' -')
        for r in rows or []:
            if r.get('slot') in found:
                r.update(subType=found[r['slot']], vendor='Bambu Lab')
    except (TypeError, ValueError, KeyError, AttributeError):
        pass


def install_bambu():
    import fleet_bambu
    original = fleet_bambu.normalized
    def normalized(d):
        result = original(d); bambu_detail(d.get('print') or {}, result.get('slots')); return result
    fleet_bambu.normalized = normalized


def sync(b, engines):
    store = open_store(b.DATA)
    for p in b.printers():
        r = b.READINGS.get(p['id'], {})
        if r.get('ok') and 0 <= time.time() - r.get('timestamp', 0) / 1000 < 20:
            store.observe(p['id'], r.get('slots'), r.get('status') in ('printing', 'paused', 'heating'))
    if not store.data['slots'] and not store.data['ledger']:
        return []
    with engines.lock:
        jobs = [dict(id=j.get('id'), stats=j.get('stats')) for j in engines.jobs.values()]
    rows = runs(b); now = {}
    try:
        import consumo_vivo
        for (pid, slot), v in consumo_vivo.current(b, jobs, rows).items():
            if not v['estimated']:
                now.setdefault(v['run'], {})[slot] = v['grams']
    except Exception:
        pass
    low = store.sync(rows, jobs, now)
    for s in low:
        try:
            import avisos
            avisos.emit(b, None, 'bobina', 'Queda poco filamento en la bobina n.º {a}: {b} g'.replace('{a}', str(s['number'])).replace('{b}', '%g' % s['remaining']))
        except Exception:
            pass
    return low


def action(b, engines, payload):
    store = open_store(b.DATA); kind = payload.get('action')
    if kind == 'load':
        result = store.load(payload, b.printers())
    elif kind == 'check':
        with engines.lock:
            job = json.loads(json.dumps(engines.jobs.get(payload.get('job')) or {}))
        result = store.check(payload.get('printer'), job)
    elif kind in ('save', 'weigh', 'archive', 'correct', 'answer', 'delete', 'merge', 'apart'):
        result = getattr(store, kind)(payload)
    else:
        raise ValueError('Solicitud no válida')
    return result


def install(b, engines):
    open_store(b.DATA)

    def loop():
        while True:
            time.sleep(20)
            try:
                sync(b, engines)
            except Exception:
                pass
    threading.Thread(target=loop, daemon=True, name='bobinas').start()
