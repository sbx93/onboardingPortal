import pandas as pd
import re
import streamlit as st
import logging
from pandas.errors import ParserError
import global_functions as gf
from CRM.alto_master import build_alto_master
from CRM.cfp_master import build_cfp_master
from CRM.jupix_master import build_jupix_master
from CRM.payprop_master import build_payprop_master
from CRM.rentman_master import build_rentman_master
from CRM.sme_master import build_sme_master
from CRM.ten_ninety_master import build_ten_ninety_master
from CRM.ea_master import build_ea_master
import  time

if 'build_master_step' not in st.session_state:
    st.session_state.build_master_step = 'define_master'
if 'crm' not in st.session_state:
    st.session_state.crm = None
if "master_defined" not in st.session_state:
    st.session_state.master_defined = False
if 'building_crm_master' not in st.session_state:
    st.session_state.building_crm_master = False


# Helper function to handle uploaded files
def handle_uploaded_files(uploaded_files, required_files_uploaded, normalized_keywords, session_state_prefix):
    crm = st.session_state.crm.lower()

    def normalize_filename(filename):
        """Normalize the filename by removing non-alphanumeric characters except for the extension."""
        base_name = filename.lower().replace(' ', '')  # Convert to lowercase and remove spaces
        base_name = re.sub(r'[^a-z0-9]', '',
                           base_name)  # Remove all non-alphanumeric characters (except the file extension)
        return base_name

    def load_file_safely(uploaded_file, is_csv, display_name):
        try:
            if is_csv:
                try:
                    df = pd.read_csv(uploaded_file, dtype=str, on_bad_lines="error", encoding='utf-8')
                except UnicodeDecodeError:
                    uploaded_file.seek(0)  # reset file pointer
                    df = pd.read_csv(uploaded_file, dtype=str, on_bad_lines='error', encoding='ISO-8859-1')
            else:
                df = pd.read_excel(uploaded_file, dtype=str)

            if df.empty:
                st.error(f"{display_name} is empty, please check the file")
                st.stop()
            return df

        except ParserError as e:
            st.error(f"{display_name} could not be parsed: {e}")
            st.stop()
        except Exception as e:
            st.error(f"Unexpected error while reading {display_name}: {e}")
            st.stop()

    for uploaded_file in uploaded_files:
        normalized_file_name = normalize_filename(uploaded_file.name)
        matched = False

        for key, variations in normalized_keywords.items():
            for variation in variations:
                if variation in normalized_file_name:
                    matched = True
                    is_csv = uploaded_file.name.lower().endswith('.csv')
                    display_name = uploaded_file.name
                    file_df = load_file_safely(uploaded_file, is_csv, display_name)

                    # Drop duplicates and empty rows
                    file_df = file_df.drop_duplicates().dropna(how='all')

                    # Create a session state key dynamically based on the normalized keyword
                    session_state_key = f"{key.replace(' ', '_')}_{crm}_df"  # Insert crm variable before '_df'
                    # Store the DataFrame in session state with the new key
                    st.session_state[session_state_key] = file_df

                    required_files_uploaded[key] = True
                    break

        if not matched:
            st.error(f"Invalid file: {uploaded_file.name}")
            st.stop()

    return required_files_uploaded


# CRM functions
def payprop_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader("Upload PayProp exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')
    required_files_uploaded = {'payments': False, 'invoices': False}
    normalized_keywords = {'payments': ['payments'], 'invoices': ['invoices'], 'properties': ['properties'],
                           'beneficiaries': ['beneficiaries'], 'tenants': ['tenants']}

    if uploaded_files:
        for file in uploaded_files:
            st.toast(f"🔄 Processing {file.name}", duration=3)
            time.sleep(1)
        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'payprop')

        if all(required_files_uploaded.values()):
            build_payprop_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


def alto_builder():
    st.write('\n')
    st.write('\n')


    st.info("""

    Please upload required Alto files. Ensure files include names below:
    - Required Files:
        - Schedule 23
        - Tenancy Details
        - Tenancy Report
    """)

    uploaded_files = st.file_uploader("Upload Alto exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'schedule 23': False,
        'tenancy details': False,
        'tenancy report': False
    }
    normalized_keywords = {
        'schedule 23': ['schedule23', 's23'],
        'tenancy details': ['tenancydetails'],
        'tenancy report': ['tenancyreport']
    }

    if uploaded_files:
        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'alto')

        if all(required_files_uploaded.values()):
            st.session_state.building_crm_master = True
            build_alto_master()

        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


def sme_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader("Upload SME exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'all tenants': False,
        'owners': False,
        'properties and balances': False,
        'rent reminders': False
    }
    normalized_keywords = {
        'all tenants': ['alltenants'],
        'owners': ['owners'],
        'properties and balances': ['propertiesandbalances'],
        'rent reminders': ['rentreminders']
    }

    if uploaded_files:

        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'sme')

        if all(required_files_uploaded.values()):
            build_sme_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


def cfp_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader("Upload CFP exports", type=["xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'landlord 1': False,
        'landlord 2': False,
        'properties': False,
        'tenancy 1': False,
        'tenancy 2': False,
        'tenants': False
    }
    normalized_keywords = {
        'landlord 1': ['landlord1'],
        'landlord 2': ['landlord2'],
        'properties': ['properties'],
        'tenancy 1': ['tenancy1'],
        'tenancy 2': ['tenancy2'],
        'tenants': ['tenants']
    }

    if uploaded_files:
        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'cfp')

        if all(required_files_uploaded.values()):
            st.session_state.building_crm_master = True

            # st.write("Keys in session_state:", list(st.session_state.keys()))

            build_cfp_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


def rentman_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader(f"Upload Rentman exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'tenants of managed properties': False,
        'landlords managed': False,
        'current managed tenancies': False
    }
    normalized_keywords = {
        'tenants of managed properties': ['tenantsofmanagedproperties'],
        'landlords managed': ['landlordsmanaged'],
        'current managed tenancies': ['currentmanagedtenancies']
    }

    if uploaded_files:
        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'rentman')

        if all(required_files_uploaded.values()):
            st.session_state.building_crm_master = True

            # st.write("Keys in session_state:", list(st.session_state.keys()))

            build_rentman_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


def jupix_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader(f"Upload Jupix exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'tenancy': False,
        'rent_pipeline_report': False

    }
    normalized_keywords = {
        'tenancy': ['tenancy'],
        'rent_pipeline_report': ['rentpipelinereport']
    }

    if uploaded_files:

        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'jupix')

        if all(required_files_uploaded.values()):
            st.session_state.building_crm_master = True

            # st.write("Keys in session_state:", list(st.session_state.keys()))

            build_jupix_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


def ten_ninety_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader(f"Upload 10Ninety exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'landlords': False,
        'properties': False,
        'lettings': False,
        'landlord bank accounts': False

    }
    normalized_keywords = {
        'landlords': ['landlords'],
        'properties': ['properties'],
        'lettings': ["lettings"],
        'landlord bank accounts': ["landlordbankaccounts"]

    }

    if uploaded_files:

        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'jupix')

        if all(required_files_uploaded.values()):
            st.session_state.building_crm_master = True

            # st.write("Keys in session_state:", list(st.session_state.keys()))

            build_ten_ninety_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()

def ea_builder():
    st.write('\n')
    st.write('\n')
    uploaded_files = st.file_uploader(f"Upload EA exports", type=["csv", "xlsx"], accept_multiple_files=True)
    st.write('\n')
    st.write('\n')

    required_files_uploaded = {
        'payprop export': False
    }
    normalized_keywords = {
        'payprop export': ["paypropexport"]
    }

    if uploaded_files:

        if st.session_state.building_crm_master is False:
            for file in uploaded_files:
                st.toast(f"🔄 Processing {file.name}", duration=3)
                time.sleep(1)

        required_files_uploaded = handle_uploaded_files(uploaded_files, required_files_uploaded,
                                                        normalized_keywords, 'jupix')

        if all(required_files_uploaded.values()):
            st.session_state.building_crm_master = True

            # st.write("Keys in session_state:", list(st.session_state.keys()))

            build_ea_master()
        else:
            missing_files = [file for file, uploaded in required_files_uploaded.items() if not uploaded]
            st.error(f"'{', '.join(missing_files)}' file(s) missing. Please upload to continue.")
            st.stop()


if st.session_state.crm is not None:
    st.markdown(
        f"<h1 style='text-align: center;'>{st.session_state.crm}</h1>",
        unsafe_allow_html=True
    )
else:
    st.markdown(
        "<h1 style='text-align: center;'>Build Master Data File</h1>",
        unsafe_allow_html=True
    )



st.write('\n')
st.write('\n')
st.write('\n')

# Step 1
if st.session_state.build_master_step == 'define_master':

    st.info("Step 1 - Define Master Columns")
    st.write("\n")
    gf.uk_toggle_master_columns()

    if st.session_state.master_defined:
        st.session_state.master_df = pd.DataFrame(columns=st.session_state.master_df.columns)
        st.session_state.build_master_step = 'select_crm'
        st.rerun()

# Step 2
if st.session_state.build_master_step == 'select_crm':

    st.info('Step 2 - Select Data Source')

    options = ['Alto', 'CFP', 'EA','Jupix', "Rentman", "SME", "10Ninety"]
    st.session_state.crm = st.selectbox('\n', options=options, index=None)
    st.write('\n')
    st.write('\n')
    if st.session_state.crm is not None:
        st.session_state.build_master_step = 'crm_selected'
        st.rerun()

# Step 3
if st.session_state.build_master_step == 'crm_selected':

    if st.session_state.crm == 'PayProp':
        st.info("""
        Please upload required files. Ensure files include names below:
        - Required Files:
            - Payments
            - Invoices
        - Optional Additional Files:
           - Properties
           - Beneficiaries
           - Tenants
        """)

        payprop_builder()
    # CRM Alto
    if st.session_state.crm == 'Alto':
        alto_builder()
    # CRM SME
    if st.session_state.crm == 'SME':
        st.info("""
        Please upload required files. Ensure files include names below:
        - Required Files:
            - All Tenants
            - Owners
            - Properties and Balances
            - Rent Reminders
        """)

        sme_builder()
    # CRM CFP
    if st.session_state.crm == "CFP":
        st.info("""
            Please upload the required files. Ensure the files include the names listed below and are saved as 'XLSX' type:
            - Required Files:
                - Landlord 1
                - Landlord 2
                - Properties
                - Tenancy 1
                - Tenancy 2
                - Tenants

        """)

        cfp_builder()
    # CRM RM
    if st.session_state.crm == "Rentman":
        st.info("""
            Please upload the required files. Ensure the files include the names listed below:
            - Required Files:
                - Tenants Of Managed Properties
                - Landlords Managed
                - Current Managed Tenancies

            ___

            Note: Please make sure files are of CSV or XLSX type
        """)

        rentman_builder()
        # CRM Jupix
    if st.session_state.crm == "Jupix":
        st.info("""
            Please upload the required files. Ensure the files include the names listed below:
            - Required Files:
                - Tenancy
                - Rent pipeline report              

                    """)

        jupix_builder()

    if st.session_state.crm == "10Ninety":
        st.info("""
            Please upload the required files. Ensure the files include the names listed below:
            - Required Files:
                - Landlords
                - Landlord bank accounts
                - Lettings
                - Properties

                    """)

        ten_ninety_builder()

    if st.session_state.crm =='EA':
        st.info("""
                    Please upload the required files. Ensure the files include the names listed below:
                    - Required File:
                        - PayProp_Export
                            """)

        ea_builder()

    # st.write('\n')
    # st.write('\n')
    # st.divider()
    #
    # gf.g_confirm_reset_button()
