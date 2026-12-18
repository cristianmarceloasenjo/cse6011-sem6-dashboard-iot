SELECT id,sensor_id,temperatura,humedad,fecha_ms,origen
FROM lecturas WHERE sensor_id='esp32-s3-dht11-01'
ORDER BY fecha_ms DESC,id DESC LIMIT 10;
