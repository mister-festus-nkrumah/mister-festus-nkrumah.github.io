-- Three tables instead of one flat file
CREATE TABLE markets AS SELECT DISTINCT market_id, market, admin1 AS region, CAST(latitude AS REAL) AS latitude FROM raw;
CREATE TABLE foods AS SELECT DISTINCT commodity_id, commodity AS food, category FROM raw;
CREATE TABLE prices AS
SELECT date, CAST(strftime('%Y', date) AS INT) AS year, CAST(strftime('%m', date) AS INT) AS month,
       market_id, commodity_id, unit, pricetype, price
FROM raw;
CREATE INDEX ix ON prices (commodity_id, unit, pricetype, date);

-- The median of each food, unit and price type in each month
CREATE TABLE month_median AS
WITH r AS (
  SELECT date, commodity_id, unit, pricetype, price,
         ROW_NUMBER() OVER w AS i, COUNT(*) OVER (PARTITION BY date, commodity_id, unit, pricetype) AS n
  FROM prices WINDOW w AS (PARTITION BY date, commodity_id, unit, pricetype ORDER BY price)
)
SELECT date, commodity_id, unit, pricetype, AVG(price) AS median, MAX(n) AS markets
FROM r WHERE i IN ((n + 1) / 2, (n + 2) / 2)
GROUP BY date, commodity_id, unit, pricetype;

-- Clean view: drop a price that is over 4 times, or under a quarter of, that month's median
CREATE VIEW clean AS
SELECT p.*, m.median, m.markets FROM prices p
JOIN month_median m USING (date, commodity_id, unit, pricetype)
WHERE NOT (m.markets >= 5 AND (p.price > 4 * m.median OR p.price < m.median / 4.0));
