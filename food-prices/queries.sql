-- Q1. How many prices survive the cleaning rule?
SELECT (SELECT COUNT(*) FROM prices) AS all_prices, (SELECT COUNT(*) FROM clean) AS kept;

-- Q2. How fast did grain and rice prices rise from 2020 to 2022, in the same markets?
WITH yearly AS (
  SELECT food, unit, market_id, year, AVG(price) AS p, COUNT(*) AS months
  FROM clean JOIN foods USING (commodity_id)
  WHERE pricetype = 'Wholesale' AND year IN (2020, 2022)
    AND (food, unit) IN (VALUES ('Maize', '100 KG'), ('Millet', '93 KG'), ('Sorghum', '109 KG'), ('Rice (local)', '50 KG'), ('Rice (imported)', '50 KG'))
  GROUP BY food, unit, market_id, year
)
SELECT a.food, a.unit, COUNT(*) AS markets,
       ROUND(AVG(a.p), 0) AS price_2020, ROUND(AVG(b.p), 0) AS price_2022,
       ROUND(AVG(b.p) / AVG(a.p), 2) AS times
FROM yearly a JOIN yearly b USING (food, unit, market_id)
WHERE a.year = 2020 AND b.year = 2022 AND a.months >= 6 AND b.months >= 6
GROUP BY a.food, a.unit
ORDER BY times DESC;

-- Q3. How far is each month from the yearly average? (moving average over 13 months, by market)
WITH trend AS (
  SELECT food, market_id, year, month, price,
         AVG(price) OVER w AS avg_price, COUNT(*) OVER w AS n,
         JULIANDAY(MAX(date) OVER w) - JULIANDAY(MIN(date) OVER w) AS days
  FROM clean JOIN foods USING (commodity_id)
  WHERE pricetype = 'Wholesale'
    AND (food, unit) IN (VALUES ('Maize', '100 KG'), ('Yam', '100 Tubers'), ('Rice (local)', '50 KG'))
  WINDOW w AS (PARTITION BY food, market_id ORDER BY date ROWS BETWEEN 6 PRECEDING AND 6 FOLLOWING)
)
SELECT food, month, COUNT(*) AS prices, ROUND(100 * AVG(price / avg_price) - 100, 1) AS pct_from_average
FROM trend WHERE n = 13 AND days <= 400 AND year BETWEEN 2008 AND 2022
GROUP BY food, month ORDER BY food, month;

-- Q4. Which markets are cheap and which are dear for maize? (2008 to 2023)
SELECT market, region, COUNT(*) AS months, ROUND(100 * AVG(price / median) - 100, 0) AS pct_from_median
FROM clean JOIN foods USING (commodity_id) JOIN markets USING (market_id)
WHERE food = 'Maize' AND unit = '100 KG' AND pricetype = 'Wholesale' AND year >= 2008
GROUP BY market_id HAVING COUNT(*) >= 60
ORDER BY pct_from_median;

-- Q5. In how many years was maize dearer in June to August than in the next October to December?
WITH s AS (
  SELECT year, AVG(CASE WHEN month IN (6, 7, 8) THEN price / avg_price END) AS lean,
         AVG(CASE WHEN month IN (10, 11, 12) THEN price / avg_price END) AS harvest
  FROM (SELECT year, month, price, AVG(price) OVER (PARTITION BY market_id, year) AS avg_price
        FROM clean JOIN foods USING (commodity_id)
        WHERE food = 'Maize' AND unit = '100 KG' AND pricetype = 'Wholesale' AND year BETWEEN 2008 AND 2022)
  GROUP BY year
)
SELECT COUNT(*) AS years, SUM(lean > harvest) AS lean_dearer, GROUP_CONCAT(CASE WHEN lean <= harvest THEN year END) AS exceptions FROM s;

-- Q6. Average maize price by year (average of the market averages)
WITH a AS (
  SELECT year, market_id, AVG(price) AS p FROM clean JOIN foods USING (commodity_id)
  WHERE food = 'Maize' AND unit = '100 KG' AND pricetype = 'Wholesale' GROUP BY year, market_id
)
SELECT year, COUNT(*) AS markets, ROUND(AVG(p), 0) AS price,
       ROUND(100 * AVG(p) / LAG(AVG(p)) OVER (ORDER BY year) - 100, 0) AS change_pct
FROM a GROUP BY year;

-- Q7. Did prices jump when the source changed in August 2019? (August against July, same markets)
WITH j AS (
  SELECT food, unit, market_id, MAX(CASE WHEN date = '2019-07-15' THEN price END) AS jul,
         MAX(CASE WHEN date = '2019-08-15' THEN price END) AS aug
  FROM prices JOIN foods USING (commodity_id)
  WHERE pricetype = 'Wholesale' GROUP BY food, unit, market_id
)
SELECT food, COUNT(*) AS markets, ROUND(AVG(aug / jul), 2) AS aug_vs_jul
FROM j WHERE jul > 0 AND aug > 0 GROUP BY food, unit HAVING COUNT(*) >= 4 ORDER BY aug_vs_jul DESC;
