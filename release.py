"""Rehearse qualifying release windows using offline checkpoint forecasts."""
import argparse
from collections import defaultdict
from dataclasses import dataclass
import json
from pathlib import Path


@dataclass(frozen=True)
class Span:
    first: int
    last: int

    def json(self):
        return [self.first, self.last]


def bounded(value, name, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f"{name} must be an integer from {low} to {high}")
    return value


def span(raw, name):
    if not isinstance(raw, list) or len(raw) != 2:
        raise ValueError(f"{name} must be an inclusive pair")
    first = bounded(raw[0], name, 0, 10**9)
    return Span(first, bounded(raw[1], name, first, 10**9))


def fields(raw, keys):
    if not isinstance(raw, dict) or raw.keys() != set(keys.split()):
        raise ValueError(f"expected fields: {keys}")
    return raw


def blocking(own, rival, ahead, behind):
    # The entire own interval must lie before or after the rival's interval.
    # Exactly meeting either headway is acceptable on the integer grid.
    return Span(rival.first - ahead - own.last + 1,
                rival.last + behind - own.first - 1)


def gaps(window, blocked):
    remaining = window.first
    for hold in sorted(blocked, key=lambda x: (x.first, x.last)):
        if hold.first > remaining:
            yield Span(remaining, hold.first - 1)
        remaining = max(remaining, hold.last + 1)
    if remaining <= window.last:
        yield Span(remaining, window.last)


def analyse(raw):
    fields(raw, "search_ms horizon_ms ahead_ms behind_ms minimum_window_ms checkpoints cars")
    search = span(raw["search_ms"], "search_ms")
    horizon = span(raw["horizon_ms"], "horizon_ms")
    ahead = bounded(raw["ahead_ms"], "ahead_ms", 0, 100000)
    behind = bounded(raw["behind_ms"], "behind_ms", 0, 100000)
    minimum = bounded(raw["minimum_window_ms"], "minimum_window_ms", 0, 100000)
    own = raw["checkpoints"]
    if not isinstance(own, dict) or not 1 <= len(own) <= 100 or any(not k.strip() for k in own):
        raise ValueError("provide 1 to 100 named checkpoints in travel order")
    targets = {key: span(value, key) for key, value in own.items()}
    starts = list(targets.values())
    if any(x.first >= y.first or x.last >= y.last for x, y in zip(starts, starts[1:])):
        raise ValueError("both bounds must advance in checkpoint order")
    cars = raw["cars"]
    if not isinstance(cars, dict) or not 1 <= len(cars) <= 30:
        raise ValueError("provide 1 to 30 forecast cars")
    forecast = defaultdict(list)
    for car, predictions in sorted(cars.items()):
        if not car.strip() or not isinstance(predictions, dict) or predictions.keys() != targets.keys():
            raise ValueError(f"{car}: each checkpoint needs a forecast list, including known-clear points")
        for key, passes in predictions.items():
            if not isinstance(passes, list) or len(passes) > 5:
                raise ValueError(f"{car}/{key}: expected a list of up to five passages")
            previous = -1
            for p in passes:
                rival = span(p, f"{car}/{key}")
                if not horizon.first <= rival.first <= rival.last <= horizon.last or rival.first <= previous:
                    raise ValueError(f"{car}/{key}: passages must be ordered, disjoint, and within horizon")
                previous = rival.last
                forecast[key].append((car, rival))

    # The forecast must cover the requested headway on both sides of our passage.
    covered = Span(max(search.first, horizon.first + behind - starts[0].first),
                   min(search.last, horizon.last - ahead - starts[-1].last))
    report = dict(search_ms=search.json(), evaluated_ms=None, windows=[], blockers=[],
                  earliest_release_ms=None)
    if covered.first > covered.last:
        return report
    report["evaluated_ms"] = covered.json()
    blocked = []
    for checkpoint, own_pass in targets.items():
        for car, rival in forecast[checkpoint]:
            hold = blocking(own_pass, rival, ahead, behind)
            clipped = Span(max(hold.first, covered.first), min(hold.last, covered.last))
            if clipped.first <= clipped.last:
                blocked.append(clipped)
                report["blockers"].append(dict(car=car, checkpoint=checkpoint,
                                               passage_ms=rival.json(), release_hold_ms=clipped.json()))
    for window in gaps(covered, blocked):
        qualifies = window.last - window.first >= minimum
        report["windows"].append(dict(release_ms=window.json(), meets_minimum=qualifies))
        if qualifies and report["earliest_release_ms"] is None:
            report["earliest_release_ms"] = window.first
    return report


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("forecast", type=Path)
    args = parser.parse_args()
    try:
        result = analyse(json.loads(args.forecast.read_text(encoding="utf8"), object_pairs_hook=unique))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return int(result["earliest_release_ms"] is None)


if __name__ == "__main__":
    raise SystemExit(main())
