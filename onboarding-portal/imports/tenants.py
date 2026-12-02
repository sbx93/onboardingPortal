import re
import pandas as pd
import streamlit as st
from io import BytesIO

from fontTools.subset import subset
from openpyxl.styles import NamedStyle, Font, Alignment
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.workbook import Workbook
import global_functions as gf
from session_tracking import log_event_with_attachment



def uk_master_to_tenant_mapping():
    return {
        "Tenant First Name": "First name",
        "Tenant Last Name": "Last name",
        "Tenant(s) Name": "Business name",
        "Tenant Passport no / Driving licence": "Passport no / Driving licence",
        "Tenant Date of birth": "Date of birth",
        "Tenant VAT number": "VAT number",
        "Tenant E-Mail Address": "E-mail address",
        "Additional Tenant E-Mail CC": "E-mail CC",
        "Tenant Mobile Number": "Mobile number",
        "Tenant Additional Phone Number": "Phone number",
        "Tenant Fax Number": "Fax number",
        "Notify Tenant E-mail": "Notify e-mail",
        "Notify Tenant Text": "Notify text",
        "Invoice Lead Days":"Invoice lead days",
        "Tenant Address 1 (Same as Property Address. Leave blank)": "Address 1",
        "Tenant Address 2": "Address 2",
        "Tenant Address 3": "Address 3",
        "Tenant City": "City",
        "Tenant County": "County",
        "Tenant Postcode": "Postcode",
        "Tenant Country": "Country",
        "Tenant Account name": "Account name",
        "Tenant Bank name": "Bank name",
        "Tenant Sort Code": "Sort code",
        "Tenant Account Number": "Account number",
        "Tenant Branch name": "Branch name",
        "Tenant Comment":"Comment",
        "Tenancy Status": "TenancyStatus",
        "Tenant Tags": "Tags"

    }
def za_master_to_tenant_mapping():
    return {
        "Tenant First Name": "First name",
        "Tenant Last Name": "Last name",
        "Tenant(s) Name": "Business name",
        "Tenant ID": "ID / reg no",
        "Tenant Date of birth": "Date of birth",
        "Tenant VAT number": "VAT number",
        "Tenant E-Mail Address": "E-mail address",
        "Additional Tenant E-Mail CC": "E-mail CC",
        "Tenant Mobile Number": "Mobile number",
        "Tenant Additional Phone Number": "Phone number",
        "Tenant Fax Number": "Fax number",
        "Notify Tenant E-Mail": "Notify e-mail",
        "Notify Tenant Text": "Notify text",
        "Invoice Lead Days":"Invoice lead days",
        "Tenant Address 1 (Same as Property Address. Leave blank)": "Address 1",
        "Tenant Address 2": "Address 2",
        "Tenant Address 3": "Address 3",
        "Tenant City": "City",
        "Tenant County": "County",
        "Tenant Postcode": "Postcode",
        "Tenant Country": "Country",
        "Tenant Account name": "Account name",
        "Tenant Bank name": "Bank name",
        "Tenant Sort Code": "Sort code",
        "Tenant Account Number": "Account number",
        "Tenant Account type": "Account type",
        "Tenant Branch name": "Branch name",
        "Tenant Comment":"Comment",
        "Tenancy Status": "TenancyStatus",
        "Tenant Tags": "Tags"

    }


if st.session_state.logged_in_za:
    master_mapping = za_master_to_tenant_mapping()
else:
    master_mapping = uk_master_to_tenant_mapping()


def validate_data(df):
    errors = []

    def name_validation(df):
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
                        all(value in empty for value in
                            [first_name, last_name, business_name])):
                    errors.append(
                        f"Error at row {idx}: First name, Last name, and Business name are all missing.")

                if first_name not in empty and last_name in empty:
                    errors.append(
                        f"Error at row {idx}: Last name missing.")

                if last_name not in empty and first_name in empty:
                    errors.append(
                        f"Error at row {idx}: First name missing.")

                if len(business_name) > 50:
                    errors.append(f"Error at row {idx}: Tenant name exceeds 50 characters.")


                first_name = first_name.title()
                first_name = re.sub(r'\s+', ' ', first_name)
                df.at[idx, 'First name'] = first_name

                last_name = last_name.title()
                last_name = re.sub(r'\s+', ' ', last_name)
                df.at[idx, 'Last name'] = last_name

                business_name = business_name.title()
                business_name = re.sub(r'\s+', ' ', business_name)
                df.at[idx, 'Business name'] = business_name

    name_validation(df)

    def address_validation(df):
        if 'Postcode' in df.columns and 'Address 1' in df.columns:

            df = df.astype(str)
            for idx, (postcode, address) in enumerate(zip(df['Postcode'], df['Address 1'])):
                if address == '' or address == '<NA>' or pd.isna(address):
                    continue
                if postcode == '' or postcode == '<NA>' or pd.isna(postcode):
                    errors.append(f"Error at row {idx}: Postcode is missing.")

    address_validation(df)

    def email_validation(df):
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
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if email == '0' or email == 'None' or email == '' or email == '<NA>' or pd.isna(email):
                    continue

                email_list = [e.strip().lower() for e in email.split(',')]

                invalid_emails = [e for e in email_list if not re.match(email_regex, e)]

                if invalid_emails:
                    for invalid_email in invalid_emails:
                        errors.append(f"Error at row {idx}: E-mail CC address '{invalid_email}' is not valid.")

                valid_emails = [e for e in email_list if e not in invalid_emails]
                df.at[idx, 'E-mail CC'] = ', '.join(valid_emails)

    email_validation(df)

    def country_validation(df):
        if 'Country' in df.columns:
            df['Country'] = df['Country'].astype(str)
            for idx, value in df['Country'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                # if value == '0' or value == 'None' or value == '' or value == '<NA>' or pd.isna(value):
                #     errors.append(f"Error at row {idx}: Country missing.")

                if len(value) != 2:
                    errors.append(f"Error at row {idx}: Invalid Country code.")
                value = value.strip().upper()
                df.at[idx, 'Country'] = value

    country_validation(df)

    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following validation errors:\n{error_message}")

    return errors

def transform_and_download_tenants(tenants_df, agent_name):
    output = BytesIO()

    wb = Workbook()
    ws = wb.active
    ws.title = "Tenants"

    for r_idx, row in enumerate(dataframe_to_rows(tenants_df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            if pd.isna(value):
                value = None
            ws.cell(row=r_idx, column=c_idx, value=value)

    business_name_col = tenants_df.columns.get_loc('Business name') + 2
    ws.freeze_panes = ws.cell(row=2, column=business_name_col)

    header_style = NamedStyle(name="header_style")
    header_style.font = Font(bold=True, size=12)
    header_style.alignment = Alignment(horizontal='center', vertical='center')

    for cell in ws[1]:
        cell.style = header_style

    for col_idx, column in enumerate(tenants_df.columns, 1):
        max_len = max(tenants_df[column].astype(str).map(len).max(), len(str(column))) + 2
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = max_len

    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()
    if 'portfolio_migration_step' in st.session_state:
        if st.session_state.portfolio_migration_step == "build_tenants":
            label = "Download Tenants & Continue"
    else:
        label = "Download Tenants"

    if st.download_button(
            label=label,
            data=xlsx_data,
            file_name=f"Tenants To Check And Import {agent_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True,
            key='ten_download'):

        log_event_with_attachment(
            event_type="Build PayProp Import",
            event_data=f"Tenants Downloaded",
            df_key="tenants_df",
            file_type="xlsx",
            file_name=f"Tenants - {st.session_state.session_id}.xlsx")
        if 'portfolio_migration_step' in st.session_state:
            if st.session_state.portfolio_migration_step == "build_tenants":
                st.session_state.migration_tenants_built = True
                st.rerun()


def add_tenant(tenants_df):
    if 'tenants_list' not in st.session_state:
        st.session_state['tenants_list'] = []

    st.session_state['tenants_df'] = tenants_df

    with st.expander('➕ Create Tenant'):
        with st.form("Create Tenant", clear_on_submit=True, border=False, enter_to_submit=False):
            col1, col2, col3 = st.columns(3)

            with col1:
                first = st.text_input("*First name")
                last = st.text_input("*Last name")
                business = st.text_input("*Business name")
                email = st.text_input("E-mail address")
                email_cc = st.text_input("E-mail CC")
                mobile = st.text_input("Mobile number")
                phone = st.text_input("Phone number")

            with col3:
                notify_email = st.selectbox("Notify e-mail", options=["Y", "N"])
                notify_text = st.selectbox("Notify text", options=["Y", "N"])
                invoice_lead_days = st.selectbox("Invoice lead days", options=list(range(0, 61)))
                customer_reference = st.text_input("Customer reference")
                tags = st.text_input("Tags")

            with col2:
                add_1 = st.text_input("Address 1")
                add_2 = st.text_input("Address 2")
                add_3 = st.text_input("Address 3")
                city = st.text_input("City")
                county = st.text_input("County")
                postcode = st.text_input("Postcode")
                country = st.text_input("*Country", value="UK")

            if st.form_submit_button("Create Tenant", use_container_width=True):
                if not any([business, first, last]):
                    st.error("Mandatory fields missing.")
                    return
                if not country:
                    st.error("Invalid country.")
                    return

                new_tenant = {
                    'First name': first,
                    'Last name': last,
                    'Business name': business,
                    'E-mail address': email,
                    'E-mail CC': email_cc,
                    'Mobile number': mobile,
                    'Phone number': phone,
                    'Notify e-mail': notify_email,
                    'Notify text': notify_text,
                    'Invoice lead days': invoice_lead_days,
                    'Address 1': add_1,
                    'Address 2': add_2,
                    'Address 3': add_3,
                    'City': city,
                    'County': county,
                    'Postcode': postcode,
                    'Country': country,
                    'Customer reference': customer_reference,
                    'Tags': tags
                }

                if business is not None:
                    if business not in tenants_df['Business name'].values:
                        st.session_state['tenants_list'].append(new_tenant)
                        st.success(f"Tenant created")
                    else:
                        st.error("Tenant already exists.")

                elif first + last is not None:
                    full_name = tenants_df['First name'] + tenants_df['Last name']
                    if first + last not in full_name.values:
                        st.session_state['tenants_list'].append(new_tenant)
                        st.success(f"Tenant created")
                    else:
                        st.error("Tenant already exists.")

def invalid_email(tenants_df):
    invalid_emails = tenants_df.copy()
    invalid_emails.insert(0, 'Delete', False)
    email_regex = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    invalid_rows = []
    invalid_emails['E-mail address'] = invalid_emails['E-mail address'].astype(str)
    for idx, email in invalid_emails['E-mail address'].items():
        if invalid_emails.loc[idx, 'Delete'] != False:
            continue

        if email == '0' or email == 'None' or email == '' or email == '<NA>' or pd.isna(email):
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
        st.session_state.tenants_valid = False

        columns_to_display = ['Delete', 'First name', 'Last name', 'Business name', 'E-mail address', 'E-mail CC',
                              'Unique ID']
        invalid_rows_df = invalid_rows_df[columns_to_display]
        invalid_rows_df = invalid_rows_df.fillna("")
        invalid_rows_df = invalid_rows_df.replace("<NA>", "")
        invalid_rows_df = invalid_rows_df.replace("None", "")

        with st.form("Invalid Tenant E-mail(s)",border=False):
            st.error("""
            🚩**Invalid E-mail(s).**
            """)
            st.write('\n')

            columns_to_disable = ['First name', 'Last name', 'Business name','Unique ID']

            edited_df = st.data_editor(invalid_rows_df, use_container_width=True,disabled=columns_to_disable,hide_index = True)
            edited_df = edited_df.fillna("")
            edited_df = edited_df.replace("<NA>", "")
            edited_df = edited_df.replace("None", "")
            st.write('\n')

            validate_data(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                edited_df = edited_df.drop(rows_to_delete)
                tenants_df.drop(rows_to_delete, inplace=True)
                tenants_df.reset_index(drop=True, inplace=True)
                st.session_state['tenants_df'] = tenants_df

                for unique_id in deleted_ids:
                    log_entry =  "Tenants: Invalid E-mail(s): Row deleted | \n"
                    st.session_state['tenants_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

            if not edited_df.equals(invalid_rows_df):
                tenants_df.update(edited_df)

            st.session_state['tenants_df'] = tenants_df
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
                                    master_column_name = 'Tenant E-Mail Address'
                                if column_name == 'E-mail CC':
                                    master_column_name = 'Additional Tenant E-Mail CC'

                                st.session_state['tenants_modified_log'].append({
                                    'unique_id': unique_id,
                                    'column_name': master_column_name,
                                    'new_value': new_value,
                                    'log_message': f"Tenants: Invalid E-mail(s): {column_name} updated to '{new_value}' | \n"
                                })

                st.session_state.tenants_step = '1'
                st.rerun()
    else:
     st.session_state.tenants_step = '2'
def len_name(tenants_df):
                invalid_name = tenants_df[tenants_df['Business name'].apply(lambda x: len(str(x)) > 50)]

                if not invalid_name.empty:
                    st.session_state.tenants_valid = False

                    columns_to_display = ['First name', 'Last name', 'Business name', 'Unique ID']

                    invalid_name = invalid_name[columns_to_display]
                    invalid_name = invalid_name.replace('<Na>', '')

                    invalid_name.insert(0, 'Delete', False)

                    with st.form("Invalid Tenant Name",border=False):
                        st.error("🚩 Invalid Tenant Name")
                        st.write('\n')

                        edited_df = st.data_editor(invalid_name,
                                                   use_container_width=True,
                                                   hide_index=True,
                                                   disabled=["Unique ID"],
                                                   key="invalid_tenant_name")
                        edited_df = edited_df.replace('<Na>','')
                        st.write('\n')

                        if st.checkbox("Auto Collapse Names"):
                            def shorten_names(name_string):
                                titles = r'\b(Mr|Mrs|Ms|Miss|Dr)\.?\s*'
                                name_string = re.sub(titles, '', name_string, flags=re.IGNORECASE)

                                def to_initial(name):
                                    parts = name.strip().split()
                                    if len(parts) >= 2:
                                        return f"{parts[0][0]} {parts[1]}"
                                    else:
                                        return name
                                names = name_string.split(',')
                                shortened = [to_initial(name) for name in names]
                                return ', '.join(shortened)

                            edited_df['Business name'] = edited_df['Business name'].apply(shorten_names)

                        validate_data(edited_df)

                        rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

                        if rows_to_delete:
                            deleted_ids = edited_df.loc[rows_to_delete, "Unique ID"].tolist()
                            edited_df = edited_df.drop(rows_to_delete)
                            tenants_df.drop(rows_to_delete, inplace=True)
                            tenants_df.reset_index(drop=True, inplace=True)
                            st.session_state['tenants_df'] = tenants_df

                            for unique_id in deleted_ids:
                                log_entry = "Tenants: Invalid Tenant Name: Row deleted | \n"
                                st.session_state['tenants_deleted_log'].append({
                                    'unique_id': unique_id,
                                    'log_message': log_entry
                                })

                        if not invalid_name.equals(edited_df):
                            tenants_df.update(edited_df)

                        st.session_state['tenants_df'] = tenants_df
                        st.write('\n')

                        if st.form_submit_button("Submit", use_container_width=True):
                            columns_to_check = ['First name', 'Last name', 'Business name']

                            for column_name in columns_to_check:
                                if column_name in edited_df.columns:
                                    for index, row in edited_df.iterrows():
                                        unique_id = row['Unique ID']
                                        new_value = row[column_name]
                                        old_value = invalid_name.loc[
                                            invalid_name['Unique ID'] == unique_id, column_name]
                                        if old_value.empty:
                                            continue
                                        old_value = old_value.values[0]

                                        if new_value != old_value:
                                            if column_name == 'First name':
                                                master_column_name = 'Tenant First name'
                                            if column_name == 'Last name':
                                                master_column_name = 'Tenant Last name'
                                            if column_name == 'Business name':
                                                master_column_name = 'Tenant(s) Name'

                                            st.session_state['tenants_modified_log'].append({
                                                'unique_id': unique_id,
                                                'column_name': column_name,
                                                'new_value': new_value,
                                                'log_message': f"Tenants: Invalid Tenant Name: {column_name} updated to '{new_value}' | \n"
                                            })
                                st.session_state.tenants_step = '1'
                                st.rerun()
                else:
                    st.session_state.tenants_step = '3'
def flag_missing_country(tenants_df):

                missing_countries = tenants_df['Country'].isna() | (tenants_df['Country'] == "")

                if missing_countries.any():
                    st.session_state.tenants_valid = False

                    missing_countries_df = tenants_df.loc[
                        missing_countries, ["First name", "Last name", 'Business name', 'Address 1', 'Address 2',
                                            'Address 3', 'City', 'County', 'Postcode', 'Country', 'Unique ID']].astype(str)
                    # missing_countries_df = missing_countries_df.astype(str)
                    missing_countries_df = missing_countries_df.replace("<NA>", pd.NA)

                    with st.form("Missing Tenant Country Codes",border=False):
                        st.error("🚩 Missing Country Codes")
                        st.write('\n')

                        action = st.radio(
                            "Select action:",
                            options=["Add country codes", "Apply 'UK' to all missing countries"],
                            index=0,horizontal=True,
                            key="missing_tenant_country_action")
                        st.write('\n')

                        if action == "Add country codes":
                            columns_to_disable = missing_countries_df.columns.drop('Country')

                            edited_df = st.data_editor(
                                missing_countries_df,
                                use_container_width=True,
                                disabled=columns_to_disable,

                                key="edit_missing_tenant_country")
                            st.write('\n')

                            validate_data(edited_df)

                            if not missing_countries_df.equals(edited_df):
                                tenants_df = tenants_df.replace('<Na>', '')
                                tenants_df.update(edited_df)

                        elif action == "Apply 'UK' to all missing countries":
                            tenants_df.loc[missing_countries, 'Country'] = "UK"
                            missing_countries_df['Country'] = "UK"
                            edited_df = missing_countries_df

                        st.session_state['tenants_df'] = tenants_df
                        st.write('\n')

                        if st.form_submit_button("Submit", use_container_width=True):
                            for index, row in edited_df.iterrows():
                                unique_id = row['Unique ID']
                                new_value = row['Country']
                                column_name = "Country"
                                if new_value != '':
                                    if column_name == 'Country':
                                        master_column_name = 'Tenant Country'
                                    st.session_state['tenants_modified_log'].append({
                                        'unique_id': unique_id,
                                        'column_name': master_column_name,
                                        'new_value': new_value,
                                        'log_message': f"Tenants: Missing Country Codes: Country amended to {new_value} | \n"
                                    })
                            st.session_state.tenants_step = '1'
                            st.rerun()
                else:
                    st.session_state.tenants_step = '4'


def tenant_notification_settings(tenants_df):

    # check columns exist
    for col in ['Notify text', 'Notify e-mail', 'Invoice lead days']:
        if col not in tenants_df.columns:
            tenants_df[col] = pd.NA



    # Notify text: invalid if not 'Y' or 'N'
    sms_col = tenants_df['Notify text'].astype(str).str.strip().str.upper()
    sms_mask = ~sms_col.isin(['Y', 'N'])

    # Notify e-mail: invalid if not 'Y' or 'N'
    email_col = tenants_df['Notify e-mail'].astype(str).str.strip().str.upper()
    email_mask = ~email_col.isin(['Y', 'N'])

    # Invoice lead days: invalid if not number between 1 and 60
    lead_days_numeric = pd.to_numeric(tenants_df['Invoice lead days'], errors='coerce')
    lead_days_mask = (
            lead_days_numeric.isna() |
            (~lead_days_numeric.between(1, 60))
    )

    # Skip if all valid
    if not sms_mask.any() and not email_mask.any() and not lead_days_mask.any():
        st.session_state.tenants_step = '5'
        st.rerun()


    # if not valid

    with st.form("Tenant Notification Settings", border=False):
        st.write("🔔 Notification Settings")
        st.write('\n')

        invoice_lead_days = None
        sms = None
        email = None

        if lead_days_mask.any():
            options = [str(i) for i in range(0, 61)]
            invoice_lead_days = st.selectbox("Select invoice lead days (for missing/invalid only)", options)

        if sms_mask.any():
            sms = st.selectbox("Notify SMS (for missing/invalid only)", ["Y", "N"], key="sms_tenant")

        if email_mask.any():
            email = st.selectbox("Notify e-mail (for missing/invalid only)", ["Y", "N"], key="email_tenant")

        st.write('\n')

        if st.form_submit_button("Submit", use_container_width=True):

            if sms is not None:
                tenants_df.loc[sms_mask, 'Notify text'] = sms

            if email is not None:
                tenants_df.loc[email_mask, 'Notify e-mail'] = email

            if invoice_lead_days is not None:
                tenants_df.loc[lead_days_mask, 'Invoice lead days'] = invoice_lead_days

            # Clean formatting
            gf.convert_column_to_clean_string(tenants_df, "Invoice lead days")

            st.session_state.tenants_step = '5'
            st.rerun()


@st.fragment
def build_tenants():
    st.write('\n')
    st.write('\n')

    st.session_state.tenants_valid = True
    if "tenants_step" not in st.session_state:
        st.session_state.tenants_step = '1'
    if 'tenants_deleted_log' not in st.session_state:
        st.session_state['tenants_deleted_log'] = []
    if 'tenants_modified_log' not in st.session_state:
        st.session_state['tenants_modified_log'] = []



    master_df = st.session_state['master_df']
    agent_name = st.session_state['agent_name']

    if 'tenants_df' not in st.session_state:
        if st.button("Build Tenants Import",use_container_width=True):
            st.toast(f"🔄 Building Tenants", duration=2)



            # Load df from template
            if st.session_state.logged_in_za:
                tenants_df = pd.read_excel("imports/za_templates/tenants.xlsx")
            else:
                tenants_df = pd.read_excel("imports/uk_templates/tenants.xlsx")




            tenants_df['Unique ID'] = master_df["Unique ID"]

            # drop inactive tenants without a balance when building migration file
            if 'portfolio_migration_step' in st.session_state:
                if st.session_state.portfolio_migration_step == "build_tenants":
                    master_df = master_df[master_df['inactive_flag'] != 'dropped_inactive_null']

                    property_account_tenant = {
                        "Business name": "Transfer of property account funds",
                        "Country": "UK"
                    }

                    property_account_tenant_df = pd.DataFrame([property_account_tenant])
                    tenants_df = pd.concat([tenants_df, property_account_tenant_df], ignore_index=True)

            # rename Za headers
            if 'Notify SMS' in tenants_df.columns:
                tenants_df.rename(columns={'Notify SMS': 'Notify text'}, inplace=True)
            if 'Province' in tenants_df.columns:
                tenants_df.rename(columns={'Province': 'County'}, inplace=True)
            if 'Postal code' in tenants_df.columns:
                tenants_df.rename(columns={'Postal code': 'Postcode'}, inplace=True)

            def map_data(tenants_df, master_df, master_mapping):
                for master_col, tenants_col in master_mapping.items():
                    if master_col in master_df.columns:
                        try:
                            mapping = master_df.set_index("Unique ID")[master_col]
                            tenants_df[tenants_col] = tenants_df["Unique ID"].map(mapping)
                        except KeyError:
                            pass
                return tenants_df

            tenants_df = map_data(tenants_df, master_df, master_mapping)


            tenants_df = tenants_df.astype("string").replace("", pd.NA)
            tenants_df = tenants_df.drop_duplicates(subset=tenants_df.columns.difference(["Unique ID"]).tolist(),keep='first').reset_index(drop=True)

    ########################################################################################################################
            def optional_features(tenants_df):
                if not st.session_state.external_id:
                    tenants_df.drop('ExternalID', axis=1, inplace=True)
                if not st.session_state.status:
                    tenants_df.drop('TenancyStatus', axis=1, inplace=True)
            optional_features(tenants_df)
            # gf.g_handle_status(tenants_df)

    ########################################################################################################################
            def tenant_status(tenants_df):
                tenant_status = []
                for col in tenants_df.columns:
                    for idx, value in tenants_df[col].items():
                        if isinstance(value, str) and "status" in value.lower():
                            # If 'Status' is found, get the values below it in the same column
                            tenant_status = tenants_df[col].iloc[idx + 1:].dropna().unique().tolist()
                            break
                    if tenant_status:
                        break

                st.session_state['tenant_status'] = tenant_status
            # tenant_status(tenants_df)
    ########################################################################################################################

            tenants_df = tenants_df[
                ~((tenants_df['First name'].isna() | (tenants_df['First name'] == '') | (
                            tenants_df['First name'] is None)) &
                  (tenants_df['Last name'].isna() | (tenants_df['Last name'] == '') | (
                              tenants_df['Last name'] is None)) &
                  (tenants_df['Business name'].isna() | (tenants_df['Business name'] == '') | (
                              tenants_df['Business name'] is None)))]



            # Remove rows that don't have Unique ID
            tenants_df = tenants_df[tenants_df['Unique ID'].str.strip().ne('')]

            st.session_state['tenants_df'] = tenants_df

            log_event_with_attachment(
                event_type="Build PayProp Import",
                event_data=f"Tenants Built",
                df_key="tenants_df",
                file_type="xlsx",
                file_name=f"Tenants Original - {st.session_state.session_id}.xlsx"
            )

            st.rerun()
########################################################################################################################
    if "tenants_df" in st.session_state:
        tenants_df = st.session_state.tenants_df

        if st.session_state.tenants_step == '1':
            invalid_email(tenants_df)
        if st.session_state.tenants_step == '2':
            len_name(tenants_df)
        if st.session_state.tenants_step == '3':
            flag_missing_country(tenants_df)
        if st.session_state.tenants_step == '4':
            tenant_notification_settings(tenants_df)
        if st.session_state.tenants_step == '5':


    ########################################################################################################################
            tenants_df = tenants_df.loc[:, ~tenants_df.columns.str.contains('^Unnamed|Unique ID', na=False)]
            tenants_df = tenants_df.replace("<NA>", pd.NA)
            tenants_df = tenants_df.replace("<Na>", pd.NA)
            gf.convert_column_to_clean_string(tenants_df, "Postcode")

            st.session_state['tenants_df'] = tenants_df

    ########################################################################################################################
            if tenants_df.empty:
                st.error("Error: Unable to map data. Please check the uploaded master data file.")
                return
            else:
                if st.session_state.tenants_valid:
                    st.success("Tenants data successfully validated. Proceed to download")
                    st.write('\n')

            if "tenants_deleted_log" in st.session_state and st.session_state.tenants_valid:
                        if 'tenants_deleted_logs_processed' not in st.session_state:
                            for deleted_log in st.session_state['tenants_deleted_log']:
                                unique_id = deleted_log['unique_id']
                                log_message = deleted_log['log_message']
                                master_index = master_df[master_df["Unique ID"] == unique_id].index
                                if not master_index.empty:
                                    master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                            st.session_state['master_df'] = master_df
                        st.session_state['tenants_deleted_logs_processed'] = True

            if 'tenants_modified_log' in st.session_state and st.session_state.tenants_valid:
                if 'tenants_modified_logs_processed' not in st.session_state:
                    for modified_log in st.session_state.tenants_modified_log:
                        unique_id = modified_log['unique_id']
                        log_message = modified_log['log_message']
                        column_name = modified_log['column_name']
                        new_value = modified_log['new_value']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                            master_df.loc[master_index, column_name] = new_value

                    st.session_state['master_df'] = master_df
                st.session_state['tenants_modified_logs_processed'] = True

            add_tenant(tenants_df)
            st.write('\n')

            if st.session_state.tenants_list:
                st.session_state.tenants_df = tenants_df
                tenant_data = pd.DataFrame(st.session_state.tenants_list)
                tenants_df = pd.concat([tenants_df, tenant_data], ignore_index=True)
                st.session_state.tenants_list = []

            if 'portfolio_migration_step' in st.session_state:
                if st.session_state.portfolio_migration_step == "build_tenants":
                    if 'Transfer of property account funds' not in tenants_df.astype(str).values:
                        property_account_tenant = {
                            "Business name": "Transfer of property account funds",
                            "Country": "UK"
                        }

                        property_account_tenant_df = pd.DataFrame([property_account_tenant])
                        tenants_df = pd.concat([tenants_df, property_account_tenant_df], ignore_index=True)
                        st.session_state.tenants_df = tenants_df
            transform_and_download_tenants(tenants_df,agent_name)
            if not 'portfolio_migration_step' in st.session_state:
                gf.download_master()
