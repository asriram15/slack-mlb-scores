"""Fetch only dates missing from the local mirror. Prefer validated full-day replacements."""
from download import RAW, acquire, schedule

if __name__ == '__main__':
    folder = RAW/'supplement'
    folder.mkdir(parents=True, exist_ok=True)
    dates = schedule(folder, 2025, False)
    missing = ['2025-05-19'] + [f'2025-09-{n}' for n in range(23,29)]
    for day in missing:
        print(acquire(folder, day, dates[day]))
