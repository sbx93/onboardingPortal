import time
import os
import streamlit as st
import mysql.connector
import pandas as pd
import global_functions as gf
from datetime import date
from session_tracking import log_event

if st.session_state.get('logged_in_admin', False):
    st.markdown("<h2 style='text-align: centre;'>Audit Log</h2>", unsafe_allow_html=True)
    st.markdown("---")
    st.write("\n")
    st.write("\n")
    st.write("\n")

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor(dictionary=True)

        # Fetch sessions
        cur.execute("""
            SELECT 
                id,
                'Session' AS activity_type,
                email,
                start_time AS timestamp,
                environment,
                NULL AS event_type,
                NULL AS event_data,
                NULL AS file_name
            FROM sessions
        """)
        sessions_rows = cur.fetchall()

        # Fetch events
        cur.execute("""
            SELECT 
                id,
                'Event' AS activity_type,
                email,
                timestamp,
                NULL AS environment,
                event_type,
                event_data,
                file_name
            FROM events
        """)
        events_rows = cur.fetchall()

        # Combine into single dataframe
        sessions_df = pd.DataFrame(sessions_rows) if sessions_rows else pd.DataFrame()
        events_df = pd.DataFrame(events_rows) if events_rows else pd.DataFrame()

        audit_df = pd.concat([sessions_df, events_df], ignore_index=True)

        if not audit_df.empty:

            st.markdown("<h3 style='text-align: left;'>Search Audit Log</h3>", unsafe_allow_html=True)

            audit_df['timestamp'] = pd.to_datetime(audit_df['timestamp'])
            audit_df = audit_df.sort_values("timestamp", ascending=True)

            # Add Delete checkbox column
            audit_df['Delete'] = False

            # --- FILTERS ---
            # Get date bounds from dataframe
            min_date = audit_df['timestamp'].min().date()
            max_date = audit_df['timestamp'].max().date()

            # Filter by email(s)
            unique_emails = sorted(audit_df['email'].dropna().unique())
            selected_emails = st.multiselect("Filter by email(s):", unique_emails)

            # Filter by activity type
            unique_activity_types = sorted(audit_df['activity_type'].dropna().unique())
            col1, col2 = st.columns(2)
            with col1:
                selected_activity_types = st.multiselect("Filter by activity type(s):", unique_activity_types)

            # Filter by event_type (for events only)
            unique_event_types = sorted(audit_df['event_type'].dropna().unique())
            with col2:
                selected_event_types = st.multiselect("Filter by event type(s):", unique_event_types)

            # Separate from and to date pickers
            col3, col4 = st.columns(2)
            with col3:
                start_date = st.date_input(
                    "From date:",
                    value=max_date,
                    min_value=min_date,
                    max_value=max_date
                )

            with col4:
                end_date = st.date_input(
                    "To date:",
                    value=max_date,
                    min_value=min_date,
                    max_value=max_date
                )

            # Filter dataframe based on selections (only apply filters if they have selections)
            filtered_df = audit_df.copy()

            if selected_emails:
                filtered_df = filtered_df[filtered_df['email'].isin(selected_emails)]

            if selected_activity_types:
                filtered_df = filtered_df[filtered_df['activity_type'].isin(selected_activity_types)]

            if selected_event_types:
                filtered_df = filtered_df[filtered_df['event_type'].isin(selected_event_types)]

            # Always apply date filters
            filtered_df = filtered_df[
                (filtered_df['timestamp'].dt.date >= start_date) &
                (filtered_df['timestamp'].dt.date <= end_date)
                ]

            # Pin email column as first column
            if 'email' in filtered_df.columns:
                cols = filtered_df.columns.tolist()
                cols.remove('email')
                filtered_df = filtered_df[['email'] + cols]

        else:
            filtered_df = pd.DataFrame()

        st.write("\n")
        st.write("\n")

        with st.form("audit_delete_form", border=False, enter_to_submit=True):
            if not filtered_df.empty:
                edited_df = st.data_editor(
                    filtered_df,
                    column_config={
                        "Delete": st.column_config.CheckboxColumn("Delete")
                    },
                    hide_index=True,
                    use_container_width=True,
                    key="audit_editor"
                )
            else:
                st.info("No audit log data available for the selected filters.")

            st.write("\n")

            if st.form_submit_button("Delete Selected Entries", use_container_width=True) and not filtered_df.empty:

                to_delete = edited_df[edited_df['Delete'] == True]

                if to_delete.empty:
                    st.info("No entries selected for deletion.")
                else:
                    # Separate sessions and events
                    sessions_to_delete = to_delete[to_delete['activity_type'] == 'Session']['id'].tolist()
                    events_to_delete = to_delete[to_delete['activity_type'] == 'Event']['id'].tolist()

                    # Check for attachments in events to be deleted
                    if events_to_delete:
                        placeholders = ",".join(["%s"] * len(events_to_delete))
                        cur.execute(
                            f"SELECT COUNT(*) as count FROM events WHERE id IN ({placeholders}) AND attachment_data IS NOT NULL",
                            events_to_delete
                        )
                        result = cur.fetchone()
                        entries_with_attachments = result['count'] if result else 0
                    else:
                        entries_with_attachments = 0

                    # Show warning if there are attachments
                    if entries_with_attachments > 0:
                        st.warning(
                            f"⚠️ **Warning**: {entries_with_attachments} selected item(s) have attachments. "
                            f"Are you sure you want to delete?"
                        )

                        # Add confirmation input
                        confirmation_input = st.text_input(
                            "Type 'delete' to confirm and press Enter:",
                            placeholder="Type 'delete' to confirm...",
                            key="delete_confirmation"
                        )

                        if confirmation_input.lower() == 'delete':
                            try:
                                # Delete sessions
                                if sessions_to_delete:
                                    delete_sessions_query = "DELETE FROM sessions WHERE id IN (%s)" % ",".join(
                                        ["%s"] * len(sessions_to_delete))
                                    cur.execute(delete_sessions_query, sessions_to_delete)

                                # Delete events
                                if events_to_delete:
                                    delete_events_query = "DELETE FROM events WHERE id IN (%s)" % ",".join(
                                        ["%s"] * len(events_to_delete))
                                    cur.execute(delete_events_query, events_to_delete)

                                conn.commit()

                                # Log the deletion event
                                deleted_ids = ",".join(map(str, sessions_to_delete + events_to_delete))
                                log_event(
                                    event_type="AUDIT_LOG_DELETE",
                                    event_data=f"Deleted {len(to_delete)} entries (Sessions: {len(sessions_to_delete)}, Events: {len(events_to_delete)}, IDs: {deleted_ids}, Had attachments: {entries_with_attachments})"
                                )

                                st.success(
                                    f"Deleted {len(to_delete)} entry/entries ({len(sessions_to_delete)} session(s), {len(events_to_delete)} event(s)).")
                                st.rerun()
                            except mysql.connector.Error as e:
                                st.error(f"MySQL error during deletion: {e}")
                                log_event(
                                    event_type="AUDIT_LOG_DELETE_ERROR",
                                    event_data=f"Failed to delete entries: {str(e)}"
                                )
                        elif confirmation_input and confirmation_input.lower() != 'delete':
                            st.error("Confirmation text does not match. Please type 'delete' to confirm.")
                    else:
                        # No attachments, proceed with deletion
                        try:
                            # Delete sessions
                            if sessions_to_delete:
                                delete_sessions_query = "DELETE FROM sessions WHERE id IN (%s)" % ",".join(
                                    ["%s"] * len(sessions_to_delete))
                                cur.execute(delete_sessions_query, sessions_to_delete)

                            # Delete events
                            if events_to_delete:
                                delete_events_query = "DELETE FROM events WHERE id IN (%s)" % ",".join(
                                    ["%s"] * len(events_to_delete))
                                cur.execute(delete_events_query, events_to_delete)

                            conn.commit()

                            # Log the deletion event
                            deleted_ids = ",".join(map(str, sessions_to_delete + events_to_delete))
                            log_event(
                                event_type="AUDIT_LOG_DELETE",
                                event_data=f"Deleted {len(to_delete)} entries (Sessions: {len(sessions_to_delete)}, Events: {len(events_to_delete)}, IDs: {deleted_ids}, Had attachments: 0)"
                            )

                            st.success(
                                f"Deleted {len(to_delete)} entry/entries ({len(sessions_to_delete)} session(s), {len(events_to_delete)} event(s)).")
                            st.rerun()
                        except mysql.connector.Error as e:
                            st.error(f"MySQL error during deletion: {e}")
                            log_event(
                                event_type="AUDIT_LOG_DELETE_ERROR",
                                event_data=f"Failed to delete entries: {str(e)}"
                            )

        # Files with attachments
        cur.execute("""
            SELECT id, file_name, timestamp 
            FROM events 
            WHERE attachment_data IS NOT NULL 
            ORDER BY timestamp ASC
        """)
        rows = cur.fetchall()

        if rows:
            file_display_to_id = {}
            options = []

            for row in rows:
                event_id = row['id']
                file_name = row['file_name']
                timestamp = row['timestamp']
                ts_str = timestamp.strftime("%Y-%m-%d %H:%M")
                display_str = f"{file_name} - ({ts_str})"
                file_display_to_id[display_str] = event_id
                options.append(display_str)

            st.write("\n")
            st.write("\n")
            st.write("\n")
            st.markdown("---")
            st.markdown("<h3 style='text-align: left;'>Download Attachments</h3>", unsafe_allow_html=True)

            selected_display = st.selectbox("Select file to download from database", options)
            if selected_display:
                event_id = file_display_to_id[selected_display]

                cur.execute("SELECT file_name, attachment_data FROM events WHERE id = %s", (event_id,))
                file_row = cur.fetchone()
                file_name = file_row['file_name']
                file_bytes = file_row['attachment_data']

                st.write("\n")

                st.download_button(label="Download", data=file_bytes, file_name=file_name, use_container_width=True)

    except mysql.connector.Error as e:
        st.error(f"MySQL error: {e}")

    except Exception as e:
        st.error(f"Error: {e}")

    finally:
        if 'cur' in locals():
            cur.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()