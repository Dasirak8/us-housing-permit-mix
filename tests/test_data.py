import csv
import hashlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from permit_data import locked_bytes, parse_annual, validate, STATES, YEARS


def sample(extra=()):
    first = ['Survey', 'FIPS', 'Region', 'Division', 'State', '', '1-unit', '', '', '2-units', '', '', '3-4 units', '', '', '5+ units']
    second = ['Date', 'State', 'Code', 'Code', 'Name'] + ['Bldgs', 'Units', 'Value'] * 8
    row = ['202599', '01', '3', '6', 'Alabama'] + ['99', '7', '99'] * 4 + ['88'] * 12
    out = io.StringIO()
    csv.writer(out).writerows([first, second, [' '], row, *extra])
    return out.getvalue().encode('ascii')


def panel():
    return [(y, code, code, 10, 4, 2, 1) for y in YEARS for code in sorted(STATES)] + [
        (y, 'US', 'United States', 510, 204, 102, 51) for y in YEARS
    ]


class DataTests(unittest.TestCase):
    def test_extracts_units_including_imputation_not_buildings_or_reported_only(self):
        territory = ['202599', '72', '0', '0', 'Puerto Rico'] + ['88'] * 24
        self.assertEqual(parse_annual(sample([territory]), 2025), [(2025, '01', 'Alabama', 7, 7, 7, 7)])

    def test_2021_excludes_territory_with_legacy_code(self):
        territory = ['202599', '43', '0', '0', 'Puerto Rico'] + ['88'] * 24
        payload = sample([territory]).replace(b'202599', b'202199')
        self.assertEqual(parse_annual(payload, 2021), [(2021, '01', 'Alabama', 7, 7, 7, 7)])

    def test_wrong_reference_period_rejected(self):
        with self.assertRaisesRegex(ValueError, 'period'):
            parse_annual(sample().replace(b'202599', b'202512'), 2025)

    def test_roster_cannot_silently_drop_zero_state(self):
        with self.assertRaisesRegex(ValueError, 'coverage'):
            validate(panel()[1:])

    def test_duplicated_keys_rejected(self):
        rows = panel()
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            validate(rows + [rows[0]])

    def test_national_reconciliation_by_year_and_structure(self):
        rows = panel()
        validate(rows)
        rows[0] = (2021, '01', '01', 9, 5, 2, 1)
        with self.assertRaisesRegex(ValueError, 'reconciliation'):
            validate(rows)

    def test_mismatched_cache_is_not_overwritten(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / 'file.txt'
            path.write_bytes(b'bad')
            lock = {'sha256': hashlib.sha256(b'abc').hexdigest(), 'bytes': 3}
            with self.assertRaisesRegex(ValueError, 'integrity'):
                locked_bytes(path, lock)
            self.assertEqual(path.read_bytes(), b'bad')
