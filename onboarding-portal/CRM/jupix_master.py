import re
import pandas as pd
import streamlit as st
import global_functions as gf
from session_tracking import log_event_with_attachment
import time


def build_jupix_master():
    agent_name = "Jupix"
    st.session_state.agent_name = agent_name
    tenancy_jupix_df = st.session_state.tenancy_jupix_df
    #rent_pipeline_report (rpr)
    rpr_jupix_df = st.session_state.rent_pipeline_report_jupix_df
    master_df = st.session_state.master_df

    #Clean rpr - strip and remove ','
    rpr_jupix_df['Address'] = rpr_jupix_df['Address'].str.replace(',','', regex=False).str.strip()


    # clean tenancy
        # concat Address Name Address Number Address Street, remove ',', strip
    tenancy_jupix_df['property_name'] = (
            tenancy_jupix_df['Address Name'].fillna('').astype(str) + ' ' +
            tenancy_jupix_df['Address Number'].fillna('').astype(str) + ' ' +
            tenancy_jupix_df['Address Street'].fillna('').astype(str)
    ).str.strip()
    tenancy_jupix_df['property_name'] = tenancy_jupix_df['property_name'].str.replace(r'\s+', ' ',
                                                                                      regex=True).str.strip()


    merged_df = pd.merge(tenancy_jupix_df,rpr_jupix_df, left_on='property_name', right_on="Address",how="left",suffixes=("_from_tenancy","_from_rpr"))

    column_mapping = {
        'Lead Tenant': 'Tenant(s) Name',
        'property_name': 'Address 1',
        'Address 2': 'Address 2',
        'Address 3': 'City',
        'Address 4': 'County',
        'Address Postcode': 'Postcode',
        'Tenant Email Address': 'Tenant E-Mail Address',
        'Contact Number 1': 'Tenant Mobile Number',
        'Rent Amount_from_tenancy': 'Rent Amount_from_tenancy',
        'Rent Payment Frequency': 'Rent Frequency',
        'Tenancy Status': 'Tenancy Status_from_tenancy',
        'Management Type_from_tenancy': 'Service Level',
        'Landlord': 'Landlord(s) Name',
        'Landlord Address': 'Landlord Contact Address 1',
        'Landlord Contact Number': 'Landlord Mobile Number',
        'Landlord Email': 'Landlord E-Mail Address',
        'Rent Date': 'Rent Date',
        'Rent Amount_from_rpr': 'Rent Amount_from_rpr',
        'Management Fee': 'Commission/Management Percentage',
        'Management Fee Type': 'Management Fee Type',
        'Fee': 'Fee',
        'Fee Plus VAT': 'Fee Plus VAT',
        'Tenancy Start Date': 'Tenancy Start Date',
        'Tenancy End Date': 'Tenancy End Date'
    }


    for merged_col, master_col in column_mapping.items():
        if merged_col in merged_df:
            master_df[master_col] = merged_df[merged_col]
        else:
            master_df[master_col] = None

#leam Master
    master_df['Property Name'] = master_df['Address 1'].copy()
    master_df['Country'] = 'UK'
    # format rent and populate rent amount if both coluns mach
    master_df['Rent Amount_from_rpr'] = pd.to_numeric(master_df['Rent Amount_from_rpr'], errors='coerce')
    master_df['Rent Amount_from_tenancy'] = master_df['Rent Amount_from_tenancy'].replace(',', '', regex=True).astype(
        float)
    master_df['Rent Amount_from_tenancy'] = pd.to_numeric(master_df['Rent Amount_from_tenancy'], errors='coerce')

    # master_df['Rent Amount'] = master_df['Rent Amount_from_tenancy'].where(
    #     master_df['Rent Amount_from_tenancy'] == master_df['Rent Amount_from_rpr'])


    # clean dates
    master_df['Tenancy Start Date'] = pd.to_datetime(master_df['Tenancy Start Date'],errors='coerce')
    master_df['Tenancy End Date'] = pd.to_datetime(master_df['Tenancy End Date'],errors='coerce')
    master_df['Rent Due Date'] = master_df['Tenancy Start Date'].dt.day
    # clkean emails
    master_df[['Landlord E-Mail Address', 'Additional Landlord E-Mail CC']] = master_df[
        'Landlord E-Mail Address'].str.split(';', n=1, expand=True)
    # commission

    # clean lld address using sme function
    gf.address_cleaner_delimeter(master_df,
                                 input_col="Landlord Contact Address 1",
                                 base_output_name="Landlord Contact"

                                 )

    master_df['Landlord Contact Number'] = master_df['Landlord Mobile Number'].copy()
    master_df['Tenant Contact Number'] = master_df['Tenant Mobile Number'].copy()

    st.session_state.master_df = master_df
    gf.clean_master()
    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True

    gf.download_master()

    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"Jupix Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")


    # master_df = st.session_state.master_df
    # st.write(master_df)
    # # st.write(merged_df)
    # st.write(tenancy_jupix_df)
    # st.write(rpr_jupix_df)