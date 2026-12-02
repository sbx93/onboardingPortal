import time
import os
import streamlit as st
import mysql.connector
import pandas as pd
import global_functions as gf
from datetime import date

if st.session_state.get('logged_in_admin', False):
    st.markdown("<h2 style='text-align: centre;'>Sessions</h2>", unsafe_allow_html=True)
    st.markdown("---")
    st.write("\n")
    st.write("\n")
    st.write("\n")

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor(dictionary=True)

        # Fetch sessions
        cur.execute("SELECT * FROM sessions;")
        sessions_rows = cur.fetchall()
        sessions_df = pd.DataFrame(sessions_rows)

        if not sessions_df.empty:
            sessions_df = sessions_df.sort_values("start_time", ascending=True)

            sessions_df['Delete'] = False

            # --- FILTERS ---
            # Get date bounds from dataframe
            min_date = sessions_df['start_time'].min().date()
            max_date = sessions_df['start_time'].max().date()

            # Filter by emails
            unique_emails = sorted(sessions_df['email'].dropna().unique())
            selected_emails = st.multiselect("Filter by email(s):", unique_emails)

            # Separate from and to date pickers
            col1, col2 = st.columns(2)
            with col1:
                start_date = st.date_input(
                    "From date:",
                    value=max_date,
                    min_value=min_date,
                    max_value=max_date
                )

            with col2:
                end_date = st.date_input(
                    "To date:",
                    value=max_date,
                    min_value=min_date,
                    max_value=max_date
                )

            # Filter dataframe (only apply filters if they have selections)
            filtered_df = sessions_df.copy()

            if selected_emails:
                filtered_df = filtered_df[filtered_df['email'].isin(selected_emails)]

            # Always apply date filters
            filtered_df = filtered_df[
                (filtered_df['start_time'].dt.date >= start_date) &
                (filtered_df['start_time'].dt.date <= end_date)
                ]

            # Pin email column as first column
            if 'email' in filtered_df.columns:
                cols = filtered_df.columns.tolist()
                cols.remove('email')
                filtered_df = filtered_df[['email'] + cols]

            st.write("\n")
            st.write("\n")

            with st.form("sessions_delete_form", border=False, enter_to_submit=True):

                edited_df = st.data_editor(
                    filtered_df,
                    column_config={
                        "Delete": st.column_config.CheckboxColumn("Delete")
                    },
                    hide_index=True,
                    use_container_width=True,
                    key="sessions_editor"
                )
                st.write("\n" * 2)
                if st.form_submit_button("Delete Selected Sessions", use_container_width=True):
                    to_delete = edited_df[edited_df['Delete'] == True]

                    if to_delete.empty:
                        st.info("No sessions selected for deletion.")
                    else:
                        ids_to_delete = to_delete['id'].tolist()
                        delete_query = "DELETE FROM sessions WHERE id IN (%s)" % ",".join(["%s"] * len(ids_to_delete))

                        try:
                            cur.execute(delete_query, ids_to_delete)
                            conn.commit()
                            st.success(f"Deleted {len(ids_to_delete)} session(s).")
                            st.rerun()

                        except mysql.connector.Error as e:
                            st.error(f"MySQL error during deletion: {e}")

        else:
            st.info("No session data available.")

    except mysql.connector.Error as e:
        st.error(f"MySQL error: {e}")

    except Exception as e:
        st.error(f"Error: {e}")

    finally:
        if 'cur' in locals():
            cur.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()