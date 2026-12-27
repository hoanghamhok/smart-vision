"""Temporal association and alert policy. All coordinates are pixels, time is source seconds."""

from collections import deque
from dataclasses import dataclass
from math import dist, hypot

from .settings import CLASSES, UNKNOWN, WORLD_START

Box = tuple[float, float, float, float]


@dataclass(frozen=True)
class Detection:
    id: int
    kind: int
    box: Box
    score: float = 1.0
    appearance: tuple | None = None
    prompt: str = ""

    @property
    def label(self):
        if self.kind == UNKNOWN:
            return "Vật chưa xác định"
        return self.prompt or CLASSES.get(self.kind, "Người")

    @property
    def method(self):
        if self.kind == UNKNOWN:
            return "Background"
        return "YOLO-World" if self.kind >= WORLD_START else "YOLO11"

    @property
    def center(self):
        x, y, r, b = self.box
        return (x + r) / 2, (y + b) / 2


@dataclass
class Item:
    uid: int
    det: Detection
    anchor: tuple
    stable_from: float
    seen: float
    owner: int | None = None
    nearby: int | None = None
    nearby_from: float = 0
    alone_from: float | None = None
    alarmed: bool = False
    state: str = "new"
    elapsed: float = 0


def overlap(a, b):
    def area(v):
        return (v[2] - v[0]) * (v[3] - v[1])

    common = max(0, min(a[2], b[2]) - max(a[0], b[0])) * max(0, min(a[3], b[3]) - max(a[1], b[1]))
    return common / max(1, area(a) + area(b) - common)


def distance(person, obj):
    """Distance from object centre to person rectangle, relative to person height."""
    x, y = obj.center
    left, t, r, b = person.box
    return hypot(max(0, left - x, x - r), max(0, t - y, y - b)) / max(1, b - t)


class AppearanceMemory:
    """Local, short-lived colour descriptor. Never match two visible people to one ID."""

    def __init__(self):
        self.gallery = {}
        self.alias = {}

    def update(self, people, now):
        from dataclasses import replace

        self.gallery = {k: v for k, v in self.gallery.items() if now - v[0] <= 90}
        self.alias = {k: v for k, v in self.alias.items() if v in self.gallery}
        result, claimed = [], set()
        for p in sorted(people, key=lambda d: d.id not in self.alias):
            uid = self.alias.get(p.id)
            if uid in claimed:
                uid = None
            if uid is None and p.appearance:
                matches = []
                for old, (last, feat, box) in self.gallery.items():
                    if old in claimed or not feat or now - last < 0.25:
                        continue
                    sim = sum(a * b for a, b in zip(p.appearance, feat))
                    matches.append((sim, old))
                matches.sort(reverse=True)
                if (
                    matches
                    and matches[0][0] >= 0.94
                    and (len(matches) == 1 or matches[0][0] - matches[1][0] > 0.04)
                ):
                    uid = matches[0][1]
            if uid is None:
                uid = p.id
                while uid in claimed:
                    uid += 1000000
            claimed.add(uid)
            self.alias[p.id] = uid
            self.gallery[uid] = now, p.appearance, p.box
            result.append(replace(p, id=uid))
        return result


class Rules:
    """One call per processed frame including frames without detections."""

    def __init__(self, timeout=30, radius=0.45, roi=None, require_owner=True):
        self.timeout, self.radius = timeout, radius
        self.roi, self.require_owner = roi, require_owner
        self.items = {}
        self.people = AppearanceMemory()
        self.serial = 0
        self.history = deque(maxlen=60)

    def recent_owner(self, obj, now):
        """Use recent sustained proximity if a person occluded the new object."""
        spans = {}
        for t, people in self.history:
            if now - t > 2.5:
                continue
            for person in people:
                gap = distance(person, obj)
                if gap > self.radius:
                    continue
                first, prev, total = spans.get(person.id, (t, t, 0))
                if t - prev > 0.6:
                    first, total = t, 0
                spans[person.id] = (first, t, total + 1)
        candidates = [
            (last, count, uid)
            for uid, (first, last, count) in spans.items()
            if last - first >= 0.5 and count >= 3
        ]
        return max(candidates)[-1] if candidates else None

    def _inside(self, obj, width, height):
        if not self.roi:
            return True
        left, t, r, b = self.roi
        x, y = obj.center
        return left <= x / width <= r and t <= y / height <= b

    def update(self, detections, now, width, height):
        people = self.people.update([d for d in detections if d.kind == 0], now)
        self.history.append((now, people))
        visible, alerts = [], []
        self.items = {k: s for k, s in self.items.items() if now - s.seen <= 1.5}
        objects = [d for d in detections if d.kind and self._inside(d, width, height)]
        # Prefer persistent tracker IDs before trying to bridge a short ID change.
        old_ids = {s.det.id for s in self.items.values()}
        used = set()
        for d in sorted(objects, key=lambda x: x.id not in old_ids):
            possible = [
                s
                for s in self.items.values()
                if s.uid not in used
                and (
                    s.det.kind == d.kind
                    or {s.det.kind, d.kind} <= {24, 26, 28}
                    or (max(s.det.kind, d.kind) >= UNKNOWN and overlap(s.det.box, d.box) >= 0.3)
                )
            ]
            s = next((s for s in possible if s.det.id == d.id), None)
            if s is None and possible:
                best = max(possible, key=lambda s: overlap(s.det.box, d.box))
                if overlap(best.det.box, d.box) >= 0.48:
                    s = best
            if s is None:
                self.serial += 1
                s = Item(self.serial, d, d.center, now, now)
                if d.kind >= UNKNOWN:
                    s.owner = self.recent_owner(d, now)
                self.items[s.uid] = s
            used.add(s.uid)
            s.seen, s.det = now, d
            x, y, r, b = d.box
            moved = dist(d.center, s.anchor) > max(5, height * 0.009, 0.22 * max(r - x, b - y))
            if moved:
                s.anchor, s.stable_from = d.center, now
                s.alone_from, s.alarmed = None, False
            near = [p for p in people if distance(p, d) <= self.radius]
            owner_here = any(p.id == s.owner for p in near)
            person = min(
                near,
                key=lambda p: (p.id != s.owner, distance(p, d), dist(p.center, d.center)),
                default=None,
            )
            candidate = person.id if person else None
            if candidate != s.nearby:
                s.nearby, s.nearby_from = candidate, now
            # Require sustained proximity. A passer-by alone must not reset the timer.
            if person and s.owner is None and now - s.nearby_from >= 0.5:
                s.owner, owner_here = candidate, True
            watched = owner_here or (person is not None and now - s.nearby_from >= 2.5)
            s.elapsed = 0
            if watched:
                s.alone_from = None
                if now - s.nearby_from >= 1.0:
                    s.alarmed = False
                s.state = "attended" if owner_here else "guarded"
            elif s.owner is None and self.require_owner:
                s.state = "new"
            elif now - s.stable_from < 1.2:
                s.state = "moving"
            else:
                if s.alone_from is None:
                    s.alone_from = now
                s.elapsed = max(0, now - s.alone_from)
                if s.elapsed >= self.timeout and not s.alarmed and person is None:
                    s.alarmed = True
                    alerts.append(s)
                s.state = "alert" if s.alarmed else "waiting"
            visible.append(s)
        return people, visible, alerts
