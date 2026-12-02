import datetime
import time
from io import BytesIO

import numpy as np
import pandas as pd
import streamlit as st
from openpyxl.styles import PatternFill, Font, Alignment

import global_functions as gf
from imports.beneficiaries import build_beneficiaries
from imports.invoices import transform_and_download_invoices
from imports.payments import transform_and_download_payments
from imports.properties import build_properties
from imports.tenants import build_tenants
from session_tracking import log_event_with_attachment


def format_column(df, column_name):
    def process_value(val):
        if pd.isna(val) or val == '':
            return '0'  # Handle NaN and empty string as '0'
        val_str = str(val)
        if val_str.endswith('.0'):
            return val_str[:-2]  # Remove trailing '.0'
        return val_str

    df[column_name] = df[column_name].apply(process_value)
    return df

def transform_migration_master():
    master_df = st.session_state.master_df
    # master_df['Invoice End Date'] = master_df['Invoice End Date'].dt.date
    # master_df['Invoice Start Date'] = master_df['Invoice Start Date'].dt.date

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
                col_index = master_df.columns.get_loc(col) + 1
                for row in range(2, len(master_df) + 2):
                    worksheet.cell(row=row, column=col_index).fill = light_green

        dark_blue_fill = PatternFill(start_color="2C3E50", end_color="2C3E50", fill_type="solid")
        white_font = Font(color="FFFFFF", bold=True)
        wrap_centered_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)

        for cell in worksheet[1]:
            cell.fill = dark_blue_fill
            cell.font = white_font
            cell.alignment = wrap_centered_alignment

        for col in worksheet.columns:
            column = col[0].column_letter
            worksheet.column_dimensions[column].width = 25

        worksheet.row_dimensions[1].height = 92

        if "Property Name" in master_df.columns:
            property_name_index = master_df.columns.get_loc("Property Name") + 1
            worksheet.freeze_panes = worksheet.cell(row=2, column=property_name_index + 1)

    output.seek(0)
    return output
st.session_state.setdefault('migration_master_df', None)
migration_master_df = st.session_state.migration_master_df

st.session_state.setdefault('payments_migration', None)
payments_migration = st.session_state.payments_migration

st.session_state.setdefault('invoices_migration', None)
invoices_migration = st.session_state.invoices_migration

st.session_state.setdefault('merged_df', None)
merged_df = st.session_state.merged_df

st.session_state.setdefault('master_df', None)
master_df = st.session_state.master_df

st.session_state.setdefault('migration_properties_built', None)
st.session_state.setdefault('migration_beneficiaries_built', None)
st.session_state.setdefault('migration_tenants_built', None)
st.session_state.setdefault('migration_payments_downloaded', None)
st.session_state.setdefault('migration_invoices_downloaded', None)
st.session_state.setdefault('check_for_found', None)


today = pd.Timestamp.today().normalize()

st.markdown("<h2 style='text-align: center; font-family: Arial, sans-serif;'>Portfolio Manager</h2>",
            unsafe_allow_html=True)
st.write("\n")
st.write("\n")



if "portfolio_migration_step" not in st.session_state:
    st.session_state.portfolio_migration_step = "select_manager_options"

if st.session_state.portfolio_migration_step == "select_manager_options":

    st.write("\n")
    st.write("\n")

    col1, col2= st.columns(2)

    with col1:
        if st.button("Build Portfolio Master",use_container_width=True):
                st.session_state.portfolio_migration_step = "upload_main_portfolio"
                st.rerun()

    with col2:
        if st.button("Build Migration Imports",use_container_width=True):
                st.session_state.portfolio_migration_step = 'select_master'
                st.rerun()


    # with col3:
    #     if st.button("Build Opening balances Imports",use_container_width=True):
    #             st.warning("Ready For Beta Testing - Please log a ticket")

if st.session_state.portfolio_migration_step == "upload_main_portfolio":
    st.info("""
    Please upload the following exports from PayProp:

    - Import/Export
      - Properties
      - Unencrypted Beneficiaries - Request Via Asana Form
      - Tenants
      - Payments
      - Invoices
    - Tenants All
    - Property Accounts
    - Invoices, credit notes, and debit notes
      - "To Date" should be approximately 12 months in the future to capture new move-ins.
    """)

    file_mappings = {
        "properties": "properties_migration",
        "tenants_all": "tenants_all_migration",
        "tenants": "tenants_migration",
        "invoices": "invoices_migration",
        "payments": "payments_migration",
        "property__account": "property_account_migration",  # uses two parts
        "beneficiaries": "beneficiaries_migration",
        "icdn": "icd_migration"
    }



    gf.process_uploaded_files(
        file_mappings=file_mappings,
        session_step_key='portfolio_migration_step',
        next_step_value='merge_files'
    )





if st.session_state.portfolio_migration_step == "merge_files":

    st.toast(f" 🔄 Merging Tenants & Properties", duration=3)
    # Tenants_all
    #     drop unwanted columns and rename
    tenants_all_migration = st.session_state.tenants_all_migration
    columns_to_drop = [
        "Currency", "ContractID", "EmailAddress", "Mobile", "Address1",
        "Address2", "Address3", "City", "Province", "PostalCode",
        "Country", "Phone", "Fax", "StartDate", "LastInvoice",
        "LastPayment", "LastReminder"
    ]
    tenants_all_migration = tenants_all_migration.drop(columns=columns_to_drop)
    tenants_all_migration.rename(columns={col: f"tenants_all_{col}" for col in tenants_all_migration.columns if
                                          not col.startswith("tenants_all_")}, inplace=True)

    # Properties


    properties_migration = st.session_state.properties_migration

    # rename columns
    if st.session_state.logged_in_za:
        properties_migration.rename(columns={'Postal code': 'Postcode'}, inplace=True)
        properties_migration.rename(columns={'Province': 'County'}, inplace=True)

    properties_migration.rename(
        columns={col: f"property_{col}" for col in properties_migration.columns if not col.startswith("property_")},
        inplace=True)

    # Filter to columns (only include columns that exist in the dataframe)
    property_columns_to_merge = [
        "property_Allow maintenance",
        "property_Monthly payment required",
        "property_Prop. acc. minimum balance",
        "property_Hold owner funds",
        "property_Approval required",
        "property_Allow payments",
        "property_Address 1",
        "property_Address 2",
        "property_Address 3",
        "property_City",
        "property_County",
        "property_Postcode",
        "property_Country",
        "property_Tags",
        "property_ID"
    ]
    # Filter out missing columns
    available_columns = [col for col in property_columns_to_merge if col in properties_migration.columns]
    missing_columns = list(set(property_columns_to_merge) - set(available_columns))
    # Proceed with merge if ID columns are present
    if "tenants_all_PropertyID" in tenants_all_migration and "property_ID" in properties_migration:

        tenants_all_migration = format_column(tenants_all_migration, 'tenants_all_PropertyID')
        properties_migration = format_column(properties_migration, 'property_ID')

        merged_df = pd.merge(
            tenants_all_migration,
            properties_migration[available_columns],
            how="left",
            left_on="tenants_all_PropertyID",
            right_on="property_ID"
        )

    if 'property_ID' in merged_df.columns:
        merged_df = merged_df.drop(columns='property_ID')

    # Add combined ID column
        merged_df = format_column(merged_df, 'tenants_all_PropertyID')
        merged_df = format_column(merged_df, 'tenants_all_No')

        merged_df['tenants_all_prop_ten_id'] = (
                merged_df['tenants_all_PropertyID'].fillna('0').astype(str) +
                merged_df['tenants_all_No'].fillna('0').astype(str)
        )

        st.session_state.merged_df = merged_df
    else:
        st.error("Merge 1 failed. Check ID column in 'Properties' file.")
        st.stop()
    st.session_state.portfolio_migration_step = "merge_files_check_owner"
    # st.rerun()
if st.session_state.portfolio_migration_step == "merge_files_check_owner":

    payments_migration = gf.split_pp_id(payments_migration, "Property")
    payments_migration = gf.split_pp_id(payments_migration, "Beneficiary")


    if 'Owner' not in payments_migration['Category'].values:

            gf.check_for_in_lists(payments_migration,"Owner","Category","payments","payment_categories")

            if st.session_state.check_for_found:

                main_owners_migration = payments_migration[
                    payments_migration['Category'].str.contains(st.session_state.owner_category, na=False) & payments_migration[
                        'Gross percentage'].notna()]
                if main_owners_migration.empty:
                    st.error(f"No data found for '{st.session_state.owner_category}'.")
                    st.stop()
                st.session_state.main_owners_migration = main_owners_migration
                st.session_state.payments_migration = payments_migration
                st.session_state.portfolio_migration_step = "merge_files_check_commission"
                st.session_state.check_for_found = False
                st.rerun()
    else:
        main_owners_migration = payments_migration[
            payments_migration['Category'].str.contains("Owner", na=False) & payments_migration[
                'Gross percentage'].notna()]

        st.session_state.main_owners_migration = main_owners_migration
        st.session_state.payments_migration = payments_migration
        st.session_state.portfolio_migration_step = "merge_files_check_commission"
        st.rerun()
if st.session_state.portfolio_migration_step == "merge_files_check_commission":

    if 'Commission' not in payments_migration['Category'].values:

        gf.check_for_in_lists(payments_migration, "Commission", "Category", "payments","payment_categories",)

        if st.session_state.check_for_found:

            main_commission_migration = payments_migration[
                payments_migration['Category'].str.contains(st.session_state.commission_category, na=False)]
            if main_commission_migration.empty:
                st.error(f"No data found for '{st.session_state.commission_category}'.")
                st.stop()
            st.session_state.main_commission_migration = main_commission_migration
            st.session_state.portfolio_migration_step = "merge_files_owner"
            st.session_state.check_for_found = False

            st.rerun()
    else:
        main_commission_migration = payments_migration[
            payments_migration['Category'].str.contains("Commission", na=False)]
        st.session_state.main_commission_migration = main_commission_migration
        st.session_state.portfolio_migration_step = "merge_files_owner"
        st.rerun()

if st.session_state.portfolio_migration_step == "merge_files_owner":
    st.toast(f" 🔄 Merging Owners", duration=3)
    main_owners_migration = st.session_state.main_owners_migration
    main_owners_migration.rename(
        columns={col: f"owner_{col}" for col in main_owners_migration.columns if not col.startswith("owner_")},
        inplace=True)

    # Payments: owner
    owner_columns_to_merge = [
        "owner_Property ID",
        "owner_Property",
        "owner_Beneficiary",
        "owner_Beneficiary ID",
        "owner_Gross percentage",
        "owner_Beneficiary reference",
        "owner_Description"

    ]
    if 'owner_Beneficiary' not in merged_df.columns:
        if 'tenants_all_PropertyID' in merged_df and 'owner_Property ID' in main_owners_migration:
            merged_df = format_column(merged_df, 'tenants_all_PropertyID')
            main_owners_migration = format_column(main_owners_migration, 'owner_Property ID')

            merged_df = pd.merge(merged_df, main_owners_migration[owner_columns_to_merge], how="left",
                                 left_on="tenants_all_PropertyID", right_on="owner_Property ID")
            merged_df = merged_df.drop(columns="owner_Property ID")
            st.session_state.merged_df = merged_df
            st.session_state.portfolio_migration_step = "merge_files_commission"
            # st.rerun()
        else:
            st.error("Merge 2 failed")
            st.stop()
if st.session_state.portfolio_migration_step == "merge_files_commission":
    st.toast(f" 🔄 Merging Commission", duration=3)
    main_commission_migration = st.session_state.main_commission_migration
    main_commission_migration.rename(columns={col: f"commission_{col}" for col in main_commission_migration.columns if
                                              not col.startswith("commission_")}, inplace=True)
    main_commission_migration.loc[main_commission_migration['commission_Gross amount'].isna(), 'Frequency'] = np.nan

    # Payments: commission
    commission_columns_to_merge = [
        "commission_Property ID",
        "commission_Gross percentage",
        "commission_Gross amount",
        "commission_VAT",
        "commission_Frequency",
        "commission_Payment day",
        "commission_Description"

    ]

    if 'tenants_all_PropertyID' in merged_df and 'commission_Property ID' in main_commission_migration:
        merged_df = format_column(merged_df, 'tenants_all_PropertyID')
        main_commission_migration = format_column(main_commission_migration, 'commission_Property ID')

        merged_df = pd.merge(merged_df, main_commission_migration[commission_columns_to_merge], how="left",
                             left_on="tenants_all_PropertyID", right_on="commission_Property ID")
        merged_df = merged_df.drop(columns="commission_Property ID")
        st.session_state.merged_df = merged_df
        st.session_state.portfolio_migration_step = "merge_files_beneficiaries"
        # st.rerun()

    else:
        st.error("Merge 2 failed")
        st.stop()
if st.session_state.portfolio_migration_step == "merge_files_beneficiaries":
    st.toast(f" 🔄 Merging Beneficiaries", duration=3)
    beneficiaries_migration = st.session_state.beneficiaries_migration

    beneficiaries_migration['Account number'] = (
        beneficiaries_migration['Account number']
        .astype(str)
        .str.replace('.', '', regex=False)
        .replace(['', 'nan', 'None'], pd.NA)
    )

    # Safely convert to nullable integer
    beneficiaries_migration['Account number'] = pd.to_numeric(
        beneficiaries_migration['Account number'],
        errors='coerce'
    ).astype('Int64')

    beneficiaries_migration.rename(columns={col: f"beneficiaries_{col}" for col in beneficiaries_migration.columns if
                                            not col.startswith("beneficiaries_")}, inplace=True)

    beneficiary_columns_to_drop_list = [
        "beneficiaries_Comment",
        "beneficiaries_Status",
        "beneficiaries_ExternalID",
    ]
    beneficiary_columns_to_drop = [col for col in beneficiary_columns_to_drop_list if
                                   col in beneficiaries_migration.columns]
    beneficiaries_migration.drop(columns=beneficiary_columns_to_drop, inplace=True)

    if 'owner_Beneficiary ID' in merged_df and 'beneficiaries_ID' in beneficiaries_migration:

        merged_df = format_column(merged_df, 'owner_Beneficiary ID')
        beneficiaries_migration = format_column(beneficiaries_migration, 'beneficiaries_ID')

        merged_df = pd.merge(merged_df, beneficiaries_migration, how="left",
                             left_on="owner_Beneficiary ID", right_on="beneficiaries_ID")
        merged_df = merged_df.drop(columns="beneficiaries_ID")
        st.session_state.merged_df = merged_df
        st.session_state.portfolio_migration_step = "merge_files_check_invoice_types"
        # st.rerun()

    else:
        st.error("Merge 3 failed")
        st.stop()
if st.session_state.portfolio_migration_step == "merge_files_check_invoice_types":
    invoices_migration = st.session_state.invoices_migration
    invoices_lists_df = invoices_migration[invoices_migration['ID'].isnull()]

    if 'Rent' not in invoices_migration['Invoice type'].values:

        gf.find_invoices_lists(invoices_lists_df)
        with st.form("unable to identify rent category", border=False):
            st.error("Unable to identify 'Rent' category. Please select...")
            rent_category = st.selectbox("Select Rent category", options=st.session_state.invoice_types)

            if st.form_submit_button("Submit", use_container_width=True):
                st.session_state.rent_category = rent_category
                invoices_migration = invoices_migration[
                    invoices_migration['Invoice type'].str.contains(rent_category, na=False)]
                st.session_state.invoices_migration = invoices_migration
                st.session_state.invoices_lists_df = invoices_lists_df
                st.session_state.portfolio_migration_step = "merge_files_invoices"
                # st.rerun()
    else:
        st.session_state.rent_category = 'Rent'
        invoices_migration = invoices_migration[
            invoices_migration['Invoice type'].str.contains("Rent", na=False)]
        st.session_state.invoices_migration = invoices_migration
        st.session_state.invoices_lists_df = invoices_lists_df
        st.session_state.portfolio_migration_step = "merge_files_invoices"
        st.rerun()
if st.session_state.portfolio_migration_step == "merge_files_invoices":
    st.toast(f" 🔄 Merging Invoices", duration=3)
    invoices_migration = st.session_state.invoices_migration
    invoices_migration = invoices_migration.loc[:, ~invoices_migration.columns.str.contains('^Unnamed')]

    invoices_migration.rename(
        columns={col: f"invoices_{col}" for col in invoices_migration.columns if not col.startswith("invoices_")},
        inplace=True)
    invoices_migration = gf.split_pp_id(invoices_migration, "invoices_Tenant")
    invoices_migration = gf.split_pp_id(invoices_migration, "invoices_Property")

    invoices_migration['invoices_prop_ten_id'] = invoices_migration["invoices_Property ID"] + invoices_migration[
        "invoices_Tenant ID"]

    invoices_columns_to_drop = [
        "invoices_ExternalID",
        "invoices_Property",
        "invoices_VAT amount",
        "invoices_Status",
    ]
    columns_to_drop = [col for col in invoices_columns_to_drop if col in invoices_migration.columns]
    invoices_migration.drop(columns=columns_to_drop, inplace=True)

    if 'tenants_all_prop_ten_id' in merged_df and 'invoices_prop_ten_id' in invoices_migration:
        merged_df = format_column(merged_df, 'tenants_all_prop_ten_id')
        invoices_migration = format_column(invoices_migration, 'invoices_prop_ten_id')

        merged_df = pd.merge(merged_df, invoices_migration, how="left", left_on="tenants_all_prop_ten_id",
                             right_on="invoices_prop_ten_id")
        merged_df = merged_df.drop(columns="invoices_prop_ten_id")
        st.session_state.merged_df = merged_df

        st.session_state.portfolio_migration_step = "merge_files_tenants"
        # st.rerun()

    else:
        st.error("Merge 4 failed")
        st.stop()
if st.session_state.portfolio_migration_step == "merge_files_tenants":
    if 'tenants_First name' not in merged_df.columns:
        st.toast(f" 🔄 Merging Tenant Details", duration=3)
        tenants_migration = st.session_state.tenants_migration
        tenants_migration.rename(
            columns={col: f"tenants_{col}" for col in tenants_migration.columns if not col.startswith("tenants_")},
            inplace=True)
        tenants_migration = tenants_migration.loc[:, ~tenants_migration.columns.str.contains("Unnamed", case=False)]

        tenants_columns_to_drop_list = [
            "tenants_Comment",
            "tenants_Status",
            "tenants_ExternalID",
            "tenants_Account name",
            "tenants_Bank name",
            "tenants_Sort code",
            "tenants_Branch name",
            "tenants_Account number"
        ]
        tenants_columns_to_drop = [col for col in tenants_columns_to_drop_list if col in tenants_migration.columns]
        tenants_migration.drop(columns=tenants_columns_to_drop, inplace=True)

        if 'tenants_all_No' in merged_df and 'tenants_ID' in tenants_migration:
            merged_df = format_column(merged_df, 'tenants_all_No')
            tenants_migration = format_column(tenants_migration, 'tenants_ID')

            merged_df = pd.merge(merged_df, tenants_migration, how="left",
                                 left_on="tenants_all_No", right_on="tenants_ID")
            merged_df = merged_df.drop(columns="tenants_ID")
            st.session_state.merged_df = merged_df
            st.session_state.portfolio_migration_step = "merge_files_property_account"
            # st.rerun()

        else:
            st.error("Merge 5 failed")
            st.stop()
if st.session_state.portfolio_migration_step == "merge_files_property_account":

    if 'p.a_ClosingBalance' not in merged_df.columns:
        st.toast(f" 🔄 Merging Property Account Balance", duration=3)
        property_account_migration = st.session_state.property_account_migration
        property_account_migration.rename(
            columns={col: f"p.a_{col}" for col in property_account_migration.columns if not col.startswith("p.a_")},
            inplace=True)
        property_account_migration = property_account_migration.loc[:,
                                     ~property_account_migration.columns.str.contains("Unnamed", case=False)]

        if 'tenants_all_PropertyID' in merged_df and 'p.a_PropertyID' in property_account_migration:
            merged_df = format_column(merged_df, 'tenants_all_PropertyID')
            property_account_migration = format_column(property_account_migration, 'p.a_PropertyID')


            merged_df = pd.merge(merged_df, property_account_migration[["p.a_PropertyID", "p.a_ClosingBalance"]],
                                 how="left",
                                 left_on="tenants_all_PropertyID", right_on="p.a_PropertyID")
            merged_df = merged_df.drop(columns="p.a_PropertyID")
            st.session_state.merged_df = merged_df
            st.session_state.portfolio_migration_step = "map_master"
            # st.rerun()

        else:
            st.error("Merge 6 failed")
            st.stop()
if st.session_state.portfolio_migration_step == "map_master":
    st.toast(f" 🔄 Mapping Master", duration=3)

    # map merged_df columns into Master_df
    master_columns = [
        "Notes", "Prop ID", "Ten ID", "LL ID", "prop_ten_id", "Property Name", "Address 1", "Address 2", "Address 3",
        "City", "County", "Postcode", "Country", "Property Customer Reference", "Property Tags", "property_Monthly payment required",
        "Rent Amount", "Rent VAT", "Invoice Description", "Add Invoice Period", "Invoice Type",
        "Rent Frequency", "Rent Due Date", "Invoice Start Date", "Invoice End Date",
        "Invoice Customer Reference", "Commission/Management Percentage", "Or Fixed Management Fee",
        "VAT Included?", "Commission Frequency", "Commission Payment day", "Commission Description",
        "Tenant Status", "Tenant Balance", "Tenant Deposit Balance", "Agreed Float Amount",
        "Property Account Closing Balance", "Agent/Branch", "Responsible User", "Hold Owner Funds",
        "Allow Maintenance", "Landlord First Name", "Landlord Last Name", "Landlord(s) Name",
        "Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)",
        "Landlord Passport no / Driving licence", "Landlord VAT number", "Landlord E-Mail Address",
        "Additional Landlord E-Mail CC", "Landlord Mobile Number", "Landlord Additional Phone Number",
        "Landlord Fax Number", "Notify Landlord E-mail", "Notify Landlord SMS",
        "Notify Landlord Payment Advice", "Landlord Contact Address 1", "Landlord Contact Address 2",
        "Landlord Contact Address 3", "Landlord Contact City", "Landlord Contact County",
        "Landlord Contact Postcode", "Landlord Contact Country", "Landlord Account Name",
        "Landlord Bank Name", "Landlord Sort Code (6 Digits No Spaces/Dashes)", "Landlord Swift Code",
        "Landlord Branch Name", "Landlord Account Number / IBAN Number", "Bank Country",
        "Beneficiary Reference", "Landlord Description", "Beneficiary Customer Reference",
        "Landlord Tags", "Tenant First Name", "Tenant Last Name", "Tenant(s) Name",
        "Tenant Account Type", "Tenant Deposit ID (Old)", "Tenant Passport no / Driving licence",
        "Tenant Date of birth", "Tenant VAT number", "Tenant E-Mail Address",
        "Additional Tenant E-Mail CC", "Tenant Mobile Number", "Tenant Additional Phone Number",
        "Tenant Fax Number", "Notify Tenant E-mail", "Notify Tenant SMS", "Tenant Invoice Lead Days",
        "Tenant Address 1 (Same as Property Address. Leave blank)", "Tenant Address 2",
        "Tenant Address 3", "Tenant City", "Tenant County", "Tenant Postcode", "Tenant Country",
        "Tenant Customer Reference", "Tenant Tags"
    ]
    migration_master_df = pd.DataFrame(columns=master_columns)

    column_mapping = {
        "Prop ID": "tenants_all_PropertyID",
        "Ten ID": "tenants_all_No",
        "LL ID": "owner_Beneficiary ID",
        "prop_ten_id":"tenants_all_prop_ten_id",
        "Property Name": "tenants_all_PropertyName",
        "Address 1": "property_Address 1",
        "Address 2": "property_Address 2",
        "Address 3": "property_Address 3",
        "City": "property_City",
        "County": "property_County",
        "Postcode": "property_Postcode",
        "Country": "property_Country",
        "Property Customer Reference": "tenants_all_CustomerRefProperty",
        "Property Tags": "property_Tags",
        "Rent Amount": "invoices_Gross amount",
        "property_Monthly payment required": "property_Monthly payment required",
        "Rent VAT": "invoices_VAT",
        "Invoice Description": "invoices_Description",
        "Add Invoice Period": "invoices_Add invoice period",
        "Invoice Type": "invoices_Invoice type",
        "Rent Frequency": "invoices_Frequency",
        "Invoice Start Date": "invoices_From date",
        "Invoice End Date": "invoices_To date",
        "Invoice Customer Reference": "invoices_Customer reference",
        "Commission/Management Percentage": "commission_Gross percentage",
        "Or Fixed Management Fee": "commission_Gross amount",
        "VAT Included?": "commission_VAT",
        "Commission Frequency": "commission_Frequency",
        "Commission Payment day": "commission_Payment day",
        "Commission Description": "commission_Description",
        "Tenant Status": "tenants_all_PayerStatus",
        "Tenant Balance": "tenants_all_Balance",
        "Tenant Deposit Balance": "tenants_all_DepBalance",
        "Agreed Float Amount": "property_Prop. acc. minimum balance",
        "Property Account Closing Balance": "p.a_ClosingBalance",
        "Agent/Branch": "tenants_all_ResponsibleAgent",
        "Responsible User": "tenants_all_ResponsibleUser",
        "Hold Owner Funds": "property_Hold owner funds",
        "Allow Maintenance": "property_Allow maintenance",
        "Landlord First Name": "beneficiaries_First name",
        "Landlord Last Name": "beneficiaries_Last name",
        "Landlord(s) Name": "beneficiaries_Business name",
        "Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)": "owner_Gross percentage",
        "Landlord Passport no / Driving licence": "beneficiaries_Passport no / Driving licence",
        "Landlord VAT number": "beneficiaries_VAT number",
        "Landlord E-Mail Address": "beneficiaries_E-mail address",
        "Additional Landlord E-Mail CC": "beneficiaries_E-mail CC",
        "Landlord Mobile Number": "beneficiaries_Mobile number",
        "Landlord Additional Phone Number": "beneficiaries_Phone number",
        "Landlord Fax Number": "beneficiaries_Fax number",
        "Notify Landlord E-mail": "beneficiaries_Notify e-mail",
        "Notify Landlord SMS": "beneficiaries_Notify text",
        "Notify Landlord Payment Advice": "beneficiaries_PaymentAdvice",
        "Landlord Contact Address 1": "beneficiaries_Address 1",
        "Landlord Contact Address 2": "beneficiaries_Address 2",
        "Landlord Contact Address 3": "beneficiaries_Address 3",
        "Landlord Contact City": "beneficiaries_City",
        "Landlord Contact County": "beneficiaries_County",
        "Landlord Contact Postcode": "beneficiaries_Postcode",
        "Landlord Contact Country": "beneficiaries_Country",
        "Landlord Account Name": "beneficiaries_Account name",
        "Landlord Bank Name": "beneficiaries_Bank name",
        "Landlord Sort Code (6 Digits No Spaces/Dashes)": "beneficiaries_Sort code",
        "Landlord Swift Code": "beneficiaries_SWIFT code",
        "Landlord Branch Name": "beneficiaries_Branch name",
        "Landlord Account Number / IBAN Number": "beneficiaries_Account number",
        "Bank Country": "beneficiaries_Bank country",
        "Beneficiary Reference": "owner_Beneficiary reference",
        "Landlord Description": "owner_Description",
        "Landlord Customer Reference": "beneficiaries_Customer reference",
        "Landlord Tags": "beneficiaries_Tags",
        "Tenant First Name": "tenants_First name",
        "Tenant Last Name": "tenants_Last name",
        "Tenant(s) Name": "tenants_Business name",
        "Tenant Account Type": "tenants_all_AccountType",
        "Tenant Deposit ID (Old)": "tenants_all_DepositID",
        "Tenant Passport no / Driving licence": "tenants_Passport no / Driving licence",
        "Tenant Date of birth": "tenants_Date of birth",
        "Tenant VAT number": "tenants_VAT number",
        "Tenant E-Mail Address": "tenants_E-mail address",
        "Additional Tenant E-Mail CC": "tenants_E-mail CC",
        "Tenant Mobile Number": "tenants_Mobile number",
        "Tenant Additional Phone Number": "tenants_Phone number",
        "Tenant Fax Number": "tenants_Fax number",
        "Notify Tenant E-mail": "tenants_Notify e-mail",
        "Notify Tenant SMS": "tenants_Notify text",
        "Tenant Invoice Lead Days": "tenants_Invoice lead days",
        "Tenant Address 1 (Same as Property Address. Leave blank)": "tenants_Address 1",
        "Tenant Address 2": "tenants_Address 2",
        "Tenant Address 3": "tenants_Address 3",
        "Tenant City": "tenants_City",
        "Tenant County": "tenants_County",
        "Tenant Postcode": "tenants_Postcode",
        "Tenant Country": "tenants_Country",
        "Rent Due Date": "invoices_Payment day",
        "Tenant Customer Reference": "tenants_all_CustomerRefTenant",
        "Tenant Tags": "tenants_all_Tags"
    }
    for master_col, merged_col in column_mapping.items():
        if merged_col in merged_df.columns:
            migration_master_df[master_col] = merged_df[merged_col]
        else:
            migration_master_df[master_col] = None

    migration_master_df["Invoice Start Date"] = pd.to_datetime(migration_master_df["Invoice Start Date"],
                                                               errors='raise')
    migration_master_df["Invoice End Date"] = pd.to_datetime(migration_master_df["Invoice End Date"], errors='raise')

    migration_master_df = migration_master_df.sort_values(axis=0, by='Tenant Status', ascending=True)
    migration_master_df['Commission/Management Percentage'] = migration_master_df[
                                                                  'Commission/Management Percentage'].astype(
        float) * 100
    migration_master_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = \
    migration_master_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'].astype(
        float) * 100

    # if sort or acc number is short add leading 0's

    if 'Landlord Sort Code (6 Digits No Spaces/Dashes)' in migration_master_df.columns:
        migration_master_df['Landlord Sort Code (6 Digits No Spaces/Dashes)'] = (
            migration_master_df['Landlord Sort Code (6 Digits No Spaces/Dashes)']
            .fillna(0)
            .astype(int)
            .astype(str)
            .str.zfill(6)
        )

    if 'Landlord Account Number / IBAN Number' in migration_master_df.columns:
        migration_master_df['Landlord Account Number / IBAN Number'] = (
            migration_master_df['Landlord Account Number / IBAN Number']
            .fillna(0)
            .astype(int)
            .astype(str)
            .str.zfill(8)
        )

        # Set both to None if they are all 0;s
        zeros = (
                (migration_master_df['Landlord Sort Code (6 Digits No Spaces/Dashes)'] == '000000') &
                (migration_master_df['Landlord Account Number / IBAN Number'] == '00000000')
        )

        migration_master_df.loc[zeros, 'Landlord Sort Code (6 Digits No Spaces/Dashes)'] = None
        migration_master_df.loc[zeros, 'Landlord Account Number / IBAN Number'] = None

    #


    #
    # migration_master_df['Property Monthly Payment Required'] = pd.to_numeric(
    #     migration_master_df['Property Monthly Payment Required'], errors='coerce'
    # )


    # Missing rent amounts for inactive or archived = use monthly payment required
    migration_master_df['Rent Amount'] = migration_master_df.apply(
        lambda row: row['property_Monthly payment required']
        if row['Tenant Status'] not in ['Active', 'Future Dated']
           and (pd.isna(row['Rent Amount']) or row['Rent Amount'] in [None, '', 0])
        else row['Rent Amount'],
        axis=1
    )

    st.session_state.migration_master_df = migration_master_df
    st.session_state.master_df = migration_master_df
    st.session_state.portfolio_migration_step = "catch_adhoc"
    # st.rerun()
if st.session_state.portfolio_migration_step == "catch_adhoc":
    st.toast(f" 🔄 Finding Future Dated Tenancies", duration=3)
    icd_df = st.session_state.icd_migration.copy()
    migration_master_df = migration_master_df.copy()

    # Ensure ID fields are strings and generate matching key
    icd_df['PropertyID'] = icd_df['PropertyID'].astype(str)
    icd_df['TenantID'] = icd_df['TenantID'].astype(str)
    icd_df['icd_prop_ten_id'] = icd_df['PropertyID'] + icd_df['TenantID']

    # Filter ICD rows: correct rent category, correct type, and future dated
    icd_df['Date'] = pd.to_datetime(icd_df['Date'], errors='coerce')
    filtered_df = icd_df[
        (icd_df['Date'] > today) &
        (icd_df['InvoiceType'] == st.session_state.rent_category) &
        (icd_df['Type'].isin(['Invoice', 'Debit note']))
    ].copy()


    filtered_df['Tenant Status'] = "Future Dated"

    # Merge ICD into migration master to update missing start dates where matching ID exists
    migration_master_df = migration_master_df.merge(
        filtered_df[['icd_prop_ten_id', 'Date']],
        left_on='prop_ten_id',
        right_on='icd_prop_ten_id',
        how='left',
        suffixes=('', '_icd')
    )

    # Fill in missing Invoice Start Dates using ICD Date
    migration_master_df['Invoice Start Date'] = migration_master_df['Invoice Start Date'].fillna(
        migration_master_df['Date']
    )

    # Set Tenant Status for matching rows
    migration_master_df.loc[
        migration_master_df['prop_ten_id'].isin(filtered_df['icd_prop_ten_id']),
        'Tenant Status'
    ] = 'Future Dated'

    # Remove temporary merge field
    migration_master_df = migration_master_df.drop(columns=['icd_prop_ten_id', 'Date'], errors='ignore')

    # Find ICD rows not in migration master (new adhoc future invoices)
    adhoc_missing_df = filtered_df[
        ~filtered_df["icd_prop_ten_id"].isin(migration_master_df["prop_ten_id"])
    ].copy()

    # Map columns from ICD to Master schema
    adhoc_column_mapping = {
        "Prop ID": "PropertyID",
        "Property Name": "Property",
        "Agent/Branch": "Agent",
        "Invoice Start Date": "Date",
        "Ten ID": "TenantID",
        "Tenant(s) Name": "Tenant",
        "Invoice Description": "Description",
        "Rent Amount": "Amount",
        "Rent VAT": "VAT",
        "Tenant Deposit ID (Old)": "DepositReference",
        "Tenant Customer Reference": "CustomerRefTenant",
        "Property Customer Reference": "CustomerRefProperty",
        "Notes": "flag"
    }

    adhoc_missing_df = adhoc_missing_df.rename(columns={v: k for k, v in adhoc_column_mapping.items()})

    # Ensure all needed columns exist in adhoc_missing_df
    for col in migration_master_df.columns:
        if col not in adhoc_missing_df.columns:
            adhoc_missing_df[col] = None

    # Align the column order to master
    adhoc_missing_df = adhoc_missing_df[migration_master_df.columns]

    # Append the new rows into master
    migration_master_df = pd.concat([migration_master_df, adhoc_missing_df], ignore_index=True)

    # Save back to session state
    st.session_state.migration_master_df = migration_master_df
    st.session_state.portfolio_migration_step = "filter_master"
if st.session_state.portfolio_migration_step == "filter_master":
    st.toast(f" 🔄 Updating Master", duration=3)
    today = pd.Timestamp.today().normalize()  # Ensure today is consistent

    # Ensure balances are numeric
    balance_cols = [
        'Tenant Balance',
        'Tenant Deposit Balance',
        'Property Account Closing Balance'
    ]
    for col in balance_cols:
        if col in migration_master_df.columns:
            migration_master_df[col] = pd.to_numeric(
                migration_master_df[col], errors='coerce'
            ).fillna(0)

    # Ensure 'Invoice Start Date' is datetime
    if 'Invoice Start Date' in migration_master_df.columns:
        migration_master_df['Invoice Start Date'] = pd.to_datetime(
            migration_master_df['Invoice Start Date'], errors='coerce'
        )

    # Initialize inactive_flag column
    migration_master_df['inactive_flag'] = None

    # Mask for inactive tenants with zero balances and missing/past invoice date
    inactive_null_mask = (
        (migration_master_df['Tenant Status'] == 'Inactive') &
        (migration_master_df['Tenant Balance'] == 0) &
        (migration_master_df['Tenant Deposit Balance'] == 0) &
        (migration_master_df['Property Account Closing Balance'] == 0) &
        (
            migration_master_df['Invoice Start Date'].isna() |
            (migration_master_df['Invoice Start Date'] < today)
        )
    )
    migration_master_df.loc[inactive_null_mask, 'inactive_flag'] = 'inactive_null'

    # Mask for inactive tenants with any balance and missing/past invoice date
    inactive_balance_mask = (
        (migration_master_df['Tenant Status'] == 'Inactive') &
        (~inactive_null_mask) &  # exclude already tagged as inactive_null
        (
            migration_master_df['Invoice Start Date'].isna() |
            (migration_master_df['Invoice Start Date'] < today)
        )
    )
    migration_master_df.loc[inactive_balance_mask, 'inactive_flag'] = 'inactive_balance'

    # Set Rent Amount to 0 for inactive_balance rows if blank/NaN
    rent_na_mask = inactive_balance_mask & (
        migration_master_df['Rent Amount'].isna() |
        (migration_master_df['Rent Amount'] == '')
    )
    migration_master_df.loc[rent_na_mask, 'Rent Amount'] = 0.00

    # Store tagged DataFrames in session state for reference
    st.session_state.tagged_inactive_null = migration_master_df.loc[inactive_null_mask].copy()
    st.session_state.tagged_inactive_balance = migration_master_df.loc[inactive_balance_mask].copy()

    # Remove inactive_null if the property also has a row in inactive_balance
    valid_property_ids = migration_master_df[
        migration_master_df['inactive_flag'].isin(['inactive_balance', None, '', np.nan])
    ]['Prop ID'].unique()
    to_delete = st.session_state.tagged_inactive_null[
        st.session_state.tagged_inactive_null['Prop ID'].isin(valid_property_ids)
    ]
    migration_master_df = migration_master_df.drop(index=to_delete.index)

    # Update session state
    st.session_state.master_df = migration_master_df
    st.session_state.portfolio_migration_step = "download_master"

    st.session_state.portfolio_migration_step = "download_master"
if st.session_state.portfolio_migration_step == "download_master":
    if 'master_df' in st.session_state and st.session_state.master_df is not None and not st.session_state.master_df.empty:
        if "migration_master_downloaded" not in st.session_state:
            if "master_download_bytes" not in st.session_state:
                excel_buffer = transform_migration_master()
                st.session_state.master_download_bytes = excel_buffer.getvalue()

            st.info("Download Migration Master File")
            st.write("\n")
            if st.download_button(
                    label="Download Migration Master",
                    data=st.session_state.master_download_bytes,
                    file_name="PayProp_Migration_Master.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key='download_button_migration'
            ):
                log_event_with_attachment(
                    event_type="Portfolio Migration",
                    event_data=f"Master Downloaded",
                    df_key="master_df",
                    file_type="xlsx",
                    file_name=f"Master - {st.session_state.session_id}.xlsx"
                )
                st.session_state.migration_master_downloaded = True
                st.rerun()
        else:
            col1, col2 = st.columns(2)
            with col1:
                if st.button("Continue To Build Migration Imports",use_container_width=True):
                    st.session_state.portfolio_migration_step = "select_master"
                    st.rerun()

            with col2:
                if st.button("Quit",use_container_width=True):
                 gf.delete_non_essential_session_states()
                 st.rerun()

if st.session_state.portfolio_migration_step == "select_master":
    st.info("Load Migration Master Data File ")

    if 'master_df' in st.session_state and st.session_state.master_df is not None and not st.session_state.master_df.empty:
        options = ['Migration Master File','Upload Master From Local Files']
        st.write('\n')
        load_master_from = st.radio("Select Master Data File Source: ", options=options, horizontal=True)
        if load_master_from == 'Upload Master From Local Files':
            uploaded_master = st.file_uploader("\n", type=["csv", "xlsx"])
            st.write('\n')
            st.write('\n')
            if uploaded_master is not None:
                st.toast(f" 🔄 Processing {uploaded_master.name}", duration=3)
                time.sleep(2)

                if 'master' not in uploaded_master.name.lower():
                    st.error("⚠️ Invalid file. Check file name includes 'master'")
                    st.stop()

                else:
                    if uploaded_master.name.endswith('.csv'):
                        st.session_state.master_df = pd.read_csv(uploaded_master, dtype=str)
                    elif uploaded_master.name.endswith('.xlsx'):
                        st.session_state.master_df = pd.read_excel(uploaded_master, dtype=str)

                    else:
                        st.error("File type not supported. Try .csv or .xlsx")
                        st.stop()

                st.toast(f" 🧹 Cleaning {uploaded_master.name}", duration=3)
                time.sleep(2)
                gf.clean_master()
                # st.session_state.master_df = master_df
                st.toast(f" ✅ {uploaded_master.name} Ready", duration=3)
                time.sleep(2)
                st.session_state.portfolio_migration_step = 'project_details'
                st.rerun()
        if load_master_from == 'Migration Master File':
            st.write("\n")
            st.write("\n")
            transform_migration_master()

            if st.button("Build Import Files For Portfolio Migration", use_container_width=True):
                    if master_df is not None:
                        gf.clean_master()
                        st.session_state.portfolio_migration_step = 'project_details'
                        st.rerun()

                    else:
                        st.error("No Master In State")



    else:

        uploaded_master = st.file_uploader("\n", type=["csv", "xlsx"])

        st.write('\n')
        st.write('\n')
        if uploaded_master is not None:
            st.toast(f" 🔄 Processing {uploaded_master.name}...", duration=3)
            time.sleep(2
                       )
            if 'master' not in uploaded_master.name.lower():
                st.error("⚠️ Invalid file. Check file name includes 'master'.")
                st.stop()

            else:
                if uploaded_master.name.endswith('.csv'):
                    st.session_state.master_df = pd.read_csv(uploaded_master, dtype=str)
                elif uploaded_master.name.endswith('.xlsx'):
                    st.session_state.master_df = pd.read_excel(uploaded_master, dtype=str)
                else:
                    st.error("File type not supported. Try .csv or .xlsx")
                    st.stop()
            st.session_state.master_df_original = st.session_state.master_df.copy()
            st.toast(f" 🧹 Cleaning  {uploaded_master.name}", duration=3)
            time.sleep(2)
            gf.clean_master()
            st.toast(f" ✅ {uploaded_master.name} Ready", duration=3)
            time.sleep(2)
            st.session_state.portfolio_migration_step = 'project_details'
            st.rerun()
if st.session_state.portfolio_migration_step == "project_details":



    if "Unique ID" not in st.session_state.master_df.columns:
        st.session_state.master_df["Unique ID"] = [f"{i + 1:05d}" for i in range(len(st.session_state.master_df))]
    if "Log" not in st.session_state.master_df.columns:
        st.session_state.master_df['Log'] = ""

    with st.form("Project Details Form", enter_to_submit=False, border=False):

        agent_name = st.text_input("*Agent Name & (ID)")
        launch_date = st.date_input("*Migration date", value=datetime.datetime.today().date())

        st.write('\n')
        if st.form_submit_button("Submit", use_container_width=True):
            if not agent_name or launch_date is None:
                st.error("Please add required info")
            else:

                # Store values in session state
                st.session_state.agent_name = agent_name
                st.session_state.launch_date = launch_date
                st.session_state.portfolio_migration_step = 'select_set_to_build'

                st.rerun()

if st.session_state.portfolio_migration_step == "select_set_to_build":
    if st.button("Build 1st Set", use_container_width=True):
        st.session_state.portfolio_migration_step = 'optional_features'
        st.rerun()
    if st.button("Build 2nd Set",use_container_width = True):

        if st.session_state.payments_migration is None and st.session_state.invoices_migration is None:
            st.session_state.portfolio_migration_step = 'upload_hq_migration_exports'
        else:
            st.session_state.portfolio_migration_step = 'upload_second_set_templates'
        st.rerun()

if st.session_state.portfolio_migration_step == "optional_features":

    col1, col2= st.columns(2)

    with col1:
        status = st.toggle("Delete entities via import", value=st.session_state.get("status", False))
        external_id = st.toggle("ExternalID", value=st.session_state.get("external_id", False))

    with col2:
        default_itl = True if 'Sort code' in master_df.columns else False
        international_bank = st.toggle("International Bank Details", value=st.session_state.get("international_bank", default_itl))
        default_maintenance = True if 'Allow Maintenance' in master_df.columns else False
        maintenance = st.toggle(
            "Allow Maintenance",
            value=st.session_state.get("maintenance", default_maintenance)
        )
        st.write('\n')

        st.session_state.status = status
        st.session_state.external_id = external_id
        st.session_state.international_bank = international_bank
        st.session_state.maintenance = maintenance

    if st.button("Submit",use_container_width=True):
        st.session_state.portfolio_migration_step = 'build_properties'
        st.rerun()

    st.write("\n")


if st.session_state.portfolio_migration_step == "build_properties":

    if st.button("➡️ Skip",type='tertiary'):
        st.session_state.migration_properties_built = True
    build_properties()

    if st.session_state.migration_properties_built:
        st.session_state.portfolio_migration_step = "build_beneficiaries"
        st.rerun()
if st.session_state.portfolio_migration_step == "build_beneficiaries":
    if st.button("➡️ Skip",type='tertiary'):
        st.session_state.migration_beneficiaries_built = True
    build_beneficiaries()
    if st.session_state.migration_beneficiaries_built:
        st.session_state.portfolio_migration_step = "build_tenants"
        st.rerun()
if st.session_state.portfolio_migration_step == "build_tenants":
    if st.button("➡️ Skip",type='tertiary'):
        st.session_state.migration_tenants_built = True
    build_tenants()
    if st.session_state.migration_tenants_built:
        st.session_state.portfolio_migration_step = "upload_second_set_templates"
        st.rerun()

if st.session_state.portfolio_migration_step == 'upload_hq_migration_exports':
    st.info("""
    
    **Export** the below reports from the **original** platform:

    - Export
      - Payments
      - Invoices

    """)

    st.write("\n")
    st.write("\n")

    uploaded_files = st.file_uploader("Upload Files", accept_multiple_files=True, type=["xlsx", "csv"])

    if uploaded_files:
        for uploaded_file in uploaded_files:
            file_name = uploaded_file.name.lower()

            try:
                if file_name.endswith(".xlsx"):
                    df = pd.read_excel(uploaded_file)
                elif file_name.endswith(".csv"):
                    df = pd.read_csv(uploaded_file)

                if df.empty:
                    st.error(f"{uploaded_file.name} is empty. Please upload a valid file")
                    st.stop()
                df = df.dropna(how='all')

            except Exception as e:
                st.error(f"{uploaded_file} invalid: {e}")
                st.stop()

            if 'payments' in file_name:
                st.session_state.payments_migration = df

            elif 'invoices' in file_name:
                st.session_state.invoices_migration = df

            else:
                st.error(f"{uploaded_file.name} does not match required files")
                st.stop()

    required_keys = [

        'invoices_migration',
        'payments_migration',
    ]


    if all(st.session_state.get(key) is not None for key in required_keys):
        st.session_state.portfolio_migration_step = "upload_second_set_templates"
        st.rerun()


if st.session_state.portfolio_migration_step == "upload_second_set_templates":
    st.info("""
        Upload the below **templates** from the **new** platform:

    - Import/Export Templates
      - Payments
      - Invoices

    """)
    uploaded_files = st.file_uploader(
        "Upload Payments & Invoices Template",
        type=["csv", "xlsx"],
        accept_multiple_files=True
    )

    if uploaded_files:
        for uploaded_file in uploaded_files:
            file_name = uploaded_file.name.lower()

            if uploaded_file.name.endswith('.csv'):
                df = pd.read_csv(uploaded_file).astype(str)
            elif uploaded_file.name.endswith('.xlsx'):
                df = pd.read_excel(uploaded_file).astype(str)
            else:
                st.error(f"File type not supported for {uploaded_file.name}")
                continue

            # Classify and store
            if 'payments' in file_name:
                st.session_state.payments_df = df
            elif 'invoices' in file_name:
                st.session_state.invoices_df_template = df
            else:
                st.error(f"Filename must include either 'payments' or 'invoices': {uploaded_file.name}")

    if (
            'payments_df' in st.session_state and
            'invoices_df_template' in st.session_state
    ):
        st.session_state.portfolio_migration_step = "build_second_set_templates"
        st.rerun()
if st.session_state.portfolio_migration_step == "build_second_set_templates":

    st.toast("🚧 Building Invoices",duration=2)
    time.sleep(1)
# Map new ID into Master

    def map_invoice_details():
        if "invoices_list" not in st.session_state:
            st.session_state.invoices_list = []

        invoices_df_map = st.session_state.invoices_df_template.copy()

        if 'Tenant First Name' in master_df.columns and 'Tenant Last Name' in master_df.columns:
            master_df['Tenant(s) Name'] = master_df.apply(
                lambda row: f"{row['Tenant First Name']} {row['Tenant Last Name']}".strip()
                if pd.isna(row['Tenant(s) Name']) or str(row['Tenant(s) Name']).strip() == ''
                else row['Tenant(s) Name'],
                axis=1
            )

            if 'invoices_df_template' in st.session_state:
                invoices_df = st.session_state['invoices_df_template']
                st.session_state.invoices_df = invoices_df

                gf.find_invoices_lists(invoices_df_map)

                def find_property_details(property_name, property_list):
                    property_name_clean = gf.remove_id_in_brackets(property_name).strip().lower()
                    for cell in property_list:
                        if property_name_clean == gf.remove_id_in_brackets(cell).strip().lower():
                            return cell
                    return None

                def find_tenant_details(tenant_name, tenant_list):
                    if pd.isna(tenant_name) or tenant_name.strip().lower() == 'nan':
                        return None
                    tenant_name_clean = gf.remove_id_in_brackets(tenant_name).strip().lower()
                    for cell in tenant_list:
                        if tenant_name_clean == gf.remove_id_in_brackets(cell).strip().lower():
                            return cell
                    return None

                # Add property details to master_df
                master_df['property_details'] = master_df['Property Name'].apply(
                    lambda x: find_property_details(x, st.session_state.property_list) if isinstance(x, str) else None
                )
                # Only log if mapping failed
                master_df['Log'] = master_df.apply(
                    lambda row: str(row['Log']) + 'Invoices: Property not mapped | \n'
                    if row['property_details'] is None else str(row['Log']),
                    axis=1
                )

                # Add tenant details to master_df
                master_df['tenant_details'] = master_df['Tenant(s) Name'].apply(
                    lambda x: find_tenant_details(x, st.session_state.tenants_list) if isinstance(x, str) else None
                )
                master_df['Log'] = master_df.apply(
                    lambda row: str(row['Log']) + 'Invoices: Tenant not mapped | \n'
                    if row['tenant_details'] is None else str(row['Log']),
                    axis=1
                )
    map_invoice_details()



    def map_payment_details():
        payments_df_map = st.session_state['payments_df'].copy()

        if 'Landlord First Name' in master_df.columns and 'Landlord Last Name' in master_df.columns:
            master_df['Landlord(s) Name'] = master_df.apply(
                lambda row: f"{row['Landlord First Name']} {row['Landlord Last Name']}".strip()
                if pd.isna(row['Landlord(s) Name']) or str(row['Landlord(s) Name']).strip() == ''
                else row['Landlord(s) Name'],
                axis=1
            )

        payments_df_map = payments_df_map.dropna(how='all').reset_index(drop=True)
        gf.find_payments_lists(payments_df_map)

        def find_property_details(property_name, property_list):
            property_name_clean = gf.remove_id_in_brackets(property_name).strip().lower()
            for cell in property_list:
                if property_name_clean == gf.remove_id_in_brackets(cell).strip().lower():
                    return cell
            return None

        def find_beneficiary_details(beneficiary_name, beneficiary_list):
            if pd.isna(beneficiary_name) or beneficiary_name.strip().lower() == 'nan':
                return None
            beneficiary_name_clean = gf.remove_id_in_brackets(beneficiary_name).strip().lower()
            for cell in beneficiary_list:
                if beneficiary_name_clean == gf.remove_id_in_brackets(cell).strip().lower():
                    return cell
            return None

        # Map properties
        master_df['property_details'] = master_df['Property Name'].apply(
            lambda x: find_property_details(x, st.session_state.property_list) if isinstance(x, str) else None
        )
        master_df['Log'] = master_df.apply(
            lambda row: str(row['Log']) + 'Payments: Property not mapped | \n'
            if row['property_details'] is None else str(row['Log']),
            axis=1
        )

        # Map beneficiaries
        master_df['beneficiary_details'] = master_df['Landlord(s) Name'].apply(
            lambda x: find_beneficiary_details(x, st.session_state.beneficiaries_list) if isinstance(x, str) else None
        )
        master_df['Log'] = master_df.apply(
            lambda row: str(row['Log']) + 'Payments: Landlord not mapped | \n'
            if row['beneficiary_details'] is None else str(row['Log']),
            axis=1
        )
    st.toast("🚧 Building Payments",duration=2)
    time.sleep(1)
    map_payment_details()


    gf.split_pp_id(payments_migration, "Property")
    gf.split_pp_id(invoices_migration, "Property")
    gf.split_pp_id(payments_migration, "Beneficiary")
    gf.split_pp_id(invoices_migration, "Tenant")


    master_df['Prop ID'] = master_df['Prop ID'].astype(str)
    master_df['Ten ID'] = master_df['Ten ID'].astype(str)
    master_df['LL ID'] = master_df['LL ID'].astype(str)






    # Filter payments_migration export to exclude properties that aren't on the master
    master_property_ids = master_df['Prop ID'].unique()
    payments_migration = payments_migration[payments_migration['Property ID'].astype(str).isin(master_property_ids)]
    # Filter invoices_migration to exclude properties that aren't on the master
    invoices_migration = invoices_migration[invoices_migration['Property ID'].astype(str).isin(master_property_ids)]


# Update old filtered export with new IDs

# payments
    # Payments replace property with new property_details
    payments_property_mapping = master_df.set_index('Prop ID')['property_details'].to_dict()
    payments_migration['Property'] = payments_migration['Property ID'].map(payments_property_mapping)

    # Payments replace [c] benef with agent_predefined
    payments_migration.loc[payments_migration['Beneficiary'].str.contains(r'\[C\]', na=False), 'Beneficiary'
    ] = st.session_state.agent_predefined

    # Payments replace remaining benef that dont include [C] with new beneficiary_details
    payments_owner_mapping = master_df.set_index('LL ID')['beneficiary_details'].to_dict()
    mask = ~payments_migration['Beneficiary'].astype(str).str.contains(r'\[C\]', na=False)
    payments_migration.loc[mask, 'Beneficiary'] = payments_migration.loc[mask, 'Beneficiary ID'].map(
        payments_owner_mapping)

    # Drop rows where Category == "Contractor"
    if "payments_migration" in st.session_state:
        st.session_state.payments_migration = st.session_state.payments_migration[
            st.session_state.payments_migration["Category"].str.strip().str.lower() != "contractor"
            ].reset_index(drop=True)
# invoices

    # Invoices replace property with new property_details - exclude inactive properties/tenants
    active_master = master_df[master_df.get('inactive_flag').isna()]
    invoices_property_mapping = active_master.set_index('Prop ID')['property_details'].to_dict()
    invoices_migration['Property'] = invoices_migration['Property ID'].map(invoices_property_mapping)

    # Invoices replace tenant with new property_details
    invoices_migration['Tenant ID'] = invoices_migration['Tenant ID'].astype(str)
    invoices_tenant_mapping = active_master.set_index('Ten ID')['tenant_details'].to_dict()
    invoices_migration['Tenant'] = invoices_migration['Tenant ID'].map(invoices_tenant_mapping)


    #  delete ID
    invoices_migration['ID'] = None
    payments_migration['ID'] = None
    payments_migration['Group Id'] = None



# Add Future Dated Invoices

    # filter master to see tenantstauts=futuredated and property_details is not na
    adhoc_master = master_df[(master_df['Tenant Status'] == 'Future Dated') & (master_df['property_details'].notna())]
    # create blank inv template to add adhoc form master
    adhoc_invoices = pd.DataFrame(columns=invoices_migration.columns)
    column_map = {
        'property_details': 'Property',
        'tenant_details': 'Tenant',
        'Rent Amount': 'Gross amount',
        'Rent VAT': 'VAT',
        'Invoice Description': 'Description',
        'Invoice Start Date': 'From date'
    }

    # Rename columns in adhoc_master to match adhoc_invoices
    mapped_df = adhoc_master[list(column_map.keys())].rename(columns=column_map)
    # # Append mapped data to adhoc_invoices
    adhoc_invoices = pd.concat([adhoc_invoices, mapped_df], ignore_index=True)
    adhoc_invoices['Invoice type'] = "Rent"
    adhoc_invoices['Frequency'] = "Single"

    invoices_migration = pd.concat([invoices_migration, adhoc_invoices], ignore_index=True)



    st.session_state.invoices_migration = invoices_migration
    st.session_state.payments_migration = payments_migration

    st.session_state.portfolio_migration_step = "download_payments_migration"

if st.session_state.portfolio_migration_step == "download_payments_migration":
    transform_and_download_payments(payments_migration, 'payments_migration')
    if st.session_state.migration_payments_downloaded:

        st.session_state.portfolio_migration_step = "download_invoices_migration"
        st.rerun()

if st.session_state.portfolio_migration_step == "download_invoices_migration":
    if not st.session_state.migration_invoices_downloaded:
        transform_and_download_invoices(invoices_migration)
        if st.session_state.migration_invoices_downloaded:
            st.rerun()

    if st.session_state.migration_invoices_downloaded:
            if st.button("Quit", use_container_width=True):
                gf.delete_non_essential_session_states()
                st.rerun()




##### Add to seperate IF - opening balanes function


# Add Tenant Balances
#     tenant_balances = master_df[(master_df['Tenant Balance'] != 0)]
#     opening_balances = pd.DataFrame(columns=invoices_migration.columns)
#     column_map = {
#         'property_details': 'Property',
#         'tenant_details': 'Tenant',
#         'Tenant Balance': 'Gross amount',
#     }
#     mapped_df = tenant_balances[list(column_map.keys())].rename(columns=column_map)
#     opening_balances = pd.concat([opening_balances, mapped_df], ignore_index=True)
#
#     opening_balances['Invoice type'] = "Rent"
#     opening_balances['Frequency'] = "Single"
#     opening_balances['Description'] = "Opening Balance"
#
#     invoices_migration = pd.concat([invoices_migration, opening_balances], ignore_index=True)


# Add tenant deposit balances
#     deposit_balances = master_df[ (master_df['Tenant Deposit Balance'] != 0)]
#     opening_deposit_balances = pd.DataFrame(columns=invoices_migration.columns)
#     column_map = {
#         'property_details': 'Property',
#         'tenant_details': 'Tenant',
#         'Tenant Deposit Balance': 'Gross amount',
#     }
#     mapped_df = deposit_balances[list(column_map.keys())].rename(columns=column_map)
#     opening_deposit_balances = pd.concat([opening_deposit_balances, mapped_df], ignore_index=True)
#
#     opening_deposit_balances['Invoice type'] = "Rent"
#     opening_deposit_balances['Frequency'] = "Annual"
#     opening_deposit_balances['Description'] = "Deposit Transfer"
#     opening_deposit_balances['From date'] = "2050-01-01"
#     opening_deposit_balances['To date'] = "2050-01-02"
#     opening_deposit_balances['Payment day'] = "3"
#
#     invoices_migration = pd.concat([invoices_migration, opening_deposit_balances], ignore_index=True)
#


# Prop Acc balance invoices
#     p_a_balances = master_df[(master_df['Property Account Closing Balance'] != 0) & (master_df['Property Account Closing Balance'].notna())]
#     p_a_invoice = pd.DataFrame(columns=invoices_migration.columns)
#     p_a_column_map = {
#         'property_details': 'Property',
#         'Property Account Closing Balance': 'Gross amount',
#     }
#     mapped_df = p_a_balances[list(p_a_column_map.keys())].rename(columns=p_a_column_map)
#     p_a_invoice = pd.concat([p_a_invoice, mapped_df], ignore_index=True)
#     p_a_invoice['Frequency'] = "Single"
#     p_a_invoice['Tenant'] = st.session_state.property_account_tenant
#     p_a_invoice['Description'] = "Transfer of property account funds"
#     p_a_invoice['Invoice type'] = "Other"
#
#     invoices_migration = pd.concat([invoices_migration, p_a_invoice], ignore_index=True)



# Prop Acc balance paym
#
#     p_a_paym = pd.DataFrame(columns=payments_migration.columns)
#     mapped_df = p_a_balances[list(p_a_column_map.keys())].rename(columns=p_a_column_map)
#     p_a_paym = pd.concat([p_a_paym, mapped_df], ignore_index=True)
#     p_a_paym['Frequency'] = "Single"
#     p_a_paym['Category'] = "Property account"
#     p_a_paym['Description'] = "Transfer of property account funds"
#     p_a_paym['Use money from'] = st.session_state.property_account_tenant
#     p_a_paym['No commission'] = "Y"
#     p_a_paym['No commission amount'] = p_a_paym['Gross amount']
#
#     payments_migration = pd.concat([payments_migration, p_a_paym], ignore_index=True)
#
#
# # delete properties that couldnt be mapped i.e on the master but not on new platform
#     invoices_migration = invoices_migration[invoices_migration['Property'].notna()]
#     invoices_migration = invoices_migration[invoices_migration['Tenant'].notna()]
#     payments_migration = payments_migration[payments_migration['Property'].notna()]
#
#
#     payments_migration = payments_migration.drop_duplicates()
#     payments_migration = payments_migration.drop(columns=["Property ID","Beneficiary ID"])
#     invoices_migration = invoices_migration.drop_duplicates()
#     invoices_migration = invoices_migration.drop(columns=["Property ID", "Tenant ID"])
#     invoices_migration = invoices_migration.loc[:, ~invoices_migration.columns.str.contains('^Unnamed')]
#     payments_migration = payments_migration.loc[:, ~payments_migration.columns.str.contains('^Unnamed')]
#



