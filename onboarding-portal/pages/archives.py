import time
import streamlit as st
import mysql.connector
import global_functions as gf
import pytz
from datetime import datetime
from session_tracking import log_event

london_tz = pytz.timezone('Europe/London')

def local_time(ts):
    if ts is None:
        return ""
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=pytz.utc)
    local_dt = ts.astimezone(london_tz)
    return local_dt.strftime("%Y-%m-%d %H:%M:%S")

def render_attachment_row(file_name, timestamp, event_id, cur):
    ts_str = local_time(timestamp)

    st.markdown(f"**{file_name}**  -  *{ts_str}*")

    download_button_key = f"download_{event_id}"
    if st.button("→ Fetch Data", key=download_button_key, type='tertiary'):
        with st.spinner("Fetching data..."):
            time.sleep(1)
            cur.execute("SELECT file_name, attachment_data FROM events WHERE id = %s", (event_id,))
            file_row = cur.fetchone()
            if file_row is None:
                st.error("File not found.")
            else:
                file_bytes = file_row['attachment_data']
                log_event("Archives", f"{file_name} Fetched")
                st.download_button(
                    label="Download",
                    data=file_bytes,
                    file_name=file_row['file_name'],
                    use_container_width=True,
                    key=f"dlbtn_{event_id}"
                )

    st.markdown("---")

def user_attachments_page():
    user_email = st.session_state.user_email

    st.markdown("""
        <h1 style="text-align: center;">Archives</h1>
        <br><br><br>
    """, unsafe_allow_html=True)

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor(dictionary=True)

        fetch_query = """
            SELECT id, file_name, timestamp 
            FROM events 
            WHERE email = %s AND environment = %s AND attachment_data IS NOT NULL
            ORDER BY timestamp ASC
        """
        cur.execute(fetch_query, (user_email, st.session_state.environment))
        rows = cur.fetchall()

        if not rows:
            st.info("You have no files with attachments.")
            return

        for row in rows:
            row['timestamp'] = row['timestamp'].astimezone(london_tz)

        for row in rows:
            row['date_only'] = row['timestamp'].date()

        available_dates = sorted({row['date_only'] for row in rows}, reverse=True)

        default_date = datetime.today().date()
        if default_date not in available_dates and available_dates:
            default_date = available_dates[0]

        selected_date = st.date_input("Select a date:", value=default_date)

        filtered_rows = [row for row in rows if row['date_only'] == selected_date]

        if not filtered_rows:
            st.warning("No attachments on this date.")
            return

        for row in filtered_rows:
            render_attachment_row(row['file_name'], row['timestamp'], row['id'], cur)

    except mysql.connector.Error as e:
        st.error(f"MySQL error: {e}")

    except Exception as e:
        st.error(f"Error: {e}")

    finally:
        if 'cur' in locals():
            cur.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()

user_attachments_page()
