import re
import requests
from openpyxl.utils import get_column_letter
import pandas as pd
import streamlit as st
from io import BytesIO
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.styles import NamedStyle
import global_functions as gf
from session_tracking import log_event_with_attachment

def master_to_property_mapping():
    return {
        "Agent/Branch": "Agent",
        "Property Name": "Property name",
        "Allow maintenance": "Allow maintenance",
        "Service Level": "Service level",
        "Rent Amount": "Monthly payment required",
        "Agreed Float Amount": "Prop. acc. minimum balance",
        "Hold Owner Funds": "Hold owner funds",
        "Property Approval required": "Approval required",
        "Property Listed from": "Listed from",
        "Property Listed until": "Listed until",
        "Property Comment": "Comment",
        "Property Allow payments": "Allow payments",
        "Address 1": "Address 1",
        "Address 2": "Address 2",
        "Address 3": "Address 3",
        "City": "City",
        "County": "County",
        "Postcode": "Postcode",
        "Country": "Country",
        "Property Customer Reference": "Customer reference",
        "Property Tags": "Tags",

    }

master_mapping = master_to_property_mapping()

def validate_data(df):
    errors = []

    def missing_property_name(df):
        if 'Property name' in df.columns:
            df['Property name'] = df['Property name'].astype(str)
            for idx, value in df['Property name'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if value == '0' or value == 'None' or value == '' or value == '<NA>' or pd.isna(value):
                    errors.append(f"Error at row {idx}: Property name missing.")

                value = value.strip().title()
                value = re.sub(r'\s+', ' ', value)
                df.at[idx, 'Property name'] = value
    missing_property_name(df)

    def address_validation(df):
        if 'Postcode' in df.columns and 'Address 1' in df.columns:

            df = df.astype(str)
            for idx, (postcode, address) in enumerate(zip(df['Postcode'], df['Address 1'])):
                if address == '' or address == '<NA>' or pd.isna(address):
                    continue
                if postcode == '' or postcode == '<NA>' or pd.isna(postcode):
                    errors.append(f"Error at row {idx}: Postcode is missing.")
    address_validation(df)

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

    def monthly_payment_validation(df):
        if 'Monthly payment required' in df.columns:
            # df['Monthly payment required'] = df['Monthly payment required'].astype(float)

            for idx, value in df['Monthly payment required'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue

                if pd.isna(value):
                    errors.append(f"Error at row {idx}: Monthly payment required missing.")
    monthly_payment_validation(df)

    def service_level_validation(df):
        if 'Service level' in df.columns:
            df['Service level'] = df['Service level'].astype(str)

            for idx, value in df['Service level'].items():
                if 'Delete' in df.columns:
                    if df.loc[idx, 'Delete'] != False:
                        continue
                if value == '0' or value == '' or value == 'None' or value == '<NA>' or pd.isna(value):
                    continue
                if value not in st.session_state.service_level:
                    errors.append(f"Error at row {idx}: Invalid service level '{value}'.")
    service_level_validation(df)
    if errors:
        error_message = "\n".join([f"- {error}" for error in errors])
        with st.expander("🚩Errors"):

         st.error(f"Please fix the following validation errors:\n{error_message}")

    return errors

def find_service_level(properties_df):
    service_level = []
    for col in properties_df.columns:
        for idx, value in properties_df[col].items():
            if isinstance(value, str) and "service level" in value.lower():
                service_level = properties_df[col].iloc[idx + 1:].dropna().unique().tolist()
                break
        if service_level:
            break

    st.session_state['service_level'] = service_level
def find_property_status(properties_df):
    property_status = []
    for col in properties_df.columns:
        for idx, value in properties_df[col].items():
            if isinstance(value, str) and "status" in value.lower():
                property_status = properties_df[col].iloc[idx + 1:].dropna().unique().tolist()
                break
        if property_status:
            break

    st.session_state['property_status'] = property_status
def flag_duplicate_properties(properties_df):
    duplicates = properties_df[properties_df.duplicated(subset='Property name', keep=False)]
    if not duplicates.empty:
        st.session_state.properties_valid = False

        duplicates = duplicates.loc[:, ~duplicates.isna().all()]
        duplicates.insert(0, 'Delete', False)
        duplicates = duplicates.sort_values(by='Property name', ascending=True)

        with st.form("Duplicate Properties",border=False):

            st.error("""
                        **🚩 Duplicate property with different values.**

                        """)

            option = st.radio("Choose an option:",
                              ("Select rows to delete",
                               "Delete duplicates and sum total rents",
                               "Delete duplicates - Keep first of each"), index=0,horizontal=True)


            if option == "Select rows to delete":
                columns_to_disable = duplicates.columns.drop('Delete')
                edited_df = st.data_editor(duplicates, use_container_width=True, hide_index=True,
                                           disabled=columns_to_disable,
                                           )
                rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

                if rows_to_delete:
                    deleted_ids = properties_df.loc[rows_to_delete, "Unique ID"].tolist()
                    properties_df.drop(rows_to_delete, inplace=True)
                    properties_df.reset_index(drop=True, inplace=True)
                    st.session_state['properties_df'] = properties_df

                    for unique_id in deleted_ids:
                        log_entry = f"Properties: Duplicate Properties: Row deleted | \n"
                        st.session_state['properties_deleted_log'].append({
                            'unique_id': unique_id,
                            'log_message': log_entry
                        })


            elif option == "Delete duplicates and sum total rents":
                unique_id = duplicates['Unique ID']
                duplicate_names = duplicates['Property name'].unique()
                merged_df = duplicates.groupby('Property name', as_index=False).agg(
                    {'Monthly payment required': 'sum', })
                properties_df = properties_df.merge(merged_df, on='Property name', how='left',
                                                    suffixes=('', '_merged'))
                properties_df['Monthly payment required'] = properties_df[
                    'Monthly payment required_merged'].fillna(
                    properties_df['Monthly payment required'])
                properties_df = properties_df.drop_duplicates(subset='Property name', keep='first').reset_index(
                    drop=True)

                for unique_id in unique_id:
                    log_entry = f"Properties: Duplicate Properties: Property deduplicated and total amounts summed | \n"
                    st.session_state['properties_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry
                    })

                properties_df = properties_df.drop(columns=['Monthly payment required_merged'])

            elif option == "Delete duplicates - Keep first of each":
                properties_df = properties_df.drop_duplicates(subset='Property name', keep='first').reset_index(
                    drop=True)

            st.session_state['properties_df'] = properties_df
            st.write('\n')
            if st.form_submit_button("Submit", use_container_width=True):
                st.session_state.properties_step = '1'
                st.rerun()
    else:
        st.session_state.properties_step = '3'
def flag_missing_country(properties_df):
    missing_countries = properties_df['Country'].isna() | (properties_df['Country'] == "")

    if missing_countries.any():
        properties_df['Country'] = properties_df['Country'].astype(str).replace("<NA>", "")
        st.session_state.properties_valid = False

        missing_countries_df = properties_df.loc[
            missing_countries, ["Property name", "Address 1", "Address 2", "Address 3",
                                "City", "County", "Postcode", "Country", "Unique ID"]]
        missing_countries_df = missing_countries_df.replace("<NA>", pd.NA)

        with st.form("Missing Country Codes",border=False):
            st.error("**🚩 Missing Country Codes**")
            st.write('\n')

            action = st.radio(
                "Select action:",
                options=["Add country codes", "Apply 'UK' to all missing countries"],
                index=0,horizontal=True,
                key="missing_property_country_action")

            st.write('\n')

            if action == "Add country codes":

                columns_to_disable = missing_countries_df.columns.drop('Country')

                edited_df = st.data_editor(
                    missing_countries_df,
                    use_container_width=True,
                    disabled=columns_to_disable,
                    hide_index=True,
                    key="edit_missing_property_country")

                st.write('\n')

                validate_data(edited_df)

                if not missing_countries_df.equals(edited_df):
                    properties_df.update(edited_df)


            elif action == "Apply 'UK' to all missing countries":
                properties_df.loc[missing_countries, 'Country'] = "UK"
                missing_countries_df['Country'] = "UK"
                edited_df = missing_countries_df

            st.session_state['properties_df'] = properties_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):

                for index, row in edited_df.iterrows():
                    unique_id = row['Unique ID']
                    new_value = row['Country']
                    column_name = "Country"
                    if new_value != '':
                        st.session_state['properties_modified_log'].append({
                            'unique_id': unique_id,
                            'column_name': column_name,
                            'new_value': new_value,
                            'log_message': f"Properties: Missing Country Codes: Country amended to {new_value} | \n"
                        })
                st.session_state.properties_step = '1'
                st.rerun()

    else:
        st.session_state.properties_step = '3'
def flag_missing_monthly_payment_required(properties_df):
    missing_payment = properties_df['Monthly payment required'].isna() | (
            properties_df['Monthly payment required'] == "")
    missing_payment_df = properties_df[missing_payment]

    if missing_payment.any():
        st.session_state.properties_valid = False

        missing_payment_df.insert(0, 'Delete', False)
        columns_to_display = ['Delete', 'Property name', 'Monthly payment required', "Unique ID"]
        missing_payment_df = missing_payment_df[columns_to_display]

        with st.form("Missing Monthly Payment Amounts",border=False):
            st.error("🚩**Missing Monthly Payment Amounts**")


            st.write('\n')

            edited_df = st.data_editor(
                missing_payment_df,
                use_container_width=True,
                disabled=['Property name', "Unique ID"],
                hide_index=True,
                column_config={
                    "Monthly Payment": {"required": True}},
                key="edit_missing_payment")
            st.write('\n')

            validate_data(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = properties_df.loc[rows_to_delete, "Unique ID"].tolist()
                properties_df.drop(rows_to_delete, inplace=True)
                st.session_state['properties_df'] = properties_df

                for unique_id in deleted_ids:
                    log_entry = "Properties: Missing Monthly Payment Amounts: Row deleted | \n"
                    st.session_state['properties_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry})

            if not edited_df.astype(str).equals(missing_payment_df.astype(str)):
                properties_df.update(edited_df)

            st.session_state['properties_df'] = properties_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                for index, row in edited_df.iterrows():
                    unique_id = row['Unique ID']
                    new_value = row['Monthly payment required']
                    column_name = "Rent Amount"
                    if pd.notna(new_value):
                        st.session_state['properties_modified_log'].append({
                            'unique_id': unique_id,
                            'column_name': column_name,
                            'new_value': new_value,
                            'log_message': f"Properties: Missing Monthly Payment Amounts: {column_name} updated to '{new_value}' | \n"
                        })

                st.session_state.properties_step = '1'
                st.rerun()
    else:
        st.session_state.properties_step = '4'
def flag_missing_service_level(properties_df):
    invalid_service_levels = properties_df[pd.notna(properties_df['Service level']) &
                                           ~properties_df['Service level'].isin(
                                               st.session_state['service_level']) & (
                                                   properties_df['Service level'] != '')]

    if not invalid_service_levels.empty:
        st.session_state.properties_valid = False

        invalid_service_levels_df = invalid_service_levels
        invalid_service_levels_df = invalid_service_levels_df.astype(str)
        invalid_service_levels_df = invalid_service_levels_df.replace("<NA>", pd.NA)

        invalid_service_levels_df.insert(0, 'Delete', False)
        columns_to_display = ['Delete', 'Property name', 'Service level', "Unique ID"]
        invalid_service_levels_df = invalid_service_levels_df[columns_to_display]

        with st.form("Invalid Service Level",border=False):
            st.error(f"""
                            🚩 **Invalid service level**
                            
                            ___
                            
                            Note: Double click the cell to view the options
                                """)
            st.write('\n')

            edited_df = st.data_editor(
                invalid_service_levels_df,
                use_container_width=True,
                disabled=['Property name', "Unique ID"],
                hide_index=True,
                column_config={"Service level": st.column_config.SelectboxColumn("Service level",
                                                                                 help="Select a valid Service level",
                                                                                 width="large",
                                                                                 options=st.session_state.service_level)},
                key="service_level_editor")
            st.write('\n')

            validate_data(edited_df)

            if not edited_df.equals(invalid_service_levels_df):
                properties_df.update(edited_df)

            rows_to_delete = edited_df[edited_df['Delete']].index.tolist()

            if rows_to_delete:
                deleted_ids = properties_df.loc[rows_to_delete, "Unique ID"].tolist()
                properties_df.drop(rows_to_delete, inplace=True)
                properties_df.reset_index(drop=True, inplace=True)
                st.session_state['properties_df'] = properties_df

                for unique_id in deleted_ids:
                    log_entry = "Properties: Invalid Service Level: Row deleted | \n"
                    st.session_state['properties_deleted_log'].append({
                        'unique_id': unique_id,
                        'log_message': log_entry})

            properties_df = properties_df.replace('None', '')
            st.session_state['properties_df'] = properties_df
            st.write('\n')

            if st.form_submit_button("Submit", use_container_width=True):
                for index, row in edited_df.iterrows():
                    unique_id = row['Unique ID']
                    new_value = row['Service level']
                    column_name = "Service Level"
                    st.session_state['properties_modified_log'].append({
                        'unique_id': unique_id,
                        'column_name': column_name,
                        'new_value': new_value,
                        'log_message': f"Properties: Invalid Service Level: {column_name} amended to {new_value} | \n"
                    })
                st.session_state.properties_step = '1'
                st.rerun()

    else:
        st.session_state.properties_step = '5'
def transform_and_download_properties(properties_df, agent_name):
    properties_df = properties_df.map(lambda x: None if pd.isna(x) else x)

    output = BytesIO()
    wb = Workbook()
    ws = wb.active
    ws.title = "Properties"

    for r_idx, row in enumerate(dataframe_to_rows(properties_df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=value)

    property_name_col = properties_df.columns.get_loc('Property name') + 2
    ws.freeze_panes = ws.cell(row=2, column=property_name_col)

    header_style = NamedStyle(name="header_style")
    header_style.font = Font(bold=True, size=12)
    header_style.alignment = Alignment(horizontal='center', vertical='center')

    for cell in ws[1]:
        cell.style = header_style

    for col_idx, column in enumerate(properties_df.columns, 1):
        max_len = max(properties_df[column].astype(str).map(len).max(), len(str(column))) + 2
        col_letter = get_column_letter(col_idx)
        ws.column_dimensions[col_letter].width = max_len

    monthly_payment_col_idx = properties_df.columns.get_loc('Monthly payment required') + 1
    prop_acc_min_balance_col_idx = properties_df.columns.get_loc('Prop. acc. minimum balance') + 1

    for row_idx in range(2, len(properties_df) + 2):
        ws.cell(row=row_idx, column=monthly_payment_col_idx).number_format = '#,##0.00'
        ws.cell(row=row_idx, column=prop_acc_min_balance_col_idx).number_format = '#,##0.00'

    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()
    if 'portfolio_migration_step' in st.session_state:
        if st.session_state.portfolio_migration_step == "build_properties":
            label = "Download Properties & Continue"
    else: label = "Download Properties"

    if st.download_button(
        label=label,
        data=xlsx_data,
        file_name=f"Properties To Check And Import {agent_name}.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        use_container_width=True
    ):
        log_event_with_attachment(
            event_type="Build PayProp Import",
            event_data=f"Properties Downloaded",
            df_key="properties_df",
            file_type="xlsx",
            file_name=f"Properties Validated - {st.session_state.session_id}.xlsx"
        )
        if 'portfolio_migration_step' in st.session_state:
            if st.session_state.portfolio_migration_step == "build_properties":
                st.session_state.migration_properties_built = True
                st.rerun()
def add_property(properties_df):
    if 'properties_list' not in st.session_state:
        st.session_state['properties_list'] = []

    st.session_state['properties_df'] = properties_df
    with st.expander('➕ Create Property'):
        with st.form("Create Property", clear_on_submit=True, border=False, enter_to_submit=False):
            col1, col2 = st.columns(2)

            with col1:
                property = st.text_input("Property name")
                agent = st.text_input("Agent")
                service_level = st.selectbox("Service level", index=None,options= st.session_state.service_level)
                amount = st.number_input("Monthly payment required", value="min")
                prop_acc_amount = st.number_input("Prop. acc. minimum balance", value="min")

                customer_reference = st.text_input("Customer reference")
                tags = st.text_input("Tags")
            with col2:
                add_1 = st.text_input("Address 1")
                add_2 = st.text_input("Address 2")
                add_3 = st.text_input("Address 3")
                city = st.text_input("City")
                county = st.text_input("County")
                postcode = st.text_input("Postcode")
                country = st.text_input("Country", value="UK")

            if st.form_submit_button("Create Property", use_container_width=True):
                # center_running()
                if not property:
                    st.error("Mandatory fields missing.")
                    return

                new_property = {
                    'Property name': property,
                    'Agent': agent,
                    'Service Level': service_level,
                    'Monthly payment required': amount,
                    'Prop. acc. minimum balance': prop_acc_amount,
                    'Address 1': add_1,
                    'Address 2': add_2,
                    'Address 3': add_3,
                    'City': city,
                    'County': county,
                    'Country': country,
                    'Postcode': postcode,
                    'Customer reference': customer_reference,
                    'Tags': tags,

                }

                if property not in properties_df['Property name'].values:
                    st.session_state['properties_list'].append(new_property)
                    st.success(f"Property created for {property}")

                else:
                    st.error("Property already exists.")

@st.fragment
def build_properties():
    st.write('\n')
    st.write('\n')
    st.session_state.properties_valid = True
    if "properties_step" not in st.session_state:
        st.session_state.properties_step = '1'
    if 'properties_deleted_log' not in st.session_state:
        st.session_state['properties_deleted_log'] = []
    if 'properties_modified_log' not in st.session_state:
        st.session_state['properties_modified_log'] = []


    master_df = st.session_state['master_df']
    agent_name = st.session_state['agent_name']

    if 'properties_df' not in st.session_state:

        if st.button("Build Properties Import", use_container_width=True):
            st.toast(f"🔄 Building Properties", duration=2)

            # Load df from template
            if st.session_state.logged_in_za:
                properties_df = pd.read_excel("imports/za_templates/properties.xlsx")
            else:
             properties_df = pd.read_excel("imports/uk_templates/properties.xlsx")

            properties_df['Unique ID'] = master_df['Unique ID']

            find_service_level(properties_df)
            find_property_status(properties_df)


            # drop inactive tenants without a balance when building migration file and for dropped_inactive_balance mark rent aount as 0
            # if 'portfolio_migration_step' in st.session_state:
            #     if st.session_state.portfolio_migration_step == "build_properties":
            #         master_df = master_df[master_df['inactive_flag'] != 'dropped_inactive_null']


            def map_data(properties_df, master_df, master_mapping):
                # Mapping properties based on unique IDs
                for master_col, properties_col in master_mapping.items():
                    if master_col in master_df.columns:
                        if properties_col in properties_df.columns:
                            try:
                                mapping = master_df.set_index("Unique ID")[master_col]
                                properties_df[properties_col] = properties_df["Unique ID"].map(mapping)
                            except KeyError:
                                # print(f"KeyError: {master_col} or {properties_col} not found in the DataFrames.")
                                pass

                # Convert to string type and replace empty strings with pd.NA
                properties_df = properties_df.astype("string").replace("", pd.NA)
                return properties_df

            properties_df = map_data(properties_df, master_df, master_mapping)

            # Deduplicate based on entire row excluding unique ID
            properties_df = properties_df.drop_duplicates(
                subset=properties_df.columns.difference(["Unique ID"]).tolist(),
                keep='first').reset_index(drop=True)

            properties_df = properties_df.dropna(subset=['Property name'], how='all')

            # Remove rows that don't have Unique ID
            properties_df = properties_df[
                properties_df['Unique ID'].notna() | properties_df['Unique ID'].str.strip().ne('')
                ]

            # Convert to number
            properties_df['Monthly payment required'] = pd.to_numeric(properties_df['Monthly payment required'],
                                                                      errors='coerce')
            properties_df['Prop. acc. minimum balance'] = pd.to_numeric(properties_df['Prop. acc. minimum balance'],
                                                                        errors='coerce').fillna(0.00)
            st.session_state['properties_df'] = properties_df

            ########################################################################################################################
            def optional_feature_states(properties_df):

                if not st.session_state.external_id:
                    properties_df.drop('ExternalID', axis=1, inplace=True)
                if not st.session_state.status:
                    properties_df.drop('Status', axis=1, inplace=True)
                if not st.session_state.maintenance:
                    properties_df.drop('Allow maintenance', axis=1, inplace=True)

            optional_feature_states(properties_df)


            gf.handle_status(properties_df)
            log_event_with_attachment(
                event_type="Build PayProp Import",
                event_data=f"Properties Built",
                df_key="properties_df",
                file_type="xlsx",
                file_name=f"Properties Original - {st.session_state.session_id}.xlsx"
            )

            st.rerun()
    ########################################################################################################################
    if "properties_df" in st.session_state:

        properties_df = st.session_state.properties_df

        if st.session_state.properties_step == '1':
            flag_duplicate_properties(properties_df)
        # if st.session_state.properties_step == '2':
        #     flag_missing_country(properties_df)
        if st.session_state.properties_step == '3':
            flag_missing_monthly_payment_required(properties_df)
        if st.session_state.properties_step == '4':
            flag_missing_service_level(properties_df)
        if st.session_state.properties_step == '5':

            ########################################################################################################################
            properties_df = properties_df.loc[:,
                            ~properties_df.columns.astype(str).str.contains('^Unnamed|Unique ID', na=False)]
            invalid_values = ['None', '<NA>']
            properties_df.replace(invalid_values, '', inplace=True)

            ########################################################################################################################

            if properties_df.empty:
                st.error("Error: Unable to map data. Please check the uploaded master data file.")
                return
            else:
                if st.session_state.properties_valid:
                    st.success("Properties data successfully validated. Proceed to download")
                    st.write('\n')

            if "properties_deleted_log" in st.session_state and st.session_state.properties_valid:
                if 'properties_deleted_logs_processed' not in st.session_state:

                    for deleted_log in st.session_state['properties_deleted_log']:
                        unique_id = deleted_log['unique_id']
                        log_message = deleted_log['log_message']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                            st.session_state['properties_deleted_logs_processed'] = True

            if 'properties_modified_log' in st.session_state and st.session_state.properties_valid:
                if 'properties_modified_logs_processed' not in st.session_state:

                    for modified_log in st.session_state.properties_modified_log:
                        unique_id = modified_log['unique_id']
                        log_message = modified_log['log_message']
                        column_name = modified_log['column_name']
                        new_value = modified_log['new_value']
                        master_index = master_df[master_df["Unique ID"] == unique_id].index
                        if not master_index.empty:
                            master_df.loc[master_index, "Log"] = str(master_df.loc[master_index, "Log"]) + log_message
                            master_df.loc[master_index, column_name] = new_value
                    st.session_state['master_df'] = master_df
            st.session_state['properties_modified_logs_processed'] = True
            add_property(properties_df)

            if st.session_state.properties_list:
                st.session_state.properties_df = properties_df
                property_data = pd.DataFrame(st.session_state.properties_list)
                properties_df = pd.concat([properties_df, property_data], ignore_index=True)
                st.session_state.properties_df = properties_df
                st.session_state.properties_list = []

            st.write('\n')

            transform_and_download_properties(properties_df, agent_name)
            if not 'portfolio_migration_step' in st.session_state:
                gf.download_master()


