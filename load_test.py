"""Bounded smoke load against the local Orbit service only."""

from concurrent.futures import ThreadPoolExecutor

from app import probe

if __name__ == "__main__":
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: probe(), range(40)))
    times = sorted(ms for code, ms in results if code == 200)
    print(f"{len(times)}/40 successful")
    if len(times) != 40:
        raise SystemExit(1)
    print("P95 (ms):", times[37])
