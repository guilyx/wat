-- Daily historical loss time series, sourced from the maintained Google Sheet.
--
-- Oryx publishes a running snapshot with no per-loss date, so the equipment and
-- system tables can only accumulate a series going forward. This table carries
-- the real daily series back to 2022-02-24.
--
-- Long format (country, date, metric, value): the sheet has ~50 columns and
-- grows over time, and a keyed time series is what charting consumes.

CREATE TABLE IF NOT EXISTS daily_loss (
    id SERIAL PRIMARY KEY,
    country VARCHAR NOT NULL,
    date VARCHAR NOT NULL,
    metric VARCHAR NOT NULL,
    value DOUBLE PRECISION NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_daily_loss_country ON daily_loss (country);
CREATE INDEX IF NOT EXISTS ix_daily_loss_date ON daily_loss (date);
CREATE INDEX IF NOT EXISTS ix_daily_loss_metric ON daily_loss (metric);

-- Series lookups are almost always "this metric, this country, over time".
CREATE INDEX IF NOT EXISTS ix_daily_loss_series ON daily_loss (country, metric, date);

ALTER TABLE daily_loss
DROP CONSTRAINT IF EXISTS uq_daily_loss_country_date_metric;

ALTER TABLE daily_loss
ADD CONSTRAINT uq_daily_loss_country_date_metric
UNIQUE (country, date, metric);
