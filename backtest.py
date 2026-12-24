#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
予測の当たり具合の確認。
過去の出船日に、ページ(index.html)と同じ計算でスコアを付け、実際の1人あたり釣果と比べる。

使い方: python3 backtest.py
注意:
  - 当日の実測(再解析)値で採点するので、10日前の予報を使う実際のページより有利な条件になる。
  - スコアの曲線は同じ期間の釣果を見て決めたものを含むため、独立した検証ではない。
  - 出船した日しか記録がない。
"""
import json
from collections import defaultdict
from statistics import mean
from build_model import LAT, LON, gj, fetch_sst, corr
import datetime

def piecewise(curve, x):
    if x <= curve[0][0]:
        return curve[0][1]
    for (a, ya), (b, yb) in zip(curve, curve[1:]):
        if a <= x <= b:
            return ya if b == a else ya + (yb - ya) * (x - a) / (b - a)
    return curve[-1][1]

def parts(S, d, sst, wave, wind):
    """index.html と同じ5要素(0〜1)。欠測の扱いも index.html に合わせる。"""
    st = sst.get(d)
    prev = sst.get((datetime.date.fromisoformat(d) - datetime.timedelta(days=7)).isoformat())
    trend = st - prev if st is not None and prev is not None else 0.3
    wv = wave.get(d)
    wd = wind.get(d)
    return {
        "sst": piecewise(S["sst_curve"], st) if st is not None else 0.5,
        "season": S["season_month"][str(int(d[5:7]))],
        "trend": piecewise(S["trend_curve"], trend),
        "wind": piecewise(S["wind_curve"], 15 if wd is None else wd),
        "wave": piecewise(S["wave_curve"], 1.0 if wv is None else wv),
    }

def score(weights, p):
    return 100 * sum(p[k] * w for k, w in weights.items())

def rank_of(S, s):
    return next((n for n, th in S["rank"] if s >= th), "E")

def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    out = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in order[i:j + 1]:
            out[k] = (i + j) / 2
        i = j + 1
    return out

def main():
    S = json.load(open("model.json", encoding="utf-8"))["scoring"]
    days = defaultdict(lambda: [0, 0])
    for r in json.load(open("shiira_catch.json", encoding="utf-8")):
        days[r["date"]][0] += r["caught"] or 0
        days[r["date"]][1] += r["anglers"] or 0
    days = {d: c / a for d, (c, a) in sorted(days.items()) if a}

    start = (datetime.date.fromisoformat(min(days)) - datetime.timedelta(days=8)).isoformat()
    end = max(days)
    q = f"latitude={LAT}&longitude={LON}&start_date={start}&end_date={end}&timezone=Asia%2FTokyo"
    sst = fetch_sst(start, end)
    m = gj(f"https://marine-api.open-meteo.com/v1/marine?{q}&daily=wave_height_max")["daily"]
    w = gj(f"https://archive-api.open-meteo.com/v1/archive?{q}&daily=wind_speed_10m_max")["daily"]
    wave = dict(zip(m["time"], m["wave_height_max"]))
    wind = dict(zip(w["time"], w["wind_speed_10m_max"]))
    for name, data in (("水温", sst), ("波", wave), ("風", wind)):
        print(f"{name}の欠測: {sum(data.get(d) is None for d in days)}/{len(days)}日")

    rows = [(d, cpa, parts(S, d, sst, wave, wind)) for d, cpa in days.items()]
    W = S["weights"]
    season_only = {"season": 1.0}

    for label, sel in (("全期間", rows),) + tuple(
            (y, [r for r in rows if r[0][:4] == y]) for y in sorted({d[:4] for d in days})):
        cpa = [r[1] for r in sel]
        print(f"\n== {label}: {len(sel)}日 平均{mean(cpa):.1f}本/人")
        by = defaultdict(list)
        for d, c, p in sel:
            by[rank_of(S, score(W, p))].append(c)
        for n, _ in S["rank"]:
            if by[n]:
                print(f"  ランク{n}: {len(by[n]):3d}日 平均{mean(by[n]):.1f}本/人")
        variants = [("今の式", W), ("月だけ", season_only)]
        variants += [(f"{k}抜き", {a: b for a, b in W.items() if a != k}) for k in W]
        for name, ww in variants:
            sc = [score(ww, r[2]) for r in sel]
            top = sorted(range(len(sel)), key=lambda i: -sc[i])[:max(1, len(sel) // 5)]
            print(f"  {name:10s} 順位相関 {corr(ranks(sc), ranks(cpa)):+.2f}"
                  f"  上位2割の日の平均 {mean(cpa[i] for i in top):.1f}本/人")

if __name__ == "__main__":
    main()
