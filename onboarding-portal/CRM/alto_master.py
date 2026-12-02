import time

import numpy as np
import streamlit as st
import pandas as pd
import global_functions as gf
from session_tracking import log_event_with_attachment


def build_alto_master():
    schedule23_df = st.session_state.schedule_23_alto_df
    modified_schedule23_df = schedule23_df.copy()
    tenancy_details_df = st.session_state.tenancy_details_alto_df
    tenancy_report_df = st.session_state.tenancy_report_alto_df

    master_df = st.session_state.master_df
    st.session_state.master_df = master_df

    agent_name = schedule23_df['Organisation Name'].iloc[0]
    st.session_state.agent_name = agent_name

    # Clean start date in T Report
    tenancy_report_df['Tenancy Start Date'] = tenancy_report_df['Tenancy Start Date'].fillna('')
    tenancy_report_df.loc[tenancy_report_df['Tenancy Start Date'].str.startswith('2999'), 'Tenancy Start Date'] = pd.NA

    # convert start date to date format
    tenancy_report_df['Tenancy Start Date'] = pd.to_datetime(tenancy_report_df['Tenancy Start Date'], errors='coerce')
    # Drop rows with no start date
    tenancy_report_df = tenancy_report_df.dropna(subset=['Tenancy Start Date'])
    # Sort Start date ascending
    tenancy_report_df = tenancy_report_df.sort_values(by=['Tenancy / Property Address', 'Tenancy Start Date'],
                                                      ascending=[True, False])
    # drop first duplicates keeping the first/most recent date
    tenancy_report_df = tenancy_report_df.drop_duplicates(subset='Tenancy / Property Address', keep='first')
    # drop tenancy status
    tenancy_report_df = tenancy_report_df[
        ~tenancy_report_df['Tenancy Status'].isin(['Vacate in Progress', 'Vacated', 'Cancelled'])]
    # If dupes left then drop all instances
    tenancy_report_df = tenancy_report_df.drop_duplicates(subset='Tenancy / Property Address', keep=False)
    # Drop rows where Property address blank
    tenancy_report_df = tenancy_report_df[
        tenancy_report_df['Tenancy / Property Address'].notna() &
        (tenancy_report_df['Tenancy / Property Address'].str.strip() != '')
        ]

    # Map columns from cleaned tenancy report to master df
    columns_mapping = {
        'Tenancy Status': 'Tenancy Status',
        'Agent/Branch': 'Branch',
        'Tenant Address - Tenancy Report': 'Tenant Address',
        'Address 1': 'Tenancy / Property Address',
        'Tenancy Address': 'Tenancy / Property Address',
        'Postcode': 'Tenancy / Property Postcode',
        'Tenant Postcode': 'Tenancy / Property Postcode',
        'Service Level': 'Management Type',
        'Commission/Management Percentage': 'Man Comm %',
        'Letting Fee %': 'Letting Fee %',
        'Property Customer Reference': 'Property Our Ref',
        'Tenant Customer Reference': 'Tenancy Our Ref',
        'Rent Amount': 'Rent',
        'Rent Frequency': 'Rent Freq',
        'Tenancy Start Date': 'Tenancy Start Date',
        'Tenancy End Date_': 'Tenancy End Date',
        'Tenancy Renewal Date': 'Tenancy Renewal Date',
        'Deposit Scheme': 'Deposit Scheme',
        'Deposit Held': 'Deposit Held',
        'Landlord(s) Name': 'Landlord',
        'Landlord Contact Address 1': 'Landlord Address',
        'Landlord Contact Postcode': 'Landlord Postcode',
        'Landlord Mobile Number': 'Landlord Phone',
        'Landlord E-Mail Address': 'Landlord Email',
        'Property Manager': 'Property Manager'
    }

    master_df = pd.DataFrame(columns=master_df.columns)

    for master_col, tenancy_col in columns_mapping.items():
        if tenancy_col in tenancy_report_df.columns:
            master_df[master_col] = tenancy_report_df[tenancy_col]

    # Rent Due Date = day of month from tenancy start date
    master_df['Rent Due Date'] = pd.to_datetime(
        master_df['Tenancy Start Date'],
        errors='coerce'
    ).dt.day

    # Create normalized lookup keys for both property and tenant addresses
    master_df['PropertyNameModified'] = master_df['Address 1'].str.replace(
        r'[^a-zA-Z0-9]', '', regex=True
    ).str.replace(' ', '').str.lower().str[:15]

    master_df['Tenant Address - Tenancy Report'] = (
        master_df['Tenant Address - Tenancy Report']
        .str.replace(r'[^a-zA-Z0-9]', '', regex=True)
        .str.replace(' ', '')
        .str.lower()
        .str[:15]
    )

    # for master_col, tenancy_col in columns_mapping.items():
    #     if tenancy_col in tenancy_report_df.columns:
    #         master_df[master_col] = tenancy_report_df[tenancy_col]

    # # Create normalized lookup keys for both property and tenant addresses
    # master_df['PropertyNameModified'] = master_df['Address 1'].str.replace(r'[^a-zA-Z0-9]', '', regex=True).str.replace(
    #     ' ', '').str.lower().str[:15]
    # master_df['Tenant Address - Tenancy Report'] = master_df['Tenant Address - Tenancy Report'].str.replace(
    #     r'[^a-zA-Z0-9]', '', regex=True).str.replace(' ', '').str.lower().str[:15]

    # Clean tenancy details
    # replace 2999 with na and replace nan with ''
    tenancy_details_df['Start Date'] = tenancy_details_df['Start Date'].fillna('')
    tenancy_details_df.loc[tenancy_details_df['Start Date'].str.startswith('2999'), 'Start Date'] = pd.NA
    # convert start date to date format
    tenancy_details_df['Start Date'] = pd.to_datetime(tenancy_details_df['Start Date'], errors='coerce')
    # Drop rows with no start date
    tenancy_details_df = tenancy_details_df.dropna(subset=['Start Date'])

    # Sort Start date ascending
    tenancy_details_df = tenancy_details_df.sort_values(by=['Property Address', 'Start Date'], ascending=[True, False])
    # drop first duplicates keeping the first/most recent date
    tenancy_details_df = tenancy_details_df.drop_duplicates(subset='Property Address', keep='first')
    # Drop rows where Tenant address blank
    tenancy_details_df = tenancy_details_df[
        tenancy_details_df['Tenant Address'].notna() &
        (tenancy_details_df['Tenant Address'].str.strip() != '')
        ]
    tenancy_details_df = tenancy_details_df[
        ~tenancy_details_df['Tenant Address'].str.fullmatch(r'X+', na=False)
    ]

    # Create normalized lookup keys in tenancy_details_df
    tenancy_details_df['Property Address'] = tenancy_details_df['Property Address'].str.replace(r'[^a-zA-Z0-9]', '',
                                                                                                regex=True).str.replace(
        ' ', '').str.lower().str[:15]
    tenancy_details_df['Tenant Address'] = tenancy_details_df['Tenant Address'].str.replace(r'[^a-zA-Z0-9]', '',
                                                                                            regex=True).str.replace(' ',
                                                                                                                    '').str.lower().str[
                                           :15]

    # Create mappings from Property Address (use PropertyNameModified to match)
    address_to_tenant = \
    tenancy_details_df.drop_duplicates(subset='Property Address', keep='first').set_index('Property Address')['Tenant']
    address_to_email_prop = dict(zip(tenancy_details_df['Property Address'], tenancy_details_df['Tenant Email']))

    # Create mappings from Tenant Address (use Tenant Address - Tenancy Report to match)
    address_to_email_tenant = dict(zip(tenancy_details_df['Tenant Address'], tenancy_details_df['Tenant Email']))
    address_to_phone = dict(zip(tenancy_details_df['Tenant Address'], tenancy_details_df['Tenant Phone']))

    # Map tenant name using PROPERTY address
    master_df['Tenant(s) Name'] = master_df['PropertyNameModified'].map(address_to_tenant)

    # Map tenant email using PROPERTY address first
    master_df['Tenant E-Mail Address'] = master_df['PropertyNameModified'].map(address_to_email_prop)

    # Fallback: Map tenant email using TENANT address if not found
    master_df['tenant email 2'] = master_df['Tenant Address - Tenancy Report'].map(address_to_email_tenant)
    master_df['Tenant E-Mail Address'] = master_df['Tenant E-Mail Address'].fillna(master_df['tenant email 2'])

    # Map tenant phone using TENANT address
    master_df['Tenant Mobile Number'] = master_df['Tenant Address - Tenancy Report'].map(address_to_phone)

    # Clean up temp columns
    if 'tenant email 2' in master_df.columns:
        master_df.drop(columns=['tenant email 2'], inplace=True)

    if "Bank Account Number" in schedule23_df and "Email Address" in schedule23_df:

        # Drop blank emails
        modified_schedule23_df = modified_schedule23_df[modified_schedule23_df['Email Address'].notna()]

        # find dupe emails
        duplicate_s23_emails = modified_schedule23_df[modified_schedule23_df['Email Address'].duplicated(keep=False)]

        # Get the emails with multiple accounts and save them in a list
        emails_with_multiple_accounts = \
            duplicate_s23_emails.groupby('Email Address').filter(lambda x: x['Bank Account Number'].nunique() > 1)[
                'Email Address'].unique().tolist()

        # Create dictionaries mapping Landlord Address to Bank Details from modified_schedule23_df
        address_to_sort_code = dict(
            zip(modified_schedule23_df['Email Address'], modified_schedule23_df['Bank Sort Code']))
        address_to_account_number = dict(
            zip(modified_schedule23_df['Email Address'], modified_schedule23_df['Bank Account Number']))

        # Use map to populate the 'Landlord Sort Code' and 'Landlord Account Number' columns in master_df
        master_df['Landlord Sort Code (6 Digits No Spaces/Dashes)'] = master_df['Landlord E-Mail Address'].map(
            address_to_sort_code)
        master_df['Landlord Account Number / IBAN Number'] = master_df['Landlord E-Mail Address'].map(
            address_to_account_number)

        if emails_with_multiple_accounts:
            master_df['flag'] = None
            master_df['flag'] = master_df.apply(
                lambda row: 'Multiple Bank Accounts Identified. Please Check.' if row[
                                                                                      'Landlord E-Mail Address'] in emails_with_multiple_accounts and
                                                                                  row[
                                                                                      'Landlord E-Mail Address'] in
                                                                                  master_df[
                                                                                      'Landlord E-Mail Address'].values else None,
                axis=1)

            master_df.loc[master_df[
                'flag'].notna(), 'Landlord Sort Code (6 Digits No Spaces/Dashes)'] = 'Multiple Bank Accounts Identified. Please Check.'
            master_df.loc[master_df[
                'flag'].notna(), 'Landlord Account Number / IBAN Number'] = 'Multiple Bank Accounts Identified. Please Check.'

        master_df['Address 1'] = master_df['Address 1'].astype(str)

        # Clean prop address - split into components
        split_prop_address = master_df['Address 1'].str.split(',', expand=True, n=4)  # Limit to max 5 columns

        # Ensure exactly 5 columns exist by adding missing ones
        for i in range(5):
            if i not in split_prop_address.columns:
                split_prop_address[i] = None

        # Reorder and ensure we have columns 0-4
        split_prop_address = split_prop_address.reindex(columns=[0, 1, 2, 3, 4])

        # Strip whitespace from string columns
        split_prop_address = split_prop_address.apply(lambda x: x.str.strip() if x.dtype == 'object' else x)

        # Assign to master_df
      # Clean and split address into components, removing empty elements caused by bad commas
        split_prop_address = master_df['Address 1'].apply(
            lambda x: [p.strip() for p in str(x).split(',') if p.strip()]
        )

        # Convert list of address parts into dataframe
        split_prop_address = pd.DataFrame(
            split_prop_address.tolist(),
            index=master_df.index
        )

        # Ensure exactly 5 columns exist
        for i in range(5):
            if i not in split_prop_address.columns:
                split_prop_address[i] = None

        split_prop_address = split_prop_address[[0, 1, 2, 3, 4]]

        # Assign split address fields
        master_df[['Address 1', 'Address 2', 'Address 3', 'City', 'County']] = split_prop_address.values
        master_df['Country'] = 'UK'

        # Prepare fields
        addr1 = master_df['Address 1'].fillna('').astype(str).str.strip()
        addr2 = master_df['Address 2'].fillna('').astype(str).str.strip()

        # If Address 1 is only a house/building number (e.g. 9, 9A),
        # merge it with Address 2 and shift everything left
        house_no_mask = addr1.str.match(r'^\d+[A-Za-z]?$')

        master_df.loc[house_no_mask, 'Address 1'] = (
            addr1[house_no_mask] + ' ' + addr2[house_no_mask]
        ).str.strip()

        master_df.loc[house_no_mask, 'Address 2'] = master_df.loc[house_no_mask, 'Address 3']
        master_df.loc[house_no_mask, 'Address 3'] = master_df.loc[house_no_mask, 'City']
        master_df.loc[house_no_mask, 'City'] = master_df.loc[house_no_mask, 'County']
        master_df.loc[house_no_mask, 'County'] = ''

        # Refresh variables after modifications
        addr1 = master_df['Address 1'].fillna('').astype(str).str.strip()
        addr2 = master_df['Address 2'].fillna('').astype(str).str.strip()

        # Build Property Name
        master_df['Property Name'] = np.where(
            addr1.str.lower().str.contains(r'\b(flat|room)\b'),
            (addr1 + ', ' + addr2).str.strip(', '),
            addr1
        )

        # Clean landlord address
        master_df = gf.address_cleaner_delimeter(
            master_df,
            input_col='Landlord Contact Address 1',
            delimiter=',',
            exclude_fields=['Postcode', 'Country'],
            base_output_name='Landlord Contact')

        # add tenant address
        gf.populate_tenant_address(master_df)

    # Clean rent
    master_df['Rent Amount'] = master_df['Rent Amount'].replace({'£': '', ',': ''}, regex=True).astype(float)

    # Drop temp lookup columns
    if 'Tenant Address - Tenancy Report' in master_df.columns:
        master_df = master_df.drop(columns=['Tenant Address - Tenancy Report'])
    if 'PropertyNameModified' in master_df.columns:
        master_df = master_df.drop(columns=['PropertyNameModified'])




    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True

    st.session_state.master_df = master_df

    gf.download_master()
    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"Alto Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")