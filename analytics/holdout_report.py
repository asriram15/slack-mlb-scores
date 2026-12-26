"""Create the static figure and per-game results for the June holdout."""
import csv
from collections import Counter
from pathlib import Path
from holdout import CUTOFF, metrics, replay

DOCS = Path(__file__).resolve().parents[1] / 'docs'


def by_game(games, fitted, original):
    with (DOCS / 'june26_results.csv').open('w', newline='') as f:
        writer = csv.writer(f, lineterminator='\n')
        writer.writerow(['date', 'away', 'home', 'game', 'appearances', 'high', 'caught',
                         'missed', 'extra', 'statcast_mae', 'original_mae', 'source'])
        for game, g in games.items():
            a, b = (metrics([r for r in rows if r['game'] == game]) for rows in (fitted, original))
            writer.writerow([g['date'], g['away'], g['home'], game, a['estimates'],
                             a['tp'] + a['fn'], a['tp'], a['fn'], a['fp'],
                             round(a['mae'], 5), round(b['mae'], 5), g['source']])


def figure(rows):
    stats = metrics(rows)
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 670" width="1080" height="670" role="img">',
           '<title>FanGraphs and estimated leverage, June 2026</title>',
           '<desc>Full range and close-up of the alert boundary. The only missed appearance had LI 2.03 and an estimate of 1.835.</desc>',
           '<rect width="1080" height="670" fill="#f6f8fb"/>',
           '<g font-family="Helvetica Neue, Arial, sans-serif" fill="#152d46">']

    def label(x, y, s, size=14, weight=400, anchor='start', color='#152d46'):
        svg.append(f'<text x="{x}" y="{y}" font-size="{size}" font-weight="{weight}" '
                   f'text-anchor="{anchor}" fill="{color}">{s}</text>')

    def line(x, y, x2, y2, color='#dae3e9', dash=''):
        svg.append(f'<path d="M{x:.2f} {y:.2f} L{x2:.2f} {y2:.2f}" stroke="{color}" {dash}/>')

    label(48, 36, 'MLB   /   JUNE 1–9, 2026      +      30 REGULAR-SEASON GAMES', 13, 700, color='#087568')
    label(48, 78, 'How closely did the Statcast model match FanGraphs?', 32, 700)
    label(48, 110, f"{stats['tp']} of {stats['tp']+stats['fn']} high-leverage appearances caught at {CUTOFF}   ·   "
                   f"{stats['fp']} extra flags   ·   {stats['mae']:.3f} mean absolute error", 18)
    colors = {'hit': '#08796c', 'low': '#6e8198', 'extra': '#c76804', 'miss': '#b61c4e'}
    labels = [('hit', 'Caught'), ('low', 'Below both cutoffs'), ('extra', 'Extra flag'), ('miss', 'Missed')]
    for x, (key, text) in zip([48, 160, 355, 488], labels):
        svg.append(f'<circle cx="{x+5}" cy="144" r="5" fill="{colors[key]}"/>')
        label(x+18, 149, text)
    label(1026, 149, 'Diagonal = exact agreement', anchor='end')
    for left, low, high, title, ticks in [
            (88, 0, 9, 'All 2,318 plate appearances', range(10)),
            (607, 1.4, 2.6, 'Near the alert cutoff', [1.4,1.6,1.8,2,2.2,2.4,2.6])]:
        top, side = 210, 390
        def x(v):
            return left + (v-low)*side/(high-low)
        def y(v):
            return top+side - (v-low)*side/(high-low)
        label(left, top-20, title, 18, 700)
        svg.append(f'<rect x="{left}" y="{top}" width="{side}" height="{side}" fill="white"/>')
        for t in ticks:
            line(x(t),top,x(t),top+side)
            line(left,y(t),left+side,y(t))
            label(x(t), top+side+20, t, 13, anchor='middle')
            label(left-10, y(t)+4, t, 13, anchor='end')
        label(left+side/2, top+side+48, 'FanGraphs LI', 15, 600, 'middle')
        svg.append(f'<text transform="translate({left-47} {top+side/2}) rotate(-90)" text-anchor="middle" font-size="15" font-weight="600">Estimated LI</text>')
        line(left,top+side,left+side,top,'#607389')
        dash = 'stroke-dasharray="5 4"'
        line(left,y(CUTOFF),left+side,y(CUTOFF),'#954d04',dash)
        line(x(2),top,x(2),top+side,'#954d04',dash)
        points = Counter((r['reference_li'],r['estimated_li']) for r in rows)
        for (a,b), n in points.items():
            if not (low <= a <= high and low <= b <= high):
                continue
            key = ('hit' if a >= 2 else 'extra') if b >= CUTOFF else ('miss' if a >= 2 else 'low')
            if key == 'miss':
                continue
            svg.append(f'<circle cx="{x(a):.2f}" cy="{y(b):.2f}" r="{min(6,2+n**.5):.1f}" '
                       f'fill="{colors[key]}" opacity=".65"><title>FanGraphs {a:.2f}, model {b:.3f}, n={n}</title></circle>')
        for r in rows:
            if r['reference_li'] >= 2 and r['flag'] == '0':
                mx, my = x(r['reference_li']), y(r['estimated_li'])
                svg.append(f'<circle cx="{mx}" cy="{my}" r="6" fill="#b61c4e" stroke="white" stroke-width="2"/>')
                if low:
                    line(mx+3, my+5, mx+45, my+58, '#b61c4e')
                    label(mx+25, my+80, 'Only miss', 15, 700, color='#b61c4e')
                    label(mx+25, my+100, '2.03 vs 1.835', 14)
        if low:
            label(left+side-6,y(CUTOFF)-7, '1.85', 13, 600, 'end', '#954d04')
    svg.append('</g></svg>')
    (DOCS / 'june26_leverage.svg').write_text('\n'.join(svg)+'\n')


if __name__ == '__main__':
    games, fitted, original = replay()
    by_game(games, fitted, original)
    figure(fitted)
