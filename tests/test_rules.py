import unittest

from smartvision.rules import AppearanceMemory, Detection, Rules

P = Detection(1, 0, (35, 5, 85, 130))
B = Detection(7, 24, (87, 80, 117, 127))
OTHER = Detection(2, 0, (120, 20, 165, 136))
FAR = Detection(1, 0, (260, 20, 300, 135))


def run(rules, t, *boxes):
    return rules.update(boxes, t, 320, 200)


def prepared(timeout=3):
    r = Rules(timeout=timeout)
    for t in (0, 0.5, 1, 1.5):
        people, items, events = run(r, t, P, B)
        assert not events
    assert items[0].owner == P.id
    return r


class TestRules(unittest.TestCase):
    def test_wait_30_seconds_and_alert_only_once(self):
        r = prepared(30)
        times = [t for t in range(2, 60) if run(r, t, FAR, B)[2]]
        self.assertEqual(times, [32])

    def test_return_before_timeout(self):
        r = prepared()
        for t in range(2, 12):
            people, items, alarms = run(r, t, B, *([P] if t >= 4 else []))
            self.assertFalse(alarms)
        self.assertEqual(items[0].state, "attended")

    def test_rearm_after_real_return(self):
        r = prepared()
        times = [t for t in range(2, 16) if run(r, t, B, *([P] if 6 <= t <= 8 else []))[2]]
        self.assertEqual(times, [5, 12])

    def test_passer_does_not_take_over(self):
        r = prepared()
        for t in (2, 3, 4):
            run(r, t, B, *([OTHER] if t == 3 else []))
        alarms = run(r, 5, B)[2]
        self.assertEqual(alarms[0].owner, 1)

    def test_guard_blocks_alarm(self):
        r = prepared()
        for t in range(2, 15):
            people, items, alarms = run(r, t, B, OTHER)
            self.assertFalse(alarms)
        self.assertEqual(items[0].state, "guarded")
        self.assertEqual(items[0].owner, 1)

    def test_ignore_object_present_from_start(self):
        r = Rules(timeout=2)
        for t in range(30):
            self.assertFalse(run(r, t, B)[2])

    def test_unlinked_option(self):
        r = Rules(timeout=2, require_owner=False)
        self.assertEqual([t for t in range(10) if run(r, t, B)[2]], [4])

    def test_stop_on_removal(self):
        r = prepared()
        run(r, 2, B)
        for t in (3, 4, 5, 6, 7):
            self.assertFalse(run(r, t)[2])
        self.assertFalse(r.items)

    def test_long_gap_forgets_association(self):
        r = prepared()
        run(r, 2, B)
        for t in range(6, 12):
            self.assertFalse(run(r, t, B)[2])

    def test_short_occlusion_and_id_swap(self):
        r = prepared()
        b2 = Detection(11, 26, B.box)
        run(r, 2, B)
        run(r, 2.3)
        for t in (3, 4, 5):
            _, items, events = run(r, t, b2)
        self.assertEqual(len(events), 1)
        self.assertEqual(items[0].uid, 1)

    def test_moving_object_does_not_alert(self):
        r = prepared()
        for t in range(2, 12):
            b = Detection(7, 24, (80 + 12 * t, 80, 110 + 12 * t, 127))
            self.assertFalse(run(r, t, b)[2])

    def test_region_uses_item_center(self):
        r = Rules(timeout=2, roi=(0.6, 0.1, 0.9, 0.9), require_owner=False)
        for t in range(10):
            self.assertFalse(run(r, t, B)[1])

    def test_two_objects_simultaneously(self):
        r = Rules(timeout=2)
        b2 = Detection(8, 67, (39, 78, 52, 90))
        run(r, 0, P, B, b2)
        run(r, 1, P, B, b2)
        for t in range(2, 5):
            _, items, events = run(r, t, B, b2)
        self.assertEqual({s.uid for s in events}, {1, 2})

    def test_short_term_appearance_recovery(self):
        m = AppearanceMemory()
        a = Detection(1, 0, P.box, 1, (0.0, 1.0))
        b = Detection(9, 0, P.box, 1, (0.0, 1.0))
        m.update([a], 0)
        self.assertEqual(m.update([b], 10)[0].id, 1)
        self.assertEqual(m.update([b], 110)[0].id, 9)

    def test_visible_ids_do_not_merge(self):
        m = AppearanceMemory()
        a = Detection(1, 0, P.box, 1, (0.0, 1.0))
        b = Detection(9, 0, OTHER.box, 1, (0.0, 1.0))
        m.update([a], 0)
        self.assertEqual({p.id for p in m.update([b, a], 1)}, {1, 9})


if __name__ == "__main__":
    unittest.main()
