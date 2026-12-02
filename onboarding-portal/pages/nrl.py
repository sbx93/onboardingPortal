from openpyxl.styles import PatternFill

import re
import calendar
import numpy as np
import pandas as pd
import streamlit as st
from lxml.html import submit_form
import global_functions as gf
from session_tracking import log_event, log_event_with_attachment
from io import BytesIO
from openpyxl import Workbook
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.styles import Alignment, Font
from openpyxl.worksheet.dimensions import ColumnDimension
import re

import io
import time

st.markdown("<h2 style='text-align: center; font-family: Arial, sans-serif;'>Non Resident Landlord Reporting</h2>", unsafe_allow_html=True)
st.write("\n")
st.write("\n")

successful_payments_nrl = st.session_state.get('successful_payments_nrl')
combined_hmrc = st.session_state.get('combined_hmrc')
beneficiaries_all_nrl = st.session_state.get('beneficiaries_all_nrl')


if "nrl_step" not in st.session_state:
    st.session_state.nrl_step = "upload_files"
if st.session_state.nrl_step == "upload_files":
    st.write("\n")

    tab1, tab2 = st.tabs(["Upload Source Reports", "Load From Archives"])
    st.markdown(
        """
        <style>
        [data-baseweb="tab-list"] {
            justify-content: space-evenly !important;
            flex-wrap: wrap;
        }
        [data-baseweb="tab"] {
            flex: 1 1 auto !important;
            text-align: center !important;
            padding: 0.5rem 1rem;
            white-space: nowrap;
        }
        </style>
        """, unsafe_allow_html=True
    )
    # --- TAB 1: Upload Source Files (existing workflow) ---
    with tab1:
        st.write("\n")

        st.info("""
        Please export and upload the following reports.

         - Beneficiaries All  
         - Successful Payments — Filter by successful payments, remittance date, select dates
        """)

        st.write("\n")

        uploaded_files = st.file_uploader(
            "Upload Files",
            accept_multiple_files=True,
            type=["xlsx", "csv"]
        )

        if uploaded_files:
            for uploaded_file in uploaded_files:
                file_name = uploaded_file.name.lower()

                try:
                    if file_name.endswith(".xlsx"):
                        df = pd.read_excel(uploaded_file)
                    elif file_name.endswith(".csv"):
                        df = pd.read_csv(uploaded_file)

                    if df.empty:
                        st.error(f"{uploaded_file.name} is empty. Please upload a valid file.")
                        st.stop()

                    df = df.dropna(how='all')

                except Exception as e:
                    st.error(f"{uploaded_file.name} invalid: {e}")
                    st.stop()

                # Match by filename pattern
                if 'beneficiaries_all' in file_name:
                    st.session_state.beneficiaries_all_nrl = df
                elif 'successful_payments' in file_name:
                    st.session_state.successful_payments_nrl = df
                else:
                    st.error(f"{uploaded_file.name} does not match required files.")
                    st.stop()

        # Proceed when both datasets uploaded
        required_keys = [
            'beneficiaries_all_nrl',
            'successful_payments_nrl'
        ]

        if all(key in st.session_state for key in required_keys):
            st.session_state.nrl_step = "find_HMRC_PAYMENTS"
            st.rerun()

    # --- TAB 2: Load From Archive ---
    with tab2:
        st.write("\n")

        st.info("""
        Load a **Non-Resident Landlord Report** directly from your archives.  
        """)

        try:
            # Connect to MySQL
            conn = gf.get_mysql_conn()
            cur = conn.cursor(dictionary=True)

            # Fetch previously logged NRL Excel reports
            cur.execute("""
                SELECT id, file_name, timestamp
                FROM events
                WHERE event_type = 'Non-resident Landlord Report'
                  AND attachment_data IS NOT NULL
                  AND file_name LIKE '%.xlsx'
                ORDER BY timestamp DESC
            """)
            archives = cur.fetchall()
            cur.close()
            conn.close()

            if not archives:
                st.warning("No archived Non-Resident Landlord reports found.")
            else:
                # Dropdown mapping: "filename (timestamp)" => record_id
                options = {f"{row['file_name']} ({row['timestamp']:%Y-%m-%d %H:%M})": row['id'] for row in archives}
                selected_label = st.selectbox("Select an archived report:", options.keys(),index=None)

                if selected_label is not None:
                    record_id = options[selected_label]

                    if st.button("Load Selected Report", use_container_width=True):
                        try:
                            # Fetch the BLOB content
                            conn = gf.get_mysql_conn()
                            cur = conn.cursor(dictionary=True)
                            cur.execute("SELECT attachment_data FROM events WHERE id = %s", (record_id,))
                            row = cur.fetchone()
                            cur.close()
                            conn.close()

                            if not row or not row["attachment_data"]:
                                st.error("No file content found for this record.")
                                st.stop()

                            # Convert BLOB to DataFrame
                            file_bytes = io.BytesIO(row["attachment_data"])
                            df = pd.read_excel(file_bytes)

                            if df.empty:
                                st.error("The archived report is empty or invalid.")
                                st.stop()

                            # Save to session and proceed to Mail Merge
                            st.session_state.combined_hmrc = df
                            st.toast(f"✅ Fetched '{selected_label}'", duration=3)
                            time.sleep(1)

                            st.session_state.nrl_step = "generate_mail_merge_template"
                            st.rerun()

                        except Exception as e:
                            st.error(f"Error loading report: {e}")

        except Exception as e:
            st.error(f"Error connecting to MySQL: {e}")

if st.session_state.nrl_step == "find_HMRC_PAYMENTS":


    if 'flagged' not in successful_payments_nrl.columns:
        successful_payments_nrl['flagged'] = None

        # tag NRL payments
    st.info("Select all rows for NRL payments made to HMRC")
    st.write("Tip: Common keywords to search = HMRC, HM Revenue, Tax, NRL, Non resident. Make sure not to include, Council Tax or Admin Fees")
    st.write("\n")
    # 1) tag PAYMENTS TO HMRC
    hmrcpayments = successful_payments_nrl.copy()
    # drop C types payments
    hmrcpayments = hmrcpayments[hmrcpayments['BenType'] != 'C']
    hmrcpayments = hmrcpayments[hmrcpayments['flagged'].isna()]
    # Drop only the columns that exist in the DataFrame

    columns_to_drop = [
        'BeforeSplitAmount', 'PaidAmount', 'FormattedPaidAmount', 'VAT', 'PaymentType',
        'CurrencyBeforeSplitAmount', 'TransactionFee', 'ServiceFee', 'Status', 'Currency AfterSplitAmount',
        'RemitID', 'DiffAmount', 'TransferredDateMonth', 'BalanceAmount', 'AdjustmentAmount', 'AdjustedAmount',
        'BenReference', 'ResponsibleAgent', 'DepRef', 'PartOfAmount',
        'CustomerRefProperty', 'CustomerRefTenant', 'CustomerRefBeneficiary', 'CustomerRefInvoice','CurrencyAfterSplitAmount'
    ]

    hmrcpayments = hmrcpayments.drop(columns=[col for col in columns_to_drop if col in hmrcpayments.columns])

    # Call search func
    exclude_words = ['refund', 'admin charge', 'admin fee', 'administration charge', 'administration fee','tax deduction','return''deduction','held']   #
    filtered_df = gf.filter_dataframe_with_search_and_exclude(
        hmrcpayments,
        default_search_columns=["BeneficiaryName","BeneficiaryType"],
        exclude_keywords=exclude_words,
        label="Payment Filter"
    )


    with st.form("\n", border=False):

        # Add checkbox column if missing
        if 'selected' not in filtered_df.columns:
            filtered_df['selected'] = False
        # Define the desired starting columns

        priority_columns = ["selected", "BeneficiaryName", "BeneficiaryType", "BenDescription", "Property"]
        # Build the full column order, ensuring no duplicates
        column_order = priority_columns + [col for col in filtered_df.columns if col not in priority_columns]

        st.write('\n')
        st.write('\n')

        edited_df = st.data_editor(
            filtered_df,
            column_config={
                "selected": st.column_config.CheckboxColumn(
                    "Select Row",
                    pinned="left"
                )
            },
            column_order=column_order,
            hide_index=True,
            use_container_width=True,
        )
        st.write('\n')
        st.write('\n')

        if st.form_submit_button("Submit NRL payments made to HMRC", use_container_width=True):
                # Apply 'HMRC_PAYMENTS' tag to selected rows
                edited_df['flagged'] = edited_df.apply(
                    lambda row: "HMRC_PAYMENTS" if row['selected'] else row.get('flagged', ""), axis=1
                )

                # Merge updated flags back to the original DataFrame using index
                successful_payments_nrl.loc[edited_df.index, 'flagged'] = edited_df['flagged']

                # Save back to session state
                st.session_state.successful_payments_nrl = successful_payments_nrl
                st.rerun()
        st.write('\n')
        st.write('\n')

        st.write('Flagged Payments',successful_payments_nrl[successful_payments_nrl['flagged'] == 'HMRC_PAYMENTS'])

        st.write('\n')
        st.write('\n')


    if st.button("Proceed To Next Step",use_container_width=True):
        st.session_state.nrl_step = "find_HMRC_DEDUCTIONS"
        st.rerun()

if st.session_state.nrl_step == "find_HMRC_DEDUCTIONS":

    # tag HMRC Deductions

    st.info("Select all rows for NRL payments that have been deducted from the Owner and paid into the Property account.")
    st.write("Tip: Common keywords to search = HMRC, HM Revenue, Tax, NRL, Non resident. Make sure not to include, Council Tax or Admin Fees")
    st.write("\n")
    # 1) tag PAYMENTS TO HMRC
    hmrcdeductions = successful_payments_nrl.copy()
    # donly show G type payments, remove HMRC_PAYMENTS, only show Payor=p.a
    hmrcdeductions = hmrcdeductions[hmrcdeductions['BenType'] == 'G']
    hmrcdeductions = hmrcdeductions[hmrcdeductions['flagged'].isna()]

    # Drop only the columns that exist in the DataFrame

    columns_to_drop = [
        'BenName','BeforeSplitAmount', 'PaidAmount', 'FormattedPaidAmount', 'VAT', 'PaymentType',
        'CurrencyBeforeSplitAmount', 'TransactionFee', 'ServiceFee', 'Status', 'Currency AfterSplitAmount',
        'RemitID', 'DiffAmount', 'TransferredDateMonth', 'BalanceAmount', 'AdjustmentAmount', 'AdjustedAmount',
        'BenReference', 'ResponsibleAgent', 'DepRef', 'PartOfAmount',
        'CustomerRefProperty', 'CustomerRefTenant', 'CustomerRefBeneficiary', 'CustomerRefInvoice',
        'CurrencyAfterSplitAmount'
    ]

    hmrcdeductions = hmrcdeductions.drop(columns=[col for col in columns_to_drop if col in hmrcdeductions.columns])

    # Call search func
    # exclude_words = ['refund', 'admin charge', 'admin fee', 'administration charge', 'administration fee',
    #                  'tax deduction', 'return''deduction', 'held']  #
    filtered_df = gf.filter_dataframe_with_search_and_exclude(
        hmrcdeductions,
        default_search_columns=["BenDescription","BeneficiaryType"],
        label="Payment Filter"
    )



    with st.form("\n", border=False):
        # Add checkbox column if missing
        if 'selected' not in filtered_df.columns:
            filtered_df['selected'] = False

        # Define the desired starting columns

        priority_columns = ["selected", "BeneficiaryName", "BeneficiaryType", "BenDescription", "Property"]
        # Build the full column order, ensuring no duplicates
        column_order = priority_columns + [col for col in filtered_df.columns if col not in priority_columns]

        st.write('\n')
        st.write('\n')



        edited_df = st.data_editor(
            filtered_df,
            column_config={
                "selected": st.column_config.CheckboxColumn(
                    "Select Row",
                    pinned="left"
                )
            },
            column_order=column_order,
            hide_index=True,
            use_container_width=True,
        )

        st.write('\n')
        st.write('\n')


        if st.form_submit_button("Submit NRL deductions from Owner", use_container_width=True):
                # Apply 'HMRC_DEDUCTIONS' tag to selected rows
                edited_df['flagged'] = edited_df.apply(
                    lambda row: "HMRC_DEDUCTIONS" if row['selected'] else row.get('flagged', ""), axis=1
                )

                # Merge updated flags back to the original DataFrame using index
                successful_payments_nrl.loc[edited_df.index, 'flagged'] = edited_df['flagged']

                # Save back to session state
                st.session_state.successful_payments_nrl = successful_payments_nrl
                st.rerun()
        st.write('\n')
        st.write('\n')

        st.write('Flagged Payments',successful_payments_nrl[successful_payments_nrl['flagged'] == 'HMRC_DEDUCTIONS'])

        st.write('\n')
        st.write('\n')

    if st.button("Proceed To Next Step", use_container_width=True):
        st.session_state.nrl_step = "find_HMRC_REFUNDS"
        st.rerun()

if st.session_state.nrl_step == "find_HMRC_REFUNDS":

    # tag HMRC Deductions

    st.info("Select all rows for NRL payments that have been refunded to the Owner.")
    st.write("Tip: Common keywords to search = HMRC, HM Revenue, Tax, NRL, Non resident. Make sure not to include, Council Tax or Admin Fees")
    st.write("\n")

    # 1) tag PAYMENTS TO HMRC
    hmrcrefunds = successful_payments_nrl.copy()
    # donly show G type payments, remove HMRC_PAYMENTS, only show Payor=p.a
    hmrcrefunds = hmrcrefunds[hmrcrefunds['BenType'] == 'B']
    hmrcrefunds = hmrcrefunds[hmrcrefunds['flagged'].isna()]


    # Drop only the columns that exist in the DataFrame

    columns_to_drop = [
        'BenName','BeforeSplitAmount', 'PaidAmount', 'FormattedPaidAmount', 'VAT', 'PaymentType',
        'CurrencyBeforeSplitAmount', 'TransactionFee', 'ServiceFee', 'Status', 'Currency AfterSplitAmount',
        'RemitID', 'DiffAmount', 'TransferredDateMonth', 'BalanceAmount', 'AdjustmentAmount', 'AdjustedAmount',
        'BenReference', 'ResponsibleAgent', 'DepRef', 'PartOfAmount',
        'CustomerRefProperty', 'CustomerRefTenant', 'CustomerRefBeneficiary', 'CustomerRefInvoice',
        'CurrencyAfterSplitAmount'
    ]

    hmrcrefunds = hmrcrefunds.drop(columns=[col for col in columns_to_drop if col in hmrcrefunds.columns])

    # Call search func
    exclude_words = ['council tax','council bill']
    filtered_df = gf.filter_dataframe_with_search_and_exclude(
        hmrcrefunds,
        default_search_columns=["BenDescription","BeneficiaryType"],
        label="Payment Filter",
        exclude_keywords=exclude_words
    )

    with st.form("\n", border=False):
        # Add checkbox column if missing
        if 'selected' not in filtered_df.columns:
            filtered_df['selected'] = False

        # Define the desired starting columns

        priority_columns = ["selected", "BeneficiaryName", "BeneficiaryType", "BenDescription", "Property"]
        # Build the full column order, ensuring no duplicates
        column_order = priority_columns + [col for col in filtered_df.columns if col not in priority_columns]

        st.write('\n')
        st.write('\n')


        edited_df = st.data_editor(
            filtered_df,
            column_config={
                "selected": st.column_config.CheckboxColumn(
                    "Select Row",
                    pinned="left"
                )
            },
            column_order=column_order,
            hide_index=True,
            use_container_width=True,
        )

        st.write('\n')
        st.write('\n')


        if st.form_submit_button("Submit NRL refunds to Owner", use_container_width=True):

                # Apply 'HMRC_REFUNDS' tag to selected rows
                edited_df['flagged'] = edited_df.apply(
                    lambda row: "HMRC_REFUNDS" if row['selected'] else row.get('flagged', ""), axis=1
                )

                # Merge updated flags back to the original DataFrame using index
                successful_payments_nrl.loc[edited_df.index, 'flagged'] = edited_df['flagged']

                # Save back to session state
                st.session_state.successful_payments_nrl = successful_payments_nrl
                st.rerun()

        st.write('\n')
        st.write('\n')

        st.write('Flagged Payments',successful_payments_nrl[successful_payments_nrl['flagged'] == 'HMRC_REFUNDS'])

        st.write('\n')
        st.write('\n')

    if st.button("Proceed To Next Step", use_container_width=True):
        st.session_state.nrl_step = "filtered_s_p"
        st.rerun()

if st.session_state.nrl_step == "filtered_s_p":
    filtered_s_p = successful_payments_nrl[successful_payments_nrl['flagged'].notna() & (successful_payments_nrl['flagged'] != '')
        ]

    if filtered_s_p.empty:
        st.error("No flagged payments")
        st.session_state.nrl_step = "find_HMRC_PAYMENTS"
        st.rerun()
    else:

        # Clean TransferredDateMonth to leave just the month
        successful_payments_nrl['TransferredDateMonth'] = successful_payments_nrl['TransferredDateMonth'].str.extract(r'\((.*?)\)')
        #
        # # add column for each unique month and add a boolean if its in that month
        if not any(col in successful_payments_nrl.columns for col in
                   successful_payments_nrl['TransferredDateMonth'].dropna().astype(str).unique()):
            for month in successful_payments_nrl['TransferredDateMonth'].dropna().astype(str).unique():
                clean_month = re.sub(r'[^a-zA-Z0-9_]', '_', month)
                successful_payments_nrl[clean_month] = successful_payments_nrl['TransferredDateMonth'].eq(month)

        #
        # filter flagged by HMRC_DEDUCTION,then for each unique value in the transferred month, total the AfterSplitAmount per PropertyID
        def ensure_all_months(df, flag, all_months):
            flag_month_cols = [f"{flag} for {month}" for month in all_months]

            for col in flag_month_cols:
                if col not in df.columns:
                    df[col] = 0  # Add missing month column filled with 0

            return df


        def summarize_hmrc_flag(df, flag_value, month_columns):
            filtered_df = df[df['flagged'] == flag_value]
            results = pd.DataFrame()

            for month in month_columns:
                temp = filtered_df[filtered_df[month] == True]
                grouped = temp.groupby(['PropertyID', 'Property'])['AfterSplitAmount'].sum().reset_index()
                grouped.rename(columns={'AfterSplitAmount': f'{flag_value} for {month}'}, inplace=True)

                if results.empty:
                    results = grouped
                else:
                    results = pd.merge(results, grouped, on=['PropertyID', 'Property'], how='outer')

            # Fill NaNs with 0 before ensuring all months (important to avoid NaNs)
            results = results.fillna(0)

            # Get all months (the same month_columns passed in)
            all_months = month_columns  # or explicitly pass all_months here if needed

            # Ensure all months columns exist BEFORE adding total
            results = ensure_all_months(results, flag_value, all_months)

            # Now add TOTAL column summing all month columns for this flag
            flag_month_cols = [col for col in results.columns if col.startswith(f'{flag_value} for')]
            results[f'Total {flag_value}'] = results[flag_month_cols].sum(axis=1)

            return results


        # Define month columns once (the base month names expected)
        month_columns = [col for col in successful_payments_nrl.columns if col in [
            'January', 'February', 'March', 'April', 'May', 'June',
            'July', 'August', 'September', 'October', 'November', 'December'
        ]]

        # Summarize each flag group
        hmrc_deductions_df = summarize_hmrc_flag(successful_payments_nrl, 'HMRC_DEDUCTIONS', month_columns)
        hmrc_payments_df = summarize_hmrc_flag(successful_payments_nrl, 'HMRC_PAYMENTS', month_columns)
        hmrc_refunds_df = summarize_hmrc_flag(successful_payments_nrl, 'HMRC_REFUNDS', month_columns)

        # Now merge all three summary dfs on PropertyID + Property
        combined_hmrc = hmrc_deductions_df \
            .merge(hmrc_payments_df, on=['PropertyID', 'Property'], how='outer') \
            .merge(hmrc_refunds_df, on=['PropertyID', 'Property'], how='outer')

        combined_hmrc = combined_hmrc.fillna(0)
        st.session_state.combined_hmrc = combined_hmrc
        # st.session_state.successful_payments_nrl = successful_payments_nrl
        st.session_state.nrl_step = "expenses"

if st.session_state.nrl_step == "expenses":
    # 1. Filter for unflagged and 'Property account' entries

    # NOTE TOTAL EXPENSES EXCLUDE C TYPE PAYMENT AND OWNER PAYMENTS AND ANYTHING IDENTIFIED AS A HMRC/TAX DEDUCTION
    filtered = successful_payments_nrl[
        (successful_payments_nrl['flagged'].isna()) &
        (successful_payments_nrl['BenType'] != "C") &
        (successful_payments_nrl['BeneficiaryType'] != "Owner")
        ]

    # 2. Group by PropertyID and sum AfterSplitAmount
    grouped = filtered.groupby('PropertyID')['AfterSplitAmount'].sum().reset_index()
    grouped.columns = ['PropertyID', 'Total Expenses']

    # 3. Only merge if the column doesn't already exist
    if 'Total Expenses' not in combined_hmrc.columns:
        combined_hmrc = combined_hmrc.merge(grouped, on='PropertyID', how='left')


    # 4. (Optional) Fill NaNs with 0 if some PropertyIDs didn't match
    combined_hmrc['Total Expenses'] = \
        combined_hmrc['Total Expenses'].fillna(0)

    st.session_state.combined_hmrc = combined_hmrc
    st.session_state.nrl_step = "owners"

if st.session_state.nrl_step == "owners":
# add function if owner is missing then select from drop down
    # get owners from succeful payments first
    owners_df = successful_payments_nrl[successful_payments_nrl['BeneficiaryType'] == "Owner"]

    # Step 2: Select needed columns and drop duplicates (in case there are multiple per PropertyID)
    owners_unique = owners_df[['PropertyID', 'BenID', 'BeneficiaryName']].drop_duplicates(subset=['PropertyID'])

    # Step 3: Left merge into combined_hmrc on PropertyID
    combined_hmrc = combined_hmrc.merge(
        owners_df[['PropertyID', 'BenID', 'BeneficiaryName']],
        on='PropertyID',
        how='left'
    )

    st.session_state.combined_hmrc = combined_hmrc
    st.session_state.nrl_step = "gross_rent"

if st.session_state.nrl_step == "gross_rent":

    # 1. Total Money Processed: sum of AfterSplitAmount grouped by PropertyID (all payments)
    total_money_processed = successful_payments_nrl.groupby('PropertyID')['AfterSplitAmount'].sum().reset_index()
    total_money_processed.columns = ['PropertyID', 'Total Money Processed']

    # 2. Total Cash Received: sum of AfterSplitAmount where PaymentType == 'Incoming payment', grouped by PropertyID
    total_cash_received = successful_payments_nrl[
        successful_payments_nrl['PaymentType'] == 'Incoming payment'
        ].groupby('PropertyID')['AfterSplitAmount'].sum().reset_index()
    total_cash_received.columns = ['PropertyID', 'Total Cash Received']

    # 3. Merge totals into combined_hmrc (only if columns don't exist yet)
    if 'Total Money Processed' not in combined_hmrc.columns:
        combined_hmrc = combined_hmrc.merge(total_money_processed, on='PropertyID', how='left')

    if 'Total Cash Received' not in combined_hmrc.columns:
        combined_hmrc = combined_hmrc.merge(total_cash_received, on='PropertyID', how='left')

    # 4. Fill NaNs with 0 if no matches
    combined_hmrc['Total Money Processed'] = combined_hmrc['Total Money Processed'].fillna(0)
    combined_hmrc['Total Cash Received'] = combined_hmrc['Total Cash Received'].fillna(0)

    st.session_state.combined_hmrc = combined_hmrc
    st.session_state.nrl_step = "landlord_details"

if st.session_state.nrl_step == "landlord_details":
    # Step 1: Create the full address in beneficiaries_all by concatenating address parts with commas, skipping NaNs/empty strings
    def combine_address(row):
        parts = [
            row.get('Address1', ''),
            row.get('Address2', ''),
            row.get('Address3', ''),
            row.get('City', ''),
            row.get('PostalCode', ''),
            row.get('Province', ''),
            row.get('Country', '')
        ]
        # Filter out empty or NaN parts and join with ', '
        return ', '.join([
            str(p).strip() for p in parts
            if pd.notna(p) and str(p).strip() != ''
        ])
    beneficiaries_all_nrl['Landlord Address'] = beneficiaries_all_nrl.apply(combine_address, axis=1)

    # Step 2: Select only columns needed for merging
    address_df = beneficiaries_all_nrl[['No', 'Landlord Address', 'CustomerRefBeneficiary']].copy()

    # Step 3: Merge into combined_hmrc on BenID = No
    combined_hmrc = combined_hmrc.merge(address_df, left_on='BenID', right_on='No', how='left')

    # Step 4: Drop the extra 'No' column from merged DataFrame to clean up
    combined_hmrc.drop(columns=['No'], inplace=True)

    # Optional: Fill missing addresses and customer refs with empty strings or NaN if preferred
    combined_hmrc['Landlord Address'] = combined_hmrc['Landlord Address'].fillna('')
    combined_hmrc['CustomerRefBeneficiary'] = combined_hmrc['CustomerRefBeneficiary'].fillna('')

    st.session_state.combined_hmrc = combined_hmrc
    st.session_state.nrl_step = "transform_and_download"

if  st.session_state.nrl_step == "transform_and_download":

    # Month name to number mapping for sorting
    month_order = {month: i for i, month in enumerate(calendar.month_name) if month}

    # Define the HMRC groups
    hmrc_groups = ["HMRC_DEDUCTIONS", "HMRC_REFUNDS", "HMRC_PAYMENTS"]

    # Base and final fixed columns
    base_columns = [
        "PropertyID", "BenID", "Property", "BeneficiaryName", "Landlord Address","CustomerRefBeneficiary","Total Money Processed", "Total Cash Received","Total Expenses"]

# Check if 5 or more months in report i.e yearly report
    # Extract all columns that match "HMRC_* for <Month>" pattern
    month_col_pattern = re.compile(r'^(HMRC_\w+) for (\w+)$')
    month_matches = [
        month for col in combined_hmrc.columns
        for match in [month_col_pattern.match(col)]
        if match
        for month in [match.group(2)]
    ]
    unique_months = set(month_matches)
    # Flag: are we in yearly mode (5 or more calendar months)?
    is_yearly_report = len(unique_months) >= 5


    # Function to get columns for a group (e.g., HMRC_DEDUCTIONS), sorted by month
    def get_hmrc_columns(df_columns, prefix):
        month_cols = []
        total_col = None

        for col in df_columns:
            if col.startswith(f"{prefix} for ") and not is_yearly_report:
                # Extract the month
                for month in month_order:
                    if f"for {month}" in col:
                        month_cols.append((month_order[month], col))
                        break
            elif col == f"Total {prefix}":
                total_col = col

        # Sort and return
        month_cols_sorted = [col for _, col in sorted(month_cols)]
        return month_cols_sorted + ([total_col] if total_col else [])


    # Build full column order
    hmrc_columns = []
    for group in hmrc_groups:
        hmrc_columns.extend(get_hmrc_columns(combined_hmrc.columns, group))

    # Final desired order
    desired_order = base_columns + hmrc_columns

    # Safely reindex DataFrame
    existing_columns = [col for col in desired_order if col in combined_hmrc.columns]
    combined_hmrc = combined_hmrc[existing_columns]

    rename_map = {
        'HMRC_DEDUCTIONS': 'NRL Tax Deduction',
        'HMRC_PAYMENTS': 'Payments To HMRC',
        'HMRC_REFUNDS': 'NRL Tax Refunded To Owner'
    }


    def rename_column(col):
        for key, value in rename_map.items():
            if key in col:
                return col.replace(key, value)
        return col


    combined_hmrc.columns = [rename_column(col) for col in combined_hmrc.columns]

    combined_hmrc = combined_hmrc.drop_duplicates()


    def export_excel(df):
        wb = Workbook()
        ws = wb.active
        ws.title = "NRL Report"

        # Write data to sheet
        for r_idx, row in enumerate(dataframe_to_rows(df, index=False, header=True), 1):
            ws.append(row)
            if r_idx == 1:
                for c_idx, cell in enumerate(ws[r_idx], 1):
                    # Header styling
                    cell.font = Font(bold=True, size=13)
                    cell.alignment = Alignment(horizontal='center', vertical='center', wrap_text=True)
            else:

                for c_idx, cell in enumerate(ws[r_idx], 1):
                    cell.alignment = Alignment(horizontal='left', vertical='center', wrap_text=True)

        # Freeze top row and e
        ws.freeze_panes = 'E2'

        # Format accounting columns G to U with £ symbol
        for row in ws.iter_rows(min_row=2, min_col=7, max_col=21):
            for cell in row:
                if isinstance(cell.value, (int, float)):
                    cell.number_format = '£#,##0.00;[Red]-£#,##0.00'

        # Auto-fit column widths
        for column_cells in ws.columns:
            max_length = 0
            column_letter = column_cells[0].column_letter
            for cell in column_cells:
                try:
                    max_length = max(max_length, len(str(cell.value)) if cell.value else 0)
                except:
                    pass
            adjusted_width = max_length + 2
            ws.column_dimensions[column_letter].width = adjusted_width

        # Define yellow fill
        yellow_fill = PatternFill(start_color="FFF2CC", end_color="FFF2CC", fill_type="solid")

        # Find the column index for 'BeneficiaryName'
        beneficiary_col_idx = None
        for idx, cell in enumerate(ws[1], 1):
            if cell.value == 'BeneficiaryName':
                beneficiary_col_idx = idx
                break

        # Highlight blanks and blank-like strings
        if beneficiary_col_idx is not None:
            for row in ws.iter_rows(min_row=2, min_col=beneficiary_col_idx, max_col=beneficiary_col_idx):
                for cell in row:
                    val = str(cell.value).strip().lower() if cell.value is not None else ""
                    if len(val) == 0 or val in {"nan", "na", "n/a", "none", "null"}:
                        cell.fill = yellow_fill

        # Define rose fill color (light rose)
        rose_fill = PatternFill(start_color="FFC0CB", end_color="FFC0CB", fill_type="solid")

        # Find the index of the "Property" column
        property_col_idx = None
        for idx, cell in enumerate(ws[1], 1):
            if cell.value == "Property":
                property_col_idx = idx
                break

        if property_col_idx is not None:
            # Collect all Property values (skip header)
            property_values = [ws.cell(row=r, column=property_col_idx).value for r in range(2, ws.max_row + 1)]

            # Find duplicates (values that appear more than once)
            duplicates = set([x for x in property_values if property_values.count(x) > 1 and x is not None])

            # Highlight cells with duplicate values
            for r in range(2, ws.max_row + 1):
                cell = ws.cell(row=r, column=property_col_idx)
                if cell.value in duplicates:
                    cell.fill = rose_fill

        # Define a "good green" fill (Excel standard 'Good' green color)
        green_fill = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")

        # Find all columns where header contains 'total' (case-insensitive)
        total_columns = []
        for cell in ws[1]:
            if cell.value and 'total' in str(cell.value).lower():
                total_columns.append(cell.column)  # this is a number

        # Highlight all cells in those columns from row 1 to max_row
        for col_idx in total_columns:
            for row_idx in range(1, ws.max_row + 1):
                cell = ws.cell(row=row_idx, column=col_idx)
                cell.fill = green_fill

        # Save to BytesIO for download
        output = BytesIO()
        wb.save(output)
        output.seek(0)
        return output


    # Generate Excel with formatting
    excel_file = export_excel(combined_hmrc)

    st.write("\n")
    st.write("\n")

    if st.download_button(
        label="Download & Continue to Mail Merge Template",
        data=excel_file,
        file_name="Non-resident Landlord Report.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    ,use_container_width=True):
        log_event_with_attachment(
            event_type="Non-resident Landlord Report",
            event_data=f"Report Downloaded",
            df_key="combined_hmrc",
            file_type="xlsx",
            file_name=f"Non-resident Landlord Report.xlsx")
        st.session_state.nrl_step = "generate_mail_merge_template"
        st.rerun()

# ============================================
# FIXED: Proper Word Mail Merge Field Generation
# ============================================
from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from io import BytesIO
import streamlit as st

if st.session_state.nrl_step == "generate_mail_merge_template":


    def add_merge_field(paragraph, field_name, bold=False):
        """Insert an actual Word MERGEFIELD into a paragraph"""
        run = paragraph.add_run()

        # Create the field character for the field start
        fldChar1 = OxmlElement('w:fldChar')
        fldChar1.set(qn('w:fldCharType'), 'begin')

        # Create the field code
        instrText = OxmlElement('w:instrText')
        instrText.set(qn('xml:space'), 'preserve')
        instrText.text = f' MERGEFIELD  "{field_name}"  \\* MERGEFORMAT '

        # Create the field character for the field end
        fldChar2 = OxmlElement('w:fldChar')
        fldChar2.set(qn('w:fldCharType'), 'end')

        # Add them to the run
        run._r.append(fldChar1)
        run._r.append(instrText)
        run._r.append(fldChar2)

        if bold:
            run.font.bold = True

        return run


    def create_hmrc_mailmerge_template():
        doc = Document()

        # Title
        title = doc.add_heading("Non-Resident Landlord (NRL6) Annual Return", level=1)
        title.alignment = WD_ALIGN_PARAGRAPH.CENTER

        doc.add_paragraph(
            "\nThis document is designed for mail merge using data from the 'Non-resident Landlord Report.xlsx'.")
        doc.add_paragraph("To use this file:")
        doc.add_paragraph("1. Open in Microsoft Word.")
        doc.add_paragraph("2. Go to the Mailings tab → Select Recipients → Use an Existing List.")
        doc.add_paragraph("3. Select your exported Excel report.")
        doc.add_paragraph("4. Preview results to verify merge fields, then Finish & Merge.\n")

        doc.add_page_break()

        # --- Mail merge body layout (NRL template style) ---
        doc.add_heading("Landlord Details", level=2)

        p = doc.add_paragraph()
        p.add_run("Landlord Name: ").bold = True
        add_merge_field(p, "BeneficiaryName")

        p = doc.add_paragraph()
        p.add_run("Address: ").bold = True
        add_merge_field(p, "Landlord_Address")  # Match Excel column name exactly (with space)

        p = doc.add_paragraph()
        p.add_run("Customer Reference: ").bold = True
        add_merge_field(p, "CustomerRefBeneficiary")

        doc.add_paragraph("\n")

        doc.add_heading("Property Details", level=2)

        p = doc.add_paragraph()
        p.add_run("Property: ").bold = True
        add_merge_field(p, "Property")

        p = doc.add_paragraph()
        p.add_run("Property ID: ").bold = True
        add_merge_field(p, "PropertyID")

        doc.add_paragraph("\n")

        doc.add_heading("Financial Summary", level=2)
        table = doc.add_table(rows=1, cols=2)
        table.style = 'Table Grid'
        hdr_cells = table.rows[0].cells
        hdr_cells[0].text = 'Description'
        hdr_cells[1].text = 'Amount (£)'

        # Match these EXACTLY to your Excel column names
        financial_fields = [
            ("Total Money Processed", "Total_Money_Processed"),
            ("Total Cash Received", "Total_Cash_Received"),
            ("Total Expenses", "Total_Expenses"),
            ("NRL Tax Deducted", "Total_NRL_Tax_Deduction"),
            ("Payments to HMRC", "Total_Payments_To_HMRC"),
            ("NRL Tax Refunded to Owner", "Total_NRL_Tax_Refunded_To_Owner")
        ]

        for desc, field_name in financial_fields:
            row = table.add_row().cells
            row[0].text = desc
            # Insert merge field in second cell
            p_cell = row[1].paragraphs[0]
            add_merge_field(p_cell, field_name)

        doc.add_paragraph("\n")
        p = doc.add_paragraph(
            "I confirm that the above Non-Resident Landlord figures are correct and in accordance with HMRC reporting requirements.")
        p.paragraph_format.space_after = Pt(12)

        doc.add_paragraph("\n\n______________________________")
        doc.add_paragraph("Signature / Date")

        # Save to BytesIO
        output = BytesIO()
        doc.save(output)
        output.seek(0)
        return output


    # --- Generate and offer for download ---
    docx_file = create_hmrc_mailmerge_template()


    st.download_button(
            label="Download HMRC Mail Merge Template",
            data=docx_file,
            file_name="HMRC_NRL_MailMerge_Template.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True
        )

