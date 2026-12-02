import pandas as pd
import streamlit as st
import global_functions as gf
from session_tracking import log_event_with_attachment
import time


def build_ten_ninety_master():



    lettings_10ninety_df = st.session_state.lettings_10ninety_df
    landlords_10ninety_df = st.session_state.landlords_10ninety_df
    landlord_bank_accounts_10ninety_df = st.session_state.landlord_bank_accounts_10ninety_df
    properties_10ninety_df = st.session_state.properties_10ninety_df
    master_df = st.session_state.master_df

    merged_df = pd.merge(lettings_10ninety_df,properties_10ninety_df,how="left",left_on="Property Id",right_on="Id",suffixes=("_from_lettings_","_from_properties_"),indicator="In lettings_10ninety_df & properties_10ninety_df")
    merged_df = pd.merge(merged_df,landlords_10ninety_df,how="left",left_on="Landlord Id",right_on="Id",suffixes=("_from_merged","_from_landlords"),indicator="In merged_df & landlords_10ninety_df")
    merged_df = pd.merge(merged_df,landlord_bank_accounts_10ninety_df,how="left",left_on="Landlord Id",right_on="ContactRoleId",suffixes=("_from_merged","_from_landlord_bank"),indicator="In merged_df & landlord_bank_accounts_10ninety_df")

    columns_mapping = {
        "Notes": "",
        "Property Customer Reference":"Property Id",
        "Tenant Customer Reference":"Tenant Id",
        "Beneficiary Customer Reference":"Landlord Id",
        "Property Reference":"Property Reference",
        "Property Name": "",
        "Address 1": "Address",
        "Address 2": "",
        "Address 3": "",
        "City": "",
        "County": "",
        "Postcode": "",
        "Country": "",
        "Agent/Branch": "Branch_from_lettings_",
        "Service Level": "Letting Service",
        "Status_from_lettings_":"Status_from_lettings_",
        "Agreed Float Amount": "",
        "Rent Amount": "Rent",
        "Rent Due Date": "",
        "Rent Frequency": "Rent Payment Frequency",
        "Deposit_from_lettings_": "Deposit_from_lettings_",
        "Next Due Date (If Not Monthly)": "",
        "Tenancy End Date": "",
        "Commission/Management Percentage": "Management Fee",
        "Letting Fee": "Letting Fee",
        "VAT Included?": "",
        "Landlord First Name": "",
        "Landlord Last Name": "",
        "Landlord(s) Name": "Landlord_from_lettings_",
        "Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)": "",
        "Withhold Non-resident landlord tax?": "",
        "Landlord E-Mail Address": "Landlord Email_from_lettings_",
        "Additional Landlord E-Mail CC": "",
        "Landlord Mobile Number": "Landlord Phone Number",
        "Landlord Additional Phone Number": "",
        "Landlord Contact Address 1": "Landlord Address",
        "Landlord Contact Address 2": "",
        "Landlord Contact Address 3": "",
        "Landlord Contact City": "",
        "Landlord Contact County": "",
        "Landlord Contact Postcode": "",
        "Landlord Contact Country": "Country_from_landlords",
        "Landlord Account Name": "AccountName",
        "Landlord Sort Code (6 Digits No Spaces/Dashes)": "SortCode",
        "Landlord Swift Code": "",
        "Landlord Account Number / IBAN Number": "AccountNumber",
        "Bank Country": "",
        "Additional Bank Information": "",
        "Beneficiary Reference": "",
        "Tenant First Name": "",
        "Tenant Last Name": "",
        "Tenant(s) Name": "Tenant",
        "Tenant E-Mail Address": "Tenant Email",
        "Additional Tenant E-Mail CC": "",
        "Tenant Mobile Number": "Tenant Phone Number",
        "Tenant Additional Phone Number": "",
        "Tenant Address 1 (Same as Property Address. Leave blank)": "",
        "Tenant Address 2": "",
        "Tenant Address 3": "",
        "Tenant City": "",
        "Tenant County": "",
        "Tenant Postcode": "",
        "Tenant Country": "",
        "Start Date":"Start Date",
        "End Date":"End Date",
        "Rent Review Date":"Rent Review Date",
        "Is HMO":"Is HMO",
        "Is UK Resident":"Is UK Resident",
        "Is Exempt From NRL Tax":"Is Exempt From NRL Tax",
    }
    # map to master
    for master_col, merged_col in columns_mapping.items():
        if merged_col in merged_df.columns:
            master_df[master_col] = merged_df[merged_col]


    mask = master_df["Commission/Management Percentage"].astype(str).str.contains('£', na=False)
    # Move the values
    master_df.loc[mask, "Or Fixed Management Fee"] = master_df.loc[mask, "Commission/Management Percentage"]
    # Optional: clear the original values (if needed)
    master_df.loc[mask, "Commission/Management Percentage"] = ""


    master_df = gf.convert_string_to_float(master_df, 'Commission/Management Percentage')
    master_df = gf.convert_string_to_float(master_df, 'Rent Amount')

    master_df = gf.address_cleaner_delimeter(
        master_df,
        input_col='Address 1',
        delimiter=',',
        base_output_name='')

    master_df = gf.address_cleaner_delimeter(
        master_df,
        input_col='Landlord Contact Address 1',
        delimiter=',',
        base_output_name='Landlord Contact')

    gf.populate_tenant_address(master_df)
    st.session_state.agent_name = "10Ninety"

    st.session_state.master_df = master_df

    gf.clean_master()
    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True
    gf.download_master()
    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"1090 Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")

    #
    # master_df = st.session_state.master_df
    # st.write(master_df)
    # st.write(merged_df)1
