import pandas as pd
import streamlit as st
import global_functions as gf
from session_tracking import log_event_with_attachment
import time


def build_rentman_master():
    tenants_rentman = st.session_state.tenants_of_managed_properties_rentman_df
    landlords_rentman = st.session_state.landlords_managed_rentman_df
    tenancies_rentman = st.session_state.current_managed_tenancies_rentman_df
    master_df = st.session_state.master_df
    agent_name = "Rentman"
    st.session_state.agent_name = agent_name

    # clean tenants_rentman - Merge multi tenants into one row keep only different/unique data
    def merge_duplicates(df):
        # Create a new DataFrame to hold the results
        result = []

        # Loop over each group by 'propref'
        for _, group in df.groupby('propref'):
            # Start with the first row of the group
            first_row = group.iloc[0]

            # Now, for each subsequent row, create new merged columns
            for i, row in group.iloc[1:].iterrows():
                for col in group.columns:
                    if col != 'propref':  # Skip the 'propref' column
                        merged_col_name = f"merged_{col}"
                        # Add the value of this column to the merged column
                        first_row[merged_col_name] = row[col]

            # Append the merged row to the result
            result.append(first_row)

        # Convert the result into a DataFrame
        merged_df = pd.DataFrame(result)

        # Remove duplicates in merged columns (if the value in the original column and the merged column are the same)
        for col in merged_df.columns:
            if col.startswith("merged_"):  # Check only merged columns
                original_col = col.replace('merged_', '')
                # If the value in the merged column equals the original column, set merged column to NaN
                merged_df.loc[merged_df[original_col] == merged_df[col], col] = None
        merged_df = merged_df.dropna(axis=1, how='all')

        return merged_df
    cleaned_tenants = merge_duplicates(tenants_rentman)
    cleaned_tenants['tenant_fullname']= cleaned_tenants['firstname'] + " " + cleaned_tenants['lastname'] + " & " + cleaned_tenants['merged_firstname']+ " " + cleaned_tenants['merged_lastname']

#Now merge
    merged_df = pd.merge(tenancies_rentman,cleaned_tenants,left_on='propref',right_on='propref',how="outer",suffixes=('_from_tenancies_rentman', '_from_tenants_rentman'))
    merged_df = pd.merge(merged_df,landlords_rentman,left_on="llord",right_on="llord",how="outer",suffixes=('_from_merged_df','_from_landlord_df'))

    column_mapping = {
        'propref': 'Property Customer Reference',
        'address_from_tenancies_rentman': 'Address 1',
        'propertymanager_from_tenancies_rentman': 'Agent/Branch',
        'startdate_from_tenancies_rentman': 'Tenancy Start Date',
        'expectedend_from_tenancies_rentman':'Tenancy End Date',
        'rent': 'Rent Amount',
        'commission': 'Commission/Management Percentage',
        'llord': 'Beneficiary Customer Reference',
        'landlord_from_merged_df': 'Landlord(s) Name',
        "landlord_tel": 'Landlord Mobile Number',
        "landlord_tel": 'Landlord Mobile Number From landlords_managed',
        "email_from_landlord_df": 'Landlord E-Mail Address',
        'deal_from_tenants_rentman': 'Tenant Customer Reference',
        'tenant': 'Tenant(s) Name',
        "email_from_merged_df": 'Tenant E-Mail Address',
        "merged_email": 'Additional Tenant E-Mail CC',
        'telephone_from_merged_df': 'Tenant Mobile Number',
        'merged_mobile': 'Tenant Additional Phone Number'
    }

    for merged_col, master_col in column_mapping.items():
        if merged_col in merged_df:
            master_df[master_col] = merged_df[merged_col]
        else:
            master_df[master_col] = None

    master_df['Country'] = 'UK'

    address_split = master_df['Address 1'].str.split(',', n=1, expand=True)
    master_df['Address 1'] = address_split[0].str.strip()  # Remove extra whitespace
    master_df['Address 2'] = address_split[1].str.strip()  # Might be NaN if no comma
    master_df['Property Name'] = master_df['Address 1']
    master_df['Commission/Management Percentage'] = master_df['Commission/Management Percentage'].str.replace('%', '',
                                                                                                              regex=False).str.strip()

    # master_df['Commission/Management Percentage'] = pd.to_numeric(master_df['Commission/Management Percentage'],
    #                                                               errors='coerce')
    pattern = r'p\.m\.|pcm|per month'
    master_df.loc[master_df['Rent Amount'].str.contains(pattern, case=False, na=False), 'Rent Frequency'] = 'Monthly'
    master_df['Rent Amount'] = master_df['Rent Amount'].str.replace(pattern, '', regex=True).str.strip()

    pattern = r'p\.w\.|pcm|per month'
    master_df.loc[master_df['Rent Amount'].str.contains(pattern, case=False, na=False), 'Rent Frequency'] = 'Weekly'
    master_df['Rent Amount'] = master_df['Rent Amount'].str.replace(pattern, '', regex=True).str.strip()

    # Create the column with default value 100
    master_df["Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)"] = 100
    # Identify duplicate property names (keep=False marks *all* duplicates)
    duplicate_props = master_df.duplicated(subset='Property Name', keep=False)
    # Set those rows to blank or NaN (or another value like '50/50' if you prefer)
    master_df.loc[
        duplicate_props, "Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)"] = None

    master_df['Tenancy Start Date'] = pd.to_datetime(master_df['Tenancy Start Date'], errors='coerce')
    master_df['Tenancy Start Date - Due Date'] = master_df['Tenancy Start Date'].dt.day

    st.session_state.master_df = master_df

    gf.clean_master()
    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True
    gf.download_master()
    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"Rentman Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")



    # st.write(master_df)
    # st.write(merged_df)
    # # st.write(tenants_rentman)
    # st.write(landlords_rentman)
    # st.write(tenancies_rentman)