-- A year × geography row holds four mutually exclusive dwelling-unit counts.
CREATE TABLE permits (
    year INTEGER NOT NULL,
    fips TEXT NOT NULL,
    geography TEXT NOT NULL,
    units_1 INTEGER NOT NULL CHECK (units_1 >= 0),
    units_2 INTEGER NOT NULL CHECK (units_2 >= 0),
    units_3_4 INTEGER NOT NULL CHECK (units_3_4 >= 0),
    units_5_plus INTEGER NOT NULL CHECK (units_5_plus >= 0),
    PRIMARY KEY (year, fips)
);

CREATE VIEW permit_totals AS
SELECT *, units_1 + units_2 + units_3_4 + units_5_plus AS total_units
FROM permits;

CREATE VIEW annual_us AS
SELECT year, units_1, units_2, units_3_4, units_5_plus, total_units,
       100.0 * units_5_plus / NULLIF(total_units, 0) AS share_5_plus_pct
FROM permit_totals
WHERE fips = 'US';

-- Rank by change in unit counts, not the growth rate of each state.
CREATE VIEW state_changes AS
SELECT now.year AS year, now.fips AS fips, now.geography AS geography,
       prior.total_units AS prior_units, now.total_units AS current_units,
       now.total_units - prior.total_units AS yoy_units,
       100.0 * (now.total_units - prior.total_units) / NULLIF(prior.total_units, 0) AS yoy_pct,
       now.units_1 - prior.units_1 AS yoy_units_1,
       now.units_2 - prior.units_2 AS yoy_units_2,
       now.units_3_4 - prior.units_3_4 AS yoy_units_3_4,
       now.units_5_plus - prior.units_5_plus AS yoy_units_5_plus
FROM permit_totals AS now
JOIN permit_totals AS prior ON now.fips = prior.fips AND now.year = prior.year + 1
WHERE now.fips <> 'US';
