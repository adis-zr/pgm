"""Derived counts, pairs and clock comparisons for inspection after assess.py."""
import csv
import json
import sys
from pathlib import Path


def summarize(folder):
    data = list(csv.DictReader((folder / "results.csv").open()))
    index = {r["id"]: r for r in data}
    if len(data) != len(index):
        raise ValueError("duplicate trial")
    result = {"jobs": len(data), "models": len({r["model"] for r in data})}
    primary = [r for r in data if r["arm"] == "new"]
    def done(r):
        return int(r["complete"])
    def pairs(rows):
        both, lost, gained, neither = [], [], [], []
        for r in rows:
            name = r["id"].rsplit("-", 1)[0]
            b = index[name + "-auto"]
            if any(r[k] != b[k] for k in ("K","hash","evidence_hash","seed","scope","eps","delta","outer")):
                raise ValueError(name)
            (both if done(b) and done(r) else lost if done(b) else gained if done(r) else neither).append(name)
        return dict(n=len(rows), fm44=len(both)+len(gained), main=len(both)+len(lost),
                    gains=len(gained), losses=len(lost), both=both, gained=gained, lost=lost, neither=neither)
    result["pairs"] = {}
    for name in ("all","exposed","fresh"):
        rows = [r for r in primary if name == "all" or r["part"] == name]
        result["pairs"][name] = pairs(rows)
        result["pairs"][name+"_first"] = pairs([r for r in rows if r["rep"]=="0"])
    result["anchors"] = {}
    for arm in ("new","auto","response"):
        anchors = [index[f"{n}-A-{rep}-{arm}"] for n in ("C64","E64","FC64","FE64") for rep in range(2)]
        result["anchors"][arm] = dict(n=len(anchors), complete=sum(map(done,anchors)),
            wall=[float(r["owned"]) for r in anchors], radius=[float(r["radius"]) if r["radius"] else None for r in anchors])
    result["cold_seconds"] = {}
    for n in ("B24","O24","FB24","DBN_11","FB26","FO26","FB28","FB30"):
        target = index[n+"-A-0-new"]
        arms = [r for r in data if r["model"]==n and r["scope"]=="A" and r["rep"]=="0" and
                r["arm"] in ("auto","support","stream") and done(r)]
        best = min(arms, key=lambda r: float(r["owned"])) if arms else None
        t = float(target["owned"])
        result["cold_seconds"][n] = dict(fm44=t if done(target) else None, accepted_arm=best["arm"] if best else None,
            accepted=float(best["owned"]) if best else None, ratio=float(best["owned"])/t if best and done(target) else None)
    result["fit"] = {}
    for arm in ("identity","scalar","new","unit"):
        rows = [index[f"{n}-A-0-{arm}"] for n in ("C64","E64","FC64","FE64","E96")]
        result["fit"][arm] = [r["model"] for r in rows if done(r)]
    for route in ("split","pac"):
        rows = [r for r in primary if r["route"]==route and done(r)]
        checked = [r for r in rows if r["truth"]=="1"]
        result[route] = dict(completed=len(rows), original_reference_calls=len(checked),
            original_coordinates=sum(int(r["K"]) for r in checked),original_misses=sum(int(r["box_misses"]) for r in checked),
            max_original_error=max(float(r["worst_error"]) for r in checked),
            missing_original_reference=[r["id"] for r in rows if r not in checked])
    bp = [r for r in data if r["arm"]=="BP_FAST" and r["truth"]=="1"]
    result["bp_original"] = dict(n=len(bp),returned=sum(r["outcome"]=="POINT" for r in bp),
        misses=[r["model"] for r in bp if r["outcome"]=="POINT" and r["point_test"]=="False"])
    return result


if __name__ == "__main__":
    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
