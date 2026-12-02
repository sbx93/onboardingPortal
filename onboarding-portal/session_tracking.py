import time
import uuid
import streamlit as st
import os
import io
from io import BytesIO
from dotenv import load_dotenv
import logging
import mysql.connector
from datetime import datetime,timedelta
import pytz
import global_functions as gf
import pandas as pd

logging.basicConfig(level=logging.INFO)
local_time = datetime.now(pytz.timezone("Europe/London"))
def get_local_time():
    return datetime.now(pytz.timezone("Europe/London"))
def update_activity():
    st.session_state.last_active = time.time()


def init_session(environment, user_email):
    session_id = str(uuid.uuid4())
    start_time = datetime.now()

    # Store session ID regardless of user role
    st.session_state["session_id"] = session_id

    connection = gf.get_mysql_conn()
    cursor = connection.cursor()
    cursor.execute("""
        INSERT INTO sessions (session_id, environment, start_time, email)
        VALUES (%s, %s, %s, %s)
    """, (session_id, environment, start_time, user_email))
    connection.commit()
    cursor.close()
    connection.close()

def log_event(event_type: str, event_data: str, agent_name: str = None):


    if "session_id" not in st.session_state:
        return

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor()

        # Calculate time threshold (30 seconds ago)
        time_threshold = get_local_time() - timedelta(seconds=30)

        # Check for recent event in DB
        cur.execute(
            """
            SELECT 1 FROM events
            WHERE session_id = %s
              AND event_type = %s
              AND event_data = %s
              AND timestamp >= %s
            LIMIT 1;
            """,
            (st.session_state.session_id, event_type, event_data, time_threshold)
        )
        exists = cur.fetchone()

        if exists:
            cur.close()
            conn.close()
            return

        # Insert the new event
        cur.execute(
            """
            INSERT INTO events (session_id, event_type, event_data, environment, timestamp, email)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                st.session_state.session_id,
                event_type,
                event_data,
                st.session_state.environment,
                get_local_time(),
                st.session_state.get("user_email", None),
            )
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        st.error(f"Failed to log event: {e}")
        st.stop()
def log_event_with_attachment(
    event_type: str,
    event_data: str,
    df_key: str,
    file_type: str = "csv",
    agent_name: str = None,
    file_name: str = None
):
    if "session_id" not in st.session_state:
        return

    if df_key not in st.session_state or st.session_state[df_key] is None:
        st.error(f"S.T: No DataFrame or buffer found in session_state under key '{df_key}'")
        return

    obj = st.session_state[df_key]

    buffer = None

    if isinstance(obj, pd.DataFrame):
        buffer = io.BytesIO()
        if file_type == "xlsx":
            obj.to_excel(buffer, index=False, engine='openpyxl')
        else:
            temp_str_io = io.StringIO()
            obj.to_csv(temp_str_io, index=False)
            buffer = io.BytesIO(temp_str_io.getvalue().encode())
    elif isinstance(obj, (io.BytesIO, io.BufferedIOBase)):
        buffer = obj
    else:
        st.error(f"S.T: Object under key '{df_key}' is not a DataFrame or BytesIO buffer")
        return

    buffer.seek(0)

    if not file_name:
        timestamp_str = get_local_time().strftime("%Y%m%d_%H%M%S")
        ext = "xlsx" if file_type == "xlsx" else "csv"
        file_name = f"{event_data}_{timestamp_str}.{ext}"

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor()

        time_threshold = get_local_time() - timedelta(seconds=30)

        # Check for recent similar event
        cur.execute(
            """
            SELECT 1 FROM events
            WHERE session_id = %s
              AND event_type = %s
              AND event_data = %s
              AND timestamp >= %s
              AND attachment_data IS NOT NULL
            LIMIT 1;
            """,
            (st.session_state.session_id, event_type, event_data, time_threshold)
        )
        exists = cur.fetchone()

        if exists:
            cur.close()
            conn.close()
            return

        # Insert new event with attachment
        cur.execute(
            """
            INSERT INTO events (session_id, event_type, event_data, environment, timestamp, file_name, attachment_data, email)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                st.session_state.session_id,
                event_type,
                event_data,
                st.session_state.environment,
                get_local_time(),
                file_name,
                buffer.read(),
                st.session_state.get("user_email", None),
            )
        )
        conn.commit()
        cur.close()
        conn.close()
    except Exception as e:
        st.error(f"Failed to log event with attachment: {e}")
        st.stop()

