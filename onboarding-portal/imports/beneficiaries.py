import re
import pandas as pd
import streamlit as st
import numpy as np
from io import BytesIO

import streamlit.proto.WidgetStates_pb2
from openpyxl.styles import NamedStyle, Font, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.workbook import Workbook
import global_functions as gf
from session_tracking import log_event_with_attachment


def uk_master_to_beneficiary_mapping():
    return {
        "Landlord First Name": "First name",
        "Landlord Last Name": "Last name",
        "Landlord(s) Name": "Business name",
        "Landlord Passport No / Driving Licence": "Passport no / Driving licence",
        "Landlord Date Of Birth":"Date of birth",
        "Landlord VAT Number": "VAT number",
        "Landlord E-Mail Address": "E-mail address",
        "Additional Landlord E-Mail CC": "E-mail CC",
        "Landlord Mobile Number": "Mobile number",
        "Landlord Additional Phone Number": "Phone number",
        "Landlord Fax Number": "Fax number",
        "Notify Landlord E-Mail": "Notify e-mail",
        "Notify Landlord Text": "Notify text",
        "Landlord Contact Address 1": "Address 1",
        "Landlord Contact Address 2": "Address 2",
        "Landlord Contact Address 3": "Address 3",
        "Landlord Contact City": "City",
        "Landlord Contact County": "County",
        "Landlord Contact Postcode": "Postcode",
        "Landlord Contact Country": "Country",
        "Landlord Account Name": "Account name",
        "Landlord Bank name": "Bank name",
        "Landlord Sort Code (6 Digits No Spaces/Dashes)": "Sort code",
        "Landlord Swift Code": "SWIFT code",
        "Landlord Branch name": "Branch name",
        "Landlord Account Number / IBAN Number": "Account number",
        "Bank Country": "Bank country",
        "Landlord Comment":"Comment",
        "Landlord Customer Reference": "Customer reference",
        "Landlord Tags":"Tags",
        "Notify Landlord Payment Advice":"PaymentAdvice"

    }
def za_master_to_beneficiary_mapping():
    return {
        "Landlord First Name": "First name",
        "Landlord Last Name": "Last name",
        "Landlord(s) Name": "Business name",
        "Landlord ID": "ID / reg no",
        "Landlord Date Of Birth":"Date of birth",
        "Landlord VAT Number": "VAT number",
        "Landlord E-Mail Address": "E-mail address",
        "Additional Landlord E-Mail CC": "E-mail CC",
        "Landlord Mobile Number": "Mobile number",
        "Landlord Additional Phone Number": "Phone number",
        "Landlord Fax Number": "Fax number",
        "Notify Landlord E-Mail": "Notify e-mail",
        "Notify Landlord Text": "Notify text",
        "Landlord Contact Address 1": "Address 1",
        "Landlord Contact Address 2": "Address 2",
        "Landlord Contact Address 3": "Address 3",
        "Landlord Contact City": "City",
        "Landlord Contact County": "County",
        "Landlord Contact Postcode": "Postcode",
        "Landlord Contact Country": "Country",
        "Landlord Account Name": "Account name",
        "Landlord Bank Name": "Bank name",
        "Landlord Sort Code (6 Digits No Spaces/Dashes)": "Branch code",
        "Landlord Branch Name": "Branch name",
        "Landlord Account Number / IBAN Number": "Account number",
        "Landlord Account Type" : "Account type",
        "Landlord Comment":"Comment",
        "Landlord Customer Reference": "Customer reference",
        "Landlord Tags":"Tags",
        "Notify Landlord Payment Advice":"PaymentAdvice"

    }

if st.session_state.logged_in_za:
    master_mapping = za_master_to_beneficiary_mapping()
else:
    master_mapping = uk_master_to_beneficiary_mapping()



def name_validation(df):
    errors = []
    if 'Business name' in df.columns:
        df['Business name'] = df['Business name'].astype(str)
    if 'First name' in df.columns:
        df['First name'] = df['First name'].astype(str)
    if 'Last name' in df.columns:
        df['Last name'] = df['Last name'].astype(str)

        for idx, row in df.iterrows():
            # Skip rows marked for deletion
            if 'Delete' in df.columns and df.loc[idx, 'Delete'] != False:
                continue

            first_name = row.get('First name', '')
            last_name = row.get('Last name', '')
            business_name = row.get('Business name', '')

            empty = ['0', '<NA>', 'nan', 'None', None]

            if ((not first_name and not last_name and not business_name) or
                    all(value in empty for value in [first_name, last_name, business_name])):
                errors.append(f"Error at row {idx}: First name, Last name, and Business name are all missing.")

            if first_name not in empty and last_name in empty:
                errors.append(f"Error at row {idx}: Last name missing.")

            if last_name not in empty and first_name in empty:
                errors.append(f"Error at row {idx}: First name missing.")

            if len(business_name) > 50:
                errors.append(f"Error at row {idx}: Beneficiary name exceeds 50 characters.")

            first_name = first_name.title()
            first_name = re.sub(r'\s+', ' ', first_name)
            df.at[idx, 'First name'] = first_name

            last_name = last_name.title()
            last_name = re.sub(r'\s+', ' ', last_name)
            df.at[idx, 'Last name'] = last_name

            business_name = business_name.title()
            business_name = re.sub(r'\s+', ' ', business_name)
            df.at[idx, 'Business name'] = business_name

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following email validation errors:\n{error_message}")
    return errors
def email_validation(df):
    errors = []
    if 'E-mail address' in df.columns:
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        df['E-mail address'] = df['E-mail address'].astype(str)

        for idx, email in df['E-mail address'].items():
            if 'Delete' in df.columns:
                if df.loc[idx, 'Delete'] != False:
                    continue

            if email == '0' or email == 'None' or email == '' or email == '<NA>' or pd.isna(email):
                continue

            elif not re.match(email_regex, str(email)):
                errors.append(f"Error at row {idx}: E-mail address '{email}' is not valid.")

            value = email.strip().lower()
            df.at[idx, 'E-mail address'] = value

    if 'E-mail CC' in df.columns:
        email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        df['E-mail CC'] = df['E-mail CC'].astype(str)

        for idx, email in df['E-mail CC'].items():
            if 'Delete' in df.columns and df.loc[idx, 'Delete'] != False:
                continue

            if email in ['0', 'None', '', '<NA>'] or pd.isna(email):
                continue

            email_list = [e.strip().lower() for e in email.split(',')]
            invalid_emails = [e for e in email_list if not re.match(email_regex, e)]

            if invalid_emails:
                for invalid_email in invalid_emails:
                    errors.append(f"Error at row {idx}: E-mail CC address '{invalid_email}' is not valid.")

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following email validation errors:\n{error_message}")
def country_validation(df):
    errors = []
    if 'Country' in df.columns:
        df['Country'] = df['Country'].astype(str)
        for idx, value in df['Country'].items():
            if 'Delete' in df.columns:
                if df.loc[idx, 'Delete'] != False:
                    continue

            if len(value) != 2:
                errors.append(f"Error at row {idx}: Invalid Country code.")
            value = value.strip().upper()
            df.at[idx, 'Country'] = value

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

          st.error(f"Please fix the following country validation errors:\n{error_message}")
def itl_address_validation(df):
    errors = []
    if 'Bank country' not in df.columns:
        if 'Postcode' in df.columns and 'Address 1' in df.columns:
            df['Postcode'] = df['Postcode'].astype(str)
            df['Address 1'] = df['Address 1'].astype(str)

            for idx, (postcode, address) in enumerate(zip(df['Postcode'], df['Address 1'])):
                if address == '' or address == '<NA>' or pd.isna(address):
                    continue
                if postcode == '' or postcode == '<NA>' or pd.isna(postcode):
                    errors.append(f"Error at row {idx}: Postcode is missing.")
    else:
        if 'Address 1' in df.columns and 'City' in df.columns and 'Postcode' in df.columns:
            for idx, (address, city, postcode, bank_country) in enumerate(
                    zip(df['Address 1'], df['City'], df['Postcode'], df['Bank country'])):
                if pd.isna(address) or address == '' or address == '<NA>':
                    errors.append(f"Error at row {idx}: Address 1 is missing.")
                if pd.isna(city) or city == '' or city == '<NA>':
                    errors.append(f"Error at row {idx}: City is missing.")
                if pd.isna(postcode) or postcode == '' or postcode == '<NA>':
                    errors.append(f"Error at row {idx}: Postcode is missing.")
                if pd.isna(bank_country) or bank_country == '' or bank_country == '<NA>':
                    errors.append(f"Error at row {idx}: Bank country is missing.")

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

          st.error(f"Please fix the following address validation errors:\n{error_message}")
def account_name_validation(df):
    errors = []
    if 'Account name' in df.columns:
        df['Account name'] = df['Account name'].astype(str)
        for idx, value in df['Account name'].items():
            if 'Delete' in df.columns:
                if df.loc[idx, 'Delete'] != False:
                    continue

            if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                errors.append(f"Error at row {idx}: Account name missing.")

            value = value.strip().title()
            value = re.sub(r'\s+', ' ', value)
            df.at[idx, 'Account name'] = value

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following account name validation errors:\n{error_message}")
def swift_and_sort_validation(df):
    errors = []
    if 'SWIFT code' in df.columns:
        for idx, (swift, sort) in df[['SWIFT code', 'Sort code']].iterrows():
            if 'Delete' in df.columns:
                if df.loc[idx, 'Delete'] != False:
                    continue

            if pd.isna(swift) and pd.isna(sort):
                errors.append(f"Error at row {idx}: Either SWIFT code or Sort code must be provided.")

            if pd.notna(sort) and sort not in ['', '<NA>', '<Na>', "None", 'nan', "Nan"] or (
                    len(str(sort)) != 6 or not str(sort).isdigit()) and pd.isna(swift) or swift in ['', '<NA>', '<Na>',
                                                                                                    "None", 'nan',
                                                                                                    "Nan"]:
                errors.append(f"Error at row {idx}: Invalid Sort code.")
    else:
        if 'Sort code' in df.columns:
            df['Sort code'] = df['Sort code'].astype(str)
            for idx, value in df['Sort code'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if len(value) != 6 or not value.isdigit():
                    errors.append(f"Error at row {idx}: Invalid Sort code.")

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following SWIFT/Sort code validation errors:\n{error_message}")
def acc_num_validation(df):
    errors = []
    if 'SWIFT code' not in df.columns:
        if 'Account number' in df.columns:
            df['Account number'] = df['Account number'].astype(str)
            for idx, value in df['Account number'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if len(value) != 8 or not value.isdigit():
                    errors.append(f"Error at row {idx}: Invalid Account number.")
    else:
        if 'Account number' in df.columns:
            df['Account number'] = df['Account number'].astype(str)
            for idx, value in df['Account number'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue
                    if len(value) < 8 or pd.isna(value) or value in ['', '<NA>', '<Na>', "None", 'nan', "Nan"]:
                        errors.append(f"Error at row {idx}: Invalid Account number.")
    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

          st.error(f"Please fix the following account number validation errors:\n{error_message}")

# ZA
def account_type_validation(df):
    errors = []
    if 'Account type' in df.columns:
        df['Account type'] = df['Account type'].astype(str)
        for idx, value in df['Account type'].items():
            if 'Delete' in df.columns:
                if df.loc[idx, 'Delete'] != False:
                    continue

            if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                errors.append(f"Error at row {idx}: Account type missing.")
                continue
            if value not in st.session_state.account_types:
                errors.append(f"Error at row {idx}: Invalid Account type '{value}'.")
                continue

            value = value.strip().title()
            value = re.sub(r'\s+', ' ', value)
            df.at[idx, 'Account type'] = value

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following account type validation errors:\n{error_message}")
def id_reg_no_validation(df):
    errors = []
    if 'ID / reg no' in df.columns:
        df['ID / reg no'] = df['ID / reg no'].astype(str)
        for idx, value in df['ID / reg no'].items():
            if 'Delete' in df.columns:
                if df.loc[idx, 'Delete'] != False:
                    continue

            if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                errors.append(f"Error at row {idx}: ID / reg no missing.")


            value = value.strip().title()
            value = re.sub(r'\s+', ' ', value)
            df.at[idx, 'ID / reg no'] = value

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please enter missing ID / reg no validation errors:\n{error_message}")


# All
def invalid_email(beneficiaries_df):
    invalid_emails = beneficiaries_df.copy()
    invalid_emails.insert(0, 'Delete', False)
    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    invalid_rows = []
    invalid_emails['E-mail address'] = invalid_emails['E-mail address'].astype(str)
    for idx, email in invalid_emails['E-mail address'].items():
        if invalid_emails.loc[idx, 'Delete'] != False:
            continue

        if email == '0' or email == '' or email == '<NA>' or pd.isna(email):
            continue

        elif not re.match(email_regex, str(email)):
            invalid_rows.append(invalid_emails.loc[idx])
    invalid_emails['E-mail CC'] = invalid_emails['E-mail CC'].astype(str)
    for idx, email_cc in invalid_emails['E-mail CC'].items():
        if invalid_emails.loc[idx, 'Delete'] != False:
            continue

        if email_cc == '0' or email_cc == '' or email_cc == '<NA>' or pd.isna(email_cc):
            continue

        emails = email_cc.split(',')
        for email in emails:
            email = email.strip()
            if not re.match(email_regex, email):
                invalid_rows.append(invalid_emails.loc[idx])
                break
    invalid_rows_df = pd.DataFrame(invalid_rows)

    if not invalid_rows_df.empty:
        st.session_state.beneficiaries_valid = False

        columns_to_display = ['Delete', 'First name', 'Last name', 'Business name', 'E-mail address', 'E-mail CC',
                              'Unique ID']
        invalid_rows_df = invalid_rows_df[columns_to_display]
        invalid_rows_df = invalid_rows_df.fillna("")
        invalid_rows_df = invalid_rows_df.replace("<NA>", "")
        invalid_rows_df = invalid_rows_df.replace("None", "")

        with st.form("Invalid Beneficiary E-mail(s)",border=False):
            st.error("""
            🚩 **Invalid E-mail(s).**
            """)
            st.write('\n')

            columns_to_disable = ['First name', 'Last name', 'Business name', 'Unique ID']

            edited_df = st.data_editor(invalid_rows_df, use_container_width=True, disabled=columns_to_disable,
                                       hide_index=True)
            edited_df = edited_df.fillna("")
            edited_df = edited_df.replace("<NA>", "")
            edited_df = edited_df.replace("None", "")
            st.write('\n')

            email_validation(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                beneficiaries_df.drop(rows_to_delete, inplace=True)
                beneficiaries_df.reset_index(drop=True, inplace=True)
                st.session_state['beneficiaries_df'] = beneficiaries_df

                for unique_id in deleted_ids:
                    log_entry = "Beneficiaries: Invalid E-mail(s): Row deleted | \n"
                    st.session_state['beneficiaries_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(invalid_rows_df):
                beneficiaries_df.update(edited_df)

            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                columns_to_check = ['E-mail address', 'E-mail CC']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = invalid_rows_df.loc[invalid_rows_df['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'E-mail address':
                                    master_column_name = 'Landlord E-Mail Address'
                                if column_name == 'E-mail CC':
                                    master_column_name = 'Additional Landlord E-Mail CC'

                                st.session_state['beneficiaries_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Beneficiaries: Invalid E-mail(s): {column_name} updated to '{new_value}' | \n"
                                })

                st.session_state.beneficiaries_step = '1'
                st.rerun()
    else:
            st.session_state.beneficiaries_step = '2'
def duplicate_beneficiaries_with_different_bank_account_information(beneficiaries_df):

    flagged_group_names = beneficiaries_df.groupby('Group name')['Account number'].nunique()
    flagged_group_names = flagged_group_names[flagged_group_names > 1].index

    filtered_df = beneficiaries_df[beneficiaries_df['Group name'].isin(flagged_group_names)].copy()

    def update_name(row):
        last4 = str(row['Account number'])[-4:]

        if row['Business name']:
            if not row['Business name'].endswith(f"({last4})"):
                row['Business name'] = f"{row['Business name']} ({last4})"
        else:
            full_name = f"{row['First name']} {row['Last name']}".strip()
            if not full_name.endswith(f"({last4})"):
                new_name = f"{full_name} ({last4})"
                name_parts = new_name.rsplit(' ', 1)
                row['First name'], row['Last name'] = name_parts if len(name_parts) == 2 else ("", new_name)
        return row

    updated_filtered_df = filtered_df.apply(update_name, axis=1)

    beneficiaries_df.update(updated_filtered_df)
    columns_to_check = ['First name', 'Last name', 'Business name']

    for column_name in columns_to_check:
        if column_name in updated_filtered_df.columns:
            for index, row in updated_filtered_df.iterrows():
                unique_id = row['Unique ID']
                new_value = row[column_name]
                old_value = filtered_df.loc[filtered_df['Unique ID'] == unique_id, column_name]
                if old_value.empty:
                    continue
                old_value = old_value.values[0]

                if new_value != old_value:
                    if column_name == 'First name':
                        master_column_name = 'Landlord First name'
                    if column_name == 'Last name':
                        master_column_name = 'Landlord Last name'
                    if column_name == 'Business name':
                        master_column_name = 'Landlord(s) Name'

                    st.session_state['beneficiaries_modified_log'].append({
                        'unique_id': unique_id,
                        'column_name': master_column_name,
                        'new_value': new_value,
                        'log_message': f"Beneficiaries: Duplicate beneficiaries with different bank account information: {column_name} updated to '{new_value}' | \n"
                    })
    st.session_state.beneficiaries_step = '5.6'

    st.rerun()
def len_name(beneficiaries_df):
    invalid_name = beneficiaries_df[beneficiaries_df['Business name'].apply(lambda x: len(str(x)) > 50)]

    if not invalid_name.empty:
        st.session_state.beneficiaries_valid = False

        columns_to_display = ['First name', 'Last name', 'Business name', 'Unique ID']

        invalid_name = invalid_name[columns_to_display]
        invalid_name.insert(0, 'Delete', False)

        with st.form("Invalid Landlord Name",border=False):
            st.error("🚩 Invalid Landlord Name")
            st.write('\n')

            edited_df = st.data_editor(invalid_name,
                                       use_container_width=True,
                                       hide_index=True,
                                       disabled=["Unique ID"],
                                       key="invalid_landlord_name")

            st.write('\n')

            if st.checkbox("Auto Collapse Names"):
                def shorten_names(name_string):
                    if pd.isna(name_string):
                        return name_string
                    name_string = str(name_string)
                    name_string = re.sub(r'\(.*?\)','',name_string).strip()
                    titles = r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s*'
                    name_string = re.sub(titles, '', name_string, flags=re.IGNORECASE)

                    def to_initial(name):
                        parts = name.strip().split()
                        if len(parts) >= 2:
                            return f"{parts[0][0]} {parts[-1]}"
                        else:
                            return name

                    names = [n.strip() for n in re.split(r'[,&]|\band\b', name_string, flags=re.IGNORECASE)]
                    shortened = [to_initial(name) for name in names if name and name.strip()]
                    return ' & '.join(shortened)

                edited_df['Business name'] = edited_df['Business name'].apply(shorten_names)

            name_validation(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                beneficiaries_df.drop(rows_to_delete, inplace=True)
                beneficiaries_df.reset_index(drop=True, inplace=True)
                st.session_state['beneficiaries_df'] = beneficiaries_df

                for unique_id in deleted_ids:
                    log_entry = "Beneficiaries: Invalid Landlord Name: Row deleted | \n"
                    st.session_state['beneficiaries_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not invalid_name.equals(edited_df):
                beneficiaries_df.update(edited_df)

            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                columns_to_check = ['First name', 'Last name', 'Business name']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = invalid_name.loc[invalid_name['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'First name':
                                    master_column_name = 'Landlord First name'
                                if column_name == 'Last name':
                                    master_column_name = 'Landlord Last name'
                                if column_name == 'Business name':
                                    master_column_name = 'Landlord(s) Name'

                                st.session_state['beneficiaries_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Beneficiaries: Invalid Landlord Name: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.beneficiaries_step = '1'
                st.rerun()
    else:
        st.session_state.beneficiaries_step = '4'
def nrl_tag(beneficiaries_df, master_df):
    if 'Withhold Non-resident landlord tax?' in master_df.columns:
        non_resident_tax_mask = master_df['Withhold Non-resident landlord tax?'] == 'Y'

        for idx, row in master_df[non_resident_tax_mask].iterrows():
            matching_idx = beneficiaries_df[beneficiaries_df['Unique ID'] == row['Unique ID']].index
            if not matching_idx.empty:
                for i in matching_idx:
                    existing_tags = beneficiaries_df.at[i, 'Tags']

                    if pd.isna(existing_tags) or existing_tags == "":
                        beneficiaries_df.at[i, 'Tags'] = "Non-resident landlord"
                    elif "Non-resident landlord" not in existing_tags:
                        beneficiaries_df.at[i, 'Tags'] = f"{existing_tags}, Non-resident landlord"
def duplicate_beneficiaries_with_duplicate_bank(beneficiaries_df):
    # Find duplicates based on Account number and Name

    duplicate_rows = beneficiaries_df[
        beneficiaries_df.duplicated(subset=['Account number', 'Group name'], keep=False)
    ]

    if not duplicate_rows.empty:
        st.session_state.beneficiaries_valid = False
        duplicate_rows.insert(0, 'Delete', False)
        duplicate_rows = duplicate_rows.sort_values(by='Account number', ascending=True)
        duplicate_rows = duplicate_rows.replace("<NA>", pd.NA)
        if 'Group name' in duplicate_rows:
            duplicate_rows = duplicate_rows.drop(columns='Group name')

        with st.form("Duplicate Beneficiaries With ***Duplicate*** Bank Account Information",border=False):
            st.error("""
                    🚩Duplicate entries found based on Account Number & Name.
                    - *Records weren't automatically deduplicated due to one or more different values.*
                    - *Auto dedupe = Remove all duplicates, first entry will be saved.*

                    """)
            st.write('\n')

            action = st.radio(
                "Select action:",
                options=["Delete selected duplicates", "Auto dedupe"],
                index=0,horizontal=True,
                key="duplicates_acc_num_action")
            st.write('\n')

            if st.session_state.international_bank:
                columns_to_display = ['Delete','First name', 'Last name', 'Business name', 'Account name',
                                      'Sort code', 'SWIFT code', 'Account number', 'Unique ID']
            else:
                columns_to_display = ['Delete','First name', 'Last name', 'Business name', 'Account name',
                                      'Sort code', 'Account number', 'Unique ID']

            duplicate_rows = duplicate_rows[columns_to_display]

            if action == "Delete selected duplicates":
                columns_to_disable = duplicate_rows.columns.drop('Delete')
                edited_df = st.data_editor(
                    duplicate_rows,
                    use_container_width=True,
                    disabled=columns_to_disable,
                    hide_index=True,
                    key="duplicates_acc_num_editor")
                st.write('\n')

                rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

                if rows_to_delete:
                    deleted_ids = beneficiaries_df.loc[rows_to_delete, "Unique ID"].tolist()
                    beneficiaries_df.drop(rows_to_delete, inplace=True)
                    beneficiaries_df.reset_index(drop=True, inplace=True)
                    st.session_state['beneficiaries_df'] = beneficiaries_df

                    for unique_id in deleted_ids:
                        log_entry = "Beneficiaries: Duplicate Beneficiaries with duplicate account number: Row deleted | \n"
                        st.session_state['beneficiaries_deleted_log'].append({
                            'unique_id': unique_id,
                            'log_message': log_entry
                        })


            elif action == "Auto dedupe":

                deduplicated_rows = duplicate_rows.drop_duplicates(subset=['Account number'], keep='first')
                rows_to_remove = duplicate_rows.index.difference(deduplicated_rows.index)
                unique_ids_to_remove = beneficiaries_df.loc[rows_to_remove, "Unique ID"].tolist()

                beneficiaries_df.drop(rows_to_remove, inplace=True)
                beneficiaries_df.reset_index(drop=True, inplace=True)
                st.session_state['beneficiaries_df'] = beneficiaries_df

                for unique_id in unique_ids_to_remove:
                    log_entry = 'Beneficiaries: Duplicate Beneficiaries with duplicate account number: Row "Auto deduped" | \n'
                    st.session_state['beneficiaries_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })


            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                st.session_state.beneficiaries_step = '5'
                st.rerun()
    else:
        st.session_state.beneficiaries_step = '5'
def check_missing_fields_itl(row, columns):
    missing_fields = []

    if 'Account name' in columns and pd.isna(row['Account name']):
        missing_fields.append("Missing Account name")
    if 'Account number' in columns and pd.isna(row['Account number']):
        missing_fields.append("Missing Account number")
    if ('SWIFT code' in columns and pd.isna(row['SWIFT code'])) and \
            ('Sort code' in columns and pd.isna(row['Sort code'])):
        missing_fields.append("Missing SWIFT code Or Sort code")

    if 'Sort code' in columns and not pd.isna(row['Sort code']):
        sort_code = row['Sort code']
        if sort_code in ['', '<NA>']:
            pass
        else:
            if len(sort_code) < 6:
                missing_fields.append(f"Sort code is less than 6 digits: {sort_code}")
            if not re.match("^[0-9]*$", sort_code):
                missing_fields.append(f"Sort code contains special characters: {sort_code}")

    if 'Account number' in columns and not pd.isna(row['Account number']):
        account_number = row['Account number']
        if len(account_number) < 8:
            missing_fields.append(f"Account number is less than 8 digits: {account_number}")
        # if not re.match("^[0-9]*$", account_number):
        #     missing_fields.append(f"Account number contains special characters: {account_number}")

    return missing_fields
def check_missing_fields_local(row, columns):

    missing_fields = []

    if 'Account name' in columns and pd.isna(row['Account name']):
        missing_fields.append("Missing Account name")
    if 'Account number' in columns and (pd.isna(row['Account number']) or str(row['Account number']).strip() == ""):
        missing_fields.append("Missing Account number")
    if 'Sort code' in columns and (pd.isna(row['Sort code']) or str(row['Sort code']).strip() == ""):
        missing_fields.append("Missing Sort code")

    if not st.session_state.logged_in_za:

        if 'Sort code' in columns and not pd.isna(row['Sort code']):
            sort_code = row['Sort code']
            if len(sort_code) < 6:
                missing_fields.append(f"Sort code is less than 6 digits: {sort_code}")
            if not re.match("^[0-9]*$", sort_code):
                missing_fields.append(f"Sort code contains special characters: {sort_code}")

        if 'Account number' in columns and not pd.isna(row['Account number']):
            account_number = row['Account number']
            if len(account_number) < 8:
                missing_fields.append(f"Account number is less than 8 digits: {account_number}")
            if not re.match("^[0-9]*$", account_number):
                missing_fields.append(f"Account number contains special characters: {account_number}")

    return missing_fields
def missing_bank_details(beneficiaries_df, check_missing_fields_itl, check_missing_fields_local):
    if st.session_state.international_bank:
        beneficiaries_df['Missing Fields'] = beneficiaries_df.apply(
            lambda row: check_missing_fields_itl(row, beneficiaries_df.columns.tolist()), axis=1)
    else:
        beneficiaries_df['Missing Fields'] = beneficiaries_df.apply(
            lambda row: check_missing_fields_local(row, beneficiaries_df.columns.tolist()), axis=1)

    missing_fields_df = beneficiaries_df[beneficiaries_df['Missing Fields'].str.len() > 0]

    if st.session_state.international_bank:
        columns_to_display = ['First name', 'Last name', 'Business name', 'Account name',
                              'Sort code', 'SWIFT code', 'Account number', 'Unique ID']

    else:
        columns_to_display = ['First name', 'Last name', 'Business name', 'Account name',
                              'Sort code', 'Account number', 'Unique ID']

    if not missing_fields_df.empty:
        st.session_state.beneficiaries_valid = False

        missing_fields_df = missing_fields_df[columns_to_display].astype(str)
        missing_fields_df = missing_fields_df.replace("<NA>", pd.NA)
        missing_fields_df.insert(0, 'Delete', False)

        with st.form("Invalid Bank Account Information",border=False):

            st.error("""
            🚩 **Invalid Bank Account Information**
            """)
            st.write('\n')

            columns_to_disable = ['First name', 'Last name', 'Business name', 'Unique ID']

            edited_df = st.data_editor(
                missing_fields_df,
                use_container_width=True,
                disabled=columns_to_disable,
                hide_index=True,
                key="editable_beneficiary_data_editor_invalid_bank_details", )
            st.write('\n')

            account_name_validation(edited_df)
            swift_and_sort_validation(edited_df)
            acc_num_validation(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                beneficiaries_df.drop(rows_to_delete, inplace=True)
                beneficiaries_df.reset_index(drop=True, inplace=True)
                st.session_state['beneficiaries_df'] = beneficiaries_df

                for unique_id in deleted_ids:
                    log_entry = "Beneficiaries: Invalid Bank Account Information: Row deleted | \n"
                    st.session_state['beneficiaries_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(missing_fields_df):
                beneficiaries_df.update(edited_df)

            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                columns_to_check = ['SWIFT code', 'Sort code', 'Account number', 'Account name']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = missing_fields_df.loc[missing_fields_df['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'SWIFT code':
                                    master_column_name = 'Landlord Swift Code'
                                if column_name == 'Sort code':
                                    master_column_name = 'Landlord Sort Code (6 Digits No Spaces/Dashes)'
                                if column_name == 'Account number':
                                    master_column_name = '"Landlord Account Number / IBAN Number"'
                                if column_name == 'Account name':
                                    master_column_name = 'Landlord Account Name'

                                st.session_state['beneficiaries_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Beneficiaries: Invalid Bank Account Information: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.beneficiaries_step = '5'
                st.rerun()
    else:
        st.session_state.beneficiaries_step = '5.5'
def flag_missing_country(beneficiaries_df):
    missing_countries = (
            beneficiaries_df['Country'].isna() |
            (beneficiaries_df['Country'].astype(str).str.strip() == "") |
            (beneficiaries_df['Country'].astype(str).str.strip().str.len() > 2)
    )
    missing_countries_df = beneficiaries_df.loc[
        missing_countries, ["First name", "Last name", 'Business name', 'Address 1', 'Address 2',
                            'Address 3', 'City', 'County', 'Postcode', 'Country', 'Unique ID']].astype(str)
    missing_countries_df = missing_countries_df.replace("<Na>", '')

    if missing_countries.any():
        st.session_state.beneficiaries_valid = False

        with st.form("Missing LandlordCountry Codes", border=False):
            st.error("🚩 Missing Country Codes")
            st.write('\n')

            if st.session_state.logged_in_za:
                territory_code = "ZA"
            else:
                territory_code = "UK"

            action = st.radio(
                "Select action:",
                options=["Add country codes", f"Apply '{territory_code}' to all missing countries"],
                index=0, horizontal=True,
                key="missing_beneficiary_country_action")
            st.write('\n')

            edited_df = None

            if action == "Add country codes":
                columns_to_disable = missing_countries_df.columns.drop('Country')

                edited_df = st.data_editor(
                    missing_countries_df,
                    use_container_width=True,
                    disabled=columns_to_disable,
                    key="edit_missing_beneficiary_country")
                st.write('\n')

                country_validation(edited_df)

                if not missing_countries_df.equals(edited_df):
                    beneficiaries_df.update(edited_df)
                    beneficiaries_df.replace('<Na>', '')

            elif action == f"Apply '{territory_code}' to all missing countries":
                beneficiaries_df.loc[missing_countries, 'Country'] = territory_code
                missing_countries_df['Country'] = territory_code
                edited_df = missing_countries_df

            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                if edited_df is None:
                    edited_df = missing_countries_df
                for index, row in edited_df.iterrows():
                    unique_id = row['Unique ID']
                    new_value = row['Country']
                    column_name = "Country"
                    if new_value != '':
                        if column_name == 'Country':
                            master_column_name = 'Landlord Contact Country'
                        st.session_state['beneficiaries_modified_log'].append({
                            'unique_id': unique_id,
                            'column_name': master_column_name,
                            'new_value': new_value,
                            'log_message': f"Beneficiaries: Missing Country Codes: Country amended to {new_value} | \n"
                        })
                st.session_state.beneficiaries_step = '5'
                st.rerun()
    else:
        if st.session_state.international_bank:
            st.session_state.beneficiaries_step = '7'
            st.rerun()
        else:
            st.session_state.beneficiaries_step = '8'
            st.rerun()
def flag_invalid_itl_address(beneficiaries_df):
    if 'Bank country' in beneficiaries_df.columns:
        if 'Bank country' != 'UK':
            missing_details = (beneficiaries_df[['Bank country', 'Address 1', 'City', 'County', 'Postcode']].isna() |
                               (beneficiaries_df[['Bank country', 'Address 1', 'City', 'County', 'Postcode']] == "")
                               ).any(axis=1)

            missing_details_df = beneficiaries_df[missing_details].astype(str)
            missing_details_df = missing_details_df[missing_details_df['Bank country'] != 'UK']

            if not missing_details_df.empty:
                st.session_state.beneficiaries_valid = False

                columns_to_display = ['First name', 'Last name', 'Business name', 'Address 1', 'Address 2',
                                      'Address 3', 'City', 'County', 'Postcode', 'Country', 'Bank country',
                                      'Unique ID']
                missing_details_df = missing_details_df[columns_to_display].astype(str)
                missing_details_df.insert(0, 'Delete', False)
                missing_details_df.sort_values(by='Business name', ascending=True)
                missing_details_df = missing_details_df.replace("<NA>", pd.NA)

                with st.form("Missing Details For International Beneficiary",border=False):
                    st.error("🚩Missing Details For International Beneficiary")
                    st.write('\n')

                    columns_to_disable = ['First name', 'Last name', 'Business name', 'Unique ID']

                    edited_df = st.data_editor(missing_details_df,
                                               use_container_width=True,
                                               disabled=columns_to_disable,
                                               key="missing international details")
                    st.write('\n')

                    itl_address_validation(edited_df)

                    rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

                    if rows_to_delete:
                        deleted_ids = beneficiaries_df.loc[rows_to_delete, "Unique ID"].tolist()
                        beneficiaries_df.drop(rows_to_delete, inplace=True)
                        beneficiaries_df.reset_index(drop=True, inplace=True)
                        st.session_state['beneficiaries_df'] = beneficiaries_df

                        edited_df = edited_df.drop(rows_to_delete)

                        for unique_id in deleted_ids:
                            log_entry = "Beneficiaries: Missing details for international Beneficiary: Row deleted | \n"
                            st.session_state['beneficiaries_deleted_log'].append({
                                'unique_id': unique_id,
                                'log_message': log_entry})

                    if not edited_df.equals(missing_details_df):
                        beneficiaries_df.update(edited_df)

                    st.session_state['beneficiaries_df'] = beneficiaries_df
                    st.write('\n')

                    if st.form_submit_button("Submit", use_container_width=True):
                        columns_to_check = ['Address 1', 'Address 2', 'Address 3', 'City', 'County', 'Postcode',
                                            'Country', 'Bank country']
                        logs_to_add = []
                        for column_name in columns_to_check:
                            if column_name in edited_df.columns:
                                for index, row in edited_df.iterrows():
                                    unique_id = row['Unique ID']
                                    new_value = row[column_name]
                                    old_value = missing_details_df.loc[
                                        missing_details_df['Unique ID'] == unique_id, column_name]
                                    if old_value.empty:
                                        continue
                                    old_value = old_value.values[0]

                                    if new_value != old_value:
                                        if column_name == 'Address 1':
                                            master_column_name = 'Landlord Contact Address 1'
                                        elif column_name == 'Address 2':
                                            master_column_name = 'Landlord Contact Address 2'
                                        elif column_name == 'Address 3':
                                            master_column_name = 'Landlord Contact Address 3'
                                        elif column_name == 'City':
                                            master_column_name = 'Landlord Contact City'
                                        elif column_name == 'County':
                                            master_column_name = 'Landlord Contact County'
                                        elif column_name == 'Postcode':
                                            master_column_name = 'Landlord Contact Postcode'
                                        elif column_name == 'Country':
                                            master_column_name = 'Landlord Contact Country'
                                        elif column_name == 'Bank country':
                                            master_column_name = 'Landlord Bank Country'

                                        logs_to_add.append({
                                            'unique_id': unique_id,
                                            'column_name': master_column_name,
                                            'new_value': new_value,
                                            'log_message': f"Beneficiaries: Duplicate beneficiaries with different bank account information: {column_name} updated to '{new_value}' | \n"
                                        })
                            if logs_to_add:
                                st.session_state['beneficiaries_modified_log'].extend(logs_to_add)

                            st.session_state.beneficiaries_step = '5'
                            st.rerun()

            else:
                st.session_state.beneficiaries_step = '8'
def flag_potential_whitelist(beneficiaries_df):

    beneficiaries_df = beneficiaries_df[
        beneficiaries_df['Account number'].notna() &
        (beneficiaries_df['Account number'] != 'None') &
        (beneficiaries_df['Account number'] != '<NA>') &
        (beneficiaries_df['Account number'].str.strip() != '')
        ]

    account_duplication_check = (beneficiaries_df.groupby('Account number')['Group name'].nunique().reset_index())
    duplicate_account_numbers = account_duplication_check[account_duplication_check['Group name'] >= 3]
    whitelist = beneficiaries_df[beneficiaries_df['Account number'].isin(duplicate_account_numbers['Account number'])]
    whitelist_df = whitelist

    if not whitelist_df.empty:
        st.session_state.beneficiaries_valid = False

        # whitelist_df.insert(0, 'Delete', False)
        if st.session_state.international_bank:
            columns_to_display = ['First name', 'Last name', 'Business name', 'Account name',
                                  'Sort code', 'SWIFT code', 'Account number', 'Unique ID']
        else:
            columns_to_display = ['First name', 'Last name', 'Business name', 'Account name',
                                  'Sort code', 'Account number', 'Unique ID']
        whitelist_df = whitelist_df[columns_to_display]

        # whitelist = whitelist.sort_values(by='Account number', ascending=True)
        whitelist_df = whitelist_df.replace("<NA>", pd.NA)
        whitelist_df.insert(0, 'Delete', False)

        with st.form("Potential Whitelist Required",border=False):

            st.warning("🚩Bank account number linked to three or more beneficiaries."
                       "Note: Download Dataframe for details required to whitelist"
                       "")
            st.write('\n')

            edited_df = st.data_editor(
                whitelist_df,
                use_container_width=True,
                hide_index=True,
                key="editable_beneficiary_data_editor_whitelist")


            st.write('\n')
            st.write('\n')

            # account_name_validation(edited_df)
            # swift_and_sort_validation(edited_df)
            # acc_num_validation(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                beneficiaries_df.drop(rows_to_delete, inplace=True)
                beneficiaries_df.reset_index(drop=True, inplace=True)
                st.session_state['beneficiaries_df'] = beneficiaries_df

                for unique_id in deleted_ids:
                    log_entry = "Beneficiaries: Potential Whitelist Required: Row deleted | \n"
                    st.session_state['beneficiaries_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(whitelist_df):
                beneficiaries_df.update(edited_df)

            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.write('\n')

            if st.form_submit_button("Submit / Proceed", use_container_width=True):
                columns_to_check = ['First name', 'Last name', 'Business name', 'Account name',
                                    'Sort code', 'SWIFT code', 'Account number']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = whitelist_df.loc[
                                whitelist_df['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'First name':
                                    master_column_name = 'Landlord First name'
                                if column_name == 'Last name':
                                    master_column_name = 'Landlord Last name'
                                if column_name == 'Business name':
                                    master_column_name = 'Landlord(s) Name'
                                if column_name == 'SWIFT code':
                                    master_column_name = 'Landlord Swift Code'
                                if column_name == 'Sort code':
                                    master_column_name = 'Landlord Sort Code (6 Digits No Spaces/Dashes)'
                                if column_name == 'Account number':
                                    master_column_name = '"Landlord Account Number / IBAN Number"'
                                if column_name == 'Account name':
                                    master_column_name = 'Landlord Account Name'

                                st.session_state['beneficiaries_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Beneficiaries: Potential Whitelist Required: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.beneficiaries_step = '9'
                st.rerun()
    else:
        st.session_state.beneficiaries_step = '9'
def beneficiary_notification_settings(beneficiaries_df):
    # check for cols
    for col in ['Notify text', 'Notify e-mail', 'PaymentAdvice']:
        if col not in beneficiaries_df.columns:
            beneficiaries_df[col] = pd.NA


    # Notify SMS
    sms_col = beneficiaries_df['Notify text'].astype(str).str.strip().str.upper()
    sms_mask = ~sms_col.isin(['Y', 'N'])

    # Notify Email
    email_col = beneficiaries_df['Notify e-mail'].astype(str).str.strip().str.upper()
    email_mask = ~email_col.isin(['Y', 'N'])

    # Payment Advice
    advice_col = beneficiaries_df['PaymentAdvice'].astype(str).str.strip().str.upper()
    advice_mask = ~advice_col.isin(['Y', 'N'])

    # skip if all valid
    if not sms_mask.any() and not email_mask.any() and not advice_mask.any():
        st.session_state.beneficiaries_step = '10'
        st.rerun()

    # if invalid
    with st.form("Landlord Notification Settings", border=False):
        st.write(" 🔔 Notification Settings")
        st.write('\n')

        sms = None
        email = None
        p_advice = None

        if sms_mask.any():
            sms = st.selectbox("Notify SMS (for missing/invalid only)", ["Y", "N"], key="sms_beneficiary")

        if email_mask.any():
            email = st.selectbox("Notify e-mail (for missing/invalid only)", ["Y", "N"], key="email_beneficiary")

        if advice_mask.any():
            p_advice = st.selectbox("Notify payment advice (for missing/invalid only)", ["Y", "N"], key="advice")

        st.write('\n')

        if st.form_submit_button("Submit", use_container_width=True):
            if sms is not None:
                beneficiaries_df.loc[sms_mask, 'Notify text'] = sms

            if email is not None:
                beneficiaries_df.loc[email_mask, 'Notify e-mail'] = email

            if p_advice is not None:
                beneficiaries_df.loc[advice_mask, 'PaymentAdvice'] = p_advice

            st.session_state['beneficiary_df'] = beneficiaries_df
            st.session_state.beneficiaries_step = '10'
            st.rerun()
def transform_and_download_beneficiaries(beneficiaries_df, agent_name):
    beneficiaries_df = beneficiaries_df.apply(lambda col: col.map(lambda x: None if pd.isna(x) else x))

    def add_leading_zeros(df):

        df['Sort code'] = df['Sort code'].apply(
            lambda x: str(x).zfill(6) if isinstance(x, str) and len(str(x)) < 6 and x != "" else x)

        df['Account number'] = df['Account number'].apply(
            lambda x: str(x).zfill(8) if isinstance(x, str) and len(str(x)) < 8 and x != "" else x)

        df['Phone number'] = df['Phone number'].apply(
            lambda x: str(x).zfill(8) if isinstance(x, str) and len(str(x)) < 11 and x != "" else x)

        return df

    beneficiaries_df = add_leading_zeros(beneficiaries_df)

    output = BytesIO()

    wb = Workbook()
    ws = wb.active
    ws.title = "Beneficiaries"

    for r_idx, row in enumerate(dataframe_to_rows(beneficiaries_df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            if isinstance(value, list) and not value:
                value = ""
            elif value is None:
                value = ""

            ws.cell(row=r_idx, column=c_idx, value=value)

    business_name_col = beneficiaries_df.columns.get_loc('Business name') + 2
    ws.freeze_panes = ws.cell(row=2, column=business_name_col)

    header_style = NamedStyle(name="header_style")
    header_style.font = Font(bold=True, size=12)
    header_style.alignment = Alignment(horizontal='center', vertical='center')

    for cell in ws[1]:
        cell.style = header_style

    for col_idx, column in enumerate(beneficiaries_df.columns, 1):
        max_len = max(beneficiaries_df[column].astype(str).map(len).max(), len(str(column))) + 2
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = max_len

    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()
    if 'portfolio_migration_step' in st.session_state:
        if st.session_state.portfolio_migration_step == "build_beneficiaries":
            label = "Download Beneficiaries & Continue"
    else: label = "Download Beneficiaries"

    if st.download_button(
        label=label,
        data=xlsx_data,
        file_name=f"Beneficiaries To Check And Import {agent_name}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    ):
        log_event_with_attachment(
            event_type="Build PayProp Import",
            event_data=f"Beneficiaries Downloaded",
            df_key="beneficiaries_df",
            file_type="xlsx",
            file_name=f"Beneficiaries - {st.session_state.session_id}.xlsx")

        if 'portfolio_migration_step' in st.session_state:
            if st.session_state.portfolio_migration_step == "build_beneficiaries":
                st.session_state.migration_beneficiaries_built = True
                st.rerun()
def flag_missing_account_type(beneficiaries_df):
    if 'Account type' in beneficiaries_df.columns:

        invalid_account_type = beneficiaries_df[
            beneficiaries_df['Account type'].isna() |
            (beneficiaries_df['Account type'].astype(str).str.strip().str.lower().isin(['', 'na', 'nan']) |
             ~beneficiaries_df['Account type'].isin(st.session_state['account_types']))
            ]

        if not invalid_account_type.empty:
            st.session_state.beneficiaries_valid = False

            invalid_account_type_df = invalid_account_type
            invalid_account_type_df = invalid_account_type_df.astype(str)
            invalid_account_type_df = invalid_account_type_df.replace("<NA>", pd.NA)

            invalid_account_type_df.insert(0, 'Delete', False)
            columns_to_display = ['Delete', 'First name', "Last name","Business name", 'Sort code','Account number','Account type', "Unique ID"]
            invalid_account_type_df = invalid_account_type_df[columns_to_display]

            with st.form("Invalid Account Type",border=False):
                st.error(f"""
                               🚩 **Invalid account type**
                                
                                ___
                                
                                Note: Double click the cell to view the options
                                    """)


                st.write('\n')

                edited_df = st.data_editor(
                    invalid_account_type_df,
                    use_container_width=True,
                    disabled=['First name', "Last name","Business name", 'Branch code','Account number', "Unique ID"],
                    hide_index=True,
                    column_config={"Account type": st.column_config.SelectboxColumn("Account type",
                                                                                     help="Select a valid Account type",
                                                                                     width="large",
                                                                                     options=st.session_state.account_types)},
                    key="account_type_editor")
                st.write('\n')

                account_type_validation(edited_df)

                if not edited_df.equals(invalid_account_type_df):
                    beneficiaries_df.update(edited_df)

                rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

                if rows_to_delete:
                    deleted_ids = beneficiaries_df.loc[rows_to_delete, "Unique ID"].tolist()
                    beneficiaries_df.drop(rows_to_delete, inplace=True)
                    beneficiaries_df.reset_index(drop=True, inplace=True)
                    st.session_state['beneficiaries_df'] = beneficiaries_df

                    for unique_id in deleted_ids:
                        log_entry = "Beneficiaries: Invalid Account Type: Row deleted | \n"
                        st.session_state['beneficiaries_deleted_log'].append({
                            'unique_id': unique_id,
                            'log_message': log_entry})

                beneficiaries_df = beneficiaries_df.replace('None', '')
                st.session_state['beneficiaries_df'] = beneficiaries_df
                st.write('\n')

                if st.form_submit_button("Submit", use_container_width=True):
                    for index, row in edited_df.iterrows():
                        unique_id = row['Unique ID']
                        new_value = row['Account type']
                        column_name = "Landlord Account Type"
                        st.session_state['beneficiaries_modified_log'].append({
                            'unique_id': unique_id,
                            'column_name': column_name,
                            'new_value': new_value,
                            'log_message': f"Beneficiaries: Invalid Account Type: {column_name} amended to {new_value} | \n"
                        })
                    st.session_state.beneficiaries_step = '1'
                    st.rerun()

        else:
            st.session_state.beneficiaries_step = '6'
    else:
        st.session_state.beneficiaries_step = '6'
def flag_missing_id(beneficiaries_df):
    if st.session_state.logged_in_za:
        missing_id_df = beneficiaries_df[
        beneficiaries_df['ID / reg no'].isna() |
        (beneficiaries_df['ID / reg no'].astype(str).str.strip().str.lower().isin(['', 'na', 'nan']))
        ]

        if not missing_id_df.empty:
            st.session_state.beneficiaries_valid = False

            missing_id_df.insert(0, 'Delete', False)
            columns_to_display = ['Delete', 'First name','Last name','Business name', "ID / reg no","Unique ID"]
            missing_id_df = missing_id_df[columns_to_display]

            with st.form("Missing ID / reg no", border=False):
                st.error("🚩**Missing ID / reg no**")

                st.write('\n')

                edited_df = st.data_editor(
                    missing_id_df,
                    use_container_width=True,
                    disabled=['First name','Last name','Business name', "Unique ID"],
                    hide_index=True,
                    column_config={
                        "ID / reg no": {"required": True}},
                    key="edit_missing_id")
                st.write('\n')

                id_reg_no_validation(edited_df)

                rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

                if rows_to_delete:
                    deleted_ids = beneficiaries_df.loc[rows_to_delete, "Unique ID"].tolist()
                    beneficiaries_df.drop(rows_to_delete, inplace=True)
                    st.session_state['beneficiaries_df'] = beneficiaries_df

                    for unique_id in deleted_ids:
                        log_entry = "Beneficiaries: Missing ID / reg no: Row deleted | \n"
                        st.session_state['beneficiaries_deleted_log'].append({
                            'unique_id': unique_id,
                            'log_message': log_entry})

                if not edited_df.astype(str).equals(missing_id_df.astype(str)):
                    beneficiaries_df.update(edited_df)

                st.session_state['beneficiaries_df'] = beneficiaries_df
                st.write('\n')

                if st.form_submit_button("Submit", use_container_width=True):
                    for index, row in edited_df.iterrows():
                        unique_id = row['Unique ID']
                        new_value = row['ID / reg no']
                        column_name = "ID / reg no"
                        if pd.notna(new_value):
                            st.session_state['beneficiaries_modified_log'].append({
                                'unique_id': unique_id,
                                'column_name': column_name,
                                'new_value': new_value,
                                'log_message': f"Beneficiaries: Missing ID / reg no: {column_name} updated to '{new_value}' | \n"
                            })

                    st.session_state.beneficiaries_step = '1'
                    st.rerun()
        else:
            st.session_state.beneficiaries_step = '3'
    else:
      st.session_state.beneficiaries_step = '3'
def add_beneficiary(beneficiaries_df):
    if 'beneficiaries_list' not in st.session_state:
        st.session_state['beneficiaries_list'] = []

    st.session_state['beneficiaries_df'] = beneficiaries_df
    with st.expander('➕ Create Beneficiary'):
        with st.form("Create Beneficiary", clear_on_submit=True, border=False, enter_to_submit=False):
            col1, col2, col3, col4 = st.columns(4)
            with col1:
                first = st.text_input("*First name")
                last = st.text_input("*Last name")
                business = st.text_input("*Business name")
                email = st.text_input("E-mail address")
                email_cc = st.text_input("E-mail CC")
                mobile = st.text_input("Mobile number")
                phone = st.text_input("Phone number")

            with col2:
                add_1 = st.text_input("Address 1")
                add_2 = st.text_input("Address 2")
                add_3 = st.text_input("Address 3")
                city = st.text_input("City")
                county = st.text_input("County")
                postcode = st.text_input("Postcode")
                country = st.text_input("*Country")
            with col3:
                acc_name = st.text_input("Account name")
                bank_name = st.text_input("Bank name")
                sort = st.text_input("*Sort code", max_chars=6)
                branch_name = st.text_input("Branch name")
                acc_num = st.text_input("*Account number", max_chars=8)
            with col4:
                notify_email = st.selectbox("Notify e-mail", options=["Y", "N"])
                notify_text = st.selectbox("Notify text", options=["Y", "N"])
                notify_advice = st.selectbox("PaymentAdvice", options=["Y", "N"])
                customer_reference = st.text_input("Customer reference")
                tags = st.text_input("Tags")

            if st.form_submit_button("Create Beneficiary", use_container_width=True):
                if not any([business, first, last]):
                    st.error("Mandatory fields missing.")
                    return
                if not country:
                    st.error("Invalid country.")

                    return
                if sort and len(sort) != 6:
                    st.error("Invalid sort code.")
                    return
                if acc_num and len(acc_num) != 8:
                    st.error("Invalid account number.")
                    return

                new_beneficiary = {
                    'First name': first,
                    'Last name': last,
                    'Business name': business,
                    'E-mail address': email,
                    'E-mail CC': email_cc,
                    'Mobile number': mobile,
                    'Phone number': phone,
                    'Notify e-mail': notify_email,
                    'Notify text': notify_text,
                    'PaymentAdvice': notify_advice,
                    'Address 1': add_1,
                    'Address 2': add_2,
                    'Address 3': add_3,
                    'City': city,
                    'County': county,
                    'Postcode': postcode,
                    'Country': country,
                    'Account name': acc_name,
                    'Bank name': bank_name,
                    'Sort code': sort,
                    'Branch name': branch_name,
                    'Account number': acc_num,
                    'Customer reference': customer_reference,
                    'Tags': tags
                }

                if business is not None:
                    if business not in beneficiaries_df['Business name'].values:
                        st.session_state['beneficiaries_list'].append(new_beneficiary)
                        st.success(f"Beneficiary created")
                    else:
                        st.error("Beneficiary already exists.")

                elif first + last is not None:
                    full_name = beneficiaries_df['First name'] + beneficiaries_df['Last name']
                    if first + last not in full_name.values:
                        st.session_state['beneficiaries_list'].append(new_beneficiary)
                        st.success(f"Beneficiary created")
                    else:
                        st.error("Beneficiary already exists.")

@st.fragment
def build_beneficiaries():
    st.write('\n')
    st.write('\n')

    st.session_state.beneficiaries_valid = True
    if "beneficiaries_step" not in st.session_state:
        st.session_state.beneficiaries_step = '1'
    if 'beneficiaries_deleted_log' not in st.session_state:
        st.session_state['beneficiaries_deleted_log'] = []
    if 'beneficiaries_modified_log' not in st.session_state:
        st.session_state['beneficiaries_modified_log'] = []


    master_df = st.session_state.get('master_df')
    agent_name = st.session_state['agent_name']

    if 'beneficiaries_df' not in st.session_state:

        if st.button("Build Beneficiaries Import", use_container_width=True):
            st.toast(f"🔄 Building Beneficiaries", duration=2)


            # Load df from template
            if st.session_state.logged_in_za:
                beneficiaries_df = pd.read_excel("imports/za_templates/beneficiaries.xlsx")
            else:
                beneficiaries_df = pd.read_excel("imports/uk_templates/beneficiaries.xlsx")

            beneficiaries_df['Unique ID'] = master_df["Unique ID"]

            gf.handle_status(beneficiaries_df)

            def map_data(beneficiaries_df, master_df, master_mapping):
                for master_col, beneficiaries_col in master_mapping.items():
                    if master_col in master_df.columns:
                        if beneficiaries_col in beneficiaries_df.columns:
                            try:
                                mapping = master_df.set_index("Unique ID")[master_col]
                                beneficiaries_df[beneficiaries_col] = beneficiaries_df["Unique ID"].map(mapping)
                            except KeyError:
                                pass

                return beneficiaries_df

            beneficiaries_df = map_data(beneficiaries_df, master_df, master_mapping)


            beneficiaries_df = beneficiaries_df.astype("string").replace(pd.NA, '')
            beneficiaries_df.replace('<Na>', '')

            def optional_features(beneficiaries_df):
                if not st.session_state.external_id:
                    beneficiaries_df.drop('ExternalID', axis=1, inplace=True)
                if not st.session_state.status:
                    beneficiaries_df.drop('Status', axis=1, inplace=True)
                if not st.session_state.international_bank:
                    beneficiaries_df.drop(['SWIFT code', 'Bank country'], axis=1, inplace=True)

            optional_features(beneficiaries_df)



            def account_types(beneficiaries_df):
                account_types = []
                for col in beneficiaries_df.columns:
                    for idx, value in beneficiaries_df[col].items():
                        if isinstance(value, str) and "account types" in value.lower():
                            account_types = beneficiaries_df[col].iloc[idx + 1:].dropna().unique().tolist()
                            break
                    if account_types:
                        break
                st.session_state['account_types'] = account_types

            account_types(beneficiaries_df)


            def beneficiary_status(beneficiaries_df):
                beneficiary_status = []
                for col in beneficiaries_df.columns:
                    for idx, value in beneficiaries_df[col].items():
                        if isinstance(value, str) and "status" in value.lower():
                            beneficiary_status = beneficiaries_df[col].iloc[idx + 1:].dropna().unique().tolist()
                            break
                    if beneficiary_status:
                        break
                st.session_state['beneficiary_status'] = beneficiary_status

            # beneficiary_status(beneficiaries_df)

            # Delete Row if  Name is None
            beneficiaries_df = beneficiaries_df[
                ~((beneficiaries_df['First name'].isna() | (beneficiaries_df['First name'] == '') | (
                            beneficiaries_df['First name'] is None)) &
                  (beneficiaries_df['Last name'].isna() | (beneficiaries_df['Last name'] == '') | (
                              beneficiaries_df['Last name'] is None)) &
                  (beneficiaries_df['Business name'].isna() | (beneficiaries_df['Business name'] == '') | (
                              beneficiaries_df['Business name'] is None)))]

            # Remove rows that don't have Unique ID
            beneficiaries_df = beneficiaries_df[
                beneficiaries_df['Unique ID'].notna() & (beneficiaries_df['Unique ID'].str.strip() != '')
                ]
            # beneficiaries_df = beneficiaries_df[~beneficiaries_df['Business Name'].str.contains('nan nan', na=False)]
            # beneficiaries_df = beneficiaries_df[~beneficiaries_df['Business Name'].str.contains('', na=False)]


            if 'Branch code' in beneficiaries_df.columns:
                beneficiaries_df.rename(columns={'Branch code': 'Sort code'}, inplace=True)
            if 'Province' in beneficiaries_df.columns:
                beneficiaries_df.rename(columns={'Province': 'County'}, inplace=True)
            if 'Postal code' in beneficiaries_df.columns:
                beneficiaries_df.rename(columns={'Postal code': 'Postcode'}, inplace=True)
            if 'Notify SMS' in beneficiaries_df.columns:
                beneficiaries_df.rename(columns={'Notify SMS': 'Notify text'}, inplace=True)


            beneficiaries_df['Sort code'] = beneficiaries_df['Sort code'].astype(str).str.replace(r'\.0$', '',
                                                                                                  regex=True)

            beneficiaries_df['Account number'] = beneficiaries_df['Account number'].astype(str).str.replace(r'\.0$', '',
                                                                                                  regex=True)

            gf.group_name(beneficiaries_df)

            beneficiaries_df = beneficiaries_df.drop_duplicates(
                subset=beneficiaries_df.columns.difference(["Unique ID"]).tolist(), keep='first').reset_index(drop=True)

            st.session_state['beneficiaries_df'] = beneficiaries_df
            log_event_with_attachment(
                event_type="Build PayProp Import",
                event_data=f"Beneficiaries Built",
                df_key="beneficiaries_df",
                file_type="xlsx",
                file_name=f"Beneficiaries Original - {st.session_state.session_id}.xlsx"
            )


            st.rerun()

    if "beneficiaries_df" in st.session_state:
        beneficiaries_df = st.session_state.beneficiaries_df

        if st.session_state.beneficiaries_step == '1':
            # beneficiaries_df = beneficiaries_df.drop(columns=['Missing Fields'], errors='ignore')

            invalid_email(beneficiaries_df)
        if st.session_state.beneficiaries_step == '2':
            flag_missing_id(beneficiaries_df)

        #     duplicate_beneficiaries_with_different_bank_account_information(beneficiaries_df, group_name)
        if st.session_state.beneficiaries_step == '3':
            len_name(beneficiaries_df)
        if st.session_state.beneficiaries_step == '4':
            nrl_tag(beneficiaries_df, master_df)
            duplicate_beneficiaries_with_duplicate_bank(beneficiaries_df)
        if st.session_state.beneficiaries_step == '5':
            missing_bank_details(beneficiaries_df, check_missing_fields_itl, check_missing_fields_local)
        if st.session_state.beneficiaries_step == '5.5':
            duplicate_beneficiaries_with_different_bank_account_information(beneficiaries_df)
        if st.session_state.beneficiaries_step == '5.6':
            flag_missing_account_type(beneficiaries_df)
        if st.session_state.beneficiaries_step == '6':
            flag_missing_country(beneficiaries_df)
        if st.session_state.beneficiaries_step == '7':
            flag_invalid_itl_address(beneficiaries_df)
        if st.session_state.beneficiaries_step == '8':
            flag_potential_whitelist(beneficiaries_df)
        if st.session_state.beneficiaries_step == '9':
            beneficiary_notification_settings(beneficiaries_df)
        if st.session_state.beneficiaries_step == '10':

            beneficiaries_df = beneficiaries_df.loc[:,
                               ~beneficiaries_df.columns.str.contains('^Unnamed|Unique ID|Group name|Missing Fields',
                                                                      na=False)]
            beneficiaries_df = beneficiaries_df.replace("<NA>", pd.NA)
            st.session_state['beneficiaries_df'] = beneficiaries_df
            st.session_state['master_df'] = master_df

            if beneficiaries_df.empty:
                st.error("Error: Unable to map data. Please check the uploaded master data file.")
                return
            else:
                if st.session_state.beneficiaries_valid:
                    st.success("Beneficiaries data successfully validated. Proceed to download")
                    st.write('\n')

            if "beneficiaries_deleted_log" in st.session_state and st.session_state.beneficiaries_valid:
                if 'beneficiaries_deleted_logs_processed' not in st.session_state:
                    for deleted_log in st.session_state['beneficiaries_deleted_log']:
                        unique_id = deleted_log['unique_id']
                        log_message = deleted_log['log_message']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                    st.session_state['master_df'] = master_df
                st.session_state['beneficiaries_deleted_logs_processed'] = True

            if 'beneficiaries_modified_log' in st.session_state and st.session_state.beneficiaries_valid:
                if 'beneficiaries_modified_logs_processed' not in st.session_state:
                    for modified_log in st.session_state.beneficiaries_modified_log:
                        unique_id = modified_log['unique_id']
                        log_message = modified_log['log_message']
                        column_name = modified_log['column_name']
                        new_value = modified_log['new_value']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                            master_df.loc[master_index, column_name] = new_value

                    st.session_state['master_df'] = master_df
                st.session_state['beneficiaries_modified_logs_processed'] = True

            add_beneficiary(beneficiaries_df)
            st.write('\n')

            if st.session_state.beneficiaries_list:
                st.session_state.beneficiaries_df = beneficiaries_df
                beneficiary_data = pd.DataFrame(st.session_state.beneficiaries_list)
                beneficiaries_df = pd.concat([beneficiaries_df, beneficiary_data], ignore_index=True)
                st.session_state.beneficiaries_df = beneficiaries_df
                st.session_state.beneficiaries_list = []

            transform_and_download_beneficiaries(beneficiaries_df, agent_name)
            if not 'portfolio_migration_step' in st.session_state:
                gf.download_master()

