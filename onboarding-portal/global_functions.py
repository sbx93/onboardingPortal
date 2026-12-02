import streamlit as st
import uuid
import pandas as pd
import re
import math
from io import BytesIO
from openpyxl.styles import PatternFill, Font, Alignment
import tempfile
import datetime
import requests
from io import BytesIO
import numpy as np
import os
import mysql.connector
import time

# master_df
@st.fragment
def download_master():
    if "master_df" in st.session_state:
        master_df = st.session_state.master_df
    if 'download_clicked' not in st.session_state:
        st.session_state.download_clicked = False


    def generate_unique_key(base_key):
        unique_key = f"{base_key}_{uuid.uuid4()}"
        return unique_key

    master_df = st.session_state['master_df']
    if 'agent_name' in st.session_state:
        agent_name = st.session_state['agent_name']
    else:
        agent_name = ""

    master_df = master_df.replace("<NA>", pd.NA)
    master_df = master_df.replace("nan", pd.NA)

    invalid_values = ['None', '<NA>']
    master_df.replace(invalid_values, '', inplace=True)

    output = BytesIO()

    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        master_df.to_excel(writer, index=False, sheet_name='Master')

        workbook = writer.book
        worksheet = workbook['Master']

        highlight_columns = [
            "Address 1",
            "Postcode",
            "Rent Amount",
            "Rent Due Date",
            "Rent Frequency",
            "Commission/Management Percentage",
            "VAT Included?",
            "Landlord(s) Name",
            "Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)",
            "Landlord Account Name",
            "Landlord Sort Code (6 Digits No Spaces/Dashes)",
            "Landlord Account Number / IBAN Number",
            "Tenant(s) Name",
            "Tenant E-Mail Address"
        ]

        light_green = PatternFill(start_color="00C6EFCE", end_color="00C6EFCE", fill_type="solid")

        for col in highlight_columns:
            if col in master_df.columns:
                col_index = master_df.columns.get_loc(col) + 1  # Excel columns are 1-indexed
                for row in range(2, len(master_df) + 2):  # Start from row 2 to avoid header
                    worksheet.cell(row=row, column=col_index).fill = light_green

        # Define dark blue fill, white font, and text wrap alignment
        dark_blue_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        white_font = Font(color="FFFFFF", bold=True)  # Set the font to bold
        wrap_centered_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        # Apply formatting to the header row
        for cell in worksheet[1]:  # 1 refers to the first row (header)
            cell.fill = dark_blue_fill
            cell.font = white_font
            cell.alignment = wrap_centered_alignment

        for col in worksheet.columns:
            column = col[0].column_letter
            worksheet.column_dimensions[column].width = 25

        worksheet.row_dimensions[1].height = 92

        property_name_index = master_df.columns.get_loc("Property Name") + 1
        worksheet.freeze_panes = worksheet.cell(row=2, column=property_name_index + 1)

    output.seek(0)
    xlsx_data = output.read()
    st.session_state.xlsx_data = xlsx_data
    st.download_button(
        label=f"Download Master",
        data=output,
        file_name=f" Master Data File - {agent_name}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True,
        key=generate_unique_key('download_button')
    )
    st.session_state.download_clicked = True
def clean_master():
    if "master_df" in st.session_state:
        master_df = st.session_state.master_df


    # Apply rename to any instance
    rename_za_to_uk_headers = {
        "Province": "County",
        "Day Of The Month The Tenants Rent Is Due": "Rent Due Date",
        "Responsible Agent": "Agent/Branch",
        "Commission Percentage VAT Incl if VAT Registered": "Commission/Management Percentage",
        "Or Fixed Commission Fee VAT Incl if VAT Registered": "Or Fixed Management Fee",
        "Notify Landlord email Y/N emails are sent free of charge": "Notify Landlord E-Mail",
        "Notify Landlord SMS Y/N sms are charged at 47c per sms": "Notify Landlord Text",
        "Landlord Contact Province": "Landlord Contact County",
        "Landlord Business Name": "Landlord(s) Name",
        "Landlord Branch Code": "Landlord Sort Code (6 Digits No Spaces/Dashes)",
        "Landlords Account Number": "Landlord Account Number / IBAN Number",
        "Tenant Business Name": "Tenant(s) Name",
        "Notify Tenant email Y/N emails are sent free of charge": "Notify Tenant E-Mail",
        "Notify Tenant SMS Y/N 47c per sms": "Notify Tenant Text",
        "Invoice Lead Days- number of days prior to the due date you want notifications to be sent": "Invoice Lead Days",
        "Tenancy Start Date": "Next Due Date (If Not Monthly)"
    }

    # Rename only if column exists
    if st.session_state.logged_in_za:
        columns_to_rename = {col: new_col for col, new_col in rename_za_to_uk_headers.items() if col in master_df.columns}
        # Apply renaming
        master_df.rename(columns=columns_to_rename, inplace=True)


    if 'Landlord Account Number (8 Digits No Spaces/Dashes)' in master_df.columns:
        master_df.rename(columns = {'Landlord Account Number (8 Digits No Spaces/Dashes)':'Landlord Account Number / IBAN Number'},inplace=True)


    if 'Landlord Country' in master_df.columns:
        master_df.rename(columns={'Landlord Country':'Landlord Contact Country'},inplace=True)
    if 'Property Name' not in master_df.columns:
        master_df['Property Name'] = None

    # Remove extra spaces in 'Property Name' column only
    if 'Property Name' in master_df.columns:
        master_df['Property Name'] = master_df['Property Name'].apply(
            lambda x: re.sub(r'\s{2,}', ' ', x).strip() if isinstance(x, str) else x
        )

    address_columns = [
        'Address 1',
        'Address 2',
        'Landlord Contact Address 1',
        'Landlord Contact Address 2'
    ]

    for col in address_columns:
        if col in master_df.columns:
            # Convert to string, replacing 'nan' with None
            master_df[col] = master_df[col].astype(str).replace({'nan': None})
            # Strip whitespace from non-null strings
            master_df[col] = master_df[col].apply(lambda x: x.strip() if isinstance(x, str) else x)


    # Clean Property address
        # Replace blanks with None
    master_df['Address 1'] = master_df['Address 1'].replace('', None)
    master_df['Address 2'] = master_df['Address 2'].astype(str).replace({'nan': None, '': None})
    master_df['Property Name'] = master_df['Property Name'].replace('', None)

    # Step 1: If Address 1 is None and Address 2 is not, move Address 2 to Address 1
    move_mask = master_df['Address 1'].isna() & master_df['Address 2'].notna()
    master_df.loc[move_mask, 'Address 1'] = master_df.loc[move_mask, 'Address 2']
    master_df.loc[move_mask, 'Address 2'] = None

    # Step 2: Merge if Address 1 is just a number and Address 2 is not None
    only_numbers_mask = (
        master_df['Address 1'].str.fullmatch(r'\b\d{1,5}[A-Za-z]?\b', na=False) &
        master_df['Address 2'].notna()
    )
    master_df.loc[only_numbers_mask, 'Address 1'] = (
        master_df.loc[only_numbers_mask, 'Address 1'].str.strip() + ' ' +
        master_df.loc[only_numbers_mask, 'Address 2'].str.strip()
    )
    master_df['Address 2'] = np.where(only_numbers_mask, np.nan, master_df['Address 2'])

    # if add 1 and 2 are blank use property name
    fill_from_property_name = master_df['Address 1'].isna() & master_df['Address 2'].isna() & master_df[
        'Property Name'].notna()
    master_df.loc[fill_from_property_name, 'Address 1'] = master_df.loc[fill_from_property_name, 'Property Name']

    # ✅ Step 3: Generate Property Name AFTER address merging
    missing_mask = master_df['Property Name'].isna()

    # Match keywords
    keywords_pattern = r'\b(Flat|Apartment|Room|Studio|Apt)\b'
    keyword_mask = (
        missing_mask &
        master_df['Address 1'].str.contains(keywords_pattern, case=False, na=False)
    )

    # If keyword is found, include Address 2
    master_df.loc[keyword_mask, 'Property Name'] = (
        master_df.loc[keyword_mask, 'Address 1'].str.strip() + ', ' +
        master_df.loc[keyword_mask, 'Address 2'].fillna('').str.strip()
    )

    if st.session_state.logged_in_za:
        master_df['Country'] = "ZA"
        master_df['Tenant Country'] = "ZA"
    else:
        master_df['Country'] = "UK"
        master_df['Tenant Country'] = "UK"

# Clean lld address
    master_df.loc[missing_mask & ~keyword_mask, 'Property Name'] = master_df.loc[missing_mask & ~keyword_mask, 'Address 1']
    master_df['Landlord Contact Address 1'] = master_df['Landlord Contact Address 1'].replace('', None)
    master_df['Landlord Contact Address 2'] = master_df['Landlord Contact Address 2'].replace('', None)

    # Step 1: If Address 1 is None and Address 2 is not, move Address 2 to Address 1
    move_mask = master_df['Landlord Contact Address 1'].isna() & master_df['Landlord Contact Address 2'].notna()
    master_df.loc[move_mask, 'Landlord Contact Address 1'] = master_df.loc[move_mask, 'Landlord Contact Address 2']
    master_df.loc[move_mask, 'Landlord Contact Address 2'] = None

    # Step 2: Merge if Address 1 is just a number and Address 2 is not None
    only_numbers_mask = (
            master_df['Landlord Contact Address 1'].str.fullmatch(r'\b\d{1,5}[A-Za-z]?\b', na=False) &
            master_df['Landlord Contact Address 2'].notna()
    )
    master_df.loc[only_numbers_mask, 'Landlord Contact Address 1'] = (
        master_df.loc[only_numbers_mask, 'Landlord Contact Address 1'].str.strip() + ' ' +
        master_df.loc[only_numbers_mask, 'Landlord Contact Address 2'].str.strip()
    )
    master_df['Landlord Contact Address 2'] = np.where(only_numbers_mask, np.nan, master_df['Landlord Contact Address 2'])


    if 'agent_name' in st.session_state:
        agent_name = st.session_state['agent_name']
    else:
        agent_name = ""


    master_df = master_df.dropna(how='all').reset_index(drop=True)

    # Clean mobile
    master_df['Landlord Mobile Number'] = (
        master_df['Landlord Mobile Number']
        .where(master_df['Landlord Mobile Number'].notna(), '')
        .astype(str)
        .str.replace(r'\D', '', regex=True)
    )

    master_df['Landlord Mobile Number'] = master_df['Landlord Mobile Number'].str.replace(r'\D', '', regex=True)
    # master_df['Landlord Additional Phone Number'] = master_df['Landlord Additional Phone Number'].str.replace(r'\D', '',
    #
    #
    #                                                                                                           regex=True)
    master_df['Landlord Additional Phone Number'] = master_df['Landlord Additional Phone Number'].astype(str)
    # master_df['Landlord Additional Phone Number'] = master_df['Landlord Additional Phone Number'].str.replace(r'\D', '',
    #                                                                                         regex=True)
    master_df['Landlord Additional Phone Number'] = (
        master_df['Landlord Additional Phone Number']
        .astype(str)
        .str.replace(r'[^0-9,]', '', regex=True)
    )

    # master_df['Tenant Mobile Number'] = master_df['Tenant Mobile Number'].str.replace(r'\D', '', regex=True)
    master_df['Tenant Mobile Number'] = (
        master_df['Tenant Mobile Number']
        .astype(str)
        .str.replace(r'\D', '', regex=True)
    )
    # master_df['Tenant Additional Phone Number'] = master_df['Tenant Additional Phone Number'].str.replace(r'\D', '',
    #                                                                                                         regex=True)
    master_df['Tenant Additional Phone Number'] = master_df['Tenant Additional Phone Number'].apply(
        lambda x: str(x) if pd.notna(x) else ''
    )
    # master_df['Tenant Additional Phone Number'] = master_df['Tenant Additional Phone Number'].str.replace(r'\D', '',
    #                                                                                                       regex=True)
    master_df['Tenant Additional Phone Number'] = (
        master_df['Tenant Additional Phone Number']
        .astype(str)
        .str.replace(r'[^0-9,]', '', regex=True)
    )

    def proper_case(val):
        if isinstance(val, str):
            val = val.strip().replace('  ', ' ').replace('  ', ' ')
            return val.title()  # Capitalise each word
        return val
    def upper_case(val):
        if isinstance(val, str):
            val = val.strip()
            val = re.sub(r'\s+', ' ', val)
            return val.upper()
        return val
    def clean_email(val):
        if isinstance(val, str):
            val = val.strip()
            val = re.sub(r'\s+', ' ', val)
            return val.lower()
        return val

    columns_to_clean = [
        'Additional Tenant E-Mail CC',
        'Tenant E-Mail Address',
        'Additional Landlord E-Mail CC',
        'Landlord E-Mail Address'
    ]

    for col in columns_to_clean:
        if col in master_df.columns:
            master_df[col] = master_df[col].apply(
                lambda x: (
                    str(x).replace(',,', ',').replace(';;', ';').rstrip(',;') if pd.notnull(x) else x
                )
            )

    def clean_case(val):
        if isinstance(val, str):
            val = val.strip()
            val = re.sub(r'\s+', ' ', val)
            return val.capitalize()
        return val
    def convert_number_to_string(val):
        if isinstance(val, float) and math.isnan(val):
            return ""

        # Handle floats
        if isinstance(val, float):
            if val.is_integer():
                return f"{int(val)}"
            return f"{val}".replace('.', '').replace(',', '')

        # removes commas if any
        if isinstance(val, int):
            return f"{val}".replace(',', '')

        return f"{val}"

    def number_format(val, decimals=2):
        try:
            return round(float(val), decimals)
        except (ValueError, TypeError):
            return ""


    def format_date(val):
        """Format date to YYYY/MM/DD, handling any data corruption"""
        # Handle corrupted types FIRST before any other checks
        if isinstance(val, pd.DataFrame):
            if val.empty:
                return None
            val = val.iloc[0, 0]  # Take first row, first column

        if isinstance(val, pd.Series):
            if len(val) == 0:
                return None
            val = val.iloc[0]  # Take first element

        # NOW check for nulls (after flattening)
        if pd.isna(val) or val == '' or val is None:
            return val

        # Handle already-formatted datetime
        if isinstance(val, pd.Timestamp):
            return val.strftime('%Y/%m/%d')

        # Try to convert and format
        try:
            return pd.to_datetime(val).strftime('%Y/%m/%d')
        except (ValueError, TypeError, AttributeError):
            return val  # Return original if all else fails

    tenant_address_columns = [
        "Tenant Address 1 (Same as Property Address. Leave blank)",
        "Tenant Address 2",
        "Tenant Address 3",
        "Tenant City",
        "Tenant County",
        "Tenant Postcode",
    ]

    # Ensure tenant address columns exist
    for col in tenant_address_columns:
        if col not in master_df.columns:
            master_df[col] = pd.NA

    # Ensure property address columns exist to avoid KeyErrors
    property_address_columns = ['Address 1', 'Address 2', 'Address 3', 'City', 'County', 'Postcode', 'Country']
    for col in property_address_columns:
        if col not in master_df.columns:
            master_df[col] = pd.NA

    def update_tenant_address(row):
        # Check if all tenant address columns are empty or NaN
        if all(pd.isna(row[col]) or str(row[col]).strip() == '' for col in tenant_address_columns):
            # Copy property address values if available
            for tenant_col, prop_col in zip(tenant_address_columns, property_address_columns):
                row[tenant_col] = row[prop_col]
        return row

    master_df = master_df.apply(update_tenant_address, axis=1)

    def clean_vat_included(val):
        if isinstance(val, str):
            val = val.strip().lower()
            if val in ['y', 'yes']:
                return 'Y'
            elif val in ['n', 'no']:
                return 'N'
        return val
    def clean_withhold_nrl(val):
        if isinstance(val, str):
            val = val.strip().lower()
            if val in ['y', 'yes']:
                return 'Y'
        return val


    formatting_rules = {
        'Property Name': proper_case,
        'Address 1': proper_case,
        'Address 2': proper_case,
        'Address 3': proper_case,
        'City': proper_case,
        'County': proper_case,
        'Postcode': upper_case,
        'Country': upper_case,
        'Rent Amount': lambda x: number_format(x, 2),
        'Rent Due Date': lambda x: number_format(x, 0),
        'Rent Frequency': clean_case,
        'Next Due Date (If Not Monthly)': format_date,
        'Tenancy End Date': format_date,
        # 'Commission/Management Percentage': number_format,
        'Or Fixed Management Fee': lambda x: number_format(x, 2),
        'VAT Included?': clean_vat_included,  # Apply custom function to this column
        'Agreed Float Amount': lambda x: number_format(x, 2),
        'Service Type/Branch': proper_case,
        'Landlord(s) Name': proper_case,
        'Landlord First Name': proper_case,
        'Landlord Last Name': proper_case,

        # 'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)': number_format,
        'Withhold Non-resident landlord tax?':clean_withhold_nrl,
        'Landlord E-Mail Address': clean_email,
        'Additional Landlord E-Mail CC': clean_email,
        # 'Landlord Mobile Number': convert_number_to_string,
        # 'Landlord Additional Phone Number': convert_number_to_string,
        'Landlord Contact Address 1': proper_case,
        'Landlord Contact Address 2': proper_case,
        'Landlord Contact Address 3': proper_case,
        'Landlord Contact City': proper_case,
        'Landlord Contact County': proper_case,
        'Landlord Contact Postcode': upper_case,
        'Landlord Contact Country': upper_case,
        'Landlord Account Name': proper_case,
        # 'Landlord Sort Code (6 Digits No Spaces/Dashes)': convert_number_to_string,
        # "Landlord Account Number / IBAN Number": convert_number_to_string,
        'Additional Bank Information': clean_case,
        'Tenant(s) Name': proper_case,
        'Tenant First Name': proper_case,
        'Tenant Last Name': proper_case,
        'Tenant E-Mail Address': clean_email,
        'Additional Tenant E-Mail CC': clean_email,
        # 'Tenant Mobile Number': convert_number_to_string,
        # 'Tenant Additional Phone Number': convert_number_to_string,
        'Tenant Address 1 (Same as Property Address. Leave blank)': proper_case,
        'Tenant Address 2': proper_case,
        'Tenant Address 3': proper_case,
        'Tenant City': proper_case,
        'Tenant County': proper_case,
        'Tenant Postcode': upper_case,
        'Tenant Country': upper_case
    }

    def process_rent_split(value):
        if isinstance(value, str):
            value = value.strip()
            if '/' in value:
                try:
                    parts = list(map(int, value.split('/')))
                    if all(0 <= part <= 100 for part in parts):
                        return np.mean(parts)
                except ValueError:
                    return np.nan
            try:
                # Try to directly convert to float if it's something like '100'
                return float(value)
            except ValueError:
                return np.nan
        elif isinstance(value, (int, float)):
            return value
        else:
            return np.nan

    if 'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)' in master_df.columns:
        master_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = master_df[
            'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'].apply(
            process_rent_split)
        master_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = master_df[
                                                                                                             'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'].astype(
            float) * 100
        master_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = master_df[
            'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'].apply(
            lambda x: x / 100 if isinstance(x, (int, float)) and x > 100 else x
        )
    if 'Commission/Management Percentage' in master_df.columns:
     master_df = convert_string_to_float(master_df, 'Commission/Management Percentage')
    if 'Commission/Management Percentage' in master_df.columns:
        master_df['Commission/Management Percentage'] = master_df[
            'Commission/Management Percentage'].astype(float)*100
    if 'Commission/Management Percentage' in master_df.columns:
        master_df['Commission/Management Percentage'] = master_df['Commission/Management Percentage'].apply(
            lambda x: x / 100 if isinstance(x, (int, float)) and x > 100 else x
        )

    # apply formatting where applicable
    for column, func in formatting_rules.items():
        if column in master_df.columns:
            master_df[column] = master_df[column].apply(func)


    master_df = master_df.apply(update_tenant_address, axis=1)


    if st.session_state.logged_in_uk:

        def clean_mobile_numbers(df):
            for column in df.columns:
                if 'Mobile Number' in column:
                    df[column] = df[column].apply(
                        lambda x: format_mobile_number(x.strip()) if isinstance(x, str) and x.strip() != '' else x)
            return df
        def format_mobile_number(number):
            if isinstance(number, str) and number.strip() != '':
                number = number.strip().replace(" ", "")
                if number.startswith(('07', '7')):
                    return '44' + number[1:] if number.startswith('07') else '44' + number
            return number
        def move_non_uk_mobile_to_additional(df):
            roles = ['Landlord', 'Tenant']

            for role in roles:
                mobile_col = f"{role} Mobile Number"
                additional_col = f"{role} Additional Phone Number"
                mask = df[mobile_col].str.strip().notna()
                non_uk_mask = mask & (
                        (df[mobile_col].str.len() < 12) |
                        (df[mobile_col].str.len() > 12) |
                        (~df[mobile_col].str.startswith('44'))
                )

                df.loc[non_uk_mask, additional_col] = df.loc[non_uk_mask, mobile_col]
                df.loc[non_uk_mask, mobile_col] = None

            for column in ['Landlord Additional Phone Number', 'Tenant Additional Phone Number']:
                df[column] = df[column].apply(lambda x: ', '.join(
                    [num.strip().zfill(11) if len(num.strip()) < 11 else num.strip() for num in str(x).split(',')]
                ))

            return df

        master_df = clean_mobile_numbers(master_df)
        master_df = format_mobile_number(master_df)
        master_df = move_non_uk_mobile_to_additional(master_df)

        master_df['Landlord Additional Phone Number'] = master_df[
            'Landlord Additional Phone Number'].replace("00000000000", "")
        master_df['Tenant Additional Phone Number'] = master_df[
            'Tenant Additional Phone Number'].replace("00000000000", "")

    def update_beneficiary_reference(master_df):
        if 'Beneficiary Reference' not in master_df.columns:
            master_df['Beneficiary Reference'] = pd.NA

        master_df['Beneficiary Reference'] = master_df['Beneficiary Reference'].astype('object')

        for idx, row in master_df.iterrows():
            if pd.isna(row['Beneficiary Reference']) or row['Beneficiary Reference'] in [None, '', '<NA>', 'None']:
                if isinstance(row['Property Name'], str) and row['Property Name'] != '':
                    master_df.at[idx, 'Beneficiary Reference'] = str(row['Property Name'][:18])

        return master_df
    master_df = update_beneficiary_reference(master_df)


    def reorder_columns(master_df, template_file_path):
        """
        Reorders columns in `master_df` using column order defined in an Excel file.
        Any columns not listed in the template are appended and ordered by category.
        """
        template_df = pd.read_excel(template_file_path)
        template_columns = list(template_df.columns)
        common_columns = [col for col in template_columns if col in master_df.columns]
        reordered_columns = common_columns
        remaining_columns = [col for col in master_df.columns if col not in common_columns]
        final_column_order = reordered_columns + remaining_columns
        master_df = master_df[final_column_order]

        return master_df
    master_df = reorder_columns(master_df, "uk_master_data_file_template.xlsx")

    def clean_options(master_df):
        """
        Cleans the 'Service Level' column by standardising certain values.
        Cleans the 'Rent Frequency' column by standardising certain values.

        Parameters:
        -----------
        master_df : pandas.DataFrame
            The DataFrame containing the 'Service Level' and 'Rent Frequency' columns.

        Returns:
        --------
        pandas.DataFrame
            The DataFrame with updated values in the 'Service Level' and 'Rent Frequency' columns.
        """
        if 'Service Level' in master_df.columns:
            master_df['Service Level'] = master_df['Service Level'].apply(
                lambda x: 'Fully managed' if isinstance(x, str) and x.strip().lower() in ['full management',
                                                                                          'fully managed',
                                                                                          'managed'] else x)
            master_df['Service Level'] = master_df['Service Level'].apply(
                lambda x: 'Let only' if isinstance(x, str) and x.strip().lower() in ['tenant find', 'let only'] else x)
            master_df['Service Level'] = master_df['Service Level'].apply(
                lambda x: 'Rent collect' if isinstance(x, str) and x.strip().lower() in ['rent collection only',
                                                                                         'rent collect',
                                                                                         'rent collection',
                                                                                         'rent collection service'] else x)
            master_df['Service Level'] = master_df['Service Level'].apply(
                lambda x: '' if isinstance(x, str) and x.strip().lower() in ['unspecified', 'not managed'] else x)


        if 'Rent Frequency' in master_df.columns:
            master_df['Rent Frequency'] = master_df['Rent Frequency'].apply(lambda x: 'Monthly' if isinstance(x,str) and x.strip().lower() in ['monthly', 'every month', 'pcm','per calendar month'] else x)
            master_df['Rent Frequency'] = master_df['Rent Frequency'].apply(lambda x: 'Weekly' if isinstance(x,str) and x.strip().lower() in ['weekly', 'every week', 'pcw','per calendar week'] else x)
            master_df['Rent Frequency'] = master_df['Rent Frequency'].apply(lambda x: 'Annually' if isinstance(x,str) and x.strip().lower() in ['annually', 'every year', 'pcy','yearly'] else x)

        return master_df
    clean_options(master_df)
    master_df = master_df.applymap(
    lambda x: None if isinstance(x, str) and x.strip().lower() in ['none', 'nan'] else x
)
    master_df = master_df.replace('nan', '')
    master_df = master_df.replace('nan nan', '')
    st.session_state.master_df = master_df

# Navigation

# This function defines the modal dialog
@st.dialog("\n", width="small", dismissible=True, on_dismiss="ignore")
def reset_dialog():
    st.write("⚠️ Are you sure?")
    col1, col2 = st.columns(2)

    with col1:
        if st.button("❌ Cancel", use_container_width=True):
            st.session_state.confirm_reset = False
            st.rerun()

    with col2:
        if st.button("⚠️ Confirm Reset", use_container_width=True):
            delete_non_essential_session_states()
            st.session_state.confirm_reset = False
            st.rerun()

# This is the main function for the reset button
@st.fragment
def confirm_reset_button():
    if "confirm_reset" not in st.session_state:
        st.session_state.confirm_reset = False
    with st.form("reset_button",border=False):
        if st.form_submit_button("🔁 Reset", use_container_width=True, type="tertiary"):
            st.session_state.confirm_reset = True
            reset_dialog()  # Opens the dialog
@st.fragment
def back_button():
    #
    col1, col2 = st.columns([1, 3])
    with col1:

        if st.button("⬅️ Back", use_container_width=False, type="tertiary"):
            delete_non_essential_session_states()

            st.rerun()

# Payments&Invoices
def check_for_in_lists(df, check_for: str, column: str, list_func:str, list_options: str):
    """
    Global function to handle checking and prompting for unmatched payment or invoice records.

    Args:

        df (pd.DataFrame): The input dataframe.
        check_for (str): The type of data to check, e.g., 'owner' or 'rent'.
        list_func: = which function to call e.g g_find_payments_lists(lists_df) or g_find_invoices_lists(lists_df) i.e payments or invoices
        column: = column name i.e category or invoice type
        list_options: = the list from gf.g_find_{list_func}_lists(lists_df) e.g st.session_state.agent_predefined

        how to call the selected value - st.session_state[f"{check_for}_selected"] = selected_value
        how to check if completed to rerun -                 st.session_state.check_for_in_lists = True

example call

check_for_in_lists(
    df=payments_df,
    check_for="owner",
    list_func=payments
    column="category",
    list_options="payment_categories"  # from st.session_state.payment_categories
)

if selected_value == 'Landlord Payment"

st.session_state.owner_category =  'Landlord Payment'

    """
    lists_df = df[df['ID'].isnull()]

    if lists_df not in st.session_state:
        st.session_state.lists_df = lists_df

    if list_func == "payments":
        find_payments_lists(lists_df)
    elif list_func == 'invoices':
        find_invoices_lists(lists_df)

    with st.form(f"Unable to identify {check_for} in {column}", border=False):
        st.error(f"Unable to identify {check_for} in {column}. Please select...")

        st.write('\n')


        selected_value = st.selectbox(
            f"Select renamed {check_for} in {column}",
            options=st.session_state.get(list_options, []))

        st.write('\n')
        st.write('\n')


        if st.form_submit_button("Submit", use_container_width=True):

            check_key = check_for.lower()
            column_key = column.lower()

            st.session_state[f"{check_key}_{column_key}"] = selected_value
            st.session_state.check_for_found = True

            st.rerun()
def find_payments_lists(df):
    # Find Property List
    property_column = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Property list', na=False).any()),
        None)
    if property_column:
        st.session_state.property_list = df[property_column].dropna().tolist()
        if 'Property list' in st.session_state.property_list:
            st.session_state.property_list.remove('Property list')

    # Find Beneficiary List
    beneficiary_column = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Beneficiary list', na=False).any()),
        None)
    if beneficiary_column:
        st.session_state.beneficiaries_list = df[beneficiary_column].dropna().tolist()
        if 'Beneficiary list' in st.session_state.beneficiaries_list:
            st.session_state.beneficiaries_list.remove('Beneficiary list')

    # Find payment_frequencies List
    payment_frequencies = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Frequency list', na=False).any()),
        None)
    if payment_frequencies:
        st.session_state.payment_frequencies = df[payment_frequencies].dropna().tolist()
        if 'Frequency list' in st.session_state.payment_frequencies:
            st.session_state.payment_frequencies.remove('Frequency list')

    # Find payment_categories List
    payment_categories = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Category', na=False).any()),
        None)
    if payment_categories:
        st.session_state.payment_categories = df[payment_categories].dropna().tolist()
        if 'Category' in st.session_state.payment_categories:
            st.session_state.payment_categories.remove('Category')

    # Find use_money_from / tenants list
    tenants_list = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Use money from list', na=False).any()),
        None)
    if tenants_list:
        st.session_state.tenants_list = df[tenants_list].dropna().tolist()
        if 'Use money from list' in st.session_state.tenants_list:
            st.session_state.tenants_list.remove('Use money from list')

    # Find agent_predefined List
    agent_predefined_col = next(
        (col for col in df.columns if df[col].astype(str).str.contains(r'\[C\]', na=False).any()),
        None
    )

    # If such a column exists, get the first matching cell
    if agent_predefined_col:
        match = df[df[agent_predefined_col].astype(str).str.contains(r'\[C\]', na=False)]
        if not match.empty:
            st.session_state.agent_predefined = match[agent_predefined_col].iloc[0]


    # Find property account tenant for portfolio mig
    property_account_tenant_col = next(
        (col for col in df.columns if df[col].astype(str).str.contains('Transfer of property account funds', na=False).any()),
        None
    )

    # If such a column exists, get the first matching cell
    if property_account_tenant_col:
        match = df[df[property_account_tenant_col].astype(str).str.contains('Transfer of property account funds', na=False)]
        if not match.empty:
            st.session_state.property_account_tenant = match[property_account_tenant_col].iloc[0]



    # agent_predefined = next(
    #     (col for col in df.columns if
    #      df[col].astype(str).str.contains(r'\[c\]', na=False).any()),
    #     None)
    # if agent_predefined:
    #     st.session_state.agent_predefined = df[agent_predefined].dropna().tolist()
def find_invoices_lists(df):
    # Find Property List
    property_column = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Property list', na=False).any()),
        None)

    if property_column:
        st.session_state.property_list = df[property_column].dropna().tolist()
        if 'Property list' in st.session_state.property_list:
            st.session_state.property_list.remove('Property list')

    # Find Tenant List
    tenant_column = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Tenant list', na=False).any()),
        None)
    if tenant_column:
        st.session_state.tenants_list = df[tenant_column].dropna().tolist()
        if 'Tenant list' in st.session_state.tenants_list:
            st.session_state.tenants_list.remove('Tenant list')

    # Find payment_frequencies List
    invoice_frequencies = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Frequency list', na=False).any()),
        None)
    if invoice_frequencies:
        st.session_state.invoice_frequencies = df[invoice_frequencies].dropna().tolist()
        if 'Frequency list' in st.session_state.invoice_frequencies:
            st.session_state.invoice_frequencies.remove('Frequency list')

    # Find payment_categories List
    invoice_types = next(
        (col for col in df.columns if
         df[col].astype(str).str.contains('Invoice types', na=False).any()),
        None)
    if invoice_types:
        st.session_state.invoice_types = df[invoice_types].dropna().tolist()
        if 'Invoice types' in st.session_state.invoice_types:
            st.session_state.invoice_types.remove('Invoice types')

# Tools
def remove_id_in_brackets(text):
    if not isinstance(text, str):
        return ""
    return re.sub(r'\[.*?\]', '', text).strip()
def split_pp_id(df, col):
    df[f"{col} ID"] = df[col].str.extract(r'\[(\d+)\]')
    return df
def address_cleaner_delimeter(df, input_col, delimiter=',', base_output_name='', exclude_fields=None):
    """
    Splits a full address in a specified DataFrame column into components and creates new columns.

    Parameters:
    -----------
    df : pandas.DataFrame
        The DataFrame containing the address data.

    input_col : str
        The name of the column in df that contains the full address string to be split.

    delimiter : str, optional (default = ',')
        The character that separates parts of the address. Common values are ',' or ';'.

    base_output_name : str, optional (default = 'landlord contact')
        A string used as the prefix for the output column names.

    exclude_fields : list of str, optional
        Fields to exclude from the output. Valid values include:
        'Address 1', 'Address 2', 'Address 3', 'City', 'County', 'Postcode', 'Country'

    Returns:
    --------
    pandas.DataFrame
        The original DataFrame with new columns (minus any excluded ones).
    """
    countries = {
        'afghanistan', 'albania', 'algeria', 'american samoa', 'andorra', 'angola', 'anguilla', 'antarctica',
        'antigua and barbuda', 'argentina', 'armenia', 'aruba', 'australia', 'austria', 'azerbaijan', 'bahamas',
        'bahrain', 'bangladesh', 'barbados', 'belarus', 'belgium', 'belize', 'benin', 'bermuda', 'bhutan', 'bolivia',
        'bosnia and herzegovina', 'botswana', 'bouvet island', 'brazil', 'british indian ocean territory',
        'brunei darussalam', 'bulgaria', 'burkina faso', 'burundi', 'cambodia', 'cameroon', 'canada', 'cape verde',
        'cayman islands', 'central african republic', 'chad', 'chile', 'china', 'christmas island',
        'cocos islands', 'colombia', 'comoros', 'congo', 'congo', 'cook islands',
        'costa rica', "côte d'ivoire", 'croatia', 'cuba', 'cyprus', 'czech republic', 'denmark', 'djibouti', 'dominica',
        'dominican republic', 'ecuador', 'egypt', 'el salvador', 'equatorial guinea', 'eritrea', 'estonia', 'ethiopia',
        'falkland islands', 'faroe islands', 'fiji', 'finland', 'france', 'french guiana', 'french polynesia',
        'french southern territories', 'gabon', 'gambia', 'georgia', 'germany', 'ghana', 'gibraltar', 'greece',
        'greenland', 'grenada', 'guadeloupe', 'guam', 'guatemala', 'guernsey', 'guinea', 'guinea-bissau', 'guyana',
        'haiti', 'heard island and mcdonald islands', 'honduras', 'hong kong', 'hungary', 'iceland', 'india',
        'indonesia', 'iran', 'iraq', 'ireland', 'israel', 'italy', 'jamaica', 'japan', 'jersey', 'jordan', 'kazakhstan',
        'kenya', 'kiribati', 'kuwait', 'kyrgyzstan', "lao people's democratic republic", 'latvia', 'lebanon', 'lesotho',
        'liberia', 'libya', 'liechtenstein', 'lithuania', 'luxembourg', 'macao', 'macedonia', 'madagascar', 'malawi',
        'malaysia', 'maldives', 'mali', 'malta', 'marshall islands', 'martinique', 'mauritania', 'mauritius', 'mayotte',
        'mexico', 'micronesia', 'moldova', 'monaco', 'mongolia', 'montenegro', 'montserrat',
        'morocco', 'mozambique', 'myanmar', 'namibia', 'nauru', 'nepal', 'netherlands', 'new caledonia', 'new zealand',
        'nicaragua', 'niger', 'nigeria', 'niue', 'norfolk island', 'northern mariana islands', 'norway', 'oman',
        'pakistan', 'palau', 'panama', 'papua new guinea', 'paraguay', 'peru', 'philippines', 'pitcairn', 'poland',
        'portugal', 'puerto rico', 'qatar', 'réunion', 'romania', 'russian federation', 'rwanda', 'saint barthélemy',
        'saint helena, ascension and tristan da cunha', 'saint kitts and nevis', 'saint lucia',
        'saint martin', 'saint pierre and miquelon', 'saint vincent and the grenadines', 'samoa',
        'san marino', 'sao tome and principe', 'saudi arabia', 'senegal', 'serbia', 'seychelles', 'sierra leone',
        'singapore', 'sint maarten', 'slovakia', 'slovenia', 'solomon islands', 'somalia', 'south africa',
        'south georgia and the south sandwich islands', 'spain', 'sri lanka', 'sudan', 'suriname',
        'svalbard and jan mayen', 'swaziland', 'sweden', 'switzerland', 'syrian arab republic', 'taiwan', 'tajikistan',
        'tanzania', 'thailand', 'timor-leste', 'togo', 'tokelau', 'tonga', 'trinidad and tobago',
        'tunisia', 'turkey', 'turkmenistan', 'turks and caicos islands', 'tuvalu', 'uganda', 'ukraine',
        'united arab emirates', 'dubai', 'united kingdom', 'northern ireland', 'united states of america',
        'united states',
        'uruguay', 'uzbekistan', 'vanuatu', 'venezuela', 'viet nam', 'wallis and futuna', 'western sahara', 'yemen',
        'zambia', 'zimbabwe', 'england', 'wales', 'scotland', 'ireland'
    }

    if exclude_fields is None:
        exclude_fields = []

    base_fields = ["Address 1", "Address 2", "Address 3", "City", "County", "Postcode", "Country"]
    included_fields = [f for f in base_fields if f not in exclude_fields]
    prefix = f"{base_output_name} " if base_output_name else ""
    output_columns = [f"{prefix}{field}" for field in included_fields]

    def split_address(address_str):
        if pd.isnull(address_str):
            return [""] * len(included_fields)

        parts = [part.strip() for part in str(address_str).split(delimiter) if part.strip()]
        result_dict = {field: "" for field in base_fields}

        # Detect Country
        if "Country" in included_fields and parts:
            possible_country = parts[-1]
            if possible_country.lower() in countries:
                result_dict["Country"] = parts.pop()
            else:
                for i in reversed(range(len(parts))):
                    if parts[i].lower() in countries:
                        result_dict["Country"] = parts.pop(i)
                        break

        # Detect Postcode
        if "Postcode" in included_fields:
            postcode_pattern = re.compile(r'\b[A-Z]{1,2}\d{1,2}[A-Z]?\s?\d[A-Z]{2}\b', re.IGNORECASE)
            for i in reversed(range(len(parts))):
                match = postcode_pattern.search(parts[i])
                if match:
                    result_dict["Postcode"] = match.group()
                    parts[i] = postcode_pattern.sub('', parts[i]).strip()
                    break

        assign_order = ["Address 1", "Address 2", "Address 3", "City", "County"]
        assign_order = [f for f in assign_order if f in included_fields]

        for i, part in enumerate(parts):
            if i < len(assign_order):
                result_dict[assign_order[i]] = part

        return [result_dict[field] for field in included_fields]

    df[output_columns] = df[input_col].apply(split_address).apply(pd.Series)
    return df
def populate_tenant_address(master_df):
    """Populate tenant address on the master df from property address"""

    master_df['Tenant Address 1 (Same as Property Address. Leave blank)'] = master_df['Address 1']
    master_df['Tenant Address 2'] = master_df['Address 2']
    master_df['Tenant Address 3'] = master_df['Address 3']
    master_df['Tenant City'] = master_df['City']
    master_df['Tenant County'] = master_df['County']
    master_df['Tenant Postcode'] = master_df['Postcode']
    master_df['Tenant Country'] = master_df['Country']

    return master_df
def convert_string_to_float(df, column_name):
    """
    Converts a string column with special char into a float.

    Parameters:
    -----------
    df : pandas.DataFrame
        The DataFrame containing the column to be processed.

    column_name : str
        The name of the column that needs to be converted.

    Returns:
    --------
    pandas.DataFrame
        The DataFrame with the specified column converted to float.
    """
    df[column_name] = df[column_name].replace({'%': '','£': '', ',': ''}, regex=True)

    df[column_name] = (
        df[column_name]
        .astype(str)
        .str.extract(r'([\d.]+)')
        .astype(float)
    )
    return df
def uk_toggle_master_columns():
    if "master_defined" not in st.session_state:
        st.session_state.master_defined = False
    st.write('\n')

    with st.form("Define Master", border=False):

        if st.session_state.logged_in_za:
            master_df = pd.read_excel("za_master_data_file_template.xlsx", dtype=str)
        else:
            master_df = pd.read_excel("uk_master_data_file_template.xlsx", dtype=str)

        col1, col2 = st.columns(2)

        with col1:
            toggle_beneficiary_reference = st.toggle('Beneficiary Reference', value=True)
            toggle_floats_held = st.toggle('Floats Held', value=True)
            toggle_tags = st.toggle("Tags", value=True)
            toggle_customer_reference = st.toggle('Customer Reference', value=False)
            toggle_dob = st.toggle('Date Of Birth', value=False)
            toggle_entity_vat_number = st.toggle('Entity VAT Number', value=False)
            toggle_first_last_name = st.toggle('Individual / First + Last Names', value=False)

        with col2:
            toggle_invoice_description = st.toggle('Invoice Description', value=False)
            toggle_lead_days = st.toggle('Invoice Lead Days', value=False)

            toggle_notify_comms = st.toggle('Notify Communication', value=False)
            toggle_passport_driving_license = st.toggle('Passport No / Driving Licence', value=False)
            toggle_tenant_address = st.toggle('Tenant Address', value=False)

            if not st.session_state.logged_in_za:
                toggle_itl_bank_details = st.toggle('International Bank Details', value=False)
                toggle_non_resident = st.toggle('Non-resident Landlord', value=False)

        st.write('\n')
        st.write('\n')
        if st.form_submit_button("Submit", use_container_width=True):
            if not toggle_beneficiary_reference:
                master_df = master_df.drop(columns=['Beneficiary Reference'], errors='ignore')
            if not toggle_floats_held:
                master_df = master_df.drop(columns=['Agreed Float Amount'], errors='ignore')
            if not toggle_tags:
                master_df = master_df.drop(columns=['Property Tags', 'Beneficiary Tags', 'Tenant Tags'], errors='ignore')
            if not toggle_customer_reference:
                master_df = master_df.drop(
                    columns=["Property Customer Reference", "Landlord Customer Reference", "Tenant Customer Reference",
                             'Invoices Customer Reference'], errors='ignore')
            if not toggle_dob:
                master_df = master_df.drop(columns=['Landlord Date Of Birth', 'Tenant Date Of Birth'], errors='ignore')
            if not toggle_entity_vat_number:
                master_df = master_df.drop(columns=['Landlord VAT Number', 'Tenant Vat Number'], errors='ignore')
            if not toggle_first_last_name:
                master_df = master_df.drop(
                    columns=['Landlord First Name', 'Landlord Last Name', 'Tenant First Name', 'Tenant Last Name'], errors='ignore')

            if not toggle_invoice_description:
                master_df = master_df.drop(columns=['Invoice Description'], errors='ignore')
            if not toggle_lead_days:
                master_df = master_df.drop(columns=['Invoice Lead Days'], errors='ignore')
            if not toggle_notify_comms:
                master_df = master_df.drop(
                    columns=['Notify Landlord E-Mail', 'Notify Landlord Text', 'Notify Landlord Payment Advice',
                             "Notify Tenant Text", "Notify Tenant E-mail"], errors='ignore')

            if not toggle_passport_driving_license:
                master_df = master_df.drop(
                    columns=['Tenant Passport No / Driving Licence', 'Landlord Passport No / Driving Licence'], errors='ignore')
            if not toggle_tenant_address:
                master_df = master_df.drop(columns=[
                    "Tenant Address 1 (Same as Property Address. Leave blank)",
                    "Tenant Address 2",
                    "Tenant Address 3",
                    "Tenant City",
                    "Tenant County",
                    "Tenant Postcode",
                    "Tenant Country"
                ], errors='ignore')

            if not st.session_state.logged_in_za:
                if not toggle_itl_bank_details:
                    master_df = master_df.drop(columns=['Landlord Swift Code', 'Bank Country'], errors='ignore')
                if not toggle_non_resident:
                    master_df = master_df.drop(columns=['Withhold Non-resident landlord tax?'], errors='ignore')

            st.session_state.master_df = master_df
            st.session_state.master_defined = True
            return master_df
        st.write('\n')
        st.write('\n')
    return None
def za_toggle_master_columns():
    if "master_defined" not in st.session_state:
        st.session_state.master_defined = False
    st.write('\n')

    with st.form("Define Master", border=False):

        master_df = pd.read_excel("za_master_data_file_template.xlsx", dtype=str)

        col1, col2 = st.columns(2)

        with col1:
            toggle_floats_held = st.toggle('Floats Held', value=True)
            toggle_id_reg = st.toggle('ID / Reg No', value=True)
            toggle_lead_days = st.toggle('Invoice Lead Days', value=True)
            toggle_notify_comms = st.toggle('Notify Communication', value=True)
            toggle_tags = st.toggle('Tags', value=True)
            toggle_beneficiary_reference = st.toggle('Beneficiary Reference', value=False)

        with col2:
            toggle_business_name = st.toggle('Business Names', value=False)
            toggle_customer_reference = st.toggle('Customer Reference', value=False)
            toggle_dob = st.toggle('Date Of Birth', value=False)
            toggle_entity_vat_number = st.toggle('Entity VAT Number', value=False)
            toggle_invoice_description = st.toggle('Invoice Description', value=False)
            toggle_tenant_address = st.toggle('Tenant Address', value=False)

        st.write('\n')
        st.write('\n')
        if st.form_submit_button("Submit", use_container_width=True):
            if not toggle_beneficiary_reference:
                master_df = master_df.drop(columns=['Beneficiary Reference'], errors='ignore')
            if not toggle_floats_held:
                master_df = master_df.drop(columns=['Agreed Float Amount'], errors='ignore')
            if not toggle_tags:
                master_df = master_df.drop(columns=['Property Tags', 'Beneficiary Tags', 'Tenant Tags'], errors='ignore')
            if not toggle_customer_reference:
                master_df = master_df.drop(
                    columns=["Property Customer Reference", "Landlord Customer Reference", "Tenant Customer Reference",
                             'Invoices Customer Reference'], errors='ignore')
            if not toggle_dob:
                master_df = master_df.drop(columns=['Landlord Date Of Birth', 'Tenant Date Of Birth'], errors='ignore')
            if not toggle_entity_vat_number:
                master_df = master_df.drop(columns=['Landlord VAT Number', 'Tenant Vat Number'], errors='ignore')
            if not toggle_business_name:
                master_df = master_df.drop(
                    columns=['Landlord Business Name', 'Tenant Business Name'], errors='ignore')
            if not toggle_invoice_description:
                master_df = master_df.drop(columns=['Invoice Description'], errors='ignore')
            if not toggle_lead_days:
                master_df = master_df.drop(columns=['Invoice Lead Days- number of days prior to the due date you want notifications to be sent'], errors='ignore')
            if not toggle_notify_comms:
                master_df = master_df.drop(
                    columns=['Notify Landlord email Y/N emails are sent free of charge', 'Notify Landlord SMS Y/N sms are charged at 47c per sms', 'Notify Landlord Payment Advice',
                             "Notify Tenant SMS Y/N 47c per sms", "Notify Tenant email Y/N emails are sent free of charge"], errors='ignore')

            if not toggle_id_reg:
                master_df = master_df.drop(
                    columns=['Tenant ID', 'Landlord ID'], errors='ignore')
            if not toggle_tenant_address:
                master_df = master_df.drop(columns=[
                    "Tenant Address 1 (Same as Property Address. Leave blank)",
                    "Tenant Address 2",
                    "Tenant Address 3",
                    "Tenant City",
                    "Tenant County",
                    "Tenant Postcode",
                    "Tenant Country"
                ], errors='ignore')

            st.session_state.master_df = master_df
            st.session_state.master_defined = True
            return master_df
        st.write('\n')
        st.write('\n')
    return None
def filter_dataframe_with_search_and_exclude(df, exclude_keywords=None, label="Search", default_search_columns=None):
    """
    Allows user to select columns to search and exclude keywords from.
    Returns a filtered DataFrame.

    Parameters:
        df (pd.DataFrame): DataFrame to filter
        exclude_keywords (list or None): Keywords to exclude (case-insensitive)
        label (str): Label prefix for UI elements
        default_search_columns (list or None): Default columns selected in search box

    Returns:
        pd.DataFrame: Filtered DataFrame
    """
    df = df.copy()

    # Let user pick which columns to search
    selectable_columns = df.columns.tolist()
    default = default_search_columns if default_search_columns else selectable_columns

    search_columns = st.multiselect(
        f"Columns to Search",
        options=selectable_columns,
        default=default
    )

    # Apply exclude filtering if exclude_keywords is provided and not empty
    if exclude_keywords and search_columns:
        pattern_exclude = '|'.join([kw.lower() for kw in exclude_keywords])
        df = df.loc[~df[search_columns].apply(
            lambda col: col.astype(str).str.lower().str.contains(pattern_exclude, na=False)
        ).any(axis=1)]

    # Apply free-text search
    search_query = st.text_input(f"Keyword Search:")
    if search_query and search_columns:
        search_query_lower = search_query.lower()
        df = df.loc[df[search_columns].apply(
            lambda col: col.astype(str).str.lower().str.contains(search_query_lower, na=False)
        ).any(axis=1)]

    return df
def handle_status(df):
    if 'Status' in df.columns:
        df['Status'] = df['Status'].astype(str)
        df.loc[df['Status'].isna() | (df['Status'].str.lower() == 'nan'), 'Status'] = "Active"
        return df
def delete_non_essential_session_states():
    st.cache_data.clear()
    st.cache_resource.clear()

    # Keep only essential session keys
    keys_to_keep = {
        "logged_in",
        "logged_in_uk",
        "logged_in_za",
        "environment",
        "session_id",
        "user_name",
        "user_email",
        "authenticated",
        'welcomed',
        'user_permissions'
    }
    for key in list(st.session_state.keys()):
        if key not in keys_to_keep:
            del st.session_state[key]
def group_name(df):
    if ("Group name") not in df:
        df['Group name'] = np.where(
            df['Business name'].isna() | (df['Business name'] == ''),
            df['First name'] + ' ' + df['Last name'],
            df['Business name'])
def replace_empty_to_none(df):
        for col in df.columns:
            df[col] = df[col].apply(
                lambda x: None if isinstance(x, str) and x.strip() == '' else x
            )
        return df

def process_uploaded_files(
        file_mappings: dict,
        session_step_key: str = None,
        next_step_value: str = None,
        ignore_filename_check: bool = False,
        store_filename: bool = False,
        accepted_file_types: list = None,
):
    """
    Processes uploaded file(s) and stores DataFrames in session state, either by matching
    filename keywords or bypassing the check if explicitly allowed. Optionally, stores
    the original uploaded filename in session state.

    Args:
        file_mappings (dict): Mapping of keyword(s) in filename to session_state keys.
        session_step_key (str, optional): Session state key controlling the current step in the app.
        next_step_value (str, optional): Value to assign to `session_step_key` upon successful file processing.
        ignore_filename_check (bool, optional): If True, filename matching will be skipped.
        store_filename (bool, optional): If True, stores the original filename in session state.
        accepted_file_types (list, optional): List of accepted file extensions (without dots).

    Raises:
        Streamlit errors for unsupported file types, empty files, or unmatched filenames.
    """
    from docx import Document
    import io
    import pandas as pd
    import time
    import streamlit as st

    st.write('\n'*4)

    # Determine if multiple files allowed
    allow_multiple = len(file_mappings) > 1

    # Set accepted file types - default to xlsx and csv if not specified
    if accepted_file_types is None:
        accepted_file_types = ["xlsx", "csv"]

    uploaded_files = st.file_uploader(
        "Upload File(s)",
        accept_multiple_files=allow_multiple,
        type=accepted_file_types,
        key=f"file_uploader_{'_'.join(file_mappings.values())}"
    )

    if uploaded_files:
        if not allow_multiple:
            uploaded_files = [uploaded_files]

        for uploaded_file in uploaded_files:
            file_name = uploaded_file.name.lower()
            st.toast(f"🔄 Processing {uploaded_file.name}", duration=3)
            time.sleep(0.5)

            try:
                if file_name.endswith(".xlsx"):
                    df = pd.read_excel(uploaded_file, dtype="str")

                elif file_name.endswith(".csv"):
                    # Auto-detect expected columns from header
                    uploaded_file.seek(0)
                    header_line = uploaded_file.readline().decode("utf-8", errors="ignore").strip()
                    EXPECTED_COLS = len(header_line.split(","))
                    uploaded_file.seek(0)

                    # Custom handler to truncate extra columns
                    def truncate_bad_line(line):
                        parts = line.split(",")
                        return parts[:EXPECTED_COLS]

                    try:
                        df = pd.read_csv(
                            uploaded_file,
                            dtype=str,
                            encoding="utf-8",
                            engine="python",           # Required for callable on_bad_lines
                            on_bad_lines=truncate_bad_line
                        )
                    except UnicodeDecodeError:
                        uploaded_file.seek(0)
                        df = pd.read_csv(
                            uploaded_file,
                            dtype=str,
                            encoding="ISO-8859-1",
                            engine="python",
                            on_bad_lines=truncate_bad_line
                        )

                elif file_name.endswith(".docx"):
                    # Parse Word document
                    buffer = io.BytesIO(uploaded_file.read())
                    doc = Document(buffer)
                    lines = [para.text.strip() for para in doc.paragraphs if para.text.strip()]
                    df = pd.DataFrame({0: lines})

                else:
                    st.error(f"{uploaded_file.name} is not a supported file type.")
                    st.stop()

                if df.empty or df.columns.size == 0:
                    st.error(f"{uploaded_file.name} is empty or invalid. Please upload a valid file.")
                    st.stop()

                df = df.dropna(how='all')

                matched = False
                for keyword, state_key in file_mappings.items():
                    sub_keywords = keyword.lower().split('__')
                    if all(sub_kw in file_name for sub_kw in sub_keywords):
                        st.session_state[state_key] = df

                        if state_key == "invoices_df_template":
                                st.session_state.invoices_template_file = uploaded_file

                        if store_filename:
                            st.session_state[f"{state_key}_filename"] = uploaded_file.name
                        matched = True
                        break

                if not matched:
                    if ignore_filename_check and len(file_mappings) == 1:
                        state_key = list(file_mappings.values())[0]
                        st.session_state[state_key] = df
                        if store_filename:
                            st.session_state[f"{state_key}_filename"] = uploaded_file.name
                        matched = True
                    else:
                        st.error(f"{uploaded_file.name} does not match any known file types.")
                        st.stop()

            except Exception as e:
                st.error(f"{uploaded_file.name} is invalid: {e}")
                st.stop()

        # Check all required keys are stored in session state
        required_keys = list(file_mappings.values())
        if all(key in st.session_state for key in required_keys):
            msg = "✅ File Processed" if len(uploaded_files) == 1 else "✅ Files Processed"
            st.toast(msg, duration=3)
            time.sleep(0.2)

            if session_step_key and next_step_value:
                st.session_state[session_step_key] = next_step_value
                st.rerun()

def convert_column_to_clean_string(df, column_name):
    """
    Converts the specified column in the DataFrame to strings.
    If the string ends with '.0', removes the '.0' part.

    Parameters:
    df (pandas.DataFrame): The DataFrame containing the column.
    column_name (str): The name of the column to convert.

    Returns:
    pandas.DataFrame: The DataFrame with the cleaned column.
    """
    # Convert column to string
    df[column_name] = df[column_name].astype(str)

    # Remove trailing '.0' if present
    df[column_name] = df[column_name].apply(lambda x: x[:-2] if x.endswith('.0') else x)
    # Replace 'nan', 'NaN', 'None', or empty strings with pd.NA
    df[column_name] = df[column_name].replace(['nan', 'NaN', 'None', ''], pd.NA)
    return df


# To finish
def g_address_cleaner_w_o_delimeter(df, address_columns, output_column, entity_type='country'):
    """
    Searches address columns in a DataFrame for known countries or cities, moves them to a dedicated output column.

    Parameters:
        df (pd.DataFrame): The DataFrame to process.
        address_columns (list of str): Column names to search for country or city names.
        output_column (str): Column name where the detected country or city will be stored.
        entity_type (str): Type of entity to look for, either 'country' or 'city'. Defaults to 'country'.

    Returns:
        pd.DataFrame: Modified DataFrame with country or city moved and address cleaned.
    """

    countries = {
        'afghanistan', 'albania', 'algeria', 'american samoa', 'andorra', 'angola', 'anguilla', 'antarctica',
        'antigua and barbuda', 'argentina', 'armenia', 'aruba', 'australia', 'austria', 'azerbaijan', 'bahamas',
        'bahrain', 'bangladesh', 'barbados', 'belarus', 'belgium', 'belize', 'benin', 'bermuda', 'bhutan', 'bolivia',
        'bosnia and herzegovina', 'botswana', 'bouvet island', 'brazil', 'british indian ocean territory',
        'brunei darussalam', 'bulgaria', 'burkina faso', 'burundi', 'cambodia', 'cameroon', 'canada', 'cape verde',
        'cayman islands', 'central african republic', 'chad', 'chile', 'china', 'christmas island',
        'cocos islands', 'colombia', 'comoros', 'congo', 'congo', 'cook islands',
        'costa rica', "côte d'ivoire", 'croatia', 'cuba', 'cyprus', 'czech republic', 'denmark', 'djibouti', 'dominica',
        'dominican republic', 'ecuador', 'egypt', 'el salvador', 'equatorial guinea', 'eritrea', 'estonia', 'ethiopia',
        'falkland islands', 'faroe islands', 'fiji', 'finland', 'france', 'french guiana', 'french polynesia',
        'french southern territories', 'gabon', 'gambia', 'georgia', 'germany', 'ghana', 'gibraltar', 'greece',
        'greenland', 'grenada', 'guadeloupe', 'guam', 'guatemala', 'guernsey', 'guinea', 'guinea-bissau', 'guyana',
        'haiti', 'heard island and mcdonald islands', 'honduras', 'hong kong', 'hungary', 'iceland', 'india',
        'indonesia', 'iran', 'iraq', 'ireland', 'israel', 'italy', 'jamaica', 'japan', 'jersey', 'jordan', 'kazakhstan',
        'kenya', 'kiribati', 'kuwait', 'kyrgyzstan', "lao people's democratic republic", 'latvia', 'lebanon', 'lesotho',
        'liberia', 'libya', 'liechtenstein', 'lithuania', 'luxembourg', 'macao', 'macedonia', 'madagascar', 'malawi',
        'malaysia', 'maldives', 'mali', 'malta', 'marshall islands', 'martinique', 'mauritania', 'mauritius', 'mayotte',
        'mexico', 'micronesia', 'moldova', 'monaco', 'mongolia', 'montenegro', 'montserrat',
        'morocco', 'mozambique', 'myanmar', 'namibia', 'nauru', 'nepal', 'netherlands', 'new caledonia', 'new zealand',
        'nicaragua', 'niger', 'nigeria', 'niue', 'norfolk island', 'northern mariana islands', 'norway', 'oman',
        'pakistan', 'palau', 'panama', 'papua new guinea', 'paraguay', 'peru', 'philippines', 'pitcairn', 'poland',
        'portugal', 'puerto rico', 'qatar', 'réunion', 'romania', 'russian federation', 'rwanda', 'saint barthélemy',
        'saint helena, ascension and tristan da cunha', 'saint kitts and nevis', 'saint lucia',
        'saint martin', 'saint pierre and miquelon', 'saint vincent and the grenadines', 'samoa',
        'san marino', 'sao tome and principe', 'saudi arabia', 'senegal', 'serbia', 'seychelles', 'sierra leone',
        'singapore', 'sint maarten', 'slovakia', 'slovenia', 'solomon islands', 'somalia', 'south africa',
        'south georgia and the south sandwich islands', 'spain', 'sri lanka', 'sudan', 'suriname',
        'svalbard and jan mayen', 'swaziland', 'sweden', 'switzerland', 'syrian arab republic', 'taiwan', 'tajikistan',
        'tanzania', 'thailand', 'timor-leste', 'togo', 'tokelau', 'tonga', 'trinidad and tobago',
        'tunisia', 'turkey', 'turkmenistan', 'turks and caicos islands', 'tuvalu', 'uganda', 'ukraine',
        'united arab emirates', 'dubai', 'united kingdom', 'northern ireland', 'united states of america',
        'united states',
        'uruguay', 'uzbekistan', 'vanuatu', 'venezuela', 'viet nam', 'wallis and futuna', 'western sahara', 'yemen',
        'zambia', 'zimbabwe', 'england', 'wales', 'scotland', 'ireland'
    }
    cities = {
        'London', 'Birmingham', 'Manchester', 'Liverpool', 'Leeds', 'Sheffield', 'Bristol',
        'Glasgow', 'Edinburgh', 'Cardiff', 'Belfast', 'Newcastle', 'Nottingham', 'Leicester',
        'Coventry', 'Bradford', 'Hull', 'Stoke-on-Trent', 'Wolverhampton', 'Southampton',
        'Derby', 'Portsmouth', 'Plymouth', 'Reading', 'Swansea', 'Aberdeen', 'Dundee',
        'Newport', 'Luton', 'Milton Keynes', 'Middlesbrough', 'Northampton', 'Norwich',
        'York', 'Peterborough', 'Exeter', 'Oxford', 'Cambridge', 'Bath', 'Chester',
        'Inverness', 'St Albans', 'Winchester', 'Canterbury', 'Carlisle', 'Gloucester',
        'Lancaster', 'Worcester', 'Salisbury', 'Durham', 'Telford', 'Woking', 'Basingstoke',
        'Blackpool', 'Bracknell', 'Harrogate', 'Scunthorpe', 'Stevenage', 'Grimsby', 'Hastings',
        'Cheltenham', 'Maidstone', 'Loughborough', 'Clacton-on-Sea', 'Wakefield', 'Bexley',
        'Ashford', 'Lichfield', 'Rugby', 'Margate', 'St Helens', 'Colchester', 'Poole',
        'Slough', 'Farnborough', 'Eastbourne', 'Solihull', 'Beverley', 'Aylesbury', 'Crawley',
        'Crewe', 'Bridgend', 'Gillingham', 'Nuneaton', 'Cumbernauld', 'Ayr', 'Dundee', 'Perth',
        'Kettering', 'Chatham', 'Harlow', 'Northwich', 'Dover', 'Kilmarnock', 'Bedford', 'Wokingham',
        'Macclesfield', 'Rochdale', 'Tynemouth', 'Warrington', 'Redditch', 'Southend-on-Sea', 'Loughborough',
        'Chesterfield', 'Bromley', 'Harlow', 'Greenock', 'Musselburgh', 'Blackburn', 'Tunbridge Wells',
        'Wallasey', 'Wellingborough', 'Woking', 'Liversedge', 'Peterhead', 'Canterbury', 'Morecambe'
    }
    counties = {
        "Bedfordshire", "Berkshire", "Buckinghamshire", "Cambridgeshire", "Cheshire", "Cornwall",
        "Cumbria", "Derbyshire", "Devon", "Dorset", "Durham", "East Riding of Yorkshire", "East Sussex",
        "Essex", "Gloucestershire", "Hertfordshire", "Humberside", "Isle of Wight", "Kent", "Lancashire",
        "Leicestershire", "Lincolnshire", "Middlesex", "Norfolk", "North Yorkshire", "Northamptonshire",
        "Northumberland", "Nottinghamshire", "Oxfordshire", "Shropshire", "Somerset", "South Yorkshire",
        "Staffordshire", "Suffolk", "Surrey", "Tyne and Wear", "Warwickshire", "West Sussex", "Wiltshire",
        "Worcestershire", "Aberdeen City", "Angus", "Argyll and Bute", "Ayrshire", "Borders", "Clackmannanshire",
        "Dumfries and Galloway", "Edinburgh", "Falkirk", "Fife", "Glasgow City", "Highland", "Inverclyde",
        "Lanarkshire", "Midlothian", "Moray", "North Ayrshire", "North Lanarkshire", "Orkney Islands",
        "Perth and Kinross", "Renfrewshire", "Scottish Borders", "South Ayrshire", "South Lanarkshire",
        "Stirling", "West Dunbartonshire", "West Lothian", "Western Isles", "Anglesey", "Blaenau Gwent",
        "Bridgend", "Caerphilly", "Cardiff", "Carmarthenshire", "Ceredigion", "Clwyd", "Conwy", "Denbighshire",
        "Dyfed", "Flintshire", "Gwynedd", "Isle of Anglesey", "Merthyr Tydfil", "Monmouthshire", "Neath Port Talbot",
        "Pembrokeshire", "Powys", "Rhondda Cynon Taf", "South Glamorgan", "West Glamorgan", "Wrexham",
        "Antrim", "Armagh", "Fermanagh", "Derry", "Down", "Tyrone", "Londonderry", "County Londonderry", "Belfast"
    }

    def clean_row(row):
        if entity_type == 'country':
            entity_set = countries
        elif entity_type == 'city':
            entity_set = cities
        elif entity_type == 'county':
            entity_set = counties
        else:
            raise ValueError("Invalid entity_type. Choose either 'country' or 'city'.")

        for col in address_columns:
            val = str(row.get(col, '')).lower()
            for entity in entity_set:
                entity_lower = entity.lower().strip()
                if entity_lower in val:
                    new_val = val.replace(entity_lower, '').strip(', ').strip()
                    row[col] = new_val
                    row[output_column] = entity.title()
                    return row
        return row

    return df.apply(clean_row, axis=1)

    # master_df = address_cleaner(
    #     master_df,
    #     address_columns=['Address 1'],
    #     output_column='Country',
    #     entity_type='country'
    # )


# MySQL
def get_mysql_conn():
    return mysql.connector.connect(
        database=os.environ.get("MYSQL_DATABASE"),
        user=os.environ.get("MYSQL_USER"),
        host=os.environ.get("MYSQL_HOST", "db"),  # defaults to "db"
        port=int(os.environ.get("MYSQL_PORT", 3306)),
        password=os.environ.get("MYSQL_PASSWORD")
    )
# use once at login - save to session state
def get_user_id_by_email(email):
    conn = get_mysql_conn()
    cursor = conn.cursor()
    cursor.execute("SELECT id FROM users WHERE email = %s", (email,))
    result = cursor.fetchone()
    cursor.close()
    conn.close()
    if result:
        return result[0]
    else:
        return None
def get_all_user_permissions(user_email):
    conn = get_mysql_conn()
    cursor = conn.cursor()

    # First get the user's current permissions
    query = """
        SELECT p.permission_name
        FROM permissions p
        JOIN user_permissions up ON up.permission_id = p.id
        JOIN users u ON u.id = up.user_id
        WHERE u.email = %s
    """
    cursor.execute(query, (user_email.lower().strip(),))
    rows = cursor.fetchall()
    user_permissions = [row[0] for row in rows]

    # If user has is_admin, fetch all permissions from permissions table
    if 'is_admin' in user_permissions:
        cursor.execute("SELECT permission_name FROM permissions")
        all_perms = cursor.fetchall()
        cursor.close()
        conn.close()
        return [row[0] for row in all_perms]

    cursor.close()
    conn.close()
    return user_permissions
def get_permissions_list():
    conn = get_mysql_conn()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT * FROM permissions ORDER BY permission_name;")
    perms = cursor.fetchall()
    cursor.close()
    conn.close()
    return perms
def get_all_users():
    conn = get_mysql_conn()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT id, email FROM users ORDER BY email;")
    users = cursor.fetchall()
    cursor.close()
    conn.close()
    return users
def get_user_permission_ids(user_id):
    conn = get_mysql_conn()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT p.id
        FROM user_permissions up
        JOIN permissions p ON up.permission_id = p.id
        WHERE up.user_id = %s
    """, (user_id,))
    rows = cursor.fetchall()
    cursor.close()
    conn.close()
    return {row[0] for row in rows}

# DEsign
def custom_metric_box(title, value, bg_color, text_color):
    st.markdown(
        f"""
        <div style="
            background-color: {bg_color};
            color: {text_color};
            padding: 8px 16px;
            border-radius: 8px;
            text-align: center;
            margin: 0 auto 10px auto;
            font-weight: bold;
            font-size: 1.2rem;
        ">
            {title}<br>{value}
        </div>
        """, unsafe_allow_html=True
    )

    #adding errors to dict to highlight on output
    def validation_error(idx, message, column=NONE):
        return{
            'idx': idx,
            'message':message,
            'column':coulmn
        }
