import os
from contextlib import contextmanager
from pathlib import Path
from dotenv import load_dotenv
import mysql.connector

load_dotenv(Path(__file__).with_name('.env'))
SENSOR = os.getenv('SEM6_SENSOR', 'esp32-s3-dht11-01')

@contextmanager
def connect():
    cn = mysql.connector.connect(
        host=os.getenv('MYSQL_HOST','127.0.0.1'), port=int(os.getenv('MYSQL_PORT','3307')),
        user=os.getenv('MYSQL_USER','estacion_app'), password=os.environ['MYSQL_PASSWORD'],
        database=os.getenv('MYSQL_DATABASE','estacion_sem6'), connection_timeout=5,
        **({'unix_socket': os.environ['MYSQL_SOCKET']} if os.getenv('MYSQL_SOCKET') else {}),
    )
    cur = cn.cursor(dictionary=True)
    try:
        yield cn, cur
    finally:
        cur.close()
        cn.close()

SCHEMA = """
CREATE TABLE IF NOT EXISTS lecturas (
    id VARCHAR(64) PRIMARY KEY,
    sensor_id VARCHAR(64) NOT NULL,
    temperatura DECIMAL(5,2) NOT NULL CHECK (temperatura BETWEEN 0 AND 50),
    humedad DECIMAL(5,2) NOT NULL CHECK (humedad BETWEEN 0 AND 100),
    fecha_ms BIGINT NOT NULL,
    origen VARCHAR(24) NOT NULL,
    INDEX idx_sensor_fecha (sensor_id, fecha_ms DESC, id DESC)
) ENGINE=InnoDB
"""
