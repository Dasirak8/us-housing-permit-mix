"""Compute analytics from the validated annual permit panel using SQLite."""
from contextlib import closing
import sqlite3

from permit_data import COUNTS, ROOT

STRUCTURES = ('1 unit', '2 units', '3–4 units', '5+ units')


def summarize(rows):
    with closing(sqlite3.connect(':memory:')) as connection:
        connection.row_factory = sqlite3.Row
        connection.executescript((ROOT / 'analysis.sql').read_text(encoding='utf-8'))
        connection.executemany('INSERT INTO permits VALUES (?, ?, ?, ?, ?, ?, ?)', rows)
        annual = [dict(row) for row in connection.execute('SELECT * FROM annual_us ORDER BY year')]
        previous, current = annual[-2:]
        states = [dict(row) for row in connection.execute(
            'SELECT * FROM state_changes WHERE year = ? ORDER BY yoy_units DESC, fips', (current['year'],)
        )]
    change = current['total_units'] - previous['total_units']
    mix = [
        {'structure': label, 'prior_units': previous[key], 'current_units': current[key],
         'yoy_units': current[key] - previous[key]}
        for label, key in zip(STRUCTURES, COUNTS, strict=True)
    ]
    residual = change - sum(row['yoy_units'] for row in states)
    if residual != 0 or any(
        row['yoy_units'] != sum(state[f'yoy_{key}'] for state in states)
        for row, key in zip(mix, COUNTS, strict=True)
    ):
        raise ValueError('State contributions do not reconcile to national totals')
    return {
        'comparison_years': [previous['year'], current['year']],
        'domestic_geographies': len(states),
        'annual_us': annual,
        'national_yoy_units': change,
        'national_yoy_pct': 100 * change / previous['total_units'],
        'domestic_contribution_residual_units': residual,
        'structure_changes': mix,
        'largest_declines': sorted(states, key=lambda r: (r['yoy_units'], r['fips']))[:5],
        'largest_increases': states[:5],
    }, states
