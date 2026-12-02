import pandas as pd
import streamlit as st
import global_functions as gf
from session_tracking import log_event_with_attachment
import time


def build_cfp_master():

    tenancy_1_cfp_df = st.session_state.tenancy_1_cfp_df
    tenancy_2_cfp_df = st.session_state.tenancy_2_cfp_df
    tenants_cfp_df = st.session_state.tenants_cfp_df
    properties_cfp_df = st.session_state.properties_cfp_df
    landlord_1_cfp_df = st.session_state.landlord_1_cfp_df
    landlord_2_cfp_df = st.session_state.landlord_2_cfp_df
    master_df = st.session_state.master_df
    agent_name = "CFP"
    st.session_state.agent_name = agent_name



    merged_df = pd.merge(tenancy_1_cfp_df,tenancy_2_cfp_df, left_on='Tenancy Code', right_on='Tenancy Code',how="outer")
    merged_df = merged_df[~merged_df['Tenancy Status'].str.lower().isin(['archive', 'vacated'])]


    properties_cfp_df = properties_cfp_df.drop(properties_cfp_df[properties_cfp_df['Property Status'].str.lower() == 'archived'].index)
    cols_to_drop = [
        'Property Address Line 1',
        'Property Address Line 2',
        'Property Address Line 3',
        'Property Address Line 4',
        'Property Address Line 5',
        'Property Postcode'
    ]

    properties_cfp_df = properties_cfp_df.drop(
        columns=[col for col in cols_to_drop if col in properties_cfp_df.columns])
    merged_df = pd.merge(merged_df, properties_cfp_df, left_on='Property Code', right_on='Property Code', how="left")


    landlord_1_cfp_df = landlord_1_cfp_df.drop(landlord_1_cfp_df[landlord_1_cfp_df["Landlord's Status"].str.lower() == 'archived'].index)

    landlord_1_cfp_df = landlord_1_cfp_df[~(
            (landlord_1_cfp_df['Bank SortCode'].isin([0, '0'])) &
            (landlord_1_cfp_df['Bank Acount Number'].isin([0, '0'])) |
            (landlord_1_cfp_df['Bank SortCode'].isna() & landlord_1_cfp_df['Bank Acount Number'].isna())
    )]

    # Group by 'Landlord Code' and check for multiple distinct 'Bank Account Number' values
    multiple_accounts = landlord_1_cfp_df.groupby('Landlord Code')['Bank Acount Number'].nunique()

    # Identify the landlord codes where more than one unique 'Bank Account Number' exists
    landlord_codes_with_multiple_accounts = multiple_accounts[multiple_accounts > 1].index

    # Replace the 'Bank Acount Number' with the message for those landlord codes
    landlord_1_cfp_df.loc[landlord_1_cfp_df['Landlord Code'].isin(
        landlord_codes_with_multiple_accounts), 'Bank Acount Number'] = 'Multiple account details. Please check'

    merged_df = pd.merge(merged_df,landlord_1_cfp_df, left_on="Landlord Code",right_on="Landlord Code",how="left")

    merged_df = pd.merge(merged_df,landlord_2_cfp_df, left_on="Landlord Code",right_on="Landlord Code",how="left")

    master_df = pd.DataFrame(columns=master_df.columns)

    column_mapping = {
        'Tenancy Property Code': 'Property Customer Reference',
        'Tenancy Address Line 1': 'Address 1',
        'Tenancy Address Line 2': 'Address 2',
        'Tenancy Address Line 3': 'Address 3',
        'Tenancy Address Line 4': 'City',
        'Tenancy Postcode': 'Postcode',
        'Tenancy Status': 'Tenancy Status',
        'Tenancy Start Date': 'Tenancy Start Date',
        'Vacating Date': 'Vacating Date',
        'Tenancy Rent amount': 'Rent Amount',
        'The First Rent DUE date': 'Rent Due Date',
        'Property Status': 'Property Status',
        'Percentage Management fee': 'Commission/Management Percentage',
        'Landlord Code': 'Beneficiary Customer Reference',
        'Landlord\'s Name': 'Landlord(s) Name',
        "Landlord's Address line 1": 'Landlord Contact Address 1',
        "Landlord's Address line 2": 'Landlord Contact Address 2',
        "Landlord's Address line 3": 'Landlord Contact Address 3',
        "Landlord's Address line 4": 'Landlord Contact City',
        "Landlord's Postcode": 'Landlord Contact Postcode',
        "Landlord's Status": 'Landlord Contact Country',
        "Landlord's Mobile Telephone Number": 'Landlord Mobile Number',
        "Landlord's E-Mail address": 'Landlord E-Mail Address',
        'Bank Account Name': 'Landlord Account Name',
        'Bank SortCode': 'Landlord Sort Code (6 Digits No Spaces/Dashes)',
        'Bank Acount Number': 'Landlord Account Number / IBAN Number',
        'Tenant Code': 'Tenant Customer Reference',
        'Tenancy Name': 'Tenant(s) Name',
        "Tenant's E-mail Address": 'Tenant E-Mail Address',
        'Tenancy Mobile Telephone Number': 'Tenant Mobile Number'
    }

    for merged_col, master_col in column_mapping.items():
        if merged_col in merged_df:
            master_df[master_col] = merged_df[merged_col]
        else:
            master_df[master_col] = None

    # Add static values where applicable
    master_df['Country'] = 'UK'
    master_df['Property Name'] = master_df['Address 1']
    master_df['Commission/Management Percentage'] = pd.to_numeric(master_df['Commission/Management Percentage'],
                                                                  errors='coerce')

    st.session_state.master_df = master_df
    gf.clean_master()
    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True

    gf.download_master()
    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"CFP Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")



    # st.write(properties_cfp_df)
    # st.write(landlord_1_cfp_df)
    # st.write(merged_df)
    # st.write(master_df)