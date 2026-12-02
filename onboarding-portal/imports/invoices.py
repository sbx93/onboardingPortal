
import time

from mysql.connector.errorcode import ER_LOCKING_SERVICE_WRONG_NAME
from openpyxl.styles import NamedStyle, Font, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.workbook import Workbook
import pandas as pd
import streamlit as st
from io import BytesIO
import re
import global_functions as gf
from session_tracking import log_event_with_attachment

def uk_master_to_invoices_mapping():
    return {

        'property_details': 'Property',
        'tenant_details': 'Tenant',
        'Rent Amount': 'Gross amount',
        'VAT On Rent': 'VAT',
        'VAT Amount On Rent': 'VAT amount',
        'Invoice Description': 'Description',
        'Add invoice period': 'Add invoice period',
        'Invoice type': 'Invoice type',
        'Rent Frequency': 'Frequency',
        'Next Due Date (If Not Monthly)': 'From date',
        'Tenancy End Date': 'To date',
        'Rent Due Date': 'Payment day',
        'Direct Debit': 'Direct Debit',
        'Invoices Customer Reference': 'Customer reference',
        'Invoice status': 'Status',
    }
master_mapping = uk_master_to_invoices_mapping()
def map_properties_to_master(master_df, property_list):

    property_errors = []

    def find_property_details(property_name):
        property_name_clean = gf.remove_id_in_brackets(property_name).strip().lower()
        for cell in property_list:
            cell_clean = gf.remove_id_in_brackets(cell).strip().lower()
            if property_name_clean == cell_clean:
                return cell
        property_errors.append(property_name)
        return None

    # Ensure 'Log' column exists
    if 'Log' not in master_df.columns:
        master_df['Log'] = ""

    # Add property_details column using the matching function
    master_df['property_details'] = master_df['Property Name'].apply(
        lambda x: find_property_details(x) if isinstance(x, str) else None
    )

    # Update 'Log' column for unmatched properties
    master_df['Log'] = master_df.apply(
        lambda row: f"{row['Log']}Invoices: Property not mapped | \n"
        if pd.isna(row['property_details']) else row['Log'],
        axis=1
    )

    # Display warnings and set session state if any errors
    if property_errors:
        st.warning("Properties not mapped")

        # Convert to a DataFrame with one column
        error_df = pd.DataFrame(property_errors, columns=["Unmapped Properties"])

        st.dataframe(error_df)

        st.session_state.map_errors = True

    return master_df  # optional return
def map_tenants_to_master(master_df, tenant_list):

    tenant_errors = []

    def find_tenant_details(tenant_name):
        if pd.isna(tenant_name) or str(tenant_name).strip().lower() in ['nan', 'none', '']:
            return None

        tenant_name_clean = gf.remove_id_in_brackets(tenant_name).strip().lower()

        for cell in tenant_list:
            cell_clean = gf.remove_id_in_brackets(cell).strip().lower()

            if tenant_name_clean == cell_clean:
                return cell

        tenant_errors.append(tenant_name)
        return None

    # Ensure 'Log' column exists
    if 'Log' not in master_df.columns:
        master_df['Log'] = ""

    # Apply the matching function to create tenant_details column
    master_df['tenant_details'] = master_df['Tenant(s) Name'].apply(
        lambda x: find_tenant_details(x) if isinstance(x, str) else None
    )

    # Update the Log for unmatched tenants
    master_df['Log'] = master_df.apply(
        lambda row: f"{row['Log']}Invoices: Tenant not mapped | \n"
        if pd.isna(row['tenant_details']) else row['Log'],
        axis=1
    )

    # Show errors and update session state
    if tenant_errors:
        st.warning("Tenants not mapped")

        # Convert to a DataFrame with one column
        error_df = pd.DataFrame(tenant_errors, columns=["Unmapped Tenants"])

        st.dataframe(error_df)

        st.session_state.map_errors = True


    return master_df
def map_data_to_invoices(invoices_df, master_df, master_mapping):
    for master_col, invoices_col in master_mapping.items():
        if master_col in master_df.columns:
            if invoices_col in invoices_df.columns:
                try:
                    mapping = master_df.set_index("Unique ID")[master_col]
                    invoices_df[invoices_col] = invoices_df["Unique ID"].map(mapping)
                except KeyError:
                    pass

    return invoices_df
def make_description(prop):
    if isinstance(prop, str):
        cleaned = re.sub(r'\[.*?\]', '', prop).strip()
        return f'Rent for {cleaned}' if cleaned != '' else None
    return None

# Validation error messages
def validate_data(df):
    invoice_frequencies = st.session_state.invoice_frequencies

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

    def name_validation(df):
        if 'Tenant' in df.columns:
            df['Tenant'] = df['Tenant'].astype(str)
            for idx, value in df['Tenant'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Tenant missing.")
                else:
                    if not re.search(r'\[\s*\w+\s*\]', value):
                        errors.append(f"Error at row {idx}: Invalid Tenant.")

                value = value.strip().title()
                value = re.sub(r'\s+', ' ', value)
                df.at[idx, 'Tenant'] = value

    name_validation(df)

    def gross_amount_validations(df):
        if 'Property' in df.columns and 'Gross amount' in df.columns:
            df['Gross amount'] = pd.to_numeric(df['Gross amount'], errors='coerce')

            for idx, value in df['Gross amount'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if value == '0' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Gross amount missing.")

    gross_amount_validations(df)

    def frequency_validation(df):
        if 'Frequency' in df.columns:

            for idx, value in df['Frequency'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if value not in st.session_state.invoice_frequencies:
                    errors.append(f"Error at row {idx}: Invalid Frequency.")

    frequency_validation(df)

    def payment_day_validation(df):
        if 'Payment day' in df.columns:
            df['Payment day'] = pd.to_numeric(df['Payment day'], errors='coerce')

            for idx, value in df['Payment day'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue
                if df.loc[idx, 'Frequency'] != 'Monthly':
                    continue

                if pd.isna(value) or value == 0:
                    errors.append(f"Error at row {idx}: Payment day missing.")

                if value > 31 or value == 0:
                    errors.append(f"Error at row {idx}: Invalid payment day.")

    payment_day_validation(df)

    def date_validation(df):
        if 'From date' in df.columns and 'To date' in df.columns:
            for idx, _ in df.iterrows():
                from_date = pd.to_datetime(df.loc[idx, 'From date'], errors='coerce')
                to_date = pd.to_datetime(df.loc[idx, 'To date'], errors='coerce')

                if pd.isna(from_date):
                    errors.append(f"Error at row {idx}: Invalid From date entered.")

                # if pd.isna(to_date):
                #     errors.append(f"Error at row {idx}: Invalid To date entered.")

                # Check that 'From date' is before 'To date'
                if not pd.isna(from_date) and not pd.isna(to_date):
                    if from_date >= to_date:
                        errors.append(f"Error at row {idx}: From date must be before To date.")

    date_validation(df)

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩 Errors Found"):
            st.error(f"Please fix the following validation errors:\n{error_message}")

    return errors

# Function Steps
def check_duplicate_tenants(invoices_df):

    if 'dupe_tens_run' in st.session_state:
        st.session_state.invoices_step = 'missing_rent_amount'

    else:
        duplicate_tenants = invoices_df[invoices_df.duplicated(subset="Tenant", keep=False)]
        if not duplicate_tenants.empty:
            st.session_state.invoices_valid = False

            with st.form("Duplicate tenants", border=False):
                st.warning("Warning: Duplicate Tenant Names. Please allocate correct tenant ID to correct Property ")
                st.write("Note: Double click the cell to view the options")
                st.write('\n')
                edited_df = st.data_editor(
                    duplicate_tenants,
                    use_container_width=True,
                    disabled=['Property name', "Unique ID"],
                    hide_index=True,
                    column_config={"Tenant": st.column_config.SelectboxColumn("Tenant",
                                                                                     help="Select the correct Tenant",
                                                                                     width="large",
                                                                                     options=st.session_state.tenants_list)},
                    key="dupe_ten_editor")
                st.write('\n')

                if not edited_df.equals(duplicate_tenants):
                    invoices_df.update(edited_df)

                if st.form_submit_button("Submit", use_container_width=True):
                    for index, row in edited_df.iterrows():
                        unique_id = row['Unique ID']
                        new_value = row['Tenant']
                        column_name = "Tenant"
                        st.session_state['invoices_modified_log'].append({
                            'unique_id': unique_id,
                            'column_name': column_name,
                            'new_value': new_value,
                            'log_message': f"Invoices: Duplicate Tenant Mapped: {column_name} amended to {new_value} | \n"
                        })

                    st.session_state.invoices_step = 'missing_rent_amount'
                    st.session_state.dupe_tens_run = True

                    st.rerun()
        else:
            st.session_state.invoices_step = 'missing_rent_amount'
            st.rerun()


def missing_rent_amount(invoices_df):
    missing_gross_amount = invoices_df[invoices_df['Gross amount'].isna() | (invoices_df['Gross amount'] == '')]

    if not missing_gross_amount.empty:
        st.session_state.invoices_valid = False
        missing_gross_amount.insert(0, 'Delete', False)
        columns_to_display = ['Delete', 'Property', 'Tenant', 'Gross amount', 'Unique ID']
        missing_gross_amount = missing_gross_amount[columns_to_display]

        with st.form("Missing Gross amount(s)",border=False):
            st.error("🚩 Missing Gross amount(s)")
            st.write("\n")
            columns_to_disable = ['Property', 'Tenant', 'Unique ID']

            edited_df = st.data_editor(
                missing_gross_amount,
                use_container_width=True,
                hide_index=True,
                disabled=columns_to_disable,
                key="edit_gross_amount_invoices")
            st.write("\n")

            validate_data(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                invoices_df.drop(rows_to_delete, inplace=True)
                invoices_df.reset_index(drop=True, inplace=True)
                st.session_state['invoices_df'] = invoices_df

                for unique_id in deleted_ids:
                    log_entry = "Invoices: Missing Gross amount(s): Row deleted | \n"
                    st.session_state['invoices_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(missing_gross_amount):
                invoices_df.update(edited_df)

            st.session_state['invoices_df'] = invoices_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):

                columns_to_check = ['Gross amount']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = missing_gross_amount.loc[
                                missing_gross_amount['Unique ID'] == unique_id, column_name]
                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                column_name = 'Gross amount'

                                st.session_state['invoices_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': column_name,
                                    'new_value': new_value,
                                    'log_message': f"Invoices: Missing Gross amount(s): {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.invoices_step = 'missing_rent_amount'
                st.rerun()

    else:
        st.session_state.invoices_step = 'missing_frequency'
        st.rerun()

def missing_frequency(invoices_df):
    frequencies = st.session_state.invoice_frequencies

    missing_frequency = invoices_df[
        invoices_df['Frequency'].isna() |
        (invoices_df['Frequency'] == "") |
        (~invoices_df['Frequency'].isin(frequencies))
        ]

    if not missing_frequency.empty:
        st.session_state.invoices_valid = False

        missing_frequency.insert(0, 'Delete', False)
        columns_to_display = ['Delete', 'Property', 'Tenant', 'Frequency', "Payment day", "Unique ID"]
        missing_frequency = missing_frequency[columns_to_display]

        with st.form("Missing Frequency",border=False):

            st.error(f"""
                        🚩Missing Frequency:

                        ___
                                
                        Note: Double click the cell to view the options


                """)
            st.write("\n")

            columns_to_disable = ['Property', 'Tenant', "Unique ID"]

            edited_df = st.data_editor(
                missing_frequency,
                use_container_width=True,
                hide_index=True,
                disabled=columns_to_disable,
                column_config={"Frequency": st.column_config.SelectboxColumn("Frequency",
                                                                             help="Select a valid Frequency",
                                                                             width="large",
                                                                             options=st.session_state.invoice_frequencies)},

                key="edit_frequency_invoices")
            st.write("\n")

            validate_data(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                invoices_df.drop(rows_to_delete, inplace=True)
                invoices_df.reset_index(drop=True, inplace=True)
                st.session_state['invoices_df'] = invoices_df

                for unique_id in deleted_ids:
                    log_entry = "Invoices: Missing Frequency: Row deleted | \n"
                    st.session_state['invoices_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(missing_frequency):
                invoices_df.update(edited_df)

            st.session_state['invoices_df'] = invoices_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):

                columns_to_check = ['Frequency', "Payment day"]

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = missing_frequency.loc[
                                missing_frequency['Unique ID'] == unique_id, column_name]

                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'Frequency':
                                    master_column = "Rent Frequency"

                            st.session_state['invoices_modified_log'].append({
                                'unique_id': unique_id,
                                'column_name': master_column,
                                'new_value': new_value,
                                'log_message': f"Invoices: Missing Frequency: {column_name} updated to '{new_value}' | \n"
                            })
                st.session_state.invoices_step = 'missing_rent_amount'
                st.rerun()

    else:
        st.session_state.invoices_step = 'to_date_validation'
        st.rerun()
def to_date_validation(invoices_df):
    invoices_df['From date'] = pd.to_datetime(invoices_df['From date'], errors='coerce')
    invoices_df['To date'] = pd.to_datetime(invoices_df['To date'], errors='coerce')
    invoices_df['To date'] = invoices_df['To date'].dt.date
    invoices_df['From date'] = invoices_df['From date'].dt.date

    invalid_dates = invoices_df[invoices_df['To date'].notna() & (invoices_df['To date'] != '')]
    # Filter rows where 'to_date' is earlier than 'from_date'
    invalid_dates = invalid_dates[invalid_dates['To date'] < invalid_dates['From date']]

    if not invalid_dates.empty:
        st.session_state.invoices_valid = False

        # invalid_dates = invalid_dates.astype(str)
        # invalid_dates = invalid_dates.replace("nan", '')

        # invalid_dates = flagged_df.drop(columns=['Flag'])

        with st.form("Invalid End Date",border=False):
            st.error("""
                🚩 Invalid End Date
                - A valid date must be entered, cannot leave blank.
                """)
            st.write("\n")

            columns_to_disable = invalid_dates.columns.drop(['From date', 'To date'])
            edited_df = st.data_editor(invalid_dates,
                                       use_container_width=True,
                                       hide_index=True,
                                       disabled=columns_to_disable,
                                       column_config={
                                           'to_date': st.column_config.DateColumn('To Date')},
                                       key="edit_from_date")
            st.write("\n")

            validate_data(edited_df)

            if not edited_df.equals(invalid_dates):
                invoices_df.update(edited_df)
                invalid_dates.update(edited_df)

            st.session_state['invoices_df'] = invoices_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):

                columns_to_check = ['To Date', 'From date']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = invalid_dates.loc[
                                invalid_dates['Unique ID'] == unique_id, column_name]

                            if old_value.empty:
                                continue

                            old_value = old_value.values[0]

                            if new_value != old_value:

                                if column_name == 'From date':
                                    master_column = "Next Due Date (If Not Monthly)"
                                if column_name == 'To date':
                                    master_column = "Tenancy End Date"

                                st.session_state['invoices_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column,
                                    'new_value': new_value,
                                    'log_message': f"Invoices: Invalid From Date: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.invoices_step = 'missing_rent_amount'
                st.rerun()

    else:
        st.session_state.invoices_step = 'missing_payment_day'
        st.rerun()
def missing_payment_day(invoices_df):
    missing_payment_day = invoices_df[
        (invoices_df['Payment day'].isna() | (invoices_df['Payment day'] == "")) &
        (invoices_df['Frequency'] == "Monthly")
        ]

    if not missing_payment_day.empty:
        st.session_state.invoices_valid = False

        missing_payment_day.insert(0, 'Delete', False)
        columns_to_display = ['Delete', 'Property', 'Tenant', 'Payment day', 'Frequency', 'Unique ID']
        missing_payment_day = missing_payment_day[columns_to_display]

        with st.form("Missing Payment Day", border=False):
            st.error("🚩 Missing Payment Day")
            st.write("\n")

            columns_to_disable = ['Property', 'Tenant', 'Frequency', 'Unique ID']

            edited_df = st.data_editor(
                missing_payment_day,
                use_container_width=True,
                hide_index=True,
                disabled=columns_to_disable,
                key="edit_payment_day")
            st.write("\n")

            validate_data(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                invoices_df.drop(rows_to_delete, inplace=True)
                invoices_df.reset_index(drop=True, inplace=True)
                st.session_state['invoices_df'] = invoices_df

                for unique_id in deleted_ids:
                    log_entry = "Invoices: Missing Payment Day: Row deleted | \n"
                    st.session_state['invoices_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(missing_payment_day):
                invoices_df.update(edited_df)

            st.session_state['invoices_df'] = invoices_df
            st.write("\n")

            if st.form_submit_button("Submit", use_container_width=True):

                columns_to_check = ['Payment day']

                for column_name in columns_to_check:
                    if column_name in edited_df.columns:
                        for index, row in edited_df.iterrows():
                            unique_id = row['Unique ID']
                            new_value = row[column_name]
                            old_value = missing_payment_day.loc[
                                missing_payment_day['Unique ID'] == unique_id, column_name]

                            if old_value.empty:
                                continue
                            old_value = old_value.values[0]

                            if new_value != old_value:
                                if column_name == 'Payment day':
                                    master_column = "Rent Due Date"

                                st.session_state['invoices_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column,
                                    'new_value': new_value,
                                    'log_message': f"Invoices: Missing Payment Day: {column_name} updated to '{new_value}' | \n"
                                })
                st.session_state.invoices_step = 'missing_rent_amount'
                st.rerun()

    else:
        st.session_state.invoices_step = 'final_step'
        st.rerun()
def add_invoice(invoices_df):
    # invoice_types = st.session_state.invoice_types
    # invoice_frequencies = st.session_state.invoice_frequencies
    launch_date = st.session_state.launch_date

    st.session_state['invoices_df'] = invoices_df
    with st.expander('➕ Create Invoice'):
        with st.form("Create Invoice", clear_on_submit=True, border=False, enter_to_submit=False):
            col1, col2 = st.columns(2)

            with col1:
                # property_list = sorted(set(st.session_state.properties_list))
                property = st.selectbox("*Select Property", index=None, options= st.session_state.property_list)
                # tenant_list = sorted(set(st.session_state.tenant_list))
                tenant = st.selectbox("*Select Tenant", index=None,options=st.session_state.tenants_list)
                gross_amount = st.number_input("*Gross amount", value="min")
                vat = st.selectbox('Vat', options=["N", "Y"])
                description = st.text_input("Description")
                invoice_period = st.selectbox("Add invoice period", options=["N", "Y"])
                invoice_type = st.selectbox("*Category", index=None,options=st.session_state.invoice_types)
            with col2:

                frequency = st.selectbox("*Frequency", index=None,options= st.session_state.invoice_frequencies)
                from_date = st.date_input("From Date", value=launch_date)
                to_date = st.date_input("To Date", value=None)
                payment_day = st.number_input("Payment Day", value=None, max_value=31)
                direct_debit = st.selectbox("Direct Debit", options=["N", "Y"])
                cust_ref = st.text_input("Customer Reference")

                from_date_str = from_date.strftime('%Y-%m-%d') if from_date else None
                to_date_str = to_date.strftime('%Y-%m-%d') if to_date else None

            if st.form_submit_button("Create Invoice", use_container_width=True, ):
                if not property or not tenant or not invoice_type or not frequency:
                    st.error("Mandatory fields missing.")
                    return

                if gross_amount is None or gross_amount == 0:
                    st.error("Mandatory fields missing.")
                    return

                new_invoice = {
                    'Property': property,
                    'Tenant': tenant,
                    'Gross amount': gross_amount,
                    'VAT': vat,
                    'Description': description,
                    'Add invoice period': invoice_period,
                    'Invoice type': invoice_type,
                    'Frequency': frequency,
                    'From date': from_date_str,
                    'To date': to_date_str,
                    'Payment day': payment_day,
                    'Direct Debit': direct_debit,
                    'Customer reference': cust_ref
                }

                st.session_state['invoices_list'].append(new_invoice)
                # st.session_state.invoice_created = True
                st.success(f"Invoice created for {property}")
def transform_and_download_invoices(invoices_df):
    agent_name = st.session_state.agent_name
    invoices_df = invoices_df.apply(lambda col: col.astype(str) if col.dtype == 'object' else col)
    invoices_df.replace('nan', None, inplace=True)

    invoices_df = invoices_df.loc[:, ~invoices_df.columns.str.contains('^Unnamed|Unique ID|Flag')]
    invoices_df = invoices_df.apply(
        lambda x: x.astype('string') if x.name not in ['Gross amount', 'Payment day'] else x)

    invoices_df = invoices_df.replace({pd.NA: None})

    # mask = (invoices_df.isna() | (invoices_df == '')) & (invoices_df.dtypes == 'float')
    #
    # columns_with_empty_values = invoices_df.columns[mask.any()]
    #
    # for col in columns_with_empty_values:
    #     # If the column is not already of dtype 'str', change it
    #     if invoices_df[col].dtype != 'O':  # 'O' is the object dtype, typically used for strings
    #         invoices_df[col] = invoices_df[col].astype(str)
    #
    #     # Set all values in that column to None
    #     invoices_df[col] = None
    #
    # st.write(invoices_df)
    # types_df = invoices_df.applymap(type)
    # st.write(types_df)

    output = BytesIO()

    wb = Workbook()
    ws = wb.active
    ws.title = "Invoices"

    for r_idx, row in enumerate(dataframe_to_rows(invoices_df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=value)

    tenant_col = invoices_df.columns.get_loc('Tenant') + 2
    ws.freeze_panes = ws.cell(row=2, column=tenant_col)

    header_style = NamedStyle(name="header_style")
    header_style.font = Font(bold=True, size=12)
    header_style.alignment = Alignment(horizontal='center', vertical='center')

    for cell in ws[1]:
        cell.style = header_style

    for col_idx, column in enumerate(invoices_df.columns, 1):
        max_len = max(invoices_df[column].astype(str).map(len).max(), len(column)) + 2
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = max_len

    gross_amount = invoices_df.columns.get_loc(
        'Gross amount') + 1

    for row_idx in range(2, len(invoices_df) + 2):
        gross_amount_cell = ws.cell(row=row_idx, column=gross_amount)
        gross_amount_cell.number_format = '#,##0.00'

    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()

    if st.download_button(
        label="Download Invoices",
        data=xlsx_data,
        file_name=f"Invoices To Check And Import {agent_name}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True):
            log_event_with_attachment(
                event_type="Build PayProp Import",
                event_data=f"Invoices Downloaded",
                df_key="invoices_df",
                file_type="xlsx",
                file_name=f"Invoices - {st.session_state.session_id}.xlsx")
            if 'portfolio_migration_step' in st.session_state:
                if st.session_state.portfolio_migration_step == "download_invoices_migration":
                    st.session_state.migration_invoices_downloaded = True
                    st.rerun()

@st.fragment
def build_invoices():


    st.session_state.setdefault('invoices_step', 'build')
    st.session_state.setdefault('invoices_df', None)
    st.session_state.setdefault('invoices_list', [])
    st.session_state.setdefault('invoices_deleted_log', [])
    st.session_state.setdefault('invoices_modified_log', [])
    st.session_state.setdefault('migration_master_df', None)
    st.session_state.setdefault('map_errors', False)
    st.session_state.setdefault('df_empty', False)


    st.session_state.invoices_valid = True
    master_df = st.session_state['master_df']

    launch_date = st.session_state['launch_date']
    agent_name = st.session_state['agent_name']
    invoices_df_map = st.session_state.invoices_df_template.copy()
    # invoices_df = st.session_state.invoices_df_template.copy()
    invoices_df_map = invoices_df_map.dropna(how='all').reset_index(drop=True)
    gf.find_invoices_lists(invoices_df_map)



    st.write("\n")


    # Combine Individual and business names for mapping
    if 'Tenant First Name' in master_df.columns and 'Tenant Last Name' in master_df.columns:
        if 'Tenant(s) Name' not in master_df.columns:
            master_df['Tenant(s) Name'] = pd.NA

        master_df['Tenant(s) Name'] = master_df.apply(
            lambda row: (
                (
                        (str(row['Tenant First Name']).strip() if pd.notna(row['Tenant First Name']) else '') + ' ' +
                        (str(row['Tenant Last Name']).strip() if pd.notna(row['Tenant Last Name']) else '')
                ).strip()
                if pd.isna(row['Tenant(s) Name']) or str(row['Tenant(s) Name']).strip() == ''
                else row['Tenant(s) Name']
            ),
            axis=1
        )

    launch_date = st.session_state['launch_date']
    agent_name = st.session_state['agent_name']
    invoices_df_map = st.session_state.invoices_df_template.copy()
    # invoices_df = st.session_state.invoices_df_template.copy()
    invoices_df_map = invoices_df_map.dropna(how='all').reset_index(drop=True)
    gf.find_invoices_lists(invoices_df_map)


# Build Once then initialise invoices_df
    if st.session_state.invoices_df is None:




            # Use uploaded template
            invoices_df = st.session_state.invoices_df_template.copy()

            #     Find prop details, pull to master  and check for errors
            master_df = map_properties_to_master(master_df, st.session_state.property_list)

            #     Find tenant details, pull to master and check for errors
            master_df = map_tenants_to_master(master_df, st.session_state.tenants_list)

            # clear df
            invoices_df = invoices_df.iloc[0:0]

            # Add unique id
            invoices_df['Unique ID'] = master_df["Unique ID"]

            # drop unnamed
            invoices_df = invoices_df.loc[:, ~invoices_df.columns.str.contains('^Unnamed')]

            # call map data to invoices function
            invoices_df = map_data_to_invoices(invoices_df, master_df, master_mapping)

            # drop duplicates
            invoices_df = invoices_df.drop_duplicates(subset=invoices_df.columns.difference(['Unique ID']),keep='first').reset_index(drop=True)

            # Drop rows with missing prop or ten
            invoices_df = invoices_df.dropna(subset=['Property', 'Tenant'])

            # Finds rows without a desc pulled from master and and adds rent for property name without ID
            rows_without_description = invoices_df['Description'].isna() & invoices_df['Property'].notna()
            invoices_df.loc[rows_without_description, 'Description'] = invoices_df.loc[rows_without_description, 'Property'].apply(make_description).astype(str)

            # Set to string then Add invoice period = Y If not Single frequency
            invoices_df['Add invoice period'] = invoices_df['Add invoice period'].astype(str)
            invoices_df.loc[invoices_df['Frequency'] != 'Single', 'Add invoice period'] = "Y"

            invoices_df.loc[invoices_df['Frequency'] != 'Single', 'Add invoice period'] = "Y"

            # Doesnt account for renamed categories
            invoices_df['Invoice type'] = 'Rent'

            # Convert from and to dates to datetime format
            invoices_df['From date'] = pd.to_datetime(invoices_df['From date'], errors='coerce')
            invoices_df['To date'] = pd.to_datetime(invoices_df['To date'], errors='coerce')

            # Removes the time
            invoices_df['To date'] = invoices_df['To date'].dt.date
            invoices_df['From date'] = invoices_df['From date'].dt.date

            # Any rows that do not have a From Date will default to the launch date set by user
            invoices_df.loc[invoices_df['From date'].isna(), 'From date'] = launch_date

            # Apply Active to Status Column if column in df
            gf.handle_status(invoices_df)

            # if no data was mapped then return
            if invoices_df.empty:
                st.session_state.df_empty = True
                st.error("Error: Unable to map data. Please check the uploaded template and master data file.")
                return

            # save invoices
            st.session_state.invoices_df = invoices_df

            # add to audit log and archives
            log_event_with_attachment(
                event_type="Build PayProp Import",
                event_data=f"Invoices Built",
                df_key="invoices_df",
                file_type="xlsx",
                file_name=f"Invoices Original - {st.session_state.session_id}.xlsx"
            )




            st.session_state.invoices_step = 'check_for_mapping_errors'
    # else:
    #     invoices_df = st.session_state.invoices_df

    if st.session_state.invoices_df is not None:
        invoices_df = st.session_state.invoices_df

        # Validate Steps Using Functions
        if st.session_state.invoices_step == 'check_for_mapping_errors':

            if st.session_state.map_errors:

                if st.button("Proceed to build Invoices", use_container_width=True):

                    st.session_state.invoices_step = 'check_duplicate_tenants'
                    st.rerun()

            else:

                st.session_state.invoices_step = 'check_duplicate_tenants'
                st.rerun()



        if st.session_state.invoices_step == 'check_duplicate_tenants':
            check_duplicate_tenants(invoices_df)
        elif st.session_state.invoices_step == 'missing_rent_amount':
            invoices_df = st.session_state.invoices_df
            missing_rent_amount(invoices_df)
        elif st.session_state.invoices_step == 'missing_frequency':
            missing_frequency(invoices_df)
        elif st.session_state.invoices_step == 'to_date_validation':
            to_date_validation(invoices_df)
        elif st.session_state.invoices_step == 'missing_payment_day':
            missing_payment_day(invoices_df)
        elif st.session_state.invoices_step == 'final_step':
            if st.session_state.invoices_valid:
                st.success("Invoices data successfully validated. Proceed to download")

            st.write("\n")
            add_invoice(invoices_df)
            st.write("\n")

            if st.session_state.invoices_list:
                st.session_state.invoices_df = invoices_df
                invoice_data = pd.DataFrame(st.session_state.invoices_list)
                invoices_df = pd.concat([invoices_df, invoice_data], ignore_index=True)
                st.session_state.invoices_df = invoices_df
                st.session_state.invoices_list = []


            if "invoices_deleted_log" in st.session_state and st.session_state.invoices_valid:
                if 'invoices_deleted_log_processed' not in st.session_state:

                    for deleted_log in st.session_state['invoices_deleted_log']:
                        unique_id = deleted_log['unique_id']
                        log_message = deleted_log['log_message']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(
                                master_df.loc[master_index, "Log"]) + log_message
                    st.session_state['master_df'] = master_df
                st.session_state['invoices_deleted_log_processed'] = True
            if 'invoices_modified_log' in st.session_state and st.session_state.invoices_valid:
                if 'invoices_modified_logs_processed' not in st.session_state:

                    for modified_log in st.session_state.invoices_modified_log:
                        unique_id = modified_log['unique_id']
                        log_message = modified_log['log_message']
                        column_name = modified_log['column_name']
                        new_value = modified_log['new_value']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(
                                master_df.loc[master_index, "Log"]) + log_message
                            master_df.loc[master_index, column_name] = new_value
                    st.session_state['master_df'] = master_df
            st.session_state['invoices_modified_logs_processed'] = True

            transform_and_download_invoices(invoices_df)
            gf.download_master()






# st.write(st.session_state.invoices_step
#         )
# build_invoices()
# st.write(st.session_state.invoices_step)



