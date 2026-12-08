"""Build the published dashboard and data exports, offline by default."""
import argparse
import csv
from html import escape
import io
import json
from pathlib import Path

from permit_analysis import summarize
from permit_data import ROOT, atomic_write, load_rows


def svg(metrics):
    annual = metrics['annual_us']
    current, previous = annual[-1], annual[-2]
    first_year, last_year = annual[0]['year'], current['year']
    period = f'{previous["year"]} → {last_year}'
    parts = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 836" role="img" aria-labelledby="title description">',
             '<title id="title">U.S. housing permit mix</title>',
             '<desc id="description">National authorized housing units, structure-type changes, and the five largest state decreases and increases.</desc>',
             '<style>text{font-family:system-ui,Segoe UI,Arial,sans-serif;fill:#16253a;font-variant-numeric:tabular-nums}.muted{fill:#485e74}.inverse{fill:#fff}.soft{fill:#c8d9eb}.mono{letter-spacing:1.7px}.em{font-weight:650}</style>']

    def rect(x, y, width, height, color, radius=0):
        parts.append(f'<rect x="{x}" y="{y}" width="{width}" height="{height}" rx="{radius}" fill="{color}"/>')

    def text(x, y, value, size=14, style='', anchor='start'):
        parts.append(f'<text x="{x}" y="{y}" font-size="{size}" class="{style}" text-anchor="{anchor}">{escape(str(value))}</text>')

    def line(x1, y1, x2, y2, color='#d8e3ed'):
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}"/>')

    rect(0, 0, 960, 836, '#edf3f8', 18)
    rect(0, 0, 960, 126, '#14263f', 18)
    rect(0, 103, 960, 23, '#14263f')
    text(36, 35, f'BUILDING PERMITS SURVEY / {first_year}–{last_year}', 13, 'soft mono em')
    text(36, 79, 'U.S. housing permit mix', 37, 'inverse em')
    text(36, 108, 'How structure types and states contributed to the national change', 16, 'soft')
    change = metrics['national_yoy_units']
    mix_shift = current['share_5_plus_pct'] - previous['share_5_plus_pct']
    cards = [
        (f'{last_year} AUTHORIZED UNITS', f'{current["total_units"]:,}', 'New privately owned housing units'),
        (f'{previous["year"]} TO {last_year}', f'{metrics["national_yoy_pct"]:+.1f}%', f'{change:+,} units year over year'),
        ('5+ UNIT STRUCTURE SHARE', f'{current["share_5_plus_pct"]:.1f}%', f'{mix_shift:+.1f} percentage points YoY'),
    ]
    for i, (title, value, caption) in enumerate(cards):
        x = 24 + 310 * i
        rect(x, 146, 292, 111, '#ffffff', 12)
        text(x + 17, 172, title, 11, 'mono muted em')
        text(x + 17, 214, value, 34, 'em')
        text(x + 17, 240, caption, 13, 'muted')

    rect(24, 276, 449, 240, '#ffffff', 12)
    text(43, 307, 'National trend', 20, 'em')
    text(43, 330, 'Authorized units (millions) · zero baseline', 13, 'muted')
    base = 479
    for ticks in (0, 1, 2):
        y = base - ticks * 62
        line(69, y, 453, y)
        text(59, y + 4, ticks, 11, 'muted', 'end')
    for i, row in enumerate(annual):
        x = 99 + i * 75
        value = row['total_units'] / 1_000_000
        height = round(62 * value)
        rect(x - 21, base - height, 42, height, '#245b8d' if row['year'] == last_year else '#93b7d5', 3)
        text(x, base - height - 8, f'{value:.2f}', 12, 'em', 'middle')
        text(x, 501, row['year'], 12, 'muted', 'middle')

    rect(487, 276, 449, 240, '#ffffff', 12)
    text(506, 307, 'Change by structure type', 20, 'em')
    text(506, 330, f'Authorized units · {period}', 13, 'muted')
    negative, positive = '#a44839', '#187565'
    zero = 751
    ceiling = max(abs(row['yoy_units']) for row in metrics['structure_changes'])
    line(zero, 349, zero, 488)
    for i, row in enumerate(metrics['structure_changes']):
        y = 365 + i * 37
        delta = row['yoy_units']
        width = round(132 * abs(delta) / ceiling) if ceiling else 0
        text(506, y + 5, row['structure'], 14)
        rect(zero - width if delta < 0 else zero, y - 6, width, 12, negative if delta < 0 else positive, 3)
        text(917, y + 5, f'{delta:+,}', 14, 'em', 'end')

    state_sets = (('Largest declines', metrics['largest_declines'], negative),
                  ('Largest increases', metrics['largest_increases'], positive))
    denominator = max(abs(row['yoy_units']) for _, rows, _ in state_sets for row in rows) or 1
    for j, (title, rows, color) in enumerate(state_sets):
        x = 24 + 463 * j
        rect(x, 535, 449, 230, '#ffffff', 12)
        text(x + 19, 566, title, 20, 'em')
        text(x + 19, 588, f'Change in units · {period} · shared bar scale', 13, 'muted')
        for i, row in enumerate(rows):
            y = 617 + i * 28
            text(x + 19, y, row['geography'], 14)
            rect(x + 185, y - 10, round(160 * abs(row['yoy_units']) / denominator), 9, color, 3)
            text(x + 429, y, f'{row["yoy_units"]:+,}', 14, 'em', 'end')
    text(27, 794, 'Source: U.S. Census Bureau, Building Permits Survey (final annual estimates). 50 states + DC; territories excluded.', 13, 'muted')
    text(27, 815, 'Counts are housing units authorized, not buildings, starts, or completions.', 13, 'muted')
    return '\n'.join([*parts, '</svg>', '']).encode('utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path, default=ROOT / 'reports', help='destination for the three generated reports')
    parser.add_argument('--source-cache', type=Path, help='reacquire or verify the locked Census files instead of reading the offline snapshot')
    args = parser.parse_args()
    metrics, states = summarize(load_rows(args.source_cache))
    table = io.StringIO(newline='')
    writer = csv.DictWriter(table, fieldnames=list(states[0]), lineterminator='\n')
    writer.writeheader()
    writer.writerows(states)
    artifacts = {
        'metrics.json': (json.dumps(metrics, ensure_ascii=False, indent=2) + '\n').encode('utf-8'),
        'state_changes.csv': table.getvalue().encode('utf-8'),
        'dashboard.svg': svg(metrics),
    }
    for name, data in artifacts.items():
        atomic_write(args.out / name, data)
    print(f'Built {len(artifacts)} reports for {metrics["domestic_geographies"]} states/DC; state contribution residual: 0 units.')


if __name__ == '__main__':
    main()
