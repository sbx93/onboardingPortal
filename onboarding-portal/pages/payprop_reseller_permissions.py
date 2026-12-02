import time

import streamlit as st
import global_functions as gf
import pandas as pd
import re
import unicodedata
import plotly.express as px
from collections import Counter
from session_tracking import  log_event,log_event_with_attachment
import io
def clean_username(name: str) -> str:
    # Remove all dots
    no_dots = name.replace('.', '')
    # Remove only leading spaces (not trailing)
    return no_dots.lstrip()


def parse_word_doc_to_df(buffer, show_debug=False):
    """
    Parse a Word document into a single-column DataFrame, detecting and preserving bullet points.

    Args:
        buffer: io.BytesIO buffer containing the Word document
        show_debug: If True, displays debug information about paragraph structure

    Returns:
        pd.DataFrame: Single-column DataFrame with column name 0
    """
    from docx import Document

    doc = Document(buffer)
    lines = []

    if show_debug:
        st.write("### DEBUG: Word Document Structure")

    for i, para in enumerate(doc.paragraphs):
        text = para.text.strip()
        if text:  # Skip empty paragraphs
            # Check if paragraph has numbering (bullets)
            is_bulleted = False

            pPr = para._element.pPr
            if pPr is not None:
                numPr = pPr.find('{http://schemas.openxmlformats.org/wordprocessingml/2006/main}numPr')
                if numPr is not None:
                    is_bulleted = True

            if show_debug:
                st.write(f"**Para {i}:** `{text[:50]}` | Style: `{para.style.name}` | Bulleted: `{is_bulleted}`")

            # Add '.' prefix to bulleted items
            if is_bulleted and not text.startswith('.'):
                text = '.' + text

            lines.append(text)

    # Create DataFrame
    df = pd.DataFrame({0: lines})

    if show_debug:
        st.write("### Resulting DataFrame:")
        st.write(df.head(20))

    return df

st.markdown(
    "<h1 style='text-align: center;'>PayProp Reseller Permissions</h1>",
    unsafe_allow_html=True
)

if 'permissions_matrix_step' not in st.session_state:
    st.session_state.permissions_matrix_step = None


# step 1 upload
if st.session_state.permissions_matrix_step is None:

    st.write("\n")
    st.write("\n")
    st.write("\n")

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor(dictionary=True)

        cur.execute(
            """
            SELECT id, file_name, timestamp, attachment_data
            FROM events
            WHERE event_type = %s
              AND attachment_data IS NOT NULL
            ORDER BY timestamp DESC
            """,
            (
                "PayProp Reseller Permissions",
            )
        )

        events = cur.fetchall()
        cur.close()
        conn.close()



        if events:

            st.info(
                "A previously uploaded permissions file is available in your archives. Select it to reuse existing data, or upload a new file.")

            # Custom CSS to style tabs layout
            st.markdown(
                """
                <style>
                /* Style tab list container */
                [data-baseweb="tab-list"] {
                    justify-content: space-evenly !important;  /* Space tabs evenly */
                    flex-wrap: wrap;  /* Allow wrapping on smaller screens */
                }

                /* Style individual tabs */
                [data-baseweb="tab"] {
                    flex: 1 1 auto !important;
                    text-align: center !important;
                    padding: 0.5rem 1rem;
                    white-space: nowrap;
                }
                </style>
                """, unsafe_allow_html=True
            )
            # Define tabs for different sections
            tab_labels =  ['Load From Archives','Upload New File']
            tabs = st.tabs(tab_labels)
            tab1, tab2 = tabs[:2]


            st.write("\n")

            with tab1:

                options = {
                    f"{e['file_name']} ({e['timestamp'].strftime('%Y-%m-%d %H:%M:%S')})": e
                    for e in events
                }

                selected = st.selectbox("Select a file to load:", list(options.keys()), index=None)

                if selected is not None:
                    st.write("\n")
                    st.write("\n")

                    if st.button("Load", use_container_width=True, type="primary"):
                        event = options[selected]
                        attachment_data = event["attachment_data"]
                        buffer = io.BytesIO(attachment_data)

                        # Always load as Excel from DB (regardless of original format)
                        df = pd.read_excel(buffer, engine="openpyxl")

                        st.session_state["permissions_matrix"] = df
                        st.session_state["matrix_df"] = df
                        st.session_state['loaded_from_db'] = True  # Skip parsing
                        st.session_state["permissions_matrix_step"] = "format"
                        st.rerun()

            with tab2:
                st.info("Copy user permissions list from the back office into a Word document (.docx), then upload.")

                st.write('\n')
                st.write('\n')

                uploaded_file = st.file_uploader(
                    "Upload Word Document",
                    type=["docx"],
                    key="permissions_word_upload"
                )

                if uploaded_file is not None:
                    st.toast(f"🔄 Processing {uploaded_file.name}", duration=3)

                    try:
                        # Read the Word doc
                        buffer = io.BytesIO(uploaded_file.read())
                        df = parse_word_doc_to_df(buffer, show_debug=False)  # Set to False after testing

                        # Store in session state
                        st.session_state["permissions_matrix"] = df

                        st.session_state["permissions_matrix_filename"] = uploaded_file.name
                        st.session_state["permissions_matrix_step"] = "format"
                        st.rerun()

                    except Exception as e:
                        st.error(f"Error processing Word document: {e}")
                        st.stop()


        else:  # No previous files found

            st.info("Copy user permissions list from the back office into a Word document (.docx), then upload.")

            st.write('\n')
            st.write('\n')

            uploaded_file = st.file_uploader(
                "Upload Word Document",
                type=["docx"],
                key="permissions_word_upload_no_archive"  # Different key to avoid conflicts

            )

            if uploaded_file is not None:
                st.toast(f"🔄 Processing {uploaded_file.name}", duration=3)

                try:

                    # Read the Word doc
                    buffer = io.BytesIO(uploaded_file.read())
                    df = parse_word_doc_to_df(buffer, show_debug=False)  # Set to False after testing

                    # Store in session state
                    st.session_state["permissions_matrix"] = df
                    st.session_state["permissions_matrix_filename"] = uploaded_file.name
                    st.session_state["permissions_matrix_step"] = "format"
                    st.rerun()


                except Exception as e:
                    st.error(f"Error processing Word document: {e}")
                    st.stop()



    except Exception as e:
        st.error(f"Error loading previous uploaded files: {e}")



# step 2 format
if st.session_state.permissions_matrix_step == "format":

    st.toast("🔄 Building Permissions Dashboard",duration=2)


    if "permissions_matrix" in st.session_state:
        matrix_df = st.session_state["permissions_matrix"]

        if "loaded_from_db" not in st.session_state:
            # ========== CLEANING / PARSING FLOW ==========

            # Assume all data is in the first column
            col = matrix_df.columns[0]
            raw_data = matrix_df[col].dropna().astype(str).tolist()

            users_dict = {}
            current_permission = None


            def clean_row(text):
                text = unicodedata.normalize("NFKD", text)
                text = text.replace('\xa0', ' ')
                text = text.replace('·', '.')
                text = text.replace('•', '.')
                return text.strip()


            for row in raw_data:
                clean = clean_row(row)

                if re.match(r'^[A-Za-z]', clean):
                    current_permission = clean
                    users_dict[current_permission] = []
                elif clean.startswith('.') and current_permission:
                    users_dict[current_permission].append(clean)

            # Save permissions
            st.session_state.permissions_list = list(users_dict.keys())

            # Deduplicate users
            all_users = [user for users in users_dict.values() for user in users]
            unique_users = list(set(user for user in all_users if user.strip() != ''))
            st.session_state.users_list = [clean_username(u) for u in unique_users]

            # Pad uneven columns and format to DataFrame
            if users_dict:
                max_len = max(len(users) for users in users_dict.values())
                data = {
                    permission: users + [''] * (max_len - len(users))
                    for permission, users in users_dict.items()
                }
                formatted_df = pd.DataFrame(data)

                # Clean user names
                matrix_df = formatted_df.applymap(lambda x: clean_username(str(x)) if pd.notnull(x) else x)

                # Rename 'OtherCommunicate' column
                if 'OtherCommunicate' in matrix_df.columns:
                    matrix_df = matrix_df.rename(columns={'OtherCommunicate': 'Communicate'})

                st.session_state.permissions_list = [
                    'Communicate' if perm == 'OtherCommunicate' else perm
                    for perm in st.session_state.permissions_list
                ]

                # Define unwanted entries
                unwanted_entries = [
                    "Top of Form", "Bottom of Form",
                    "View permissions", "Damage deposits", "Manual payments",
                    "PayProp Capital", "Property accounts", "Financial information",
                    "Cheque", "Agent related", "Other", "When logged in on agent portfolio",
                ]

                # Remove rows with any unwanted entries
                matrix_df = matrix_df[
                    ~matrix_df.apply(lambda row: row.astype(str).str.contains('|'.join(unwanted_entries)).any(), axis=1)
                ]

                # Filter out unwanted permissions
                st.session_state.permissions_list = [
                    perm for perm in st.session_state.permissions_list if perm not in unwanted_entries
                ]

                # Save cleaned matrix_df to session
                st.session_state.matrix_df = matrix_df


                # save into table
                log_event_with_attachment(
                    event_type="PayProp Reseller Permissions",
                    event_data=f"PayProp Reseller Permissions Uploaded",
                    df_key="matrix_df",
                    file_type="xlsx",
                    file_name=f"{st.session_state.user_name} - {st.session_state.permissions_matrix_filename}")


        else:
            # ========== SKIP FORMATTING AND LOGGING: ==========
            matrix_df = st.session_state.matrix_df

            # Permissions = headers
            st.session_state.permissions_list = list(matrix_df.columns)

            # Users = all cell values (flattened), deduplicated
            all_users = pd.unique(matrix_df.values.ravel())
            unique_users = [u for u in all_users if isinstance(u, str) and u.strip()]
            st.session_state.users_list = list(set(unique_users))

            log_event("PayProp Reseller Permissions","PayProp reseller permissions loaded from archives")


        st.session_state.permissions_matrix_step = "user_flow"
        st.rerun()

    else:
        st.warning("No valid permissions or users found. Check your file formatting.")




# Step 3 user flow
if st.session_state.permissions_matrix_step == "user_flow":


    st.markdown("---")

    # Load the permission descriptions file
    permissions_desc = pd.read_excel('reseller_permissions_table.xlsx')

    # Build mapping: Permission Name -> Permission Description
    perm_desc_dict = dict(zip(
        permissions_desc['Permission Name'].str.strip(),
        permissions_desc['Permission Description'].str.strip()
    ))

    # --- Fetch session state data ---
    matrix_df = st.session_state.get("matrix_df")
    users_list = st.session_state.get("users_list", [])
    permissions_list = st.session_state.get("permissions_list", [])

    if matrix_df is None or not users_list or not permissions_list:
        st.warning("Please upload and process your permissions matrix file first.")
        # st.write(st.session_state["permissions_matrix"])
        gf.confirm_reset_button()
        st.stop()

    # --- Build permissions dict: permission -> list of users ---
    permissions = {}
    for perm in permissions_list:
        if perm in matrix_df.columns:
            users = matrix_df[perm].dropna().astype(str).str.strip()
            users = users[users != ''].tolist()
            permissions[perm] = users
        else:
            permissions[perm] = []

    # --- Build user_permissions dict: user -> list of permissions ---
    user_permissions = {user: [] for user in users_list}
    for perm, users in permissions.items():
        for user in users:
            if user in user_permissions:
                user_permissions[user].append(perm)
            else:
                user_permissions[user] = [perm]

    for perm in permissions:
        permissions[perm].sort()
    for user in user_permissions:
        user_permissions[user].sort()

    # Custom CSS for tabs
    st.markdown(
        """
        <style>
        [data-baseweb="tab-list"] {
            justify-content: space-evenly !important;
            flex-wrap: wrap;
        }
        [data-baseweb="tab"] {
            flex: 1 1 auto !important;
            text-align: center !important;
            padding: 0.5rem 1rem;
            white-space: nowrap;
        }
        </style>
        """, unsafe_allow_html=True
    )

    tab_labels = [
        "Search Users",
        "Search Permissions",
        "Compare Users",
        "Data Analytics",
        "Visual Analytics ",
        "Reports"
    ]

    tabs = st.tabs(tab_labels)
    tab1, tab2, tab3, tab4, tab5, tab6 = tabs


    def display_perm_with_desc(perm):
        desc = perm_desc_dict.get(perm, "")
        tooltip_html = f"""
        <style>
        .tooltip {{
            position: relative;
            display: inline-block;
            cursor: help;
            color: #4CAF50;  /* soft green */
            font-weight: normal;
            color: black;
            margin-right: 5px;
        }}
        .tooltip .tooltiptext {{
            visibility: hidden;
            width: 300px;
            background-color: #555;
            color: #fff;
            text-align: left;
            border-radius: 6px;
            padding: 8px;
            position: absolute;
            z-index: 1;
            bottom: 125%;
            left: 50%;
            margin-left: -150px;
            opacity: 0;
            transition: opacity 0.3s;
            font-size: 0.8rem;
            line-height: 1.2;
        }}
        .tooltip:hover .tooltiptext {{
            visibility: visible;
            opacity: 1;
        }}
        .tooltip-icon {{
            font-style: normal;
            font-weight: normal;
            color: #888;
            margin-left: 6px;
            font-size: 0.8rem;
        }}
        </style>

        <span>• {perm}
            <span class="tooltip-icon tooltip">ⓘ
                <span class="tooltiptext">{desc}</span>
            </span>
        </span>
        """
        st.markdown(tooltip_html, unsafe_allow_html=True)


    def display_missing_perm_with_desc(perm):
        desc = perm_desc_dict.get(perm, "")
        tooltip_html = f"""
        <style>
        .tooltip-missing {{
            position: relative;
            display: inline-block;
            cursor: help;
            color: black;
            margin-right: 5px;
        }}
        .tooltip-missing .tooltiptext {{
            visibility: hidden;
            width: 300px;
            background-color: #555;
            color: #fff;
            text-align: left;
            border-radius: 6px;
            padding: 8px;
            position: absolute;
            z-index: 1;
            bottom: 125%;
            left: 50%;
            margin-left: -150px;
            opacity: 0;
            transition: opacity 0.3s;
            font-size: 0.8rem;
            line-height: 1.2;
        }}
        .tooltip-missing:hover .tooltiptext {{
            visibility: visible;
            opacity: 1;
        }}
        .tooltip-icon {{
            font-style: normal;
            font-weight: normal;
            color: #888;
            margin-left: 6px;
            font-size: 0.8rem;
        }}
        </style>

        <span>✗ {perm}
            <span class="tooltip-icon tooltip-missing">ⓘ
                <span class="tooltiptext">{desc}</span>
            </span>
        </span>
        """
        st.markdown(tooltip_html, unsafe_allow_html=True)


    def custom_metric_box(title, value, bg_color, text_color):
        st.markdown(
            f"""
            <div style="
                background-color: {bg_color};
                color: {text_color};
                padding: 8px 16px;
                border-radius: 8px;
                text-align: center;
                margin: 0 auto 10px auto;
                font-weight: bold;
                font-size: 1.2rem;
            ">
                {title}<br>{value}
            </div>
            """, unsafe_allow_html=True
        )
        st.write("\n")


    with tab1:

        st.write("\n")
        st.info("Search by **user** to view associated permissions:")
        st.write("\n")

        selected_user = st.selectbox("Select a user:", sorted(users_list), index=None)
        st.write("\n")

        if selected_user:
            user_perms = set(user_permissions.get(selected_user, []))
            all_perms = set(permissions_list)
            missing_perms = sorted(all_perms - user_perms)

            col1, col2 = st.columns(2)

            with col1:
                custom_metric_box("Total Permissions", len(user_perms), "#d4edda", "#155724")
                st.write("\n")

                for perm in sorted(user_perms):
                    display_perm_with_desc(perm)

            with col2:
                custom_metric_box("Missing Permissions", len(missing_perms), "#f8d7da", "#721c24")
                st.write("\n")

                for perm in missing_perms:
                    display_missing_perm_with_desc(perm)

    with tab2:
        st.write("\n")
        st.info("Search by **permission** to view associated users:")
        st.write("\n")

        selected_perm = st.selectbox("Select a permission:", sorted(permissions_list), index=None)

        if selected_perm:
            perm_users = permissions.get(selected_perm, [])
            st.write("\n")

            custom_metric_box("Total Users", len(perm_users), "#d4edda", "#155724")

            desc = perm_desc_dict.get(selected_perm)
            if desc:
                st.markdown(f"**Description:** {desc}")
                st.write("\n")

            for user in sorted(perm_users):
                st.write(f"• {user}")

    with tab3:
        st.write("\n")
        col1, col2 = st.columns(2)

        with col1:
            user1 = st.selectbox("Select first user:", [""] + sorted(users_list), key="user1")
        with col2:
            user2 = st.selectbox("Select second user:", [""] + sorted(users_list), key="user2")
        st.write("\n")
        st.write("\n")

        if user1 and user2:
            perms1 = set(user_permissions.get(user1, []))
            perms2 = set(user_permissions.get(user2, []))

            col1, col2, col3 = st.columns(3)

            with col1:
                custom_metric_box(f"{user1} Only", len(perms1 - perms2), "#d4edda", "#155724")

            with col2:
                custom_metric_box("Shared", len(perms1 & perms2), "#d1ecf1", "#0c5460")  # light blue, dark blue text

            with col3:
                custom_metric_box(f"{user2} Only", len(perms2 - perms1), "#f8d7da", "#721c24")


            col_a, col_b, col_c = st.columns(3)

            with col_a:

                for perm in sorted(perms1 - perms2):
                    display_perm_with_desc(perm)

            with col_b:

                for perm in sorted(perms1 & perms2):
                    display_perm_with_desc(perm)

            with col_c:

                for perm in sorted(perms2 - perms1):
                    display_perm_with_desc(perm)

    with tab4:
        st.write("\n")
        st.write("\n")

        perm_counts = {user: len(perms) for user, perms in user_permissions.items()}
        user_counts = {perm: len(users) for perm, users in permissions.items()}

        col1, col2= st.columns(2)

        with col1:
            # Temp use the permission login as agent to determine the total users as there are duplicate users we do not want to remove for now

            # custom_metric_box("Total Users", len(users_list), "#d4edda", "#155724")  # light green bg, dark green text
            login_as_agent_users = len(permissions.get("Log in as an agent", []))
            custom_metric_box("Total Users", login_as_agent_users, "#d4edda", "#155724")

        with col2:
            custom_metric_box("Total Permissions", len(permissions_list), "#f8d7da",
                              "#721c24")  # light red bg, dark red text

        st.markdown("---")

        col_left, col_right = st.columns(2)

        with col_left:
            st.subheader("Top 10 Users by Permission Count")
            top_users = sorted(perm_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            df_top_users = pd.DataFrame(top_users, columns=['User', 'Permissions'])
            st.dataframe(df_top_users, hide_index=True, use_container_width=True)

        with col_right:
            st.subheader("Most Common Permissions")
            top_perms = sorted(user_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            df_top_perms = pd.DataFrame(top_perms, columns=['Permission', 'Users'])
            st.dataframe(df_top_perms, hide_index=True, use_container_width=True)

        st.markdown("---")

        st.subheader("Most Restrictive Permissions")
        bottom_perms = sorted(user_counts.items(), key=lambda x: x[1])[:10]
        df_bottom_perms = pd.DataFrame(bottom_perms, columns=['Permission', 'Users'])

        # Add description column
        df_bottom_perms['Description'] = df_bottom_perms['Permission'].map(perm_desc_dict).fillna('')

        st.dataframe(df_bottom_perms, hide_index=True, use_container_width=True)

    with tab5:
        import plotly.express as px

        st.subheader("Top 20 Users by Permission Count")
        perm_counts = {user: len(perms) for user, perms in user_permissions.items()}
        top_20_users = sorted(perm_counts.items(), key=lambda x: x[1], reverse=True)[:20]
        df_top_20 = pd.DataFrame(top_20_users, columns=['User', 'Permissions'])

        fig1 = px.bar(df_top_20, x='Permissions', y='User', orientation='h',
                      title='Top 20 Users by Permission Count',
                      color='Permissions', color_continuous_scale='Blues')
        fig1.update_layout(height=600)
        st.plotly_chart(fig1, use_container_width=True)

        st.subheader("Top 20 Most Common Permissions")
        user_counts = {perm: len(users) for perm, users in permissions.items()}
        top_20_perms = sorted(user_counts.items(), key=lambda x: x[1], reverse=True)[:20]
        df_top_20_perms = pd.DataFrame(top_20_perms, columns=['Permission', 'Users'])

        # Add descriptions as hover text
        df_top_20_perms['Description'] = df_top_20_perms['Permission'].map(perm_desc_dict).fillna('')

        fig2 = px.bar(df_top_20_perms, x='Users', y='Permission', orientation='h',
                      title='Top 20 Most Common Permissions',
                      color='Users', color_continuous_scale='Greens',
                      hover_data={'Description': True})
        fig2.update_layout(height=600)
        st.plotly_chart(fig2, use_container_width=True)

    with tab6:
        st.write("\n")
        st.info("Export Reports")

        report_type = st.selectbox("Select report type:", [
            "User-Permission Matrix",
            "User Summary Report",
            "Permission Summary Report",
            "Users Per Permissions",
            "Users & Permissions List"
        ], index=None)

        if report_type is not None:

            if report_type == "User-Permission Matrix":
                display_data = []
                download_data = []

                for user in sorted(users_list):
                    display_row = {'User': user}
                    download_row = {'User': user}
                    for perm in sorted(permissions_list):
                        has_perm = perm in user_permissions.get(user, [])
                        display_row[perm] = '✓' if has_perm else ''
                        download_row[perm] = 'Y' if has_perm else ''
                    display_data.append(display_row)
                    download_data.append(download_row)

                df_display = pd.DataFrame(display_data)
                df_download = pd.DataFrame(download_data)


                st.write("\n")

                st.dataframe(df_display, use_container_width=True, height=400)

                csv = df_download.to_csv(index=False)
                st.write("\n")

                if st.download_button("Download CSV", csv, "permission_matrix.csv", "text/csv", use_container_width=True):
                    st.session_state.df_key = df_download
                    log_event_with_attachment(
                        event_type="PayProp Reseller Permissions",
                        event_data="User-Permission Matrix Report Downloaded",
                        df_key="df_key",
                        file_name="permission_matrix_report.csv"
                    )

            elif report_type == "User Summary Report":
                summary_data = []
                for user in sorted(users_list):
                    perms = user_permissions.get(user, [])
                    summary_data.append({
                        'User': user,
                        'Total Permissions': len(perms),
                        'Permissions': ', '.join(sorted(perms))
                    })

                df_summary = pd.DataFrame(summary_data)
                st.dataframe(df_summary, use_container_width=True, height=400)

                csv = df_summary.to_csv(index=False)
                if st.download_button("Download CSV", csv, "user_summary.csv", "text/csv", use_container_width=True):
                    st.session_state.df_key = df_summary
                    log_event_with_attachment(
                        event_type="PayProp Reseller Permissions",
                        event_data="User Summary Report Downloaded",
                        df_key="df_key",
                        file_name="user_summary_report.csv"
                    )

            elif report_type == "Permission Summary Report":
                perm_data = []
                for perm in sorted(permissions_list):
                    users = permissions.get(perm, [])
                    perm_data.append({
                        'Permission': perm,
                        'Total Users': len(users),
                        'Users': ', '.join(sorted(users)),
                        'Description': perm_desc_dict.get(perm, '')
                    })

                df_perms = pd.DataFrame(perm_data)
                st.write("\n")

                st.dataframe(df_perms, use_container_width=True, height=400)

                csv = df_perms.to_csv(index=False)
                st.write("\n")

                if st.download_button("Download CSV", csv, "permission_summary.csv", "text/csv", use_container_width=True):
                    st.session_state.df_key = df_perms
                    log_event_with_attachment(
                        event_type="PayProp Reseller Permissions",
                        event_data="Permission Summary Report Downloaded",
                        df_key="df_key",
                        file_name="permission_summary_report.csv"
                    )

            elif report_type == "Users Per Permissions":
                st.write("\n")

                st.dataframe(st.session_state.matrix_df, use_container_width=True, height=400)
                csv = st.session_state.matrix_df.to_csv(index=False)
                st.write("\n")

                if st.download_button("Download CSV", csv, "audit_report.csv", "text/csv", use_container_width=True):
                    st.session_state.df_key = matrix_df
                    log_event_with_attachment(
                        event_type="PayProp Reseller Permissions",
                        event_data="Users Per Permission Report Downloaded",
                        df_key="df_key",
                        file_name="users_per_permission_report.csv"
                    )


            elif report_type == "Users & Permissions List":

                audit_data = []
                for user in sorted(users_list):
                    for perm in user_permissions.get(user, []):
                        audit_data.append({
                            'User': user,
                            'Permission': perm
                        })

                df_audit = pd.DataFrame(audit_data)
                st.write("\n")
                st.dataframe(df_audit, use_container_width=True, height=400)
                csv = df_audit.to_csv(index=False)
                st.write("\n")

                if st.download_button("Download CSV", csv, "audit_report.csv", "text/csv", use_container_width=True):
                    st.session_state.df_key = df_audit
                    log_event_with_attachment(
                        event_type="PayProp Reseller Permissions",
                        event_data="Users & Permissions List Report Downloaded",
                        df_key="df_key",
                        file_name="users_&_permissions_list.csv"
                    )

