"""@bruin
# ingestion.trips: fetch monthly parquet files from TLC and append to raw table
name: ingestion.trips
type: python
image: python:3.11
connection: duckdb-default
materialization:
  type: table
  strategy: create+replace
columns:
  - name: vendor_id
    type: string
  - name: pickup_datetime
    type: timestamp
  - name: dropoff_datetime
    type: timestamp
  - name: passenger_count
    type: integer
  - name: trip_distance
    type: float
  - name: pickup_location_id
    type: integer
  - name: dropoff_location_id
    type: integer
  - name: payment_type
    type: string
  - name: fare_amount
    type: float
  - name: extra
    type: float
  - name: mta_tax
    type: float
  - name: tip_amount
    type: float
  - name: tolls_amount
    type: float
  - name: improvement_surcharge
    type: float
@bruin"""

import os
import pandas as pd
import requests
from datetime import datetime, timezone
from dateutil.relativedelta import relativedelta

# PARCHE PARA WINDOWS: Evita el error "Cannot locate timezone 'UTC'"
os.environ["PYARROW_IGNORE_TIMEZONE_DATABASE"] = "1"

def fetch_and_process_file(url, taxi_type):
    """
    Función auxiliar para reducir la Complejidad Cognitiva.
    Maneja la descarga, el renombrado y la limpieza de fechas.
    """
    try:
        df = pd.read_parquet(url)
        
        # Mapa de nombres unificado (Lógica original conservada)
        rename_dict = {
            "tpep_pickup_datetime": "pickup_datetime", 
            "tpep_dropoff_datetime": "dropoff_datetime",
            "lpep_pickup_datetime": "pickup_datetime", 
            "lpep_dropoff_datetime": "dropoff_datetime"
        }
        df = df.rename(columns={k: v for k, v in rename_dict.items() if k in df.columns})

        # Limpieza de zona horaria para que DuckDB y PyArrow no fallen en Windows
        for col in ["pickup_datetime", "dropoff_datetime"]:
            if col in df.columns:
                df[col] = pd.to_datetime(df[col], errors="coerce").dt.tz_localize(None)

        df["taxi_type"] = taxi_type
        df["extracted_at"] = datetime.now(timezone.utc)
        
        print(f" >> {len(df)} rows fetched")
        return df
    except Exception as e:
        print(f" >> Warning: failed to fetch {url}: {e}")
        return None

def materialize(variables=None):
    """
    Función principal. El argumento variables=None evita el TypeError.
    La complejidad ahora es baja (aprox 8-10).
    """
    # Inicialización segura
    vars_dict = variables or {}
    start_str = os.environ.get("BRUIN_START_DATE", "2021-01-01")
    end_str = os.environ.get("BRUIN_END_DATE", "2021-01-31")
    
    start = datetime.strptime(start_str, "%Y-%m-%d")
    end = datetime.strptime(end_str, "%Y-%m-%d")
    
    # URL base corregida con la carpeta trip-data
    base_url = "https://d37ci6vzurychx.cloudfront.net/trip-data"
    taxi_types = vars_dict.get("taxi_types", ["yellow"])
    
    all_frames = []
    current = start.replace(day=1)

    # Bucle de meses
    while current < end:
        ym = current.strftime("%Y-%m")
        for t_type in taxi_types:
            url = f"{base_url}/{t_type}_tripdata_{ym}.parquet"
            print(f"Fetching: {url}")
            
            df = fetch_and_process_file(url, t_type)
            if df is not None:
                all_frames.append(df)
        
        current += relativedelta(months=1)

    if not all_frames:
        return pd.DataFrame()

    return pd.concat(all_frames, ignore_index=True)


