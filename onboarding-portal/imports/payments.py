import time
from collections import Counter
import global_functions as gf
from openpyxl.styles import NamedStyle, Font, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.workbook import Workbook
import pandas as pd
import streamlit as st
from io import BytesIO
import re
from session_tracking import log_event_with_attachment


def uk_master_to_owner_payment_mapping():
    return {

        'property_details': 'Property',
        'Landlord Category': 'Category',
        'beneficiary_details': 'Beneficiary',
        'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)': 'Gross percentage',
        'Landlord fixed amount': 'Gross amount',
        'Landlord VAT?': 'VAT',
        'Landlord VAT Amount': 'VAT amount',
        'Landlord VAT Percentage': 'VAT percentage',
        'Landlord Frequency': 'Frequency',
        'Landlord Payment Day': 'Payment day',
        'Landlord From date': 'From date',
        'Landlord To date': 'To date',
        'Beneficiary Reference': 'Beneficiary reference',
        'Landlord Description': 'Description',
        'Landlord - Use money from': 'Use money from',
        'Landlord - No commission': 'No commission',
        'Landlord - No commission amount': 'No commission amount',
        'Enabled': 'Enabled',
    }
owner_master_mapping = uk_master_to_owner_payment_mapping()
def uk_master_to_commission_payment_mapping():
    return {

        'property_details': 'Property',
        'Commission Category': 'Category',
        'predefined agent': 'Beneficiary',
        'Commission/Management Percentage': 'Gross percentage',
        'Or Fixed Management Fee': 'Gross amount',
        'VAT Included?': 'VAT',
        'Commission Vat Amount': 'Vat amount',
        'Commission Vat Percentage': 'Vat percentage',
        'Commission Frequency': 'Frequency',
        'Commission Payment Day': 'Payment day',
        'Commission - From date': 'From date',
        'Commission - To date': 'To date',
        'Commission reference': 'Beneficiary reference',
        'Commission Description': 'Description',
        'Commission - Use money from': 'Use money from',
        'Commission - No commission': 'No commission',
        'Commission - No commission amount': 'No commission amount',
        'Enabled': 'Enabled',
        'Unique ID': 'Unique ID'
    }
commission_master_mapping = uk_master_to_commission_payment_mapping()

def validate_owner_data(df):
    errors = []

    def property_validation(df):
        if 'Property' in df.columns:
            df['Property'] = df['Property'].astype(str)
            for idx, value in df['Property'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Property missing.")
                else:
                    if not re.search(r'\[\s*\w+\s*\]', value):
                        errors.append(f"Error at row {idx}: Invalid property.")

                value = value.strip().title()
                value = re.sub(r'\s+', ' ', value)
                df.at[idx, 'Property'] = value

    property_validation(df)

    def name_validations(df):
        if 'Beneficiary' in df.columns:
            df['Beneficiary'] = df['Beneficiary'].astype(str)
            for idx, value in df['Beneficiary'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue
                if 'Category' in df.columns and df.loc[idx, 'Category'] == 'Property account':
                    continue

                if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Beneficiary missing.")
                else:
                    if not re.search(r'\[\s*\w+\s*\]', value):
                        errors.append(f"Error at row {idx}: Invalid Beneficiary.")

                value = value.strip().title()
                value = re.sub(r'\s+', ' ', value)
                df.at[idx, 'Beneficiary'] = value

    name_validations(df)

    def ownership_validation(df):
        if 'Property' in df.columns and 'Gross percentage' in df.columns:
            df['Gross percentage'] = pd.to_numeric(df['Gross percentage'], errors='coerce')

            gross_sum = df.groupby('Property')['Gross percentage'].transform('sum')

            if not (gross_sum == 100).all():
                invalid_properties = df[gross_sum != 100]
                for idx, row in invalid_properties.iterrows():
                    if 'Delete' in df.columns:
                        if df.loc[idx, 'Delete'] != False:
                            continue
                    errors.append(
                        f"Error at row {idx}: Payments for '{row['Property']}' do not add up to 100.")

    ownership_validation(df)

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Owner Errors"):
            st.error(f"Please fix the following validation errors:\n{error_message}")

    return errors
def validate_commission_data(df):
    errors = []

    def property_validation(df):
        if 'Property' in df.columns:
            df['Property'] = df['Property'].astype(str)
            for idx, value in df['Property'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Property missing.")
                else:
                    if not re.search(r'\[\s*\w+\s*\]', value):
                        errors.append(f"Error at row {idx}: Invalid property.")

                value = value.strip().title()
                value = re.sub(r'\s+', ' ', value)
                df.at[idx, 'Property'] = value

    property_validation(df)

    def name_validations(df):
        if 'Beneficiary' in df.columns:
            df['Beneficiary'] = df['Beneficiary'].astype(str)
            for idx, value in df['Beneficiary'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue
                if 'Category' in df.columns and df.loc[idx, 'Category'] == 'Property account':
                    continue

                if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Beneficiary missing.")
                else:
                    if not re.search(r'\[\s*\w+\s*\]', value):
                        errors.append(f"Error at row {idx}: Invalid Beneficiary.")

                value = value.strip().title()
                value = re.sub(r'\s+', ' ', value)
                df.at[idx, 'Beneficiary'] = value

    name_validations(df)

    def gross_amount_validation(df):
        if 'Gross amount' in df.columns and 'Gross percentage' in df.columns:
            for idx, (gross_amount, gross_percentage) in df[['Gross amount', 'Gross percentage']].iterrows():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                    if (gross_amount == 0 or pd.isna(gross_amount) or gross_amount == '' or gross_amount == '<NA>') and \
                            (gross_percentage == 0 or pd.isna(
                                gross_percentage) or gross_percentage == '' or gross_percentage == '<NA>'):
                        errors.append(
                            f"Error at row {idx}: Invalid Commission.")
                    if gross_percentage > 100:
                        errors.append(
                            f"Error at row {idx}: Invalid Commission.")

    gross_amount_validation(df)

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Commission Errors"):
            st.error(f"Please fix the following validation errors:\n{error_message}")

    return errors


def renamed_property_account(master_df):
    if 'Withhold Non-resident landlord tax?' in master_df.columns:
        if 'Property account' not in st.session_state.payment_categories:
            with st.form("\n",border=False):
                st.warning("Property account has been renamed. Please select:")
                renamed_property_account = st.selectbox("\n",options=st.session_state.payment_categories,index=None)
                st.write("\n")
                st.write("\n")
                if st.form_submit_button("Submit",use_container_width=True):
                    st.session_state.renamed_property_account = renamed_property_account
                    st.session_state.payments_step = '-1'
                    st.rerun()
    else:
        st.session_state.payments_step = '1'




def nrl_payment_rule(payments_owners_df, master_df, payment_categories, launch_date):
    if 'Withhold Non-resident landlord tax?' in master_df.columns:

        if 'Property account' not in payment_categories:
            selected_category = st.session_state.renamed_property_account
        else:
            selected_category = 'Property account'


        for idx, row in master_df.iterrows():
            if row['Withhold Non-resident landlord tax?'] == 'Y':

                new_row = {
                    'Property': row['property_details'],
                    'Category': selected_category,
                    'Beneficiary': '',
                    'Gross percentage': "20",
                    'Unique ID': row['Unique ID'],
                    'From date': launch_date,
                    'Description': f"Non-resident landlord tax for {row['Landlord(s) Name'] if pd.notna(row['Landlord(s) Name']) else ''}"
                }

                if row['Unique ID'] in payments_owners_df['Unique ID'].values:
                    existing_idx = payments_owners_df[payments_owners_df['Unique ID'] == row['Unique ID']].index[0]

                    before = payments_owners_df.iloc[:existing_idx + 1]
                    after = payments_owners_df.iloc[existing_idx + 1:]
                    new_row_df = pd.DataFrame([new_row])
                    payments_owners_df = pd.concat([before, new_row_df, after], ignore_index=True)

    return payments_owners_df


def ownership_not_equal_to_100(payments_owners_df):
    payments_owners_df['Gross percentage'] = pd.to_numeric(payments_owners_df['Gross percentage'], errors='coerce')
    gross_sum = payments_owners_df.groupby('Property')['Gross percentage'].transform('sum')
    payments_owners_df['Flagged'] = (gross_sum != 100) | (payments_owners_df['Gross percentage'] == 0) | (
        payments_owners_df['Gross percentage'].isna())
    duplicated_properties = payments_owners_df[payments_owners_df.duplicated('Property', keep=False)]
    duplicated_properties_flagged = duplicated_properties[
        duplicated_properties['Gross percentage'].isna() | (duplicated_properties['Gross percentage'] == 0)]
    payments_owners_df.loc[
        payments_owners_df['Property'].isin(duplicated_properties_flagged['Property']), 'Flagged'] = True
    flagged_rows = payments_owners_df[payments_owners_df['Flagged']]
    if not flagged_rows.empty:
        st.session_state.payments_valid = False

        #continue anyway even if not 100%
        st.warning("Some owner payments do not equal 100%")
        if st.checkbox("Continue anyway with these errors", key="override_ownership_100"):
            st.session_state.payments_step = '2'
            st.rerun()
        
        flagged_rows.insert(0, 'Delete', False)
        columns_to_display = ['Delete', 'Property', 'Beneficiary', 'Category', 'Gross percentage', 'Description','Unique ID'
                              ]
        flagged_rows = flagged_rows[columns_to_display]
        flagged_rows = flagged_rows.sort_values(by='Property', ascending=True)

        with st.form("Beneficiary Payments Do Not Add Up To 100%",border=False):
            st.error("🚩 Beneficiary Payments Do Not Add Up To 100%")
            st.write("\n")
            columns_to_disable = ['Property', 'Beneficiary', 'Category', 'Description', 'Unique ID']

            edited_df = st.data_editor(
                flagged_rows,
                use_container_width=True,
                hide_index=True,
                disabled=columns_to_disable,
                key='ownership_!=_100_editor')
            st.write("\n")

            validate_owner_data(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                payments_owners_df.drop(rows_to_delete, inplace=True)
                payments_owners_df.reset_index(drop=True, inplace=True)
                st.session_state['payments_owners_df'] = payments_owners_df

                for unique_id in deleted_ids:
                    log_entry = "Owner Payments: Ownership != 100%: Row deleted | \n"
                st.session_state['payments_deleted_log'].append({
                    'unique_id': unique_id,
                    'log_message': log_entry
                })

            if not edited_df.equals(flagged_rows):
                payments_owners_df.update(edited_df)

            st.session_state['payments_owners_df'] = payments_owners_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):
                # payments_owners_df = payments_owners_df.drop('Flagged', axis=1)

                columns_to_check = ['Gross percentage']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = flagged_rows.loc[flagged_rows['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'Gross percentage':
                                    master_column_name = 'Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'

                                st.session_state['payments_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Owner Payments: Ownership != 100%: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.payments_step = '1'
                st.rerun()

    else:
        st.session_state.payments_step = '2'
def beneficiary_reference(payments_owners_df):
    st.session_state.payments_valid = False

    agent_name = st.session_state.agent_name
    with st.form("Select Beneficiary Reference",border=False):
        st.info("Select Beneficiary Reference")

        payment_type = st.selectbox("Choose One:", ['Bulk payments', 'Individual payments'], index=1)

        if payment_type == 'Bulk payments':

            st.session_state.bulk = True
            beneficiary_reference = agent_name.partition('(')[0].strip()[:18]
            st.write(f"Beneficiary reference set to '{beneficiary_reference}'.")

            user_input = st.text_input("Enter custom bulk reference to replace Agent name", value=beneficiary_reference,
                                       max_chars=18)
            if user_input:
                payments_owners_df['Beneficiary reference'] = user_input

            payments_owners_df[
                'Beneficiary reference'] = user_input if user_input else beneficiary_reference

        elif payment_type == 'Individual payments':
            # payments_owners_df['Beneficiary reference'] = payments_owners_df['Property'].str.replace(r'\s*\[.*?\]$', '',
            #                                                                                          regex=True).str[
            #                                               :18]
            st.write(f"Beneficiary reference set to Property Name (capped to 18 characters).")

        st.write("\n")

        if st.form_submit_button("Submit", use_container_width=True):
            if payment_type == 'Bulk payments':
                st.session_state.bulk_submit_count += 1
                if st.session_state.bulk_submit_count == 1:
                    st.session_state.payments_step = '2'
                else:
                    st.session_state.payments_step = '3'
            else:
                st.session_state.payments_step = '3'

                st.session_state['payments_owners_df'] = payments_owners_df
            st.rerun()
def fixed_payment_commission(payments_commission_df, master_df, agent_predefined):
    filtered_payments_commission_df = payments_commission_df[payments_commission_df['Gross amount'].notna()]

    populated_gross_amount = filtered_payments_commission_df[filtered_payments_commission_df['Gross amount'].notna()]
    filtered_payments_commission_df['Frequency'] = filtered_payments_commission_df['Frequency'].astype('string')

    if not populated_gross_amount.empty:
        st.session_state.fixed_payments = True
        st.session_state.payments_valid = False
        filtered_payments_commission_df.loc[populated_gross_amount.index, 'Frequency'] = 'Monthly'

        mapping = master_df.set_index("Unique ID")['Rent Due Date']
        filtered_payments_commission_df.loc[populated_gross_amount.index, 'Payment day'] = \
            filtered_payments_commission_df.loc[populated_gross_amount.index, 'Unique ID'].map(mapping)

        def adjust_payment_day(day):
            new_day = day - 7
            if new_day < 1:
                new_day += 31
            return new_day

        filtered_payments_commission_df['Adjusted Payment day'] = filtered_payments_commission_df['Payment day'].apply(
            adjust_payment_day)
        filtered_payments_commission_df['Payment day'] = filtered_payments_commission_df['Adjusted Payment day']

        if 'Adjusted Payment day' in filtered_payments_commission_df.columns:
            filtered_payments_commission_df = filtered_payments_commission_df.drop(columns=['Adjusted Payment day'])

        payments_commission_df.update(filtered_payments_commission_df)

        with st.form("Check Fixed Commission Dates:",border=False):
            st.warning("""
            🚩 Check Fixed Commission Dates:

            - Payment day has been populated with the 'Rent Due Date' minus 7 calendar days
            - Frequency has been populated with 'Monthly'

            Create Ad hoc invoice below if required.

            """)
            st.write("\n")

            columns_to_display = ['Property', 'Gross percentage', 'Gross amount', 'VAT', 'Frequency', 'Payment day',
                                  'From date', 'Unique ID']
            filtered_payments_commission_df = filtered_payments_commission_df[columns_to_display]
            columns_to_disable = ["Gross percentage", "Gross amount", 'Property', 'VAT', 'Unique ID']
            edited_df = st.data_editor(filtered_payments_commission_df, use_container_width=True,
                                       disabled=columns_to_disable, hide_index=True)
            edited_df = edited_df.replace(['nan', '<NA>', pd.NA], '')
            st.write("\n")

            if not edited_df.equals(filtered_payments_commission_df):
                validate_commission_data(edited_df)
                payments_commission_df.update(edited_df)

            duplicated_rows = []
            properties_selected = set()

            for property in edited_df['Property'].unique():
                checkbox_key = f"Create Ad hoc payment instruction for {property}"
                property_name = re.sub(r'\[.*\]', '', property)
                if st.checkbox(checkbox_key):
                    selected_rows = edited_df[edited_df['Property'] == property]

                    # Add the duplicated row only once per unique property
                    duplicated_rows_for_property = selected_rows.copy()
                    duplicated_rows_for_property['Unique ID'] = duplicated_rows_for_property['Unique ID'].astype(
                        str) + '_duplicated'
                    duplicated_rows_for_property['Category'] = st.session_state.commission_category
                    duplicated_rows_for_property['Beneficiary'] = st.session_state.agent_predefined
                    duplicated_rows_for_property['Description'] = f"Management fee for {property_name}"

                    duplicated_rows_for_property['Frequency'] = 'Single'
                    duplicated_rows_for_property['From date'] = ''

                    # Append to the duplicated rows list only if it hasn't been added before
                    duplicated_rows.append(duplicated_rows_for_property)

                    # Mark this property as selected to prevent further duplicates
                    properties_selected.add(property)

            if duplicated_rows:
                duplicated_rows_df = pd.concat(duplicated_rows, ignore_index=True)
                edited_df = pd.concat([edited_df, duplicated_rows_df], ignore_index=True)
                payments_commission_df = pd.concat([payments_commission_df, duplicated_rows_df], ignore_index=True)

                for index, row in edited_df.iterrows():
                    unique_id = row['Unique ID'].split('_')[0]
                    st.session_state['payments_modified_log'].append({
                        'unique_id': unique_id,
                        'log_message': 'Commission: Fixed Commission Updates: Ad hoc payment instruction created | \n'
                    })

            st.session_state['payments_commission_df'] = payments_commission_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):

                columns_to_check = ["Payment day", "Frequency", "From date"]

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]

                            if pd.isna(new_value):
                                continue

                            old_value = filtered_payments_commission_df.loc[
                                filtered_payments_commission_df['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.iloc[0]

                            if new_value != old_value:
                                if column_name == 'Payment day':
                                    master_column_name = 'Rent Due Date'
                                elif column_name == 'Frequency':
                                    master_column_name = 'Rent Frequency'
                                elif column_name == 'From date':
                                    master_column_name = 'Commission From Date'
                                else:
                                    continue

                                st.session_state['payments_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Commission: Fixed Commission Updates: {column_name} updated to '{new_value}' | \n"
                                })
                payments_commission_df['Payment day'] = payments_commission_df['Payment day'].apply(
                    lambda x: int(x) if pd.notna(x) and x == int(x) else x)
                st.session_state.payments_step = '4'
                st.rerun()
    else:
        st.session_state.payments_step = '4'
        st.rerun()
def missing_commission(payments_commission_df):
    allow_zero_commission = st.checkbox('Allow 0% commission (no management fee)')

    if allow_zero_commission:
        missing_commission = payments_commission_df[
            ((payments_commission_df['Gross percentage'].isna()) |
            (payments_commission_df['Gross percentage'] == '')) &
            ((payments_commission_df['Gross amount'].isna()) |
            (payments_commission_df['Gross amount'] == ''))
            ]
    else:
        missing_commission = payments_commission_df[
            ((payments_commission_df['Gross percentage'].isna()) |
            (payments_commission_df['Gross percentage'] == '') |
            (payments_commission_df['Gross percentage'] == 0)) &
            ((payments_commission_df['Gross amount'].isna()) |
            (payments_commission_df['Gross amount'] == '') |
            (payments_commission_df['Gross amount'] == 0))]


    payments_commission_df = payments_commission_df[
        ~((payments_commission_df['Gross percentage'] == 0) & (
                payments_commission_df['Gross amount'] == 0))]

    if not missing_commission.empty:
        st.session_state.payments_valid = False

        columns_to_display = ['Property', 'Gross percentage', 'Gross amount', "VAT", 'Unique ID']
        missing_commission = missing_commission[columns_to_display]
        missing_commission.insert(0, 'Delete', False)
        missing_commission = missing_commission.replace('', None)

        with st.form('Missing Commission Value',border=False):
            st.error('🚩 Missing Commission Value')
            st.write("\n")

            columns_to_disable = ['Property', 'Unique ID']

            edited_df = st.data_editor(missing_commission,
                                       use_container_width=True,
                                       disabled=columns_to_disable,
                                       key="editable_data_editor_missing_commission")
            st.write("\n")

            validate_commission_data(edited_df)

            if not edited_df.equals(missing_commission):
                payments_commission_df.update(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                payments_commission_df = payments_commission_df.drop(rows_to_delete)
                payments_commission_df.reset_index(drop=True, inplace=True)
                st.session_state['payments_commission_df'] = payments_commission_df

                for unique_id in deleted_ids:
                    log_entry = f"Commission: Missing commission value: Row deleted | \n"
                    st.session_state['payments_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            payments_commission_df = payments_commission_df.replace('None', '')
            st.session_state['payments_commission_df'] = payments_commission_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):
                columns_to_check = ['Gross percentage', 'Gross amount', "VAT"]

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = missing_commission.loc[
                                missing_commission['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'Gross percentage':
                                    master_column_name = 'Commission/Management Percentage'
                                if column_name == 'Gross amount':
                                    master_column_name = 'Or Fixed Management Fee'
                                if column_name == 'VAT':
                                    master_column_name = 'VAT Included?'

                                st.session_state['payments_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Commission: Missing commission value: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.payments_step = '4'
                st.rerun()

    else:
        st.session_state.payments_step = '5'
def add_payment(payments_combined_df):
    if 'payments_list' not in st.session_state:
        st.session_state['payments_list'] = []
    payment_frequencies = st.session_state.payment_frequencies
    payment_categories = st.session_state.payment_categories
    tenants_list = st.session_state.tenants_list
    launch_date = st.session_state.launch_date

    # unique_key = str(uuid.uuid4())
    st.session_state['payments_combined_df'] = payments_combined_df
    with st.expander('➕ Create Payment'):
        with st.form("Create Payment", clear_on_submit=True, border=False, enter_to_submit=False):

            col1, col2 = st.columns(2)

            with col1:

                property = st.selectbox("*Select Property",index=None, options= st.session_state.property_list)
                payment_categories = st.selectbox("*Category", index=None,options= st.session_state.payment_categories)
                beneficiary = st.selectbox("*Select Beneficiary", index=None,options= st.session_state.beneficiaries_list)
                gross_percentage = st.number_input("Gross percentage", value=None)
                gross_amount = st.number_input("Gross amount", value=None)
                vat = st.selectbox('Vat', options=["N", "Y"])
                frequency = st.selectbox("Frequency", index=None,options= st.session_state.payment_frequencies)

            with col2:

                payment_day = st.number_input("Payment Day", value=None, max_value=31)
                from_date = st.date_input("From Date", value=launch_date)
                to_date = st.date_input("To Date", value=None)
                from_date_str = from_date.strftime('%Y-%m-%d') if from_date else None
                to_date_str = to_date.strftime('%Y-%m-%d') if to_date else None
                ben_reference = st.text_input("Beneficiaries reference", max_chars=18)
                description = st.text_input("Description")
                use_money_from = st.selectbox("Use money from", index=None,options= st.session_state.tenants_list)

            if st.form_submit_button("Create Payment", use_container_width=True, ):
                if not property or not beneficiary or not payment_categories:
                    st.error("Mandatory fields missing.")
                    return

                if (gross_amount is None or gross_amount == 0) and (gross_percentage is None or gross_percentage == 0):
                    st.error("Mandatory fields missing.")
                    return

                new_payment = {
                    'Property': property,
                    'Beneficiary': beneficiary,
                    'Gross percentage': gross_percentage,
                    'Gross amount': gross_amount,
                    'VAT': vat,
                    'Category': payment_categories,
                    'Frequency': frequency,
                    'From date': from_date_str,
                    'To date': to_date_str,
                    "Beneficiaries reference": ben_reference,
                    'Payment day': payment_day,
                    'Description': description,
                    "Use money from": use_money_from
                }

                st.session_state['payments_list'].append(new_payment)
                st.success(f"Payment created for {property}")
def transform_and_download_payments(df, df_key=""):
    agent_name = st.session_state.agent_name

    df = gf.replace_empty_to_none(df)
    df = df.astype(object).where(pd.notna(df), None)

    output = BytesIO()

    wb = Workbook()
    ws = wb.active
    ws.title = "Payments"

    for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=value)

    tenant_col = df.columns.get_loc('Beneficiary') + 2
    ws.freeze_panes = ws.cell(row=2, column=tenant_col)

    header_style = NamedStyle(name="header_style")
    header_style.font = Font(bold=True, size=12)
    header_style.alignment = Alignment(horizontal='center', vertical='center')

    for cell in ws[1]:
        cell.style = header_style

    for col_idx, column in enumerate(df.columns, 1):
        max_len = max(df[column].astype(str).map(len).max(), len(column)) + 2
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = max_len

    gross_amount_col = df.columns.get_loc('Gross amount') + 1
    for row_idx in range(2, len(df) + 2):
        value = df.iloc[row_idx - 2]['Gross amount']

        if pd.notna(value):
            try:
                value = float(value)
            except (ValueError, TypeError):
                value = None
        else:
            value = None

        gross_amount_cell = ws.cell(row=row_idx, column=gross_amount_col, value=value)
        gross_amount_cell.number_format = '#,##0.00'
    if 'portfolio_migration_step' in st.session_state:
        if st.session_state.portfolio_migration_step == 'download_payments_migration':
            # Gross percentage
            gross_percentage_col = df.columns.get_loc('Gross percentage') + 1
            for row_idx in range(2, len(df) + 2):
                gross_percentage_value = df.iloc[row_idx - 2]['Gross percentage']

                if pd.notna(gross_percentage_value):
                    try:
                        gross_percentage_value = float(gross_percentage_value)
                        gross_percentage_cell = ws.cell(row=row_idx, column=gross_percentage_col)
                        gross_percentage_cell.value = gross_percentage_value
                        gross_percentage_cell.number_format = '0.00%'
                    except (ValueError, TypeError):
                        ws.cell(row=row_idx, column=gross_percentage_col, value=None)
                else:
                    ws.cell(row=row_idx, column=gross_percentage_col, value=None)

            # Vat percentage (same logic)
            vat_percentage_col = df.columns.get_loc('VAT percentage') + 1
            for row_idx in range(2, len(df) + 2):
                vat_percentage_value = df.iloc[row_idx - 2]['VAT percentage']

                if pd.notna(vat_percentage_value):
                    try:
                        vat_percentage_value = float(vat_percentage_value)
                        vat_percentage_cell = ws.cell(row=row_idx, column=vat_percentage_col)
                        vat_percentage_cell.value = vat_percentage_value
                        vat_percentage_cell.number_format = '0.00%'
                    except (ValueError, TypeError):
                        ws.cell(row=row_idx, column=vat_percentage_col, value=None)
                else:
                    ws.cell(row=row_idx, column=vat_percentage_col, value=None)


    else:
        gross_percentage_col = df.columns.get_loc('Gross percentage') + 1
        for row_idx in range(2, len(df) + 2):
            gross_percentage_value = df.iloc[row_idx - 2]['Gross percentage']

            if pd.notna(gross_percentage_value):
                try:
                    # Convert to float just in case it's a string
                    gross_percentage_value = float(gross_percentage_value)

                    gross_percentage_value *= 100
                    if gross_percentage_value > 100:
                        gross_percentage_value /= 10000

                    gross_percentage_cell = ws.cell(row=row_idx, column=gross_percentage_col)
                    gross_percentage_cell.value = gross_percentage_value
                    gross_percentage_cell.number_format = '0.00%'
                except (ValueError, TypeError):
                    # If conversion fails, leave cell blank
                    ws.cell(row=row_idx, column=gross_percentage_col, value=None)
            else:
                # Leave cell blank
                ws.cell(row=row_idx, column=gross_percentage_col, value=None)

    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()

    if st.download_button(
        label="Download Payments",
        data=xlsx_data,
        file_name=f"Payments To Check And Import {agent_name}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    ):
        if 'portfolio_migration_step' in st.session_state:
            log_event_with_attachment(
                event_type="Portfolio Migration",
                event_data="Payments Downloaded",
                df_key=df_key,
                file_type="xlsx",
                file_name=f"Payments - {st.session_state.session_id}.xlsx"
            )
            if st.session_state.portfolio_migration_step == "download_payments_migration":
                st.session_state.migration_payments_downloaded = True
                st.rerun()
        else:
            log_event_with_attachment(
                event_type="Build PayProp Import",
                event_data="Payments Downloaded",
                df_key=df_key,
                file_type="xlsx",
                file_name=f"Payments - {st.session_state.session_id}.xlsx"
            )

@st.fragment
def build_payments():
    st.write("\n")
    st.session_state.payments_valid = True
    st.session_state.owner_rules_empty = False
    if 'bulk_submit_count' not in st.session_state:
        st.session_state.bulk_submit_count = 0
    if "payments_step" not in st.session_state:
        st.session_state.payments_step = 'build'
    if 'payments_deleted_log' not in st.session_state:
        st.session_state['payments_deleted_log'] = []
    if 'payments_modified_log' not in st.session_state:
        st.session_state['payments_modified_log'] = []
    if 'agent_predefined' not in st.session_state:
        st.session_state['agent_predefined'] = None

    # load other states
    master_df = st.session_state['master_df']
    launch_date = st.session_state['launch_date']
    agent_name = st.session_state['agent_name']
    agent_predefined = st.session_state['agent_predefined']
    payments_df_map = st.session_state['payments_df'].copy()

    # payment_categories = st.session_state['payment_categories']
    if 'Landlord First Name' in master_df.columns and 'Landlord Last Name' in master_df.columns:
        if 'Landlord(s) Name' not in master_df.columns:
            master_df['Landlord(s) Name'] = pd.NA

        master_df['Landlord(s) Name'] = master_df.apply(
            lambda row: (
                (
                        (str(row['Landlord First Name']).strip() if pd.notna(
                            row['Landlord First Name']) else '') + ' ' +
                        (str(row['Landlord Last Name']).strip() if pd.notna(row['Landlord Last Name']) else '')
                ).strip()
                if pd.isna(row['Landlord(s) Name']) or str(row['Landlord(s) Name']).strip() == ''
                else row['Landlord(s) Name']
            ),
            axis=1
        )

        # master_df = master_df[~master_df['Landlord(s) Name'].str.contains('nan nan', na=False)]



    st.write("\n")



    if 'payments_owners_df' not in st.session_state and st.session_state.payments_step == 'build':

        # Copy og into owners state
        payments_owners_df = st.session_state['payments_df'].copy()
        st.session_state['payments_owners_df'] = payments_owners_df
        payments_commission_df = st.session_state['payments_df'].copy()
        st.session_state['payments_commission_df'] = payments_commission_df

        payments_df_map = payments_df_map.dropna(how='all').reset_index(drop=True)
        gf.find_payments_lists(payments_df_map)

        # Map Properties
        property_errors = []

        def find_property_details(property_name, property_list):
            property_name_clean = gf.remove_id_in_brackets(property_name).strip().lower()
            match_found = False
            for cell in property_list:
                cell_clean = gf.remove_id_in_brackets(cell).strip().lower()
                if property_name_clean == cell_clean:
                    match_found = True
                    return cell
            if not match_found:
                property_errors.append(f"{property_name}")
            return None

        # Loop through each property name from  master_df
        for property_name in master_df['Property Name']:
            find_property_details(property_name, st.session_state.property_list)
        if property_errors:
            st.warning("Properties not mapped")

            # Convert to a DataFrame with one column
            error_df = pd.DataFrame(property_errors, columns=["Unmapped Properties"])

            st.dataframe(error_df)

            st.session_state.map_errors = True
        # Add property details to master_df
        master_df['property_details'] = master_df['Property Name'].apply(
            lambda x: find_property_details(x, st.session_state.property_list) if isinstance(x,
                                                                                             str) else None)
        master_df['Log'] = master_df.apply(
            lambda row: str(row['Log']) + 'Payments: Property not mapped | \n' if pd.isna(
                row['property_details']) else str(row['Log']),
            axis=1)

        # Map Beneficiaries

        beneficiary_errors = []

        def find_beneficiary_details(beneficiary_name, beneficiary_list):
            if pd.isna(beneficiary_name) or beneficiary_name.strip().lower() == 'nan':
                return None
            beneficiary_name_clean = gf.remove_id_in_brackets(beneficiary_name).strip().lower()
            match_found = False
            for cell in beneficiary_list:
                cell_clean = gf.remove_id_in_brackets(cell).strip().lower()
                # Perform exact match
                if beneficiary_name_clean == cell_clean:
                    match_found = True
                    return cell
            if not match_found:
                beneficiary_errors.append(f"{beneficiary_name}")
            return None

        for beneficiary_name in master_df['Landlord(s) Name']:
            find_beneficiary_details(beneficiary_name, st.session_state.beneficiaries_list)
        if beneficiary_errors:
                st.warning("Beneficiaries not mapped")

                # Convert to a DataFrame with one column
                error_df = pd.DataFrame(beneficiary_errors, columns=["Unmapped Beneficiaries"])

                st.dataframe(error_df)

                st.session_state.map_errors = True

        # Add beneficiary details to master_df
        master_df['beneficiary_details'] = master_df['Landlord(s) Name'].apply(
            lambda x: find_beneficiary_details(x, st.session_state.beneficiaries_list) if isinstance(x, str) else None)

        master_df['Log'] = master_df.apply(
            lambda row: str(row['Log']) + 'Payments: Landlord not mapped | \n' if pd.isna(
                row['beneficiary_details']) else str(row['Log']),
            axis=1
        )

        # clear dfs
        payments_owners_df = payments_owners_df.iloc[0:0]
        payments_commission_df = payments_commission_df.iloc[0:0]

        # Add unique id
        payments_owners_df['Unique ID'] = master_df["Unique ID"]
        payments_commission_df['Unique ID'] = master_df["Unique ID"]

        # drop unnamed
        payments_owners_df = payments_owners_df.loc[:, ~payments_owners_df.columns.str.contains('^Unnamed')]
        payments_commission_df = payments_commission_df.loc[:, ~payments_commission_df.columns.str.contains('^Unnamed')]

        def map_owner_data(payments_owners_df, master_df, owner_master_mapping):
            for master_col, payments_col in owner_master_mapping.items():
                if master_col in master_df.columns:
                    if payments_col in payments_owners_df.columns:
                        try:
                            mapping = master_df.set_index("Unique ID")[master_col]
                            payments_owners_df[payments_col] = payments_owners_df["Unique ID"].map(mapping)
                        except KeyError:
                            pass
            return payments_owners_df

        payments_owners_df = map_owner_data(payments_owners_df, master_df, owner_master_mapping)

        def map_commission_data(payments_commission_df, master_df, commission_master_mapping):
            for master_col, commission_col in commission_master_mapping.items():
                if master_col in master_df.columns:
                    if commission_col in payments_commission_df.columns:
                        try:
                            mapping = master_df.set_index("Unique ID")[master_col]
                            payments_commission_df[commission_col] = payments_commission_df["Unique ID"].map(
                                mapping)
                        except KeyError:
                            pass

            return payments_commission_df

        payments_commission_df = map_commission_data(payments_commission_df, master_df, commission_master_mapping)

        # Drop duplicates based on all columns except 'unique_id and benef'
        payments_owners_df = payments_owners_df.drop_duplicates(
            subset=payments_owners_df.columns.difference(['Unique ID']), keep='first').reset_index(drop=True)
        payments_commission_df = payments_commission_df.drop_duplicates(
            subset=payments_commission_df.columns.difference(['Unique ID']), keep='first').reset_index(drop=True)
        #
        # #Drop rows with missing values
        payments_owners_df = payments_owners_df.dropna(subset=['Property'], how='all')
        payments_owners_df = payments_owners_df.dropna(subset=['Beneficiary'], how='all')
        payments_commission_df = payments_commission_df.dropna(subset=['Property'], how='all')
        payments_commission_df = payments_commission_df[~(
                (payments_commission_df['Gross percentage'] == 0) &
                (payments_commission_df['Gross amount'] == 0)
        )]
        # Owner Description
        if 'Landlord Description' not in master_df.columns:
            payments_owners_df['Description'].astype(object)
            for idx, row in payments_owners_df.iterrows():
                if row['Property'] is not None:
                    property_name = row['Property']
                    if isinstance(property_name, str):
                        # Remove text within square brackets [xxx] (including the brackets)
                        cleaned_property_name = re.sub(r'\[.*?\]', '', property_name).strip()

                    # Set the 'Description' for the row if there is a valid property name
                    if pd.notnull(cleaned_property_name) and cleaned_property_name != '':
                        payments_owners_df.at[idx, 'Description'] = f'Rent for {cleaned_property_name}'
        # Commission Description
        if 'Commission Description' not in master_df.columns:
            for idx, row in payments_commission_df.iterrows():
                if row['Property'] is not None:
                    property_name = row['Property']
                    if isinstance(property_name, str):
                        # Remove text within square brackets [xxx] (including the brackets)
                        cleaned_property_name = re.sub(r'\[.*?\]', '', property_name).strip()

                    # Set the 'Description' for the row if there is a valid property name
                    if pd.notnull(cleaned_property_name) and cleaned_property_name != '':
                        payments_commission_df.at[
                            idx, 'Description'] = f'Management fee for {cleaned_property_name}'
        # Owner category
        if 'Owner' not in st.session_state.payment_categories:
            st.write("The category 'Owner' has been renamed or deleted. Select new category below:")

            selected_category = st.selectbox('Please select the "owner" category:',
                                             options=st.session_state.payment_categories)
            payments_owners_df['Category'] = selected_category
        else:
            payments_owners_df['Category'] = 'Owner'
        # Commission category
        st.session_state.commission_category = 'Commission'
        if 'Commission' not in st.session_state.payment_categories:
            st.write(
                "The category 'Commission' has been renamed or deleted. Select new category below:")
            selected_category = st.selectbox('Please select the "Commission" category:',
                                             options=st.session_state.payment_categories)
            payments_commission_df['Category'] = selected_category
            st.session_state.commission_category = selected_category
        else:
            payments_commission_df['Category'] = 'Commission'


        # Add agent predefined
        payments_commission_df['Beneficiary'] = agent_predefined

        # If one is emoty then stopp
        if payments_owners_df.empty:
            st.error("Error: Unable to map data. Please check the uploaded template and master data file.")
            return

        if property_errors or beneficiary_errors:
            if st.button("Proceed To Build Payments Import", use_container_width=True):
                st.session_state.payments_step = '-2'
                st.session_state.payments_owners_df = payments_owners_df
                st.session_state.payments_commission_df = payments_commission_df
        else:
            st.session_state.payments_step = '-2'
            st.session_state.payments_owners_df = payments_owners_df
            st.session_state.payments_commission_df = payments_commission_df

    else:
        payments_owners_df = st.session_state.payments_owners_df
        payments_commission_df = st.session_state.payments_commission_df
        if st.session_state.payments_step == 'build':
            st.session_state.payments_step = '-2'

    st.session_state.payments_owners_df = payments_owners_df
    st.session_state.payments_commission_df = payments_commission_df

    log_event_with_attachment(
        event_type="Build PayProp Import",
        event_data=f"Payments Built",
        df_key="payments_commission_df",
        file_type="xlsx",
        file_name=f"Payments Original - {st.session_state.session_id}.xlsx"
    )

    if st.session_state.payments_step == '-2':
        renamed_property_account(master_df)
    if st.session_state.payments_step == '-1':
        # NRL Owner Rules
        payments_owners_df = nrl_payment_rule(payments_owners_df, master_df, st.session_state.payment_categories,
                                              launch_date)
        st.session_state.payments_step = '1'
    if st.session_state.payments_step == '1':
        ownership_not_equal_to_100(payments_owners_df)
    if st.session_state.payments_step == '2':
        beneficiary_reference(payments_owners_df)
    if st.session_state.payments_step == '3':
        fixed_payment_commission(payments_commission_df, master_df, agent_predefined)
    if st.session_state.payments_step == '4':
        missing_commission(payments_commission_df)
    if st.session_state.payments_step == '5':

        # Combine the payments_owners_df and payments_commission_df
        payments_combined_df = pd.concat([payments_owners_df, payments_commission_df], ignore_index=True)
        payments_combined_df = payments_combined_df[payments_owners_df.columns]
        payments_combined_df = payments_combined_df.loc[:,
                               ~payments_combined_df.columns.str.contains('^Unnamed|Unique ID|Flagged')]
        payments_combined_df['Gross percentage'] = pd.to_numeric(payments_combined_df['Gross percentage'],
                                                                 errors='coerce')


        gf.convert_column_to_clean_string(payments_combined_df,'Payment day')
        gf.handle_status(payments_combined_df)


        st.session_state.payments_combined_df = payments_combined_df

        payments_combined_df = st.session_state.payments_combined_df

        if st.session_state.payments_valid:
            st.success("Payments data successfully validated. Proceed to download")
        st.write("\n")
        add_payment(payments_combined_df)
        st.write("\n")

        if st.session_state.payments_list:
            payment_data = pd.DataFrame(st.session_state.payments_list)
            payments_combined_df = pd.concat([payments_combined_df, payment_data], ignore_index=True)
            # payments_commission_df['Payment day'] = payments_commission_df['Payment day'].apply(
            #     payments_commission_df = pd.concat([payments_combined_df, payment_data], ignore_index=True)
            st.session_state.payments_combined_df = payments_combined_df

        # if "portfolio_migration_step" in st.session_state:
        #     transform_and_download_payments(payments_migration, 'payments_migration')
        #
        # else:

        transform_and_download_payments(payments_combined_df, 'payments_combined_df')
        gf.download_master()

    if "payments_deleted_log" in st.session_state and st.session_state.payments_valid:
        if 'payments_deleted_log_processed' not in st.session_state:

            for deleted_log in st.session_state['payments_deleted_log']:
                unique_id = deleted_log['unique_id']
                log_message = deleted_log['log_message']
                master_index = master_df[master_df["Unique ID"] == unique_id].index
                if not master_index.empty:
                    master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
            st.session_state['master_df'] = master_df
        st.session_state['payments_deleted_log_processed'] = True

    if 'payments_modified_log' in st.session_state and st.session_state.payments_valid:
        if 'payments_modified_logs_processed' not in st.session_state:

            for modified_log in st.session_state.payments_modified_log:
                unique_id = modified_log['unique_id']
                log_message = modified_log['log_message']
                column_name = modified_log['column_name']
                new_value = modified_log['new_value']
                master_index = master_df[master_df["Unique ID"] == unique_id].index
                if not master_index.empty:
                    master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                    master_df.loc[master_index, column_name] = new_value
            st.session_state['master_df'] = master_df
    st.session_state['payments_modified_logs_processed'] = True
