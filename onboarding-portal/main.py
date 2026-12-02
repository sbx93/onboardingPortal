import time
import streamlit as st
import requests
import logging
import traceback
import pathlib
import sys
from pages.login import login
from PIL import Image
import base64
from io import BytesIO
import subprocess
import os
import global_functions as gf
from pages.login import set_login_state
from datetime import datetime, timedelta,date
import pytz

from dotenv import load_dotenv
load_dotenv()

# --------------------------------------------------------------
# Page configuration for Streamlit app
# --------------------------------------------------------------
st.set_page_config(
    page_title="Client Services Portal",
    page_icon="rb.png",
    initial_sidebar_state="collapsed",
    layout="wide"
)

# --------------------------------------------------------------
# Custom CSS styling for hover effects on buttons
# --------------------------------------------------------------
# st.markdown(
#     """
#     <style>
#     /* Change hover color for all buttons */
#     div.stButton > button:hover {
#         background-color: #0294D2 !important;  /* Primary color on hover */
#         color: white;  /* Text color remains white */
#     }
#     </style>
#     """,
#     unsafe_allow_html=True
# )

# --------------------------------------------------------------
# Styling for headers using a custom font family and color
# --------------------------------------------------------------
font_family = "'Source Sans Pro', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, 'Open Sans', 'Helvetica Neue', sans-serif"
st.markdown(f"""
<style>
    h1, h2, h3, h4, h5, h6 {{
        font-family: {font_family} !important;
        color: #2C3E50 !important;  /* Dark blue-gray for headers */
        letter-spacing: 0.03em;
        line-height: 1.2;
        margin-top: 0.5em;
        margin-bottom: 0.5em;
        text-align: center;
    }}
</style>
""", unsafe_allow_html=True)

# --------------------------------------------------------------
# Styling for the main page container: background, border radius, shadow, etc.
# --------------------------------------------------------------
page_style = """
<style>
.block-container {
    background-color: white !important;
    border-radius: 12px;
    box-shadow: 0 4px 15px rgba(0, 0, 0, 0.15);
    padding: 15px 2%;
    margin: 120px auto;
    width: 100%;
    max-width: 1200px;
    box-sizing: border-box;
}
</style>
"""
st.markdown(page_style, unsafe_allow_html=True)

# --------------------------------------------------------------
# Function to load external CSS from a file
# --------------------------------------------------------------
def load_css(file_path):
    """Load and embed CSS styles from a given file path into the Streamlit app."""
    with open(file_path) as f:
        st.html(f"<style>{f.read()}</style>")

css_path = pathlib.Path("styles.css")
load_css(css_path)

# --------------------------------------------------------------
# Styling for the header/nav bar to set background color and layout
# --------------------------------------------------------------
st.markdown(
    """
    <style>
        .stAppToolbar {
            background-color: #19252e !important;  /* Dark background for toolbar */
            width: 100vw;
            padding: 0 20px;
        }
        .st-emotion-cache-qreyob {
            display: flex !important;
            justify-content: center !important;
            gap: 150px;
            padding: 10px 0;
            background-color: transparent !important;
        }
        .st-emotion-cache-epvm6 {
            color: white !important;
            font-size: 15px !important;       
            font-weight: 500 !important;     
            font-family: 'Segoe UI', sans-serif !important;  
        }
        .st-emotion-cache-uv7gtw svg {
            color: white !important;
            fill: white !important;
        }
    </style>
    """,
    unsafe_allow_html=True
)

# --------------------------------------------------------------
# Define pages in the application with permissions
# --------------------------------------------------------------
home = st.Page(page="pages/home.py", title="Home", default=True)
home.permission = "home"

audit_log = st.Page(page="pages/audit_log.py", title="Audit Log")
audit_log.permission = "audit_log"

archives = st.Page(page="pages/archives.py", title="Archives")
archives.permission = "archives"

build_master = st.Page(page="pages/build_master.py", title="Build Master Data File")
build_master.permission = "build_master"


iq = st.Page(page="pages/iq.py", title="Portal IQ")
iq.permission = "iq"

build_imports = st.Page(page="pages/build_imports.py", title="Build PayProp Imports")
build_imports.permission = "build_imports"


data_lookup = st.Page(page="pages/data_lookup.py", title="Data LookUp")
data_lookup.permission = "data_lookup"

build_templates = st.Page(page="pages/build_templates.py", title="Build Templates")
build_templates.permission = "build_templates"

master_template = st.Page(page="pages/master_template.py", title="Master Template")
master_template.permission = "master_template"

portfolio_migration = st.Page(page="pages/portfolio_manager.py", title="Portfolio Manager")
portfolio_migration.permission = "portfolio_migration"

nrl = st.Page(page="pages/nrl.py", title=" Non-resident Landlord Report")
nrl.permission = "nrl"

schedule23 = st.Page(page="pages/schedule23.py", title="👤 Schedule 23")
schedule23.permission = "schedule23"

export_instructions = st.Page(page="pages/export_instructions.py", title="Export Instructions")
export_instructions.permission = "export_instructions"

Settings = st.Page(page="pages/settings.py", title="Settings")
Settings.permission = "Settings"

payprop_reseller_permissions = st.Page(page="pages/payprop_reseller_permissions.py", title="PayProp Reseller Permissions")
payprop_reseller_permissions.permission = "payprop_reseller_permissions"

processing_events = st.Page(page="pages/processing_events.py", title="Processor Events")
processing_events.permission = "processing_events"

account_balance = st.Page(page="pages/account_balance.py", title="👤 Build Account Balance Report")
account_balance.permission = "account_balance"

igrow = st.Page(page="pages/igrow.py", title="🆕 Build iGrow Report")
igrow.permission = "igrow"

onboarding_helper_functions = st.Page(page ="pages/onboarding_helper_functions.py", title="Onboarding Helper Functions")
onboarding_helper_functions.permission = "build_master"

onboarding_resources = st.Page(page ="pages/onboarding_resources.py", title="Onboarding Resources")
onboarding_resources.permission = "build_master"

# --------------------------------------------------------------
# Admin-specific pages
# --------------------------------------------------------------
# admin_sessions = st.Page(page="admin_page/admin_sessions.py", title="Sessions")
# admin_sessions.permission = "admin_sessions"

admin_events = st.Page(page="admin_page/admin_events.py", title="Audit Log")
admin_events.permission = "admin_events"

admin_stats = st.Page(page="admin_page/admin_stats.py", title="Stats")
admin_stats.permission = "admin_stats"

admin_tables = st.Page(page="admin_page/admin_tables.py", title="Edit Tables")
admin_tables.permission = "admin_tables"

admin_user_permissions = st.Page(page="admin_page/admin_user_permissions.py", title="User Permissions")
admin_user_permissions.permission = "admin_user_permissions"

admin_permissions = st.Page(page="admin_page/admin_permissions.py", title="Portal Permissions")
admin_permissions.permission = "admin_permissions"



# --------------------------------------------------------------
# Function to filter pages based on user permissions
# --------------------------------------------------------------

def allowed(page):
    user_permissions = st.session_state.get("user_permissions", [])

    # ✅ Admin can see everything
    if st.session_state.get("logged_in_admin"):
        return True

    # ✅ UK / ZA users can see non-admin pages even with no permissions (LOCAL DEV)
    if os.getenv('ENV') == 'development':
        if st.session_state.get("logged_in_uk") or st.session_state.get("logged_in_za"):
            return True

    # ✅ Fallback to permission-based access
    return getattr(page, "permission", None) in user_permissions


# --------------------------------------------------------------
# Display logo with link
# --------------------------------------------------------------
st.logo(
    "pp-icon_dark_background.png",
    size="large",
    link="https://uk.payprop.com/reseller/login"
)

# --------------------------------------------------------------
# Initialize session state variables if not already set
# --------------------------------------------------------------
for key in ['logged_in', 'logged_in_uk', 'logged_in_za','logged_in_admin','authenticated']:
    if key not in st.session_state:
        st.session_state[key] = False

# --------------------------------------------------------------
# Handle login screen if not logged in
# --------------------------------------------------------------
if not st.session_state.logged_in:
    @st.cache_resource
    def get_logo_html():
        """
        Load logo image and convert to base64 HTML image tag for embedding.
        Cached to avoid reloading on every rerun.
        """
        image = Image.open("pp-icon_white_background.png")
        buffered = BytesIO()
        image.save(buffered, format="PNG")
        img_base64 = base64.b64encode(buffered.getvalue()).decode()
        return f"""
        <div style="text-align: center;">
            <img src="data:image/png;base64,{img_base64}" width="100">
        </div>
        """

    img_html = get_logo_html()

    # Layout the login section in the middle column
    col1, col2, col3 = st.columns([1, 1, 1])
    with col2:
        st.write("\n")
        st.markdown(img_html, unsafe_allow_html=True)
        st.write("\n")
        st.markdown("<h3 style='text-align: center;'>Client Services Portal</h3>", unsafe_allow_html=True)
        st.write("\n")
        st.write("\n")

        # Call login function to handle authentication
        login()

        st.write("\n")
        st.write("\n")

# --------------------------------------------------------------
# Define page configuration based on user login state
# --------------------------------------------------------------
page_config = {}

# If user is logged into UK or ZA instance
if st.session_state.logged_in_uk or st.session_state.logged_in_za:
    page_config = {
        "Home": list(filter(allowed, [home, audit_log])),  # Filter pages based on permission
        "Resources": list(filter(allowed, [archives, master_template, export_instructions, iq, onboarding_helper_functions, onboarding_resources])),
        "Tools": list(filter(allowed, [build_master, build_imports, build_templates, data_lookup, nrl, portfolio_migration, schedule23, payprop_reseller_permissions, processing_events, account_balance, igrow])),
        "Support": list(filter(allowed, [Settings]))
    }
# If user is admin
elif st.session_state.logged_in_admin:
    page_config = {
        "Dashboard": [admin_stats],
        "Tables": [admin_tables, admin_events],
        "Users & Permissions": [admin_permissions, admin_user_permissions],
    }

# --------------------------------------------------------------
# Run the navigation and page rendering if logged in
# --------------------------------------------------------------
if st.session_state.logged_in:
    user_permissions = st.session_state.get("user_permissions", [])

    # Check if user has **no** permissions at all
    if not user_permissions:
        st.error("🚫 You do not have access to this app. Please submit a ticket.")

    try:
        # Initialize navigation with the page configuration
        pg = st.navigation(page_config, position="top")
        pg.run()
    except Exception:
        # Log exception details
        error_details = traceback.format_exc()
        logging.exception("Unhandled exception in app:")

        # Show detailed traceback if user has admin or view_errors permission
        if any(p in st.session_state.get("user_permissions", []) for p in ["is_admin", "view_errors"]):
            exc_type, exc_value, exc_tb = sys.exc_info()
            full_trace = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
            st.error(full_trace)
        else:
            # Generic error message for regular users
            st.write("\n")

            st.error("""
                ⚠️ Something went wrong.

                Please submit a ticket or contact ryan.burleigh@payprop.co.uk
            """)
            st.write("\n\n")

# --------------------------------------------------------------
# Function to switch user instance (UK, ZA, Admin)
# Clears existing login flags and sets new one
# --------------------------------------------------------------
def switch_instance(new_instance):
    """
    Switch the current user session instance to a new one (UK, ZA, Admin).
    Clears previous session flags and sets the new one.
    """
    # Clear existing login flags
    for key in ['logged_in_uk', 'logged_in_za', 'logged_in_admin']:
        st.session_state[key] = False

    # Set the new instance based on input
    if new_instance == "UK" or new_instance == "🇬🇧":
        st.session_state.logged_in_uk = True
    elif new_instance == "ZA" or new_instance == "🇿🇦":
        st.session_state.logged_in_za = True
    elif new_instance == "Admin" or new_instance == "👨‍💻":
        st.session_state.logged_in_admin = True

    # Store the current instance in session
    st.session_state.instance = new_instance

    # Clear caches if necessary
    st.cache_data.clear()
    st.cache_resource.clear()

    # Re-run login to refresh user/session info
    login()
    st.rerun()

# --------------------------------------------------------------
# Determine current user instance based on login flags
# --------------------------------------------------------------
if st.session_state.logged_in:
    if st.session_state.logged_in_uk:
        instance = "🇬🇧"
    elif st.session_state.logged_in_za:
        instance = "🇿🇦"
    elif st.session_state.logged_in_admin:
        instance = "👨‍💻"
    else:
        instance = "Unknown"

    # Function to switch the instance again (duplicate for clarity? Could be combined)
    def switch_instance(new_instance):
        # Reset all login flags
        for key in ['logged_in','logged_in_uk', 'logged_in_za','logged_in_admin']:
            st.session_state[key] = False

        # Set the new instance based on input
        if new_instance == "UK" or new_instance == "🇬🇧":
            st.session_state.logged_in_uk = True
        elif new_instance == "ZA" or new_instance == "🇿🇦":
            st.session_state.logged_in_za = True
        elif new_instance == "Admin" or new_instance == "👨‍💻":
            st.session_state.logged_in_admin = True

        st.session_state.instance = new_instance

        # Clear caches for a clean session
        st.cache_data.clear()
        st.cache_resource.clear()

        # Call login to refresh session info
        login()

    # UI elements for switching instances
    st.write("\n")
    st.divider()
    st.write("\n")

# --------------------------------------------------------------
# Automatic cleanup of old attachments from MySQL database
# Runs only if logged in
# --------------------------------------------------------------
if st.session_state.logged_in:
    @st.fragment
    def auto_delete_db_data():
        """
        Deletes all events older than 6 months from the MySQL database.
        Runs only once per session.
        Only applies to specific event_types or activity_type = 'Session'.
        """
        if not st.session_state.setdefault("deleted_old_files", False):
            try:
                conn = gf.get_mysql_conn()
                cur = conn.cursor(dictionary=True)

                six_months_ago = datetime.now(pytz.utc) - timedelta(days=6 * 30)

                # Define the event types to include
                allowed_event_types = (
                    "Build Master From CRM",
                    "Build PayProp Import",
                    "Master Template",
                    "Portfolio Migration"
                )

                delete_query = f"""
                    DELETE FROM events
                    WHERE timestamp < %s
                      AND (
                          event_type IN ({', '.join(['%s'] * len(allowed_event_types))})
                          OR activity_type = %s
                      )
                """

                params = [six_months_ago, *allowed_event_types, "Session"]

                # Execute delete query for filtered old events
                cur.execute(delete_query, params)
                conn.commit()
                st.session_state["deleted_old_files"] = True

            except Exception as e:
                # Log or handle exception as needed
                pass
            finally:
                # Clean up database connections
                if 'cur' in locals():
                    cur.close()
                if 'conn' in locals() and conn.is_connected():
                    conn.close()
    # Run the cleanup functions
    auto_delete_db_data()

# --------------------------------------------------------------
# Footer display: Logged-in info and reset button
# --------------------------------------------------------------


if st.session_state.logged_in:
    col1, col2, col3 = st.columns(3)
    with col1:
        # Custom styled footer button container
        st.markdown(
            """
            <style>
            .footer-button-container {
                display: flex;
                align-items: center;
                justify-content: center;
                height: 10px; /* Match button height */
            }
            .footer-button {
                background-color: transparent;
                color: #888888;
                text-align: center;
                font-weight: 500;
                font-size: 0.9rem;
            }
            </style>
            """,
            unsafe_allow_html=True
        )
        # Display logged-in username
        st.markdown(
            f"""
            <div class='footer-button-container'>
                <div class='footer-button'>Logged in as {st.session_state.user_name}</div>
            </div>
            """,
            unsafe_allow_html=True
        )

    with col2:
        # Button to reset session or perform other actions
        gf.confirm_reset_button()

    with col3:
        # Button to switch instance (UK, ZA, Admin)
        if st.button(instance, type="tertiary", use_container_width=True):
            try:
                # Connect to database
                conn = gf.get_mysql_conn()
                cur = conn.cursor()

                # Fetch user groups
                fetch_user_groups = """
                    SELECT DISTINCT user_group 
                    FROM users 
                    WHERE email = %s;
                """
                cur.execute(fetch_user_groups, (st.session_state.user_email.lower().strip(),))
                groups = [row[0] for row in cur.fetchall()]

                # Check for admin rights or multiple group memberships
                is_admin = "admin_users" in groups
                is_in_multiple_groups = len(groups) > 1

                # Map emoji to instance
                emoji_to_instance = {
                    "🇬🇧": "UK",
                    "🇿🇦": "ZA",
                    "👨‍💻": "Admin"
                }

                # Switch to selected instance
                selected_instance = emoji_to_instance.get(instance, "UK")
                switch_instance(selected_instance)

            except Exception as e:
                st.error("Error checking user permissions.")

            finally:
                if 'cur' in locals():
                    cur.close()
                if 'conn' in locals() and conn.is_connected():
                    conn.close()

# --------------------------------------------------------------
# Add Git info footer row
# --------------------------------------------------------------
def get_commit_version():
    try:
        # Get short commit hash
        commit_hash = (
            subprocess.check_output(["git", "rev-parse", "--short", "HEAD"])
            .decode("utf-8")
            .strip()
        )
        # Get commit date of the HEAD
        commit_date = (
            subprocess.check_output(
                ["git", "show", "-s", "--format=%ci", "HEAD"]
            )
            .decode("utf-8")
            .strip()
        )
        # Remove the UTC offset (+0000)
        commit_date_clean = commit_date.split(" ")[0] + " " + commit_date.split(" ")[1]

        return f"{commit_date_clean} | Version {commit_hash}"
    except Exception:
        return "Version info unavailable"

st.markdown(
            f"""
            <div style='text-align: center; font-size: 0.8rem; color: #888888; margin-top: 5px;'>
                {get_commit_version()}
            </div>
            """,
            unsafe_allow_html=True
        )



st.write("\n")
