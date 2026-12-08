"""Acquire and validate final Census annual state estimates."""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parent
YEARS = tuple(range(2021, 2026))
STATES = frozenset('01 02 04 05 06 08 09 10 11 12 13 15 16 17 18 19 20 21 22 23 24 25 26 27 28 29 30 31 32 33 34 35 36 37 38 39 40 41 42 44 45 46 47 48 49 50 51 53 54 55 56'.split())
GEOGRAPHIES = STATES | {'US'}
COUNTS = ('units_1', 'units_2', 'units_3_4', 'units_5_plus')
FIELDS = ('year', 'fips', 'geography', *COUNTS)
MAX_FILE = 100_000


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        temp = Path(fp.name)
        try:
            fp.write(data)
            fp.close()
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)


def locked_bytes(path, lock):
    def check(data):
        if len(data) != lock['bytes'] or sha256(data) != lock['sha256']:
            raise ValueError(f'integrity mismatch for {path.name}; pinned input not replaced')
        return data

    if path.exists():
        with path.open('rb') as fp:
            return check(fp.read(MAX_FILE + 1))
    request = Request(lock['url'], headers={'User-Agent': 'us-housing-permit-mix/1.0', 'Accept': 'text/plain, */*;q=0.5'})
    for attempt in range(3):
        try:
            with urlopen(request, timeout=15) as response:
                data = check(response.read(MAX_FILE + 1))
            break
        except (URLError, TimeoutError) as exc:
            if attempt == 2 or (isinstance(exc, HTTPError) and exc.code not in {429, 500, 502, 503, 504}):
                raise
            sleep(2 ** attempt)
    atomic_write(path, data)
    return data


def parse_annual(payload, year):
    rows = csv.reader(io.StringIO(payload.decode('utf-8-sig'), newline=''))
    categories = next(rows, [])
    headings = next(rows, [])
    indexes = (6, 9, 12, 15)
    if (len(categories) < 16 or len(headings) != 29 or headings[:5] != ['Date', 'State', 'Code', 'Code', 'Name']
            or [categories[i].strip() for i in indexes] != ['1-unit', '2-units', '3-4 units', '5+ units']
            or [headings[i].strip() for i in indexes] != ['Units'] * 4):
        raise ValueError(f'Unexpected Census file schema for {year}')
    result = []
    for cells in rows:
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) != 29:
            raise ValueError(f'Malformed row in {year}')
        period, code, region, division, name = [cell.strip() for cell in cells[:5]]
        if period not in {str(year), f'{year}99'}:
            raise ValueError(f'Unexpected period {period} in the {year} annual file')
        if year == 2021 and (region, division) == ('0', '0') and (code, name) in {
            ('43', 'Puerto Rico'), ('52', 'Virgin Islands'),
        }:
            continue  # Legacy codes actually encountered in the 2021 archive.
        if code not in GEOGRAPHIES:
            if not re.fullmatch(r'R[1-4]|D[1-9]|60|66|69|72|78', code):
                raise ValueError(f'Unexpected geography code {code!r} in {year}')
            continue
        result.append((year, code, name, *(int(cells[i]) for i in indexes)))
    return result


def validate(rows):
    by_key = {}
    names = {}
    for year, code, name, *counts in rows:
        key = (year, code)
        if key in by_key:
            raise ValueError(f'duplicate geography-year {key}')
        if not name or names.setdefault(code, name) != name or len(counts) != 4 or any(type(n) is not int or n < 0 for n in counts):
            raise ValueError(f'invalid name or unit counts at {key}')
        by_key[key] = counts
    expected = {(year, code) for year in YEARS for code in GEOGRAPHIES}
    if set(by_key) != expected:
        raise ValueError(f'coverage mismatch: {len(expected - set(by_key))} missing, {len(set(by_key) - expected)} extra')
    for year in YEARS:
        for i, field in enumerate(COUNTS):
            if sum(by_key[year, code][i] for code in STATES) != by_key[year, 'US'][i]:
                raise ValueError(f'state-to-US reconciliation failed: {year} {field}')
    return sorted(rows)


def encode_snapshot(rows):
    output = io.StringIO(newline='')
    writer = csv.writer(output, lineterminator='\n')
    writer.writerow(FIELDS)
    writer.writerows(rows)
    return output.getvalue().encode('utf-8')


def load_rows(cache=None):
    lock = json.loads((ROOT / 'data/source-lock.json').read_text(encoding='utf-8'))
    if cache is None:
        payload = (ROOT / 'data/state_annual_units.csv').read_bytes()
    else:
        rows = []
        for year in YEARS:
            source = lock['annual_files'][str(year)]
            rows.extend(parse_annual(locked_bytes(cache / f'st{year}a.txt', source), year))
        payload = encode_snapshot(validate(rows))
    if sha256(payload) != lock['snapshot_sha256']:
        raise ValueError('Published snapshot SHA-256 does not match the lock')
    reader = csv.reader(io.StringIO(payload.decode('utf-8'), newline=''))
    if tuple(next(reader)) != FIELDS:
        raise ValueError('Unexpected snapshot schema')
    return validate([(int(year), code, name, *(int(n) for n in counts)) for year, code, name, *counts in reader])
