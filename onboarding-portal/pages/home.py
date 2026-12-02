import streamlit as st



st.markdown("""
    <h1 style="text-align: center;">Client Services Portal</h1>
""", unsafe_allow_html=True)

st.write('\n')
st.write('\n')
st.write('\n')

if "welcomed" not in st.session_state:
    st.toast(f"Hi {st.session_state.user_name}!   👋")
    st.session_state.welcomed = True

st.write('\n')
st.write('\n')
st.write('\n')

st.info("""Updates: September 2025


""")
st.info("""

- **Portfolio Manager**
    - New options to select the stage of the Migration
    - Improvements from beta testing
- Confirmation notifications added
- Build PayProp Imports
    - Records not mapped are now presented in a downloadable DataFrame for future reference.
    - Conditions amended to facilitate ZA master data file.
    - Conditions amended to facilitate ZA import validations
    - By default, the ‘Allow Maintenance’ optional feature is enabled to align with the behavior of newly created platforms
- Master Template
    - ZA Master file added
- **NEW:** Portal IQ
    - Provides a high level breakdown of what the function does



""")

st.write('\n')
st.divider()
st.write('\n')

st.info("""Updates: August 2025


""")
st.info("""

- **Integrated Database**
    - **NEW: Audit Log**
    - **NEW: Archives**
        - Allows users to download all files generated through the app over the past 6 months

""")

st.write('\n')
st.divider()
st.write('\n')


st.info("""Updates: July 2025


""")
st.info("""

- **Updated Logo**
- **Automatic Authentication**
    - Users have been introduced to assist with future features
    - Multi Instances for UK, Staging, ZA
- **NEW: Portfolio Migration**
    - Step 1 - Building the master - Ready
    - Step 2 - Filtering Master & Building Imports - Ready for beta testing
- **Data LookUp**
     - Improvements

""")

st.write('\n')
st.divider()
st.write('\n')




st.info("""Updates: June 2025


""")
st.info("""

- **Redesign**
- **Files**
    - Define Master Data Template updated
- **Build PayProp Imports**
    - All columns on the PayProp templates can now be mapped from the master.
    - New function added to handle duplicate tenants. This will avoid mapping incorrect tenants with the same name to the wrong property.
    - If 'Delete entities via import' is selected, the status column will be set to 'Active'
    - Portfolio Overview no longer requires all templates to have been built.
- **Build Master Data File** - Alto:
    - Improved Tenant Email and Mobile linking
    - Removed commas in Property Name unless its 'Flat' or 'Room'
    - Replaced 'Tenant(s) Name' to pull 'Tenant' from 'Tenancy Details' instead of 'Tenancy Agreement Name' in 'Tenancy Report'.

""")

st.write('\n')
st.divider()
st.write('\n')




st.info("""Updates: May 2025

**FEEDBACK**: Implemented following a suggestion received via 'Submit A Ticket'

""")
st.info("""

- **Master Data File Cleaner**
    - Cleans and converts the commission value if it is 'text' containing a '%'.
    - Property and Landlord Address Tidied:
         - If Address 1 is just a number or a number and letter e.g. '1A', and Address 2 is 'London Road', Address 1 is updated to '1A London Road'.
         - If Address 1 is blank and Address 2 isn’t, the value from Address 2 is moved to Address 1.
         - [**FEEDBACK - James Hughes**]:  If Property Name is blank, it is populated from Address 1, unless Address 1 contains; "Flat," "Apartment," "Room," "Studio," or "Apt." Then, Property Name = Address 1 + Address 2.
- **Build Master From CRM Exports**
    - Updates to CFP builder
    - Updates to SME builder
""")


st.write('\n')

st.info("""
- **LookUp**
  - Options added to select merge type
- **NEW: Files: Build Templates**
  - Launch Day - Float Template
  - Launch Day - Arrears Template
  - Secondary Payments - Commission VAT
- **NEW: Build Master From CRM Exports**
  - 10Ninety ready for testing
  - EA ready for testing
- **Build PayProp Imports**
  - Business names exceeding 50 characters now have an option to "Auto Collapse
  - Automatically updates the beneficiary name to include the last 4 digits of the account number if a duplicate beneficiary with a different account number is found.
  - Added option to delete all duplicate properties flagged.
- **Master Data File Cleaner**
  - Emails containing double ,, or ;; are replaced with a single one, and any trailing special characters are removed.
  - Automatically renames 'Service Level' and 'Rent Frequency' (e.g., "Managed" → "Fully managed", "PCM" → "Monthly")
  - If 'Property Name' is empty, it's populated from Address 1
  - Automatically adds property country code as UK
- **Master Data File Columns Renamed**
  - 'Landlord Country' → 'Landlord Contact Country'
  - 'Landlord Account Number (8 Digits No Spaces/Dashes)' → 'Landlord Account Number / IBAN Number'
- **Define Master Data Columns**
  - Customer Reference columns now optional
  - Tenant Address columns now optional
""")


st.write('\n')
st.divider()
st.write('\n')

# Collated April update
st.info("Updates: April 2025")
st.info("""
- **PayProp Import Builder**
  - Improved UX flow and performance
  - Reset button added
  - Ability to collapse business names longer than 50 characters
  - Add new records to templates via the UI
  - Portfolio Overview visible when all imports built in same session
  - Load master file from CRM Master Builder
  - Use the logo to log into PayProp
- **Build Master From CRM Exports**
  - Ready for beta testing: Alto, CFP, PayProp, SME
  - Rentman and Jupix ready for testing
  - Reset button added
- **Property Service Level Update**
  - New value: 'Commercial' added in line with platform update
- **Data Tools**
  - LookUp: Added ability to merge columns within the portal
- **Export instructions now accessible from the portal**
- **Submit Feedback / Report An Issue available**
""")

st.write("\n")
st.write("\n")


