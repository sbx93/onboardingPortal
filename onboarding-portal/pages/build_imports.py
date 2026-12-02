import time
from datetime import datetime
from email.policy import default

import pandas as pd
import streamlit as st
from pyarrow import duration
from streamlit import empty
from session_tracking import log_event_with_attachment
from imports.beneficiaries import build_beneficiaries
from imports.invoices import build_invoices
from imports.payments import build_payments
from imports.portfolio_overview import portfolio_overview
from imports.properties import build_properties
from imports.tenants import build_tenants
from imports.updated_master import updated_master
import global_functions as gf

# --------------------------------------------------------------
# Page Title: PayProp Import Builder
# --------------------------------------------------------------
st.markdown(
    "<h1 style='text-align: center;'>PayProp Import Builder</h1>",
    unsafe_allow_html=True
)

# Add spacing for visual clarity
st.write('\n')
st.write('\n')
st.write('\n')

# --------------------------------------------------------------
# Initialize session state variables if they don't exist
# These variables hold the data and state during the import process
# --------------------------------------------------------------
if 'master_df' not in st.session_state:
    st.session_state.master_df = None
if 'form_submitted' not in st.session_state:
    st.session_state.form_submitted = False
if 'payments_df' not in st.session_state:
    st.session_state.payments_df = None
if 'invoices_df_template' not in st.session_state:
    st.session_state.invoices_df_template = None
if 'agent_name' not in st.session_state:
    st.session_state.agent_name = None
if 'launch_date' not in st.session_state:
    st.session_state.launch_date = None
if 'international_bank' not in st.session_state:
    st.session_state.international_bank = None
if 'secondary_payments' not in st.session_state:
    st.session_state.secondary_payments = None
if 'status' not in st.session_state:
    st.session_state.status = None
if 'external_id' not in st.session_state:
    st.session_state.external_id = None
if 'maintenance' not in st.session_state:
    st.session_state.maintenance = True
if "step" not in st.session_state:
    st.session_state.step = 'upload_master'
if 'errors' not in st.session_state:
    st.session_state.errors = []

# --------------------------------------------------------------
# Function to display the Project Details form (Step 2)
# Collects agent name and launch date, saves to session state
# --------------------------------------------------------------
def project_details():
    """
    Display form for user to input project details: agent name and launch date.
    Validates input, stores in session state, resets master data, and proceeds.
    """
    st.info("Step 2: Populate Project Details:")
    st.write('\n')
    with st.form("Project Details Form",enter_to_submit=False,border=False):
        # Input for agent name
        agent_name = st.text_input("*Agent Name & (ID)")
        # Input for launch date, defaults to today
        launch_date = st.date_input("*Launch date", value=datetime.today().date())

        st.write('\n')
        # Submit button
        if st.form_submit_button("Submit",use_container_width=True):
            # Validate inputs
            if not agent_name or launch_date is None:
                st.error("Please add required info")
            else:
                # Show confirmation to user
                st.toast(f"✅ Agent Name Set:  {agent_name}", duration=3)
                time.sleep(1)
                st.toast(f"✅ Launch Date Set: {launch_date}", duration=3)
                time.sleep(1)

                # Clean previous master data
                gf.clean_master()
                # Save entered values in session state
                st.session_state.agent_name = agent_name
                st.session_state.launch_date = launch_date
                # Proceed to next step
                st.session_state.step = 'optional_features'
                st.rerun()

            st.write('\n')
            st.write('\n')

# --------------------------------------------------------------
# Function to save optional features toggled by user
# Stores the choices in session state
# --------------------------------------------------------------
def save_optional_features():
    """
    Save optional features toggled by user:
    - Delete entities via import
    - ExternalID
    - Allow Maintenance
    - International Bank Details (only if not ZA login)
    """
    col1, col2 = st.columns(2)
    with col1:
        # Toggle for deleting entities
        st.session_state.status = st.toggle("Delete entities via import", value=st.session_state.status)
        # Toggle for ExternalID
        st.session_state.external_id = st.toggle("ExternalID", value=st.session_state.external_id)
        # Toggle for maintenance mode
        st.session_state.maintenance = st.toggle("Allow Maintenance", value=st.session_state.maintenance)

    with col2:
        # Show international bank toggle only if not logged into ZA
        if not st.session_state.logged_in_za:
            st.session_state.international_bank = st.toggle("International Bank Details",value=st.session_state.international_bank)

# --------------------------------------------------------------
# Step 1: Upload or use existing master data file
# --------------------------------------------------------------
if st.session_state.step == 'upload_master':
    st.info("Step 1: Load Master Data File ")
    # Check if master_df exists and is not empty
    if 'master_df' in st.session_state and st.session_state.master_df is not None and not st.session_state.master_df.empty:
        options = ['Upload Master From Local Files','Use Master From Session']
        st.write('\n')
        # Option to upload new master file or use existing
        load_master_from = st.radio("Select Master Data File Source: ", options= options,horizontal=True)
        if load_master_from == 'Upload Master From Local Files':
            # Process uploaded master files
            gf.process_uploaded_files(
                file_mappings={"master": "master_df"},
                session_step_key="step",
                next_step_value="project_details"
            )

            # Save original copy if successful
            if isinstance(st.session_state.get("master_df"), pd.DataFrame):
                st.session_state.master_df_original = st.session_state.master_df.copy()

        if load_master_from == 'Use Master From Session':
            # Use existing master_df in session
            if 'master_df' in st.session_state:
                # Ensure 'Unique ID' exists
                if "Unique ID" not in st.session_state.master_df.columns:
                    st.session_state.master_df["Unique ID"] = [f"{i + 1:05d}" for i in range(len(st.session_state.master_df))]
                # Ensure 'Log' column exists
                if "Log" not in st.session_state.master_df.columns:
                    st.session_state.master_df['Log'] = ""
                st.write("\n")
                st.write("\n")
                st.dataframe(st.session_state.master_df)
                st.write("\n")
                st.write("\n")
                # Confirm to proceed
                if st.button("Confirm",use_container_width=True):
                    # Proceed to project details step
                    if 'master_df' in st.session_state:
                        st.session_state.step = 'project_details'
                        st.rerun()
            else:
                st.error("No Master In State")
    else:
        # No master data uploaded, process upload
        gf.process_uploaded_files(
            file_mappings={"master": "master_df"},
            session_step_key="step",
            next_step_value="project_details"
        )

        # Save original copy
        if isinstance(st.session_state.get("master_df"), pd.DataFrame):
            st.session_state.master_df_original = st.session_state.master_df.copy()

# --------------------------------------------------------------
# Step 2: Populate project details
# --------------------------------------------------------------
elif st.session_state.master_df is not None and st.session_state.step == 'project_details':
    # Remove 'Unique ID' and 'Log' columns if they exist to avoid duplication
    if "Unique ID" in st.session_state.master_df.columns:
        st.session_state.master_df = st.session_state.master_df.drop(columns='Unique ID')
    if "Log" in st.session_state.master_df.columns:
        st.session_state.master_df = st.session_state.master_df.drop(columns='Log')

    # Ensure 'Unique ID' exists
    if "Unique ID" not in st.session_state.master_df.columns:
        st.session_state.master_df["Unique ID"] = [f"{i + 1:05d}" for i in range(len(st.session_state.master_df))]
    # Ensure 'Log' exists
    if "Log" not in st.session_state.master_df.columns:
        st.session_state.master_df['Log'] = ""
    # Call the project details form
    project_details()

# --------------------------------------------------------------
# Step 3: Optional features selection
# --------------------------------------------------------------
elif st.session_state.step == 'optional_features':
    # Ensure agent name and launch date are set
    if st.session_state.agent_name and st.session_state.launch_date and st.session_state.master_df is not None:
        st.info("Step 3: Select Optional Features:")
        st.write('\n')
        # Form for optional features toggles
        with st.form("Optional Features",border= False):
            save_optional_features()
            st.write('\n')
            # Submit button
            if st.form_submit_button("Submit",use_container_width=True):
                # Confirm selection
                st.toast("✅ Optional features selected",duration=3)
                # Proceed to build imports step
                st.session_state.step = 'build_imports'
                st.rerun()

# --------------------------------------------------------------
# Step 4: Validate & download data for the agent
# --------------------------------------------------------------
elif st.session_state.step == 'build_imports':
    # Get agent name for display
    agent_name = st.session_state.agent_name
    st.info(f"Step 4: Validate & Download Data for {agent_name}:")
    st.write("\n")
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
    tab_labels = ["Properties", "Beneficiaries", "Tenants", "Payments", "Invoices", "Master","Portfolio Overview"]
    tabs = st.tabs(tab_labels)
    tab2, tab3, tab4, tab5, tab6, tab1, tab7 = tabs[:7]

    # Build Properties section
    with tab2:
        build_properties()

    # Build Beneficiaries section
    with tab3:
        build_beneficiaries()

    # Build Tenants section
    with tab4:
        build_tenants()

    # Build Payments section
    with tab5:
        # Process uploaded payment files if not already loaded
        if st.session_state.payments_df is None:
            gf.process_uploaded_files(
                file_mappings={"payments": "payments_df"},
                session_step_key=None,
                next_step_value=None,
                ignore_filename_check=False
            )
        # Build payment UI if data exists
        if st.session_state.payments_df is not None:
            build_payments()

    # Build Invoices section
    with tab6:
        # Process uploaded invoices file if not loaded
        if st.session_state.invoices_df_template is None:
            gf.process_uploaded_files(
                file_mappings={"invoices": "invoices_df_template"},
                session_step_key=None,
                next_step_value=None,
                ignore_filename_check=False
            )

            
        # Build invoice UI if data exists
        if st.session_state.invoices_df_template is not None:
            build_invoices()

    # Build Master section
    with tab1:
        updated_master()

    # Build Portfolio Overview section
    with tab7:
        portfolio_overview()
