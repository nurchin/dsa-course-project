"""FR-3.3 cross-check: the engine against a small, independent reference model.

The model keeps plain Python dictionaries and lists, computes travel times
with Floyd-Warshall instead of Dijkstra, and applies the Section 2 rules by
brute force (sort every pending request, try every vehicle). Random sessions
are run through both; every DISPATCH must choose the same request, the same
vehicle and the same cost, and every COMPLETE, CANCEL, CLOSE and REOPEN must
be accepted or rejected exactly when the model says so.
"""
import random
import unittest

from clede.engine import Engine

INF = float("inf")


class ReferenceModel:
    def __init__(self, names):
        self.names = names
        self.roads = {}       # (a, b) with a < b in names order -> [weight, open]
        self.vehicles = {}    # id -> {"at", "routine", "emergency", "busy"}
        self.packages = {}    # id -> destination
        self.requests = {}    # id -> {"kind", "dest", "arrival", "urgency", "state", "vehicle"}

    def key(self, a, b):
        return (a, b) if self.names.index(a) < self.names.index(b) else (b, a)

    def distances(self):
        n = len(self.names)
        dist = [[0 if i == j else INF for j in range(n)] for i in range(n)]
        for (a, b), (weight, is_open) in self.roads.items():
            if is_open:
                i, j = self.names.index(a), self.names.index(b)
                dist[i][j] = dist[j][i] = min(dist[i][j], weight)
        for k in range(n):
            for i in range(n):
                for j in range(n):
                    if dist[i][k] + dist[k][j] < dist[i][j]:
                        dist[i][j] = dist[i][k] + dist[k][j]
        return dist

    def choose(self):
        """(request id, vehicle id, cost) the rules require, or None."""
        dist = self.distances()
        pending = [(rid, r) for rid, r in self.requests.items() if r["state"] == "pending"]
        emergencies = sorted((p for p in pending if p[1]["kind"] == "emergency"),
                             key=lambda p: (-p[1]["urgency"], p[1]["arrival"]))
        routine = sorted((p for p in pending if p[1]["kind"] == "routine"), key=lambda p: p[1]["arrival"])
        for rid, request in emergencies + routine:
            options = []
            for vid, vehicle in self.vehicles.items():
                if vehicle["busy"] or not vehicle[request["kind"]]:
                    continue
                cost = dist[self.names.index(vehicle["at"])][self.names.index(request["dest"])]
                if cost < INF:
                    options.append((cost, vid))
            if options:
                cost, vid = min(options)
                return rid, vid, cost
        return None


def random_session(seed):
    rng = random.Random(seed)
    names = [f"N{i}" for i in range(rng.randint(4, 8))]
    engine = Engine(balanced_index=seed % 2 == 0)
    model = ReferenceModel(names)
    script = ["VERTEX " + " ".join(names)]
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            if rng.random() < 0.35:
                weight = rng.randint(0, 9)
                script.append(f"ROAD {names[i]} {names[j]} {weight}")
                model.roads[(names[i], names[j])] = [weight, True]
    for line in script:
        assert engine.execute(line).ok, line
    return rng, engine, model


class ReferenceModelTest(unittest.TestCase):
    def check_dispatch(self, engine, model, outcome):
        expected = model.choose()
        first = outcome.lines[0]
        if expected is None:
            self.assertTrue(first.startswith("NO ASSIGNMENT POSSIBLE"), outcome.lines)
            return
        rid, vid, cost = expected
        self.assertTrue(first.startswith(f"DISPATCHED: {rid} "), (expected, outcome.lines))
        self.assertIn(f"-> {vid} at {model.vehicles[vid]['at']}", first)
        route_text, cost_text = outcome.lines[1].strip()[len("route "):].split(", cost ")
        self.assertEqual(int(cost_text), cost)
        # The route must start at the vehicle, end at the destination,
        # use only open roads, and add up to the cost.
        path = route_text.split("-")
        self.assertEqual(path[0], model.vehicles[vid]["at"])
        self.assertEqual(path[-1], model.requests[rid]["dest"])
        total = 0
        for a, b in zip(path, path[1:]):
            weight, is_open = model.roads[model.key(a, b)]
            self.assertTrue(is_open, f"route uses closed road {a}-{b}")
            total += weight
        self.assertEqual(total, cost)
        model.requests[rid]["state"] = "assigned"
        model.requests[rid]["vehicle"] = vid
        model.vehicles[vid]["busy"] = True

    def test_engine_matches_the_reference_model(self):
        dispatches = assignments = 0
        for seed in range(150):
            rng, engine, model = random_session(seed)
            names = model.names
            vehicle_ids = [f"V{i}" for i in range(6)]
            package_ids = [f"P{i}" for i in range(8)]
            request_ids = [f"R{i}" for i in range(14)]
            for _ in range(250):
                roll = rng.random()
                if roll < 0.12:
                    vid, at = rng.choice(vehicle_ids), rng.choice(names)
                    caps = rng.choice(["ROUTINE", "EMERGENCY", "BOTH"])
                    outcome = engine.execute(f"VEHICLE {vid} {at} {caps}")
                    self.assertEqual(outcome.ok, vid not in model.vehicles)
                    if outcome.ok:
                        model.vehicles[vid] = {"at": at, "routine": caps != "EMERGENCY",
                                               "emergency": caps != "ROUTINE", "busy": False}
                elif roll < 0.2:
                    pid, dest = rng.choice(package_ids), rng.choice(names)
                    if engine.execute(f"PACKAGE {pid} {dest}").ok:
                        model.packages[pid] = dest
                elif roll < 0.32:
                    rid, pid = rng.choice(request_ids), rng.choice(package_ids)
                    if engine.execute(f"ROUTINE {rid} {pid}").ok:
                        model.requests[rid] = {"kind": "routine", "dest": model.packages[pid], "state": "pending",
                                               "arrival": len(model.requests) + 1, "urgency": None,
                                               "vehicle": None}
                elif roll < 0.44:
                    rid, dest, urgency = rng.choice(request_ids), rng.choice(names), rng.randint(1, 5)
                    outcome = engine.execute(f"EMERGENCY {rid} {dest} {urgency}")
                    self.assertEqual(outcome.ok, rid not in model.requests)
                    if outcome.ok:
                        model.requests[rid] = {"kind": "emergency", "dest": dest, "state": "pending",
                                               "arrival": len(model.requests) + 1, "urgency": urgency,
                                               "vehicle": None}
                elif roll < 0.66:
                    outcome = engine.execute("DISPATCH")
                    self.check_dispatch(engine, model, outcome)
                    dispatches += 1
                    assignments += outcome.lines[0].startswith("DISPATCHED")
                elif roll < 0.78:
                    assigned = sorted(r for r, q in model.requests.items() if q["state"] == "assigned")
                    rid = rng.choice(assigned) if assigned and rng.random() < 0.8 else rng.choice(request_ids)
                    outcome = engine.execute(f"COMPLETE {rid}")
                    request = model.requests.get(rid)
                    self.assertEqual(outcome.ok, request is not None and request["state"] == "assigned")
                    if outcome.ok:
                        request["state"] = "completed"
                        vehicle = model.vehicles[request["vehicle"]]
                        vehicle["busy"], vehicle["at"] = False, request["dest"]
                elif roll < 0.86:
                    rid = rng.choice(request_ids)
                    outcome = engine.execute(f"CANCEL {rid}")
                    request = model.requests.get(rid)
                    self.assertEqual(outcome.ok, request is not None and request["state"] == "pending")
                    if outcome.ok:
                        request["state"] = "cancelled"
                elif roll < 0.95:
                    a, b = rng.sample(names, 2)
                    road = model.roads.get(model.key(a, b))
                    close = rng.random() < 0.6
                    outcome = engine.execute(f"{'CLOSE' if close else 'REOPEN'} {a} {b}")
                    self.assertEqual(outcome.ok, road is not None and road[1] == close)
                    if outcome.ok:
                        road[1] = not close
                else:
                    vid = rng.choice(vehicle_ids)
                    outcome = engine.execute(f"REMOVE VEHICLE {vid}")
                    vehicle = model.vehicles.get(vid)
                    self.assertEqual(outcome.ok, vehicle is not None and not vehicle["busy"])
                    if outcome.ok:
                        del model.vehicles[vid]
            self.assertEqual(engine.check_consistency(), [], f"seed {seed}")
        self.assertGreater(dispatches, 7000)
        self.assertGreater(assignments, 1500)


if __name__ == "__main__":
    unittest.main()
