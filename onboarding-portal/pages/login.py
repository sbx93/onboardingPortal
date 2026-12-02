from operator import index
import streamlit as st
import global_functions as gf
import os
import ast
from dotenv import load_dotenv
import mysql.connector
from session_tracking import  init_session
import time


def authenticating_progress_bar():
    if st.session_state.authenticated is False:
        bar = st.progress(0, text=f"Authenticating {st.session_state.user_email}")

        for percent_complete in range(100):
            time.sleep(0.005)
            bar.progress(percent_complete + 1, text=f"Authenticating {st.session_state.user_email}")
        time.sleep(0.5)
        bar.empty()
        st.session_state.authenticated = True
    else:
        pass

def set_login_state(instance,user_email):
    for key in list(st.session_state.keys()):
        del st.session_state[key]

    # Get the part before the @
    name_part = user_email.split("@")[0]
    # Get the first part before the dot and capitalize it
    user_name = name_part.split(".")[0].capitalize()

    # Set fresh login flags
    st.session_state["logged_in"] = True
    st.session_state["logged_in_uk"] = instance == "UK"
    st.session_state["logged_in_za"] = instance == "ZA"
    st.session_state["logged_in_admin"] = instance == "Admin"
    st.session_state["environment"] = instance
    st.session_state["user_email"] = user_email
    st.session_state["user_name"] = user_name

    # Fetch user permissions
    user_permissions = gf.get_all_user_permissions(user_email)
    st.session_state['user_permissions'] = user_permissions

    st.session_state.authenticated = True

    init_session(instance, user_email)

    st.rerun()

@st.fragment
def login():
    headers = st.context.headers
    user_email = headers.get("X-Vouch-User")

    # Local testing fallback
    if user_email is None:
        user_email = "james.hughes@payprop.co.uk"

    st.session_state['user_email'] = user_email
    

    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor()

        # Fetch user groups
        fetch_user_groups = "SELECT DISTINCT user_group FROM users WHERE email = %s;"
        cur.execute(fetch_user_groups, (user_email.lower().strip(),))
        rows = cur.fetchall()


        # if not rows:
        #     authenticating_progress_bar()
        #     st.error("🚫 You do not have access to this app. Please contact ryan.burleigh@payprop.co.uk")
        #     st.stop()

        user_groups = [row[0] for row in rows]

        # Mapping from DB group names to UI-friendly instance names
        group_to_instance = {
            "uk_users": "UK",
            "za_users": "ZA",
            "admin_users": "Admin"
        }

        # Special case: admin_users can access all
        if "admin_users" in user_groups:
            accessible_instances = ["UK", "ZA","Admin"]
        else:
            accessible_instances = [group_to_instance[group] for group in user_groups if group in group_to_instance]

        if len(accessible_instances) == 1:
            # Auto login
            authenticating_progress_bar()
            set_login_state(accessible_instances[0], user_email)

        else:
            authenticating_progress_bar()
            selected_instance = st.selectbox("Select Instance:", options=accessible_instances, index=None)

            if selected_instance is not None:
                set_login_state(selected_instance, user_email)

    except mysql.connector.Error as e:
        
        st.error(f"""
                ⚠️ Database connection error.

                {e}
            """)

        st.stop()

    except Exception as e:
        st.exception(e)
        st.stop()

    finally:
        if 'cur' in locals():
            cur.close()
        if 'conn' in locals() and conn.is_connected():
            conn.close()






