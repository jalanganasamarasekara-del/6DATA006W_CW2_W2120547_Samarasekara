-- Azure Stream Analytics job query (1 Streaming Unit).
-- Input alias  : EventHubInput  (Event Hub 'shop-events', consumer group $Default, JSON/UTF-8)
-- Output alias : AdlsSink       (ADLS Gen2 container 'streaming-sink', JSON line-separated,
--                                path pattern  windows/{date}/{time}   date YYYY/MM/DD  time HH)
SELECT
    category,
    System.Timestamp() AS window_end,
    COUNT(*)           AS EventVolume,
    AVG(metric_value)  AS AvgMetricValue,   -- ODD: normalised customer satisfaction (-1..1)
    MAX(latency_ms)    AS MaxLatencyMs      -- ODD: simulated page latency in ms
INTO AdlsSink
FROM EventHubInput TIMESTAMP BY event_timestamp
GROUP BY category, TumblingWindow(second, 10)
