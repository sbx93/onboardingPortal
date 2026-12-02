import streamlit as st
import pandas as pd
import os
import re
import io
import webbrowser



# Adjust width as needed
st.title("Schedule 23 Portal ")

# Allowed users: Secure key and associated user info
ALLOWED_KEYS = {
    "admin": {"name": "Ryan Burleigh", "role": "Admin"},
    "editor": {"name": "User Two", "role": "Editor"},
}

# # Login function using a secure key
# def login():
#
#
#
#     # Input field for the secure key
#     secure_key = st.text_input("Enter your secure key", type="password")
#
#     if st.button("Login"):
#         if secure_key in ALLOWED_KEYS:
#             user_info = ALLOWED_KEYS[secure_key]
#             st.success(f"Login successful! Welcome, {user_info['name']} ({user_info['role']}).")
#             st.session_state["logged_in"] = True
#             st.session_state["user_info"] = user_info
#             st.rerun()  # Correct use of st.rerun() to trigger a rerun
#         else:
#             st.error("Invalid secure key.")

# List of required files
required_files = [
    "Successful Payments.csv",
    "s23.csv",
    "All_Properties.csv",
    "Deposits.csv",
    "Beneficiaries_All.csv"
]


def upload_files():
    """Handle uploading of the required files."""

    supporting_files = []
    missing_files = set(required_files)

    uploaded_files = st.file_uploader("Upload Supporting Documents", type=["xlsx", "xls", "csv"],
                                      accept_multiple_files=True)

    if uploaded_files:
        uploaded_file_names = {uploaded_file.name for uploaded_file in uploaded_files}
        missing_files.difference_update(uploaded_file_names)
        supporting_files = [uploaded_file for uploaded_file in uploaded_files if uploaded_file.name in required_files]

        if missing_files:
            st.warning(f"Missing files: {', '.join(missing_files)}")
            return []  # Return an empty list if required files are missing

    return supporting_files  # Return the list of uploaded files


def load_data(supporting_files):
    """Load supporting data files into a dictionary of DataFrames."""
    data_dict = {}
    for uploaded_file in supporting_files:
        # Use the appropriate pandas function based on file extension
        try:
            if uploaded_file.name.endswith('.csv'):
                data_dict[uploaded_file.name] = pd.read_csv(uploaded_file)
            elif uploaded_file.name.endswith(('.xlsx', '.xls')):
                data_dict[uploaded_file.name] = pd.read_excel(uploaded_file)
        except Exception as e:
            st.error(f"Error loading {uploaded_file.name}: {e}")
            continue
    return data_dict


def load_file_name_details():
    data_dict = st.session_state.saved_files.get('data_dict', None)
    if data_dict is None:
        st.error("No data found in session state.")
        return

    # Ensure the required DataFrames exist
    if 's23.csv' not in data_dict:
        st.error("S23 data file missing.")
        return

    s23_data = data_dict['s23.csv']

    agency_name = s23_data['Agency Name'].iloc[0]
    tax_year = s23_data['Tax Year'].iloc[0]

    return f'{agency_name} - {tax_year}'


# Function to handle the deletion of rows based on BankStatementID
def delete_matching_deposit_bsid():
    """Delete rows in 'Successful Payments' based on matching 'BankStatementID' from 'Deposits'."""
    if 'saved_files' not in st.session_state:
        st.error("No saved files found in session state deposit bsid.")
        return

    data_dict = st.session_state.saved_files.get('data_dict', None)
    if data_dict is None:
        st.error("No data found in session state.")
        return

    # Ensure the required DataFrames exist
    if 'Successful Payments.csv' not in data_dict or 'Deposits.csv' not in data_dict:
        st.error("Required data files are missing.")
        return

    successful_payments_df = data_dict['Successful Payments.csv']
    deposits_df = data_dict['Deposits.csv']

    if 'BankStatementID' not in successful_payments_df.columns or 'BSID' not in deposits_df.columns:
        st.warning("Required columns are missing.")
        return

    deposits_bsid_values = set(deposits_df['BSID'].dropna())

    # Find matching rows (to be deleted)
    rows_to_delete = successful_payments_df[
        successful_payments_df['BankStatementID'].isin(deposits_bsid_values)
    ]

    # Filter out the rows that have matching BankStatementID and BSID
    filtered_successful_payments_df = successful_payments_df[
        ~successful_payments_df['BankStatementID'].isin(deposits_bsid_values)
    ]

    st.session_state['data_saved_without_deposit_bsid'] = filtered_successful_payments_df


# st.success("Transactions deleted if Deposit BSID exists:")
# Show the preview of the deleted rows
#  st.write("Deleted Rows Preview")
#  st.write(rows_to_delete)  # Display the rows that were deleted
# st.write('Updated session...')
# st.write(filtered_successful_payments_df)


def delete_regex_categories():
    """Filter rows in the 'Successful Payments' sheet based on exact matches with specific keywords in the 'BeneficiaryType' column."""
    keywords = {
        "dps", "tds", "sds", "mydeposits", "the deposit protection service", "deposit protection service",
        "tenancy deposit scheme", "security deposit", "damage deposit", "tds custodial",
        "tds insured", "safe deposit scotland", "dps custodial", "deposit custodial",
        "Deposit returned", "property account", "deposit (custodial)", "dps deposit"
    }

    if 'data_saved_without_deposit_bsid' not in st.session_state:
        st.error("No data found in session state regex categories.")
        return

    successful_payments_data = st.session_state['data_saved_without_deposit_bsid']

    if 'BeneficiaryType' in successful_payments_data.columns:
        # Handle non-string values gracefully by catching errors
        match_keyword = successful_payments_data['BeneficiaryType'].apply(
            lambda x: x.lower() in keywords if hasattr(x, 'lower') else False
        )

        # Find the rows to be deleted
        rows_to_delete = successful_payments_data[match_keyword]

        # Filter out the rows that have matching keywords
        filtered_successful_payments_data = successful_payments_data[~match_keyword]

        st.session_state['data_saved_without_regex_categories'] = filtered_successful_payments_data
    # st.success("Regex applied to Beneficiary Type")

    # Show the preview of the deleted rows
    # st.write("Deleted Rows Preview")
    # st.write(rows_to_delete)  # Display the rows that were deleted

    # Display the filtered DataFrame
    #  st.write("Updated session...")
    # st.write(filtered_successful_payments_data)
    else:
        st.error("The 'BeneficiaryType' column is missing from the data.")


def delete_regex_entities():
    """Filter rows in the 'Successful Payments' sheet based on exact matches with specific keywords in the 'entity' columns."""
    keywords = {
        "dps", "tds", "sds", "mydeposits", "the deposit protection service", "deposit protection service",
        "tenancy deposit scheme", "security deposit", "damage deposit", "tds custodial",
        "tds insured", "safe deposit scotland", "dps custodial", "deposit (custodial)",
        "dps (deposit protection service)", "dps deposit"
    }

    if 'data_saved_without_regex_categories' not in st.session_state:
        st.error("No data found in session state regex entities.")
        return

    successful_payments_data = st.session_state['data_saved_without_regex_categories']

    required_columns = ['BeneficiaryName', 'PayorName', 'Property', 'PaymentType']
    if all(col in successful_payments_data.columns for col in required_columns):
        # Check for exact match of each cell in the required columns against the keywords
        match_keyword = successful_payments_data[required_columns].apply(
            lambda col: col.apply(lambda x: x.lower() in keywords if isinstance(x, str) else x in keywords)
        ).any(axis=1)

        # Find the rows to be deleted
        rows_to_delete = successful_payments_data[match_keyword]

        # Filter out rows that have an exact match
        filtered_successful_payments_data = successful_payments_data[~match_keyword]

        st.session_state['data_saved_without_regex_entities'] = filtered_successful_payments_data
    # st.success(f"Regex applied to {required_columns}.")

    # Show the preview of the deleted rows
    #  st.write("Deleted Rows Preview")
    # st.write(rows_to_delete)  # Display the rows that were deleted

    # Display the filtered DataFrame
    # st.write("Updated session...")
    # st.write(filtered_successful_payments_data)
    else:
        st.error("One or more columns are missing from the data.")


def remove_selected_categories():
    """Prompt user to select categories to remove."""
    if 'data_saved_without_regex_entities' not in st.session_state:
        st.error("No data found in session state selected categories.")
        return

    successful_payments_data = st.session_state['data_saved_without_regex_entities']

    keywords = {
        "dps", "tds", "sds", "mydeposits", "the deposit protection service", "deposit protection service",
        "tenancy deposit scheme", "security deposit", "damage deposit", "tds custodial",
        "tds insured", "safe deposit scotland", "dps custodial", "deposit custodial",
        "Deposit returned", "property account", "deposit (custodial)", "deposit"
    }

    if 'BeneficiaryType' in successful_payments_data.columns:
        unique_categories = successful_payments_data[
            'BeneficiaryType'].dropna().unique()  # Drop NaN values before unique()

        st.info('Remove damage deposit and property account entries')

        # Save the initial selection of categories
        if 'selected_categories_initial' not in st.session_state:
            st.session_state['selected_categories_initial'] = unique_categories.tolist()

        # Create a collapsible form using st.expander
        with st.expander("Select categories to remove:", expanded=False):
            selected_categories = st.multiselect(
                "",
                options=unique_categories,
                default=unique_categories,
                key='selected_categories'
            )

        # Check for partial matches with keywords
        for category in selected_categories:
            category_str = str(category)  # Ensure category is a string
            matched_keywords = []  # List to collect matched keywords

            for keyword in keywords:
                if re.search(r'\b' + re.escape(keyword) + r'\b', category_str, re.IGNORECASE):
                    matched_keywords.append(keyword)

            # Only show a warning if any matches were found, and list all matching keywords
            if matched_keywords:
                st.warning(f"Potential Partial Match Found: {category_str} (Matches: {', '.join(matched_keywords)})")

        # Compare initial and selected categories to find removed ones
        categories_removed = list(set(st.session_state['selected_categories_initial']) - set(selected_categories))

        if categories_removed:
            st.write("Data removed::")

            # Filter out all rows belonging to the removed categories
            rows_to_remove = successful_payments_data[
                successful_payments_data['BeneficiaryType'].isin(categories_removed)
            ]

            # Display the rows that will be removed (those with removed categories)
            st.write(rows_to_remove)

        if selected_categories:
            # Filter the data based on the selected categories
            filtered_data = successful_payments_data[
                successful_payments_data['BeneficiaryType'].isin(selected_categories)
            ]

            # Update the session state with the filtered data
            st.session_state['data_saved_without_selected_categories'] = filtered_data

    if st.button('Next', key="next_selected_categories_button"):
        st.session_state['step'] = 'beneficiaries'
        st.rerun()


def remove_selected_beneficiaries():
    """Prompt user to select beneficiaries to remove."""
    if 'data_saved_without_selected_categories' not in st.session_state:
        st.error("No data found in session state selected beneficiaries.")
        return

    successful_payments_data = st.session_state['data_saved_without_selected_categories']

    keywords = {
        "dps", "tds", "sds", "mydeposits", "the deposit protection service", "deposit protection service",
        "tenancy deposit scheme", "security deposit", "damage deposit", "tds custodial",
        "tds insured", "safe deposit scotland", "dps custodial", "deposit custodial",
        "Deposit returned", "deposit (custodial)", "deposit"
    }

    if 'BeneficiaryName' in successful_payments_data.columns:
        unique_beneficiaries = successful_payments_data['BeneficiaryName'].unique()
        partial_matches = []

        # Check for partial matches with keywords in the relevant columns
        for category in unique_beneficiaries:
            category_str = str(category)  # Ensure category is a string
            matched_keywords = []  # List to collect matched keywords

            for keyword in keywords:
                if re.search(r'\b' + re.escape(keyword) + r'\b', category_str, re.IGNORECASE):
                    matched_keywords.append(keyword)

            if matched_keywords:
                partial_matches.append(category_str)
                st.warning(f"Potential Partial Match Found: {category_str} (Matches: {', '.join(matched_keywords)})")

        if not partial_matches:
            st.session_state['data_saved_without_selected_beneficiaries'] = successful_payments_data
            st.session_state['step'] = 'tenants'
            st.rerun()

        st.info('Remove damage deposit entries')

        # Create a collapsible form using st.expander
        with st.expander("Select beneficiaries to remove:", expanded=False):
            selected_beneficiaries = st.multiselect(
                '',
                options=unique_beneficiaries,
                default=unique_beneficiaries
            )

        if selected_beneficiaries:
            rows_to_remove = successful_payments_data[
                ~successful_payments_data['BeneficiaryName'].isin(selected_beneficiaries)
            ]

            filtered_data = successful_payments_data[
                successful_payments_data['BeneficiaryName'].isin(selected_beneficiaries)
            ]

            st.session_state['data_saved_without_selected_beneficiaries'] = filtered_data

            # Removed the preview of deleted rows
            # st.write("Deleted Rows Preview:")
            # st.write(rows_to_remove)

    if st.button('Next', key="next_selected_beneficiaries_button"):
        st.session_state['step'] = 'tenants'
        st.rerun()
    if st.button('Previous', key='previous_step_beneficiaries'):
        st.session_state['step'] = 'categories'
        st.rerun()


def remove_selected_tenants():
    """Prompt user to select tenants to remove."""
    if 'data_saved_without_selected_beneficiaries' not in st.session_state:
        st.error("No data found in session state selected tenants.")
        return

    successful_payments_data = st.session_state['data_saved_without_selected_beneficiaries']

    keywords = {
        "dps", "tds", "sds", "mydeposits", "the deposit protection service", "deposit protection service",
        "tenancy deposit scheme", "security deposit", "damage deposit", "tds custodial",
        "tds insured", "safe deposit scotland", "dps custodial", "deposit custodial",
        "Deposit returned", "deposit (custodial)", "deposit"
    }

    if 'PayorName' in successful_payments_data.columns:
        unique_payors = successful_payments_data['PayorName'].unique()
        partial_matches = []

        # Check for partial matches with keywords in the relevant column
        for payor in unique_payors:
            payor_str = str(payor)  # Ensure payor is a string
            matched_keywords = []  # List to collect matched keywords

            for keyword in keywords:
                if re.search(r'\b' + re.escape(keyword) + r'\b', payor_str, re.IGNORECASE):
                    matched_keywords.append(keyword)

            if matched_keywords:
                partial_matches.append(payor_str)
                st.warning(f"Potential Partial Match Found: {payor_str} (Matches: {', '.join(matched_keywords)})")

        if not partial_matches:
            st.session_state['data_saved_without_selected_payors'] = successful_payments_data
            st.session_state['step'] = 'properties'
            st.rerun()

        st.info('Remove damage deposit entries')

        # Create a collapsible form using st.expander
        with st.expander("Select tenants to remove:", expanded=False):
            selected_payors = st.multiselect(
                '',
                options=unique_payors,
                default=unique_payors
            )

        if selected_payors:
            rows_to_remove = successful_payments_data[
                ~successful_payments_data['PayorName'].isin(selected_payors)
            ]

            filtered_data = successful_payments_data[
                successful_payments_data['PayorName'].isin(selected_payors)
            ]

            st.session_state['data_saved_without_selected_payors'] = filtered_data

            # Removed the preview of deleted rows
            # st.write("Deleted Rows Preview:")
            # st.write(rows_to_remove)

    if st.button('Next', key="next_selected_tenants_button"):
        st.session_state['step'] = 'properties'
        st.rerun()
    if st.button('Previous', key='previous_step_tenants'):
        st.session_state['step'] = 'categories'
        st.rerun()




def remove_selected_properties():
    """Prompt user to select properties to remove."""
    if 'data_saved_without_selected_payors' not in st.session_state:
        st.error("No data found in session state selected properties.")
        return

    successful_payments_data = st.session_state['data_saved_without_selected_payors']

    keywords = {
        "dps", "tds", "sds", "mydeposits", "the deposit protection service", "deposit protection service",
        "tenancy deposit scheme", "security deposit", "damage deposit", "tds custodial",
        "tds insured", "safe deposit scotland", "dps custodial", "deposit custodial",
        "Deposit returned", "deposit (custodial)", "deposit"
    }

    if 'Property' in successful_payments_data.columns:
        unique_properties = successful_payments_data['Property'].unique()
        partial_matches = []

        # Check for partial matches with keywords in the relevant column
        for property_name in unique_properties:
            property_str = str(property_name)  # Ensure property is a string
            matched_keywords = []  # List to collect matched keywords

            for keyword in keywords:
                if re.search(r'\b' + re.escape(keyword) + r'\b', property_str, re.IGNORECASE):
                    matched_keywords.append(keyword)

            if matched_keywords:
                partial_matches.append(property_str)
                st.warning(f"Potential Partial Match Found: {property_str} (Matches: {', '.join(matched_keywords)})")

        if not partial_matches:
            st.session_state['data_saved_without_selected_properties'] = successful_payments_data
            st.session_state['step'] = 'total_afterslpitamount'
            st.rerun()

        st.info('Remove damage deposit entries')

        # Create a collapsible form using st.expander
        with st.expander("Select properties to remove:", expanded=False):
            selected_properties = st.multiselect(
                '',
                options=unique_properties,
                default=unique_properties
            )

        if selected_properties:
            rows_to_remove = successful_payments_data[
                ~successful_payments_data['Property'].isin(selected_properties)
            ]

            filtered_data = successful_payments_data[
                successful_payments_data['Property'].isin(selected_properties)
            ]

            st.session_state['data_saved_without_selected_properties'] = filtered_data

            # Removed the preview of deleted rows
            # st.write("Deleted Rows Preview:")
            # st.write(rows_to_remove)

    if st.button('Next', key="next_selected_properties_button"):
        st.session_state['step'] = 'total_afterslpitamount'
        st.rerun()
    if st.button('Previous', key='previous_step_properties'):
        st.session_state['step'] = 'categories'
        st.rerun()


def total_aftersplitamount():
    if 'data_saved_without_selected_properties' not in st.session_state:
        st.error("No data found in session state selected properties.")
        return

    successful_payments_data = st.session_state['data_saved_without_selected_properties']

    # Check if the necessary columns exist
    if 'PropertyID' in successful_payments_data.columns and 'AfterSplitAmount' in successful_payments_data.columns:
        # Group by PropertyID and sum AfterSplitAmount
        property_sums = successful_payments_data.groupby('PropertyID')['AfterSplitAmount'].sum().reset_index()

        # Rename the summed column to 'SummedAfterSplitAmount'
        property_sums = property_sums.rename(columns={'AfterSplitAmount': 'SummedAfterSplitAmount'})

        # Merge the summed data back into the original data
        successful_payments_data = successful_payments_data.merge(property_sums, on='PropertyID', how='left')

        # Store the updated data in session state
        st.session_state['data_saved_with_summed_payments'] = successful_payments_data

        # Display the updated data
        # st.write('summed payments added')
        # st.write(successful_payments_data)

        st.session_state['step'] = 'create_ownerid'
        st.rerun()


def create_ownerid():
    if 'data_saved_with_summed_payments' not in st.session_state:
        st.error("No data found in session state with summed payments.")
        return

    successful_payments_data = st.session_state['data_saved_with_summed_payments']

    # Check if required columns exist
    if not {'BeneficiaryType', 'BenID', 'PropertyID'}.issubset(successful_payments_data.columns):
        st.error('Required columns not found in the dataset.')
        return

    # Create or update the OwnerID column
    if 'Owner' in successful_payments_data['BeneficiaryType'].unique():
        # Copy BenID into OwnerID for rows with 'Owner' in BeneficiaryType
        successful_payments_data['OwnerID'] = successful_payments_data.apply(
            lambda row: row['BenID'] if row['BeneficiaryType'] == 'Owner' else None,
            axis=1
        )
    else:
        # Allow user to select a category if 'Owner' is not present
        unique_categories = successful_payments_data['BeneficiaryType'].dropna().unique()
        selected_category = st.selectbox(
            'Select Owner Category',
            options=unique_categories,
            index=0,
            key='selected_category'
        )

        if selected_category:
            # Copy BenID into OwnerID based on the selected category
            successful_payments_data['OwnerID'] = successful_payments_data.apply(
                lambda row: row['BenID'] if row['BeneficiaryType'] == selected_category else None,
                axis=1
            )

    # Fill missing OwnerID for matching PropertyCode
    successful_payments_data['OwnerID'] = successful_payments_data.groupby('PropertyID')['OwnerID'].transform(
        lambda x: x.ffill().bfill() if x.isnull().any() else x
    )

    # Remove duplicates based on propid and ownerid
    successful_payments_data = successful_payments_data.drop_duplicates(subset=['PropertyID', 'OwnerID'])

    # Save updated data in session state
    st.session_state['filtered_sp'] = successful_payments_data

    st.session_state['step'] = 'schedule23_ids'
    st.rerun()


# st.write(successful_payments_data)


def copy_id_to_schedule23():
    if 'filtered_sp' not in st.session_state:
        st.error("No data state for 'filtered_sp'")
        return

    successful_payments_data = st.session_state['filtered_sp']

    # Check if required columns exist in the source DataFrame
    if 'PropertyID' not in successful_payments_data.columns or \
            'OwnerID' not in successful_payments_data.columns or \
            'SummedAfterSplitAmount' not in successful_payments_data.columns:
        st.error("Missing one or more required columns: PropertyID, OwnerID")
        return

    # Define column names
    columns = [
        'Landlord Name', 'Address 1', 'Address 2', 'Address 3', 'City', 'County', 'Postcode',
        'Total Payment', 'Currency', 'Let Property Address', 'Let Property Postcode', 'Tax Year',
        'Agency Name', 'Beneficiary ID', 'Blank Column 1', 'Blank Column 2', 'Blank Column 3', 'Landlord Sort Code',
        'Landlord Bank Account', 'Landlord E-mail', 'Landlord Phone', 'Property ID'
    ]

    # Create a new DataFrame with 23 columns
    schedule23 = pd.DataFrame(columns=columns)

    # Copy data into specific columns
    schedule23['Property ID'] = successful_payments_data['PropertyID']  # Correct column assignment
    schedule23['Beneficiary ID'] = successful_payments_data['OwnerID']  # Correct column assignment
    schedule23['Total Payment'] = successful_payments_data['SummedAfterSplitAmount']  # Correct column assignment

    # Save the new DataFrame to session state with updated key
    st.session_state['schedule23_state'] = schedule23
    st.session_state['step'] = 'load s23'
    st.rerun()


def load_s23():
    data_dict = st.session_state.saved_files.get('data_dict', None)
    if data_dict is None:
        st.error("No data found in session state.")
        return

    # Ensure the required DataFrames exist
    if 's23.csv' not in data_dict:
        st.error("s23 file missing.")
        return

    s23_data = data_dict['s23.csv']

    st.session_state['s23_state'] = s23_data
    st.session_state['step'] = 'lookup property data'
    st.rerun()


def load_property_data_to_schedule23():
    s23 = st.session_state['s23_state']
    schedule23 = st.session_state['schedule23_state']

    if 'Property ID' not in s23.columns:
        st.error('Property ID missing from s23')
        return
    if 'Property ID' not in schedule23.columns:
        st.error('Property ID missing from Schedule 23')
        return

    # Get a valid value from the 'Currency' column in s23
    valid_currency = s23['Currency'].dropna().values[0] if 'Currency' in s23.columns and not s23[
        'Currency'].isna().all() else ''
    valid_tax_year = s23['Tax Year'].dropna().values[0] if 'Tax Year' in s23.columns and not s23[
        'Tax Year'].isna().all() else ''
    valid_agency_name = s23['Agency Name'].dropna().values[0] if 'Agency Name' in s23.columns and not s23[
        'Agency Name'].isna().all() else ''

    for idx, row in schedule23.iterrows():
        propid = row['Property ID']

        # Find the matching row
        matching_row = s23[s23['Property ID'] == propid]

        if matching_row.empty:
            # Populate default values if Property ID is not found
            schedule23.at[idx, 'Currency'] = valid_currency
            schedule23.at[idx, 'Tax Year'] = valid_tax_year
            schedule23.at[idx, 'Agency Name'] = valid_agency_name
            continue

        # Populate with matching values
        let_property_address = matching_row['Let Property Address'].values[
            0] if 'Let Property Address' in matching_row.columns else None
        let_property_postcode = matching_row['Let Property Postcode'].values[
            0] if 'Let Property Postcode' in matching_row.columns else None

        schedule23.at[idx, 'Let Property Address'] = let_property_address
        schedule23.at[idx, 'Let Property Postcode'] = let_property_postcode

    # Populate the entire 'Currency' column with the valid value from s23
    schedule23['Currency'] = valid_currency
    schedule23['Tax Year'] = valid_tax_year
    schedule23['Agency Name'] = valid_agency_name

    # Save updated Schedule 23 to session state
    st.session_state['schedule23_state'] = schedule23

    # Update progress and rerun
    st.session_state['step'] = 'load missing prop data'
    st.rerun()


def load_missing_prop_details():
    data_dict = st.session_state.saved_files.get('data_dict', None)
    if data_dict is None:
        st.error("No data found in session state.")
        return



    if 'All_Properties.csv' not in data_dict:
        st.error("All properties data missing.")
        return

    all_properties_data = data_dict['All_Properties.csv']
    schedule23 = st.session_state['schedule23_state']

    if 'No' not in all_properties_data.columns:
        st.error('Property ID missing from All_Properties')
        return
    if 'Property ID' not in schedule23.columns:
        st.error('Property ID missing from Schedule 23')
        return

    for idx, row in schedule23.iterrows():
        let_property_address = row['Let Property Address']
        propid = row['Property ID']

        # Check if 'Let Property Address' is blank, None, or NaN
        if pd.isna(let_property_address) or let_property_address.strip() == '' or let_property_address == 'None':
            matching_row = all_properties_data[all_properties_data['No'] == propid]

            if matching_row.empty:
                # Skip rows where Property ID is not found
                continue

            if not matching_row.empty:
                property_name = matching_row['PropertyName'].values[0]
                postcode = matching_row['PostCode'].values[0]

                schedule23.at[idx, 'Let Property Address'] = property_name
                schedule23.at[idx, 'Let Property Postcode'] = postcode

    # Update the session state and display the dataframe after the loop
    st.session_state['schedule23_state'] = schedule23
    st.session_state['step'] = 'load benid'

    st.rerun()  # Uncomment this if you want the script to re-run after updating


# def load_missing_landlord_details():
# to be done with Beneficiaries All also need to update datadic and upload files etc


def load_missing_benID():
    s23 = st.session_state['s23_state']
    schedule23 = st.session_state['schedule23_state']

    if 'Property ID' not in s23.columns:
        st.error('Property ID missing from s23')
        return
    if 'Property ID' not in schedule23.columns:
        st.error('Property ID missing from Schedule 23')
        return

    # Iterate over the rows in schedule23
    for idx, row in schedule23.iterrows():
        propid = row['Property ID']

        # Find the matching row in s23
        matching_row = s23[s23['Property ID'] == propid]

        if matching_row.empty:
            # Skip rows where Property ID is not found in s23
            continue

        # Check if Beneficiary ID is missing (e.g., "None", NaN, or empty string)
        if pd.isna(row['Beneficiary ID']) or row['Beneficiary ID'] == 'None' or row['Beneficiary ID'] == '':
            # Update Beneficiary ID from the matching row in s23
            beneficiary_id = matching_row['Beneficiary ID'].values[
                0] if 'Beneficiary ID' in matching_row.columns else None
            schedule23.at[idx, 'Beneficiary ID'] = beneficiary_id

    # Save the updated Schedule 23 to session state
    st.session_state['schedule23_state'] = schedule23
    st.session_state['step'] = 'input missing benid'
    st.rerun()


def input_missing_benid():
    st.info(
        """Missing owner(s). Add beneficiary ID(s) or leave blank and hit 'Next'."""
    )

    schedule23 = st.session_state['schedule23_state']

    # Check if any rows have missing Beneficiary IDs
    missing_ben_ids = schedule23[
        schedule23['Beneficiary ID'].isna() | (schedule23['Beneficiary ID'] == '') | (
                    schedule23['Beneficiary ID'] is None)
        ]

    # Automatically move to the next step if no missing Beneficiary IDs
    if missing_ben_ids.empty:
        st.session_state['step'] = 'load landlord data'
        st.rerun()

    # Iterate over the rows with missing Beneficiary IDs
    for idx, row in missing_ben_ids.iterrows():
        beneficiary_id = row['Beneficiary ID']
        property_address = row['Let Property Address']
        property_id = row['Property ID']

        # Create a separate form for each missing Beneficiary ID
        with st.form(key=f"ben_id_form_{property_id}"):
            # Display a message for missing Beneficiary ID
            new_ben_id = st.text_input(f'Enter Beneficiary ID for {property_address} ID [{property_id}]',
                                       key=f"ben_id_{property_id}")

            # Dynamic audit log link
            audit_log_link = f"https://uk.payprop.com/c/auditlog/detail?filter_user_id=&from_date=&item=property&item_id={property_id}&sub_item=payment&to_date="
            st.markdown(f"[View Audit Log]({audit_log_link})", unsafe_allow_html=True)

            # Submit button for each form
            submit_button = st.form_submit_button(label=f"Submit Beneficiary ID")

            if submit_button:
                # If the user provides an input, update the dataframe
                if new_ben_id:  # Skip if the input is blank
                    try:
                        # Convert the input to float64 (or the appropriate numeric type)
                        new_ben_id = float(new_ben_id)
                        schedule23.loc[schedule23['Property ID'] == property_id, 'Beneficiary ID'] = new_ben_id
                        st.rerun()

                    except ValueError:
                        # If conversion fails (i.e., the input is not a valid float), show an error
                        st.error(
                            f"Invalid Beneficiary ID entered for Property ID [{property_id}]. Please enter a valid ID.")

    # After submitting, save the updated data and move to the next step
    st.session_state['schedule23_state'] = schedule23

    # Add navigation buttons
    if st.button('Next', key="next_missing_benid"):
        st.session_state['step'] = 'load landlord data'
        st.rerun()

    if st.button('Previous', key='previous_step_missing_bank'):
        st.session_state['step'] = 'categories'
        st.rerun()


def load_landlord_data_to_schedule23():
    s23 = st.session_state['s23_state']
    schedule23 = st.session_state['schedule23_state']

    if 'Beneficiary ID' not in s23.columns:
        st.error('Beneficiary ID missing from s23')
        return
    if 'Beneficiary ID' not in schedule23.columns:
        st.error('Beneficiary ID missing from Schedule 23')
        return

    for idx, row in schedule23.iterrows():
        beneficiary_id = row['Beneficiary ID']

        # Match the combination of Property ID and Beneficiary ID
        matching_row = s23[(s23['Beneficiary ID'] == beneficiary_id)]

        if matching_row.empty:
            # Skip rows where no matching combination is found
            continue

        # Extract and update the data in Schedule 23
        if not matching_row.empty:
            name = matching_row['Landlord Name'].values[0]
            address_1 = matching_row['Address 1'].values[0]
            address_2 = matching_row['Address 2'].values[0]
            address_3 = matching_row['Address 3'].values[0]
            city = matching_row['City'].values[0]
            county = matching_row['County'].values[0]
            postcode = matching_row['Postcode'].values[0]
            sortcode = matching_row['Landlord Sort Code'].values[0]
            accnum = matching_row['Landlord Bank Account'].values[0]
            email = matching_row['Landlord E-mail'].values[0]
            phone = matching_row['Landlord Phone'].values[0]

            schedule23.at[idx, 'Landlord Name'] = name
            schedule23.at[idx, 'Address 1'] = address_1
            schedule23.at[idx, 'Address 2'] = address_2
            schedule23.at[idx, 'Address 3'] = address_3
            schedule23.at[idx, 'City'] = city
            schedule23.at[idx, 'County'] = county
            schedule23.at[idx, 'Postcode'] = postcode
            schedule23.at[idx, 'Landlord Sort Code'] = sortcode
            schedule23.at[idx, 'Landlord Bank Account'] = accnum
            schedule23.at[idx, 'Landlord E-mail'] = email
            schedule23.at[idx, 'Landlord Phone'] = phone

    # Save updated Schedule 23 to session state
    st.session_state['schedule23_state'] = schedule23
    st.session_state['step'] = 'input missing bank'
    st.rerun()




def input_missing_bank():
    schedule23 = st.session_state['schedule23_state']

    st.info('Missing Bank Account Details')

    # Initialize or retrieve the set of processed Beneficiary IDs
    if 'processed_beneficiaries' not in st.session_state:
        st.session_state['processed_beneficiaries'] = set()

    processed_beneficiaries = st.session_state['processed_beneficiaries']

    # Track if there are any missing bank details
    missing_bank_details = False

    # Iterate over the unique Beneficiary IDs
    for beneficiary_id in schedule23['Beneficiary ID'].unique():
        # Skip if Beneficiary ID is 0
        if beneficiary_id == 0:
            continue

        # Skip processing if the Beneficiary ID has already been handled
        if beneficiary_id in processed_beneficiaries:
            continue

        # Filter rows with this specific Beneficiary ID
        rows_with_benid = schedule23[schedule23['Beneficiary ID'] == beneficiary_id]

        # Check if either 'Landlord Sort Code' or 'Landlord Bank Account' is missing
        missing_sortcode = rows_with_benid['Landlord Sort Code'].isna().any()
        missing_bank_account = rows_with_benid['Landlord Bank Account'].isna().any()

        if missing_sortcode or missing_bank_account:
            # Mark that there are missing bank details
            missing_bank_details = True

            # Convert the Beneficiary ID to an integer (if it's a float) before displaying
            beneficiary_id_display = int(beneficiary_id) if isinstance(beneficiary_id, float) else beneficiary_id

            # Create a form for input
            with st.form(key=f"bank_details_form_{beneficiary_id}"):

                if missing_sortcode:
                    new_sortcode = st.text_input(
                        f'Enter Landlord Sort Code for Beneficiary ID [{beneficiary_id_display}]',
                        value="", key=f"sort_code_{beneficiary_id}")
                if missing_bank_account:
                    new_bank_account = st.text_input(
                        f'Enter Landlord Bank Account for Beneficiary ID [{beneficiary_id_display}]',
                        value="", key=f"bank_account_{beneficiary_id}")

                beneficiary_details_link = f"https://uk.payprop.com/c/beneficiary/{beneficiary_id_display}/detail"
                st.markdown(f"[View Beneficiary Details]({beneficiary_details_link})", unsafe_allow_html=True)

                # Submit button for the form
                submit_button = st.form_submit_button(
                    label=f"Submit Bank Details for Beneficiary ID [{beneficiary_id_display}]")

                if submit_button:
                    # Ensure new_sortcode is treated as a string
                    if new_sortcode:
                        # Directly set the new sort code as a string
                        schedule23.loc[
                            schedule23['Beneficiary ID'] == beneficiary_id, 'Landlord Sort Code'] = str(
                            new_sortcode)

                    # Ensure new_bank_account is treated as a string
                    if new_bank_account:
                        # Directly set the new bank account as a string
                        schedule23.loc[
                            schedule23['Beneficiary ID'] == beneficiary_id, 'Landlord Bank Account'] = str(
                            new_bank_account)

                    # Add Beneficiary ID to processed set
                    st.session_state['processed_beneficiaries'].add(beneficiary_id)
                    st.rerun()

    # Save the updated Schedule 23 to session state
    st.session_state['schedule23_state'] = schedule23

    # If there are no missing bank details, automatically move to the next step
    if not missing_bank_details:
        st.session_state['step'] = 'duplicate payments'
        st.rerun()

    else:
        # Provide a button to move to the next step if there are missing bank details
        if st.button('Next', key="next_missing_bank"):
            st.session_state['step'] = 'duplicate payments'
            st.rerun()

        # Show confirmation to go back to the properties step
        if 'go_back_confirmed' not in st.session_state:
            st.session_state['go_back_confirmed'] = False

        # If the user clicked "Previous", show a confirmation
        if st.button('Previous', key="previous_missing_bank"):
            st.session_state['go_back_confirmed'] = True

        # If confirmation is required to go back, prompt user
        if st.session_state['go_back_confirmed']:
            st.warning("Are you sure you want to go back? Missing Beneficiary ID's will be reset.")
            if st.button('Yes, Go back', key="go_back_missing_bank"):
                st.session_state['step'] = 'categories'
                st.rerun()


def duplicate_payments():
    schedule23 = st.session_state['schedule23_state']
    submitted_forms = st.session_state.get('submitted_forms', set())

    st.subheader('Ownership Management')

    # Identify duplicate Property IDs
    duplicate_property_ids = schedule23[schedule23.duplicated(subset=['Property ID'], keep=False)][
        'Property ID'].unique()

    # If no duplicate payments exist, automatically move to 'download' step
    if len(duplicate_property_ids) == 0:
        st.session_state['step'] = 'download'
        st.rerun()

    for property_id in duplicate_property_ids:
        # Skip the form for this property ID if it has already been submitted
        if property_id in submitted_forms:
            continue

        # Filter rows with the duplicate Property ID
        rows_with_property_id = schedule23[schedule23['Property ID'] == property_id]

        # Create a single form for all duplicates of the same Property ID
        with st.form(key=f"duplicate_payment_form_{property_id}"):
            # Display Property Address and Current Total Payment only once at the top
            let_property_address = rows_with_property_id.iloc[0]['Let Property Address']
            current_total_payment = rows_with_property_id.iloc[0]['Total Payment']
            st.write(f"##### Multiple ownership for property ID: {property_id}")
            st.write(f"**Let property address:** {let_property_address}")
            st.write(f"Total payment: £{current_total_payment}")

            # Track if the user changed any payments
            total_payment_updated = False
            input_payments = []

            # Create input fields for each duplicate row
            for idx, row in rows_with_property_id.iterrows():
                beneficiary_name = row['Landlord Name']
                beneficiary_id = row['Beneficiary ID']
                current_payment = row['Total Payment']

                # Display the input for new total payment with beneficiary info
                new_payment = st.text_input(
                    f"Enter split total payment for Beneficiary Name {beneficiary_name} [{beneficiary_id}]",
                    value=str(current_payment), key=f"payment_{property_id}_{beneficiary_id}"
                )

                # Collect the input values
                try:
                    input_payments.append(float(new_payment))
                except ValueError:
                    st.error(
                        f"Invalid payment amount for Beneficiary Name {beneficiary_name}. Please enter a valid number.")

                # Check if the user provided a new payment value
                if new_payment != str(current_payment):
                    total_payment_updated = True

            # Display the dynamic URL with the property_id in the link
            link_url = f"https://uk.payprop.com/cgi-bin/gigac.cgi?fact_report=successful_payments&what_date=out&category_type=&dates=custom&start_date=2023-04-06&end_date=2024-04-05&search_term=&cmd=c_property_transactions&fact=1&release_date=&project_id={property_id}&fact_format=html"
            st.markdown(f"[View Property Transactions]({link_url})")

            # Submit button for the form
            submit_button = st.form_submit_button(label="Update Payments")

            # Validation: Check if the sum of inputs matches the current total payment
            if submit_button:
                if abs(sum(
                        input_payments) - current_total_payment) < 0.01:  # Allowing a small margin for floating-point precision
                    # Update the DataFrame with new payment values
                    for idx, new_payment in zip(rows_with_property_id.index, input_payments):
                        schedule23.at[idx, 'Total Payment'] = new_payment

                    st.success(f"Total Payments for Property ID {property_id} have been successfully updated.")
                    st.session_state['schedule23_state'] = schedule23

                    # Add this property ID to the set of submitted forms
                    submitted_forms.add(property_id)
                    st.session_state['submitted_forms'] = submitted_forms
                    st.rerun()
                else:
                    st.error(
                        f"The total of the entered payments (£{sum(input_payments):.2f}) does not match the current total payment (£{current_total_payment:.2f}). Please adjust the amounts.")

    # Provide a button to move to the next step
    if st.button('Next', key="next_duplicate_payments"):
        st.session_state['schedule23_state'] = schedule23
        st.session_state['step'] = 'beneficiaries_all'
        st.rerun()

    # Show confirmation to go back to the properties step
    if 'go_back_confirmed_2' not in st.session_state:
        st.session_state['go_back_confirmed_2'] = False

    if st.button('Previous', key="previous_missing_bank"):
        st.session_state['go_back_confirmed_2'] = True

    if st.session_state['go_back_confirmed_2']:
        st.warning(
            "Are you sure you want to go back? Any duplicate payments, missing bank details & missing beneficiary IDs will be reset.")



def lookup_missing_landlords():
    data_dict = st.session_state.saved_files.get('data_dict', None)
    beneficiaries_all_df = data_dict['Beneficiaries_All.csv']
    schedule23 = st.session_state['schedule23_state']

    # schedule23['Beneficiary ID'] = schedule23['Beneficiary ID'].astype(str)
    schedule23['Landlord Name'] = schedule23['Landlord Name'].astype(str)
    # beneficiaries_all_df['No'] = beneficiaries_all_df['No'].astype(str)

    for index, row in schedule23.iterrows():
        # Check if Landlord Name is missing or 'None'
        if row['Landlord Name'] in [0, '0', None, "''", '<NA>', 'nan', None]:
            beneficiary_id = row['Beneficiary ID']
            # Look up the corresponding Name in beneficiaries_all_df based on Beneficiary ID
            matching_row = beneficiaries_all_df[beneficiaries_all_df['No'] == beneficiary_id]

            if not matching_row.empty:
                # Retrieve the Name and address details from the matching row
                landlord_name = matching_row.iloc[0]['Name']
                address_1 = matching_row.iloc[0]['Address1']
                address_2 = matching_row.iloc[0]['Address2']
                address_3 = matching_row.iloc[0]['Address3']
                city = matching_row.iloc[0]['City']
                county = matching_row.iloc[0]['Province']
                post_code = matching_row.iloc[0]['PostalCode']

                # Update the Landlord Name and address fields in schedule23

                schedule23.at[index, 'Address 1'] = address_1
                schedule23.at[index, 'Address 2'] = address_2
                schedule23.at[index, 'Address 3'] = address_3
                schedule23.at[index, 'City'] = city
                schedule23.at[index, 'County'] = county
                schedule23.at[index, 'Postcode'] = post_code
                schedule23.at[index, 'Landlord Name'] = landlord_name

    schedule23 = schedule23.replace('nan','')
    st.session_state['schedule23_state'] = schedule23
    st.session_state['step'] = 'download'
    st.rerun()

def download_schedule23():
    schedule23 = st.session_state['schedule23_state']  # Get the DataFrame from session state
    # Replace specific column names with empty strings
    schedule23.columns = schedule23.columns.map(lambda x: "" if "Blank Column" in x else x)

    if "Beneficiary ID" in schedule23.columns:
        schedule23.loc[schedule23["Beneficiary ID"].isna() | (schedule23["Beneficiary ID"] == ""),
        ["Landlord Sort Code", "Landlord Bank Account"]] = ""

    # Ensure "Landlord Sort Code" is padded to 6 characters, but skip empty or None values
    if "Landlord Sort Code" in schedule23.columns:
        schedule23["Landlord Sort Code"] = schedule23["Landlord Sort Code"].apply(
            lambda x: str(x).zfill(6) if pd.notna(x) and x != "" else x
        )

    # Ensure "Landlord Bank Account" is padded to 8 characters, but skip empty or None values
    if "Landlord Bank Account" in schedule23.columns:
        schedule23["Landlord Bank Account"] = schedule23["Landlord Bank Account"].apply(
            lambda x: str(x).zfill(8) if pd.notna(x) and x != "" else x
        )
    # Sort the DataFrame by "Landlord Name" in ascending order
    schedule23 = schedule23.sort_values(by="Landlord Name", ascending=True)

    # Create an Excel writer with auto-fit columns
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine='xlsxwriter') as writer:
        schedule23.to_excel(writer, index=False, sheet_name='Schedule 23', startrow=1, header=False)

        # Auto-fit columns and apply formatting
        workbook = writer.book
        worksheet = writer.sheets['Schedule 23']

        # Add custom format for header row without borders
        header_format = workbook.add_format({'bold': True, 'align': 'center', 'valign': 'vcenter', 'border': 0})

        # Write headers manually without borders
        for col_num, header in enumerate(schedule23.columns):
            worksheet.write(0, col_num, header, header_format)

        # Adjust column widths and apply accounting format to "Total Payment" column
        accounting_format = workbook.add_format(
            {'num_format': '_(* #,##0.00_);_(* (#,##0.00);_(* "-"??_);_(@_)'})  # Two decimal places
        for idx, col in enumerate(schedule23.columns):
            max_len = max(
                schedule23[col].astype(str).map(len).max() if col != "" else 0,  # Skip empty headers
                len(col)  # Length of column name
            ) + 2  # Add some padding
            worksheet.set_column(idx, idx, max_len)

            # Apply accounting format to "Total Payment" column
            if col == "Total Payment":
                worksheet.set_column(idx, idx, max_len, accounting_format)

        buffer.seek(0)  # Go to the start of the buffer

    # Streamlit download button
    st.download_button(
        label="Download Schedule 23",
        data=buffer,
        file_name=f'Schedule 23 - {load_file_name_details()}.xlsx',
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    # Show confirmation to go back to the previous step
    if 'go_back_confirmed_3' not in st.session_state:
        st.session_state['go_back_confirmed_3'] = False

    if st.button('Previous', key="previous_download"):
        st.session_state['go_back_confirmed_3'] = True

    if st.session_state['go_back_confirmed_3']:
        st.warning("Are you sure you want to go back? Any unsaved changes to the Schedule 23 will be lost.")
        if st.button('Yes, Go back', key="go_back_to_step"):
            st.session_state['step'] = 'categories'  # Adjust this to the correct previous step key
            st.rerun()


def main():
    # Ensure session state is initialized for login check
    # if "logged_in" not in st.session_state:
    #     st.session_state["logged_in"] = False

    # # If user is logged in, proceed with the app logic
    # if st.session_state["logged_in"]:
    #     user_info = st.session_state["user_info"]
    #     st.sidebar.success(f"Logged in as {user_info['name']} ({user_info['role']})")
    #     st.header(f"Welcome, {user_info['name']}!")

        # st.title('Schedule 23')
        st.info(
            "Log into PayProp Partner, and then login to the agents platform. Download 'S23' report. Stay logged in to use shortcuts later.")
        st.markdown("""
        [Login to PayProp](https://uk.payprop.com/r/dashboard)
        """)

        # Initialize session state for saved files if not already initialized
        if 'saved_files' not in st.session_state:
            st.session_state.saved_files = {}

        # File upload UI and processing if files haven't been uploaded yet
        if not st.session_state.saved_files.get('uploaded_files'):
            st.subheader("Please upload the following files:")
            st.info("Make sure the file names are named exactly as below:")
            st.markdown("""
            - **All_Properties.csv**
            - **Successful Payments.csv**
            - **s23.csv** - [Download 's23'](https://uk.payprop.com/c/reports/owners)
            - **Deposits.csv**
            """)

            supporting_files = upload_files()

            if supporting_files:
                data_dict = load_data(supporting_files)
                st.session_state.saved_files = {
                    'uploaded_files': supporting_files,
                    'data_dict': data_dict
                }
                st.subheader(f"{load_file_name_details()}")

                # Call the functions that manipulate the data
                delete_matching_deposit_bsid()
                delete_regex_categories()
                delete_regex_entities()
                remove_selected_categories()

        else:
            st.subheader(f"{load_file_name_details()}")
            # If session state already contains saved files, proceed directly with processing
            delete_matching_deposit_bsid()
            delete_regex_categories()
            delete_regex_entities()

            # Initialize session state for step if not already set
            if 'step' not in st.session_state:
                st.session_state['step'] = 'categories'

            # Main flow based on the current step
            if st.session_state['step'] == 'categories':
                remove_selected_categories()
            elif st.session_state['step'] == 'beneficiaries':
                remove_selected_beneficiaries()
            elif st.session_state['step'] == 'tenants':
                remove_selected_tenants()
            elif st.session_state['step'] == 'properties':
                remove_selected_properties()
            elif st.session_state['step'] == 'total_afterslpitamount':
                total_aftersplitamount()
            elif st.session_state['step'] == 'create_ownerid':
                create_ownerid()
            elif st.session_state['step'] == 'schedule23_ids':
                copy_id_to_schedule23()
            elif st.session_state['step'] == 'load s23':
                load_s23()
            elif st.session_state['step'] == 'lookup property data':
                load_property_data_to_schedule23()
            elif st.session_state['step'] == 'load missing prop data':
                load_missing_prop_details()
            elif st.session_state['step'] == 'load benid':
                load_missing_benID()
            elif st.session_state['step'] == 'input missing benid':
                input_missing_benid()
            elif st.session_state['step'] == 'load landlord data':
                load_landlord_data_to_schedule23()
            elif st.session_state['step'] == 'input missing bank':
                input_missing_bank()
            elif st.session_state['step'] == 'duplicate payments':
                duplicate_payments()
            elif st.session_state['step'] == 'beneficiaries_all':
                lookup_missing_landlords()
            elif st.session_state['step'] == 'download':
                download_schedule23()




# Run the app
if __name__ == "__main__":
    main()
