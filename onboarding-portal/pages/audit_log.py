import streamlit as st
import mysql.connector
import pandas as pd
import pytz
from datetime import datetime
import global_functions as gf

user_email = st.session_state.user_email
london_tz = pytz.timezone('Europe/London')

def local_time(ts):
    if ts is None:
        return ""
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=pytz.utc)
    local_dt = ts.astimezone(london_tz)
    return local_dt.strftime("%Y-%m-%d %H:%M:%S")

def render_event_data(event_type, event_data, timestamp):
    html = f"""
    <style>
    .event-data-box {{
        background-color: #f9f9f9;
        border: 1px solid #ddd;
        padding: 10px 15px;
        margin-bottom: 10px;
        font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
        font-size: 14px;
        border-radius: 5px;
        display: flex;
        justify-content: space-between;
        white-space: nowrap;
        align-items: center;
    }}
    .event-left {{
        flex-grow: 1;
        white-space: normal;
    }}
    .event-right {{
        color: #666;
        font-style: italic;
        margin-left: 10px;
        white-space: nowrap;
        font-size: 13px;
    }}
    </style>
    <div class="event-data-box">
        <div class="event-left">{event_type}: {event_data}</div>
        <div class="event-right">{timestamp}</div>
    </div>
    """
    return html

def render_session_and_email(session_id, email):
    html = f"""
    <div style="display:flex; justify-content: space-between; margin-bottom: 5px; font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; font-size: 13px; color: #555;">
        <div style="font-weight: 500; color: #888;">Session ID: <span style="font-weight: 400; color: #444;">{session_id if session_id is not None else 'N/A'}</span></div>
        <div style="font-weight: 600; color: #222;">{email}</div>
    </div>
    """
    return html

try:
    conn = gf.get_mysql_conn()
    cur = conn.cursor(dictionary=True)

    # Fetch events
    cur.execute("SELECT * FROM events WHERE email = %s AND environment = %s;",
                (user_email, st.session_state.environment))
    events_rows = cur.fetchall()
    events_df = pd.DataFrame(events_rows)

    # Fetch sessions
    cur.execute("SELECT * FROM sessions WHERE email = %s AND environment = %s;",
                (user_email, st.session_state.environment))
    sessions_rows = cur.fetchall()
    sessions_df = pd.DataFrame(sessions_rows)

    # Add session data as events
    if not sessions_df.empty:
        sessions_df = sessions_df.rename(columns={"start_time": "timestamp"})
        sessions_df["event_data"] = "Logged In"
        sessions_df["event_type"] = "Session"

    # Combine both dataframes
    if not events_df.empty and not sessions_df.empty:
        combined_df = pd.concat([events_df, sessions_df], ignore_index=True)
    elif not events_df.empty:
        combined_df = events_df.copy()
    elif not sessions_df.empty:
        combined_df = sessions_df.copy()
    else:
        combined_df = pd.DataFrame()

    # Header
    st.markdown("""
        <h1 style="text-align: center;">Audit Log</h1>
        <br><br><br>
    """, unsafe_allow_html=True)

    # Main display
    if not combined_df.empty:
        combined_df['timestamp'] = pd.to_datetime(combined_df['timestamp'])
        combined_df['date_only'] = combined_df['timestamp'].dt.date

        available_dates = sorted(combined_df['date_only'].unique(), reverse=True)

        default_date = datetime.today().date()
        if default_date not in available_dates and available_dates:
            default_date = available_dates[0]

        selected_date = st.date_input("Select a date:", value=default_date, width=100)

        st.write("\n\n")

        if selected_date not in available_dates:
            st.warning("No activity on this date.")
        else:
            filtered_df = combined_df[combined_df['date_only'] == selected_date]
            filtered_df = filtered_df.sort_values("timestamp", ascending=True)

            for _, row in filtered_df.iterrows():
                session_id = row.get("session_id", None)
                email = row.get("email", user_email)

                st.markdown(render_session_and_email(session_id, email), unsafe_allow_html=True)

                event_type = row.get("event_type", "Session")
                event_data = row.get("event_data", "")
                timestamp_str = local_time(row['timestamp'])

                st.markdown(render_event_data(event_type, event_data, timestamp_str), unsafe_allow_html=True)
                st.markdown("---")

    else:
        st.info("No events or sessions found for this user.")

except mysql.connector.Error as e:
    st.error(f"MySQL error: {e}")

except Exception as e:
    st.error(f"Error: {e}")

finally:
    if 'cur' in locals():
        cur.close()
    if 'conn' in locals() and conn.is_connected():
        conn.close()
