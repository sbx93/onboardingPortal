import streamlit as st
import pandas as pd
import global_functions as gf
from session_tracking import log_event_with_attachment
import time


def build_ea_master ():


    payprop_export_ea_df = st.session_state.payprop_export_ea_df
    master_df = st.session_state.master_df

    has_2nd_applicant = payprop_export_ea_df['2nd Applicant first name'].notna() | payprop_export_ea_df['2nd Applicant Tenants surname'].notna()

    # Concatenate name parts where 2nd applicant exists
    payprop_export_ea_df.loc[has_2nd_applicant, 'Tenants business name'] = (
            payprop_export_ea_df.loc[has_2nd_applicant, 'Tenants first name'].fillna('') + ' ' +
            payprop_export_ea_df.loc[has_2nd_applicant, 'Tenants surname'].fillna('') + ', ' +
            payprop_export_ea_df.loc[has_2nd_applicant, '2nd Applicant first name'].fillna('') + ' ' +
            payprop_export_ea_df.loc[has_2nd_applicant, '2nd Applicant Tenants surname'].fillna('')
    ).str.strip(', ')

    # Clear the original columns where the business name was updated
    columns_to_clear = ['Tenants first name', 'Tenants surname', '2nd Applicant first name',
                        '2nd Applicant Tenants surname']
    payprop_export_ea_df.loc[has_2nd_applicant, columns_to_clear] = ''


    columns_mapping = {
    "Notes": "",
    "Property Name": "",
    "Address 1": "Property Address 1",
    "Address 2": "Property Address 2",
    "Address 3": "Property Address 3",
    "City": "City",
    "County": "County",
    "Postcode": "Postal Code",
    "Country": "",
    "Agent/Branch": "",
    "Service Level": "",
    "Agreed Float Amount": "",
    "Rent Amount": "Monthly Rent Amount",
    "Rent Due Date": "Day of the month the tenants rent is due",
    "Rent Frequency": "Rent Frequency",
    "Next Due Date (If Not Monthly)": "",
    "Tenancy End Date": "Tenancy End Date",
    "Commission Amount": "Commission Amount",
    "Commission Type": "Commission Type",
    "Active": "Active",
    "Or Fixed Management Fee": "",
    "VAT Included?": "",
    "Landlord First Name": "Landlords First Name",
    "Landlord Last Name": "Landlords Surname",
    "Landlord(s) Name": "Landlords Business Name",
    "Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)": "",
    "Landlord E-Mail Address": "Landlords email address",
    "Additional Landlord E-Mail CC": "Landlords cc email address",
    "Landlord Mobile Number": "Landlords Mobile number",
    "Landlord Additional Phone Number": "",
    "Landlord Contact Address 1": "Landlords address 1",
    "Landlord Contact Address 2": "Landlords address 2",
    "Landlord Contact Address 3": "Landlords address 3",
    "Landlord Contact City": "City.1",
    "Landlord Contact County": "Count.1",
    "Landlord Contact Postcode": "Postcode",
    "Landlord Contact Country": "Country",
    "Landlord Account Name": "Landlords Account name",
    "Landlord Sort Code (6 Digits No Spaces/Dashes)": "Landlords sort code",
    "Landlord Account Number / IBAN Number": "Landlords account number",
    "Additional Bank Information": "",
    "Beneficiary Reference": "",
    "Tenant(s) Name": "Tenants business name",
    "Tenant First Name": "Tenants first name",
    "Tenant Last Name": "Tenants surname",
    "Tenant E-Mail Address": "Tenants email address",
    "Additional Tenant E-Mail CC": "Tenants cc email address",
    "Tenant Mobile Number": "Tenants mobile number",
    "Tenant Additional Phone Number": "",
    "Tenant Address 1 (Same as Property Address. Leave blank)": "",
    "Tenant Address 2": "",
    "Tenant Address 3": "",
    "Tenant City": "",
    "Tenant County": "",
    "Tenant Postcode": "",
    "Tenant Country": ""
}
    # map to master
    for master_col, merged_col in columns_mapping.items():
        if merged_col in payprop_export_ea_df.columns:
            master_df[master_col] = payprop_export_ea_df[merged_col]

    mask = master_df['Tenant(s) Name'].notna()
    master_df.loc[mask, ['Tenant First Name', 'Tenant Last Name']] = pd.NA

    mask = master_df['Landlord(s) Name'].notna()
    master_df.loc[mask, ['Landlord First Name', 'Landlord Last Name']] = pd.NA

    master_df['Property Name'] = master_df['Address 1'] + " " + master_df["Address 2"]

    master_df = gf.convert_string_to_float(master_df, 'Rent Due Date')



    st.session_state.master_df = master_df
    st.session_state.agent_name = "EA"

    gf.clean_master()
    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True

    gf.download_master()
    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"EA Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")
    #
    # master_df = st.session_state.master_df
    # st.write(master_df)
