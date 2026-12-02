import re
from datetime import date

import numpy as np
import pandas as pd
import streamlit as st
from io import BytesIO

from openpyxl.styles import Alignment, Font, PatternFill, NamedStyle
from openpyxl.utils import get_column_letter
from openpyxl.utils.dataframe import dataframe_to_rows
from openpyxl.workbook import Workbook
import global_functions as gf
from session_tracking import log_event_with_attachment

def transform_and_download_template():

    st.write("\n")
    st.write("\n")
    template_df = st.session_state.template_df

    # template_df = template_df.apply(lambda x: x.astype(str))  # Ensure everything is string
    # template_df = template_df.replace(['', 'nan', 'NaN', 'None'], None)  # Replace with None
    # template_df.to_excel('output.xlsx', index=False)

    output = BytesIO()

    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"

    # Add the dataframe to the worksheet
    for r_idx, row in enumerate(dataframe_to_rows(template_df, index=False, header=True), 1):
        for c_idx, value in enumerate(row, 1):
            ws.cell(row=r_idx, column=c_idx, value=value)

    # Payments formatting
    if 'Beneficiary' in template_df.columns:
        ben_col = template_df.columns.get_loc('Beneficiary') + 2
        ws.freeze_panes = ws.cell(row=2, column=ben_col)

        header_style = NamedStyle(name="header_style")
        header_style.font = Font(bold=True, size=12)
        header_style.alignment = Alignment(horizontal='center', vertical='center')

        for cell in ws[1]:
            cell.style = header_style

        for col_idx, column in enumerate(template_df.columns, 1):
            max_len = max(template_df[column].astype(str).map(len).max(),
                          len(column)) + 2  # Add padding
            col_letter = get_column_letter(
                col_idx)  # Use get_column_letter to convert index to valid Excel column
            ws.column_dimensions[col_letter].width = max_len
        if "VAT On Commission" not in template_df['Description'].values:
            red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

            # Get the column indexes for the columns to highlight
            cols_to_highlight = ['No commission amount', 'Gross amount']
            col_indexes = [
                template_df.columns.get_loc(col) + 1 for col in cols_to_highlight if col in template_df.columns
            ]

            # Create a named style for Number format (with two decimal places)
            number_style = NamedStyle(name="number_style", number_format='#,##0.00')

            # Find the column index of "Gross Amount"
            gross_amount_col_index = template_df.columns.get_loc('Gross amount') + 1  # +1 because openpyxl is 1-indexed

            # Apply the number style to the "Gross Amount" column
            for row in range(2, len(template_df) + 2):  # Start from row 2 to skip the header
                ws.cell(row=row, column=gross_amount_col_index).style = number_style
            # Apply the red fill to all rows (excluding header) in those columns
            for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
                for col_idx in col_indexes:
                    row[col_idx - 1].fill = red_fill

            yellow_fill = PatternFill(start_color="FFFACD", end_color="FFFACD", fill_type="solid")  # Light yellow

            # Get column index for 'Use money from' if it exists
            if 'Use money from' in template_df.columns:
                use_money_col_idx = template_df.columns.get_loc('Use money from') + 1

                # Apply the yellow fill to that column (excluding header)
                for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
                    row[use_money_col_idx - 1].fill = yellow_fill
    elif 'Tenant' in template_df.columns:
        ten_col = template_df.columns.get_loc('Tenant') + 2
        ws.freeze_panes = ws.cell(row=2, column=ten_col)

        header_style = NamedStyle(name="header_style")
        header_style.font = Font(bold=True, size=12)
        header_style.alignment = Alignment(horizontal='center', vertical='center')

        for cell in ws[1]:
            cell.style = header_style

        for col_idx, column in enumerate(template_df.columns, 1):
            max_len = max(template_df[column].astype(str).map(len).max(),
                          len(column)) + 2  # Add padding
            col_letter = get_column_letter(
                col_idx)  # Use get_column_letter to convert index to valid Excel column
            ws.column_dimensions[col_letter].width = max_len

        red_fill = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")

        # Get the column indexes for the columns to highlight
        cols_to_highlight = ['Gross amount']
        col_indexes = [
            template_df.columns.get_loc(col) + 1 for col in cols_to_highlight if col in template_df.columns
        ]

        # Create a named style for Number format (with two decimal places)
        number_style = NamedStyle(name="number_style", number_format='#,##0.00')

        # Find the column index of "Gross Amount"
        gross_amount_col_index = template_df.columns.get_loc('Gross amount') + 1  # +1 because openpyxl is 1-indexed

        # Apply the number style to the "Gross Amount" column
        for row in range(2, len(template_df) + 2):  # Start from row 2 to skip the header
            ws.cell(row=row, column=gross_amount_col_index).style = number_style
        # Apply the red fill to all rows (excluding header) in those columns
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for col_idx in col_indexes:
                row[col_idx - 1].fill = red_fill

    # Save to the BytesIO buffer
    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()

    if st.download_button(
            label="Download",
            data=xlsx_data,
            file_name=f"{st.session_state.file_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True):

        log_event_with_attachment(
            event_type="Build Templates",
            event_data=f"{st.session_state.file} Downloaded",
            df_key="template_df",
            file_type="xlsx",
            file_name=f"{st.session_state.file} - {st.session_state.session_id}.xlsx"
        )

        # gf.delete_non_essential_session_states()
        st.rerun()

    st.write("\n")
    st.write("\n")
def transform_and_download_deposit_release(df, df_key=""):



    df = gf.replace_empty_to_none(df)
    agent_name = gf.remove_id_in_brackets(st.session_state.agent_predefined)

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
        gross_amount_cell = ws.cell(row=row_idx, column=gross_amount_col)
        gross_amount_cell.number_format = '#,##0.00'

    no_comm_amt_col = df.columns.get_loc('No commission amount') + 1
    for row_idx in range(2, len(df) + 2):
        no_comm_amt_cell = ws.cell(row=row_idx, column=no_comm_amt_col)
        no_comm_amt_cell.number_format = '#,##0.00'

    wb.save(output)
    output.seek(0)
    xlsx_data = output.read()

    if st.download_button(
            label="Download",
            data=xlsx_data,
            file_name=f"Deposit Release Payments Template for {agent_name}.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            use_container_width=True
    ):
        log_event_with_attachment(
            event_type="Build Templates",
            event_data="Deposit Release Template Downloaded",
            df_key=df_key,
            file_type="xlsx",
            file_name=f"Deposit Release - {st.session_state.session_id}.xlsx"
        )

if "files_step" not in st.session_state:
    st.session_state.files_step = "default"
if "file" not in st.session_state:
    st.session_state.file = None
if st.session_state.files_step == 'default':
    st.markdown("<h1 style='text-align: center;'>Build Templates</h1>", unsafe_allow_html=True)
    st.write('\n')
    st.write('\n')
else:
    st.markdown(
        f"<h1 style='text-align: center;'>{st.session_state.file}</h1>",
        unsafe_allow_html=True
    )
if st.session_state.files_step == 'default':
    options = [

        "Launch Day - Float Template",
        "Launch Day - Arrears Template",
        "Secondary Payments - Commission VAT"]

    if "deposit_release" in st.session_state.get("user_permissions", []):
        options.append("Deposit Release")


    st.session_state.file = st.selectbox('\n', options=options, index=None)
    st.write('\n')
    st.write('\n')

    if st.session_state.file is not None:
        st.session_state.files_step = 'chosen'
        st.rerun()
if st.session_state.files_step == 'chosen':
    gf.back_button()
    st.write("\n")



    if st.session_state.file == "Launch Day - Float Template":

        if 'float_step' not in st.session_state:
            st.session_state.float_step = 'step1'
        if 'uploaded_file' not in st.session_state:
            st.session_state.uploaded_file = None

        if st.session_state.float_step == 'step1':

            st.info("""
            Upload PayProp payments export
            """)

            uploaded_file = st.file_uploader("\n", accept_multiple_files=False, type=["csv", "xlsx"])
            st.write('\n')
            st.write('\n')

            if uploaded_file is not None:
                if 'payments' not in uploaded_file.name.lower():
                    st.error("Please upload valid payments file.")
                    st.stop()

                if uploaded_file.name.endswith('.csv'):
                    st.session_state.uploaded_file = pd.read_csv(uploaded_file)
                elif uploaded_file.name.endswith('.xlsx'):
                    st.session_state.uploaded_file = pd.read_excel(uploaded_file)

                if st.session_state.uploaded_file.iloc[0:39999].isnull().all().all():
                    st.error("Error - File Empty")
                    st.stop()

            if st.session_state.uploaded_file is not None:
                st.session_state.float_step = 'step2'
                st.rerun()

        if st.session_state.float_step == 'step2':

            payments = st.session_state.uploaded_file

            template_df = payments.copy()

            # Filter df then find paym categories and use money rom from global func
            payments_lists_df = payments.copy()
            payments_lists_df = payments_lists_df[payments_lists_df['ID'].isnull()]
            gf.find_payments_lists(payments_lists_df)

            payments = payments.loc[:,~payments.columns.str.contains('^Unnamed')]

            # Filter payments
            payments = payments[payments['Category'].isin(['Owner'])]
            # payments['Property_Name'] = payments['Property'].apply(remove_id_in_brackets)

            # Populate Template
            template_df = template_df.iloc[0:0]

            template_df['Property'] = payments['Property']
            template_df['Frequency'] = "Single"
            template_df['From date'] = date.today()
            template_df['Description'] = "Transfer Of Landlord Funds Held"
            template_df['No commission'] = "Y"
            if "Status" in template_df.columns:
                template_df['Status'] = "Active"

            if 'Property account' in st.session_state.payment_categories:
                template_df['Category'] = "Property account"
                st.session_state.float_step = 'step_2_select_tenant'
                st.session_state.template_df = template_df

            else:
                with st.form('select property account', border=False):
                    st.error("Unable to find 'Property account'. Select system category from list: ")
                    category = st.selectbox('Select One...',
                                            options=['Select One...'] + st.session_state.payment_categories)
                    template_df['Category'] = category
                    st.session_state.template_df = template_df

                    if st.form_submit_button("Submit", use_container_width=True):
                        st.session_state.float_step = 'step_2_select_tenant'
                        st.rerun()

        if st.session_state.float_step == 'step_2_select_tenant':
            template_df = st.session_state.template_df
            st.info("Select 'Use Money From' - Usually a 'Movement Of Landlord Funds' Tenant")
            with st.form("Use money from", border=False):
                tenant = st.selectbox("\n", options=st.session_state.tenants_list)
                st.write("\n")
                st.write("\n")
                if st.form_submit_button("Submit", use_container_width=True):
                    if tenant == 'Any Tenant':
                        pass
                    else:
                        template_df['Use money from'] = tenant

                    st.session_state.template_df = template_df
                    st.session_state.float_step = 'step3'
                    st.rerun()
                st.write("\n")
                st.write("\n")
        if st.session_state.float_step == 'step3':
            file_name = "Float Transfer Template For Agent To Complete"
            st.session_state.file_name = file_name
            transform_and_download_template()

            # st.write(st.session_state.template)
            # st.write(payments)

    if st.session_state.file == "Launch Day - Arrears Template":
        if 'arrears_step' not in st.session_state:
            st.session_state.arrears_step = 'step1'
        if 'uploaded_file' not in st.session_state:
            st.session_state.uploaded_file = None

        if st.session_state.arrears_step == 'step1':
            st.info("""

                        Upload PayProp invoices export.

                        """)

            uploaded_file = st.file_uploader("\n", accept_multiple_files=False, type=["csv", "xlsx"])
            st.write('\n')
            st.write('\n')
            if uploaded_file is not None:
                if 'invoices' not in uploaded_file.name.lower():
                    st.error("Please upload valid invoices file.")
                    st.stop()

                if uploaded_file.name.endswith('.csv'):
                    st.session_state.uploaded_file = pd.read_csv(uploaded_file)
                elif uploaded_file.name.endswith('.xlsx'):
                    st.session_state.uploaded_file = pd.read_excel(uploaded_file)

                if st.session_state.uploaded_file.iloc[0:39999].isnull().all().all():
                    st.error("Error - File Empty")
                    st.stop()

            if st.session_state.uploaded_file is not None:
                st.session_state.arrears_step = 'step2'
                st.rerun()

        if st.session_state.arrears_step == 'step2':
            invoices = st.session_state.uploaded_file

            invoices_lists_df = invoices.copy()
            invoices_lists_df = invoices_lists_df[invoices_lists_df['ID'].isnull()]

            invoices = invoices[invoices['Property'].notna()]
            template_df = invoices.copy()

            #             find invoice types
            gf.find_invoices_lists(invoices_lists_df)

            # Populate Template
            template_df = template_df.iloc[0:0]
            template_df = template_df.loc[:,
                       ~template_df.columns.str.contains('^Unnamed')]

            template_df['Property'] = invoices['Property']
            template_df['Tenant'] = invoices['Tenant']

            template_df['Frequency'] = "Single"
            template_df['From date'] = date.today()
            template_df['Description'] = "Opening Balance - Rent Arrears"

            if "Status" in template_df.columns:
                template_df['Status'] = "Active"

            if 'Rent' in st.session_state.invoice_types:
                template_df['Invoice type'] = "Rent"
                st.session_state.arrears_step = 'step3'
                st.session_state.template_df = template_df

            else:
                with st.form('select rent', border=False):
                    st.error("Unable To Find 'Rent'. Select system category from list: ")
                    type = st.selectbox('Select One...', options=['Select One...'] + st.session_state.invoice_types)
                    template_df['Invoice type'] = type
                    st.session_state.template_df = template_df

                    if st.form_submit_button("Submit", use_container_width=True):
                        st.session_state.arrears_step = 'step3'
                        st.rerun()

        if st.session_state.arrears_step == 'step3':
            template_df = st.session_state.template_df
            st.session_state.file_name = "Tenant Opening Balances Template"
            transform_and_download_template()

    if st.session_state.file == "Secondary Payments - Commission VAT":
        if 'vat_step' not in st.session_state:
            st.session_state.vat_step = 'step1'
        if 'uploaded_file' not in st.session_state:
            st.session_state.uploaded_file = None

        if st.session_state.vat_step == 'step1':

            st.info("""
                        Upload PayProp payments export
                        
                        ___
                    
                        Note: This only applies to percentage payment rules
                        """)

            uploaded_file = st.file_uploader("\n", accept_multiple_files=False, type=["csv", "xlsx"])
            st.write('\n')
            st.write('\n')

            if uploaded_file is not None:
                if 'payments' not in uploaded_file.name.lower():
                    st.error("Please upload valid payments file.")
                    st.stop()

                if uploaded_file.name.endswith('.csv'):
                    st.session_state.uploaded_file = pd.read_csv(uploaded_file)
                elif uploaded_file.name.endswith('.xlsx'):
                    st.session_state.uploaded_file = pd.read_excel(uploaded_file)

                if st.session_state.uploaded_file.iloc[0:39999].isnull().all().all():
                    st.error("Error - File Empty")
                    st.stop()

            if st.session_state.uploaded_file is not None:
                st.session_state.vat_step = 'step2'
                st.rerun()

        if st.session_state.vat_step == 'step2':

            payments = st.session_state.uploaded_file

            payments_lists_df = payments.copy()
            payments_lists_df = payments_lists_df[payments_lists_df['ID'].isnull()]
            gf.find_payments_lists(payments_lists_df)

            payments = payments.loc[:,
                       ~payments.columns.str.contains('^Unnamed')]

            template_df = payments.copy()

            # and what if no commission category
            if 'Commission' in st.session_state.payment_categories:
                template_df = template_df[template_df['Category'].isin(['Commission'])]
                st.session_state.vat_step = 'step_2_select_beneficiary'
                st.session_state.template_df = template_df
            else:
                with st.form("missing_commission", border=False):
                    st.error("Unable to find 'Commission'. Select system category from list: ")
                    category = st.selectbox('Select One...',
                                            options=['Select One...'] + st.session_state.payment_categories)
                    template_df = template_df[template_df['Category'].isin([category])]

                    if st.form_submit_button("Submit", use_container_width=True):
                        st.session_state.template_df = template_df

                        st.session_state.vat_step = 'step_2_select_beneficiary'
                        st.rerun()

        if st.session_state.vat_step == 'step_2_select_beneficiary':
            template_df = st.session_state.template_df
            template_df = template_df[template_df['Gross percentage'].notna()]
            template_df['Gross percentage'] = template_df['Gross percentage'] * 100
            template_df['Group ID'] = template_df['ID']

            # Duplicate
            keep_cols = ['Group ID', 'Property', ]
            template_df = template_df.loc[np.repeat(template_df.index, 2)].reset_index(drop=True)
            for col in template_df.columns:
                if col not in keep_cols:
                    template_df.loc[template_df.index % 2 == 1, col] = None

            # set 16.67%
            template_df['Gross percentage'] = template_df['Gross percentage'].fillna(16.67)
            template_df.loc[template_df['Beneficiary'].isna(), 'Description'] = "VAT On Commission"

            st.info("""Select secondary beneficiary - Usually Agents Business Account""" )
            with st.form("select secondary beneficiary", border=False):
                selected_beneficiary = st.selectbox("Select Secondary Beneficiary",
                                                    options=st.session_state.beneficiaries_list)
                if st.form_submit_button("Submit", use_container_width=True):
                    template_df.loc[template_df['Beneficiary'].isna(), 'Beneficiary'] = selected_beneficiary
                    st.session_state.template_df = template_df
                    st.session_state.vat_step = 'step3'
                    st.rerun()
        if st.session_state.vat_step == 'step3':
            st.session_state.file_name = f"Secondary Payments - Commission VAT Template"

            transform_and_download_template()

            template_df = st.session_state.template_df

    if st.session_state.file == "Deposit Release":

            if 'deposit_release_step' not in st.session_state:
                st.session_state.deposit_release_step = 'step1'
            if 'uploaded_file' not in st.session_state:
                st.session_state.uploaded_file = None


            # Upload files
            if st.session_state.deposit_release_step == 'step1':

                st.info("""
                
                Deposit Releases – Creates a Payments file and generates a payment instruction for each tenant with a 'DepositBalance', to assist clients in releasing deposits held in PayProp. 
                
                Upload the below reports
               
               - Tenants All
               - Payments template
    
                            
                                   """)

                file_mappings = {"payments":"payments_deposit_release",
                                 "tenants__all":"tenants_all_deposit_release"
                                 }

                gf.process_uploaded_files(
                    file_mappings=file_mappings,
                    session_step_key='deposit_release_step',
                    next_step_value='step2'
                )
            # confirm category to use on the payments file to release deposit
            if st.session_state.deposit_release_step == 'step2':

                gf.find_payments_lists(st.session_state.payments_deposit_release)

                with st.form("'n",border=False,enter_to_submit=True):
                    st.info("Please select the **Category** for the deposit release payments")
                    deposit_release_category = st.selectbox("\n",index=None,options=st.session_state.payment_categories)
                    st.write("\n")
                    st.write("\n")

                    if st.form_submit_button("Submit",use_container_width=True):

                        if deposit_release_category is not None:
                            st.toast(f"✅ {deposit_release_category} selected",duration =3)
                            st.session_state.deposit_release_category = deposit_release_category
                            st.session_state.deposit_release_step = "step3"
                            st.rerun()

                        else:
                            st.write("\n")
                            st.write("\n")
                            st.error("Please select a category")

            # confirm beneficiary to release deposit to
            if st.session_state.deposit_release_step == 'step3':


                with st.form("'n",border=False,enter_to_submit=True):
                    st.info("Please select the **Beneficiary** for the deposit release payments")
                    deposit_release_beneficiary = st.selectbox("\n",index=None,options=st.session_state.beneficiaries_list)
                    st.write("\n")
                    st.write("\n")

                    if st.form_submit_button("Submit",use_container_width=True):

                        if deposit_release_beneficiary is not None:
                            st.toast(f"✅ {deposit_release_beneficiary} selected",duration =3)
                            st.session_state.deposit_release_beneficiary = deposit_release_beneficiary
                            st.session_state.deposit_release_step = "step4"
                            st.rerun()

                        else:
                            st.write("\n")
                            st.write("\n")
                            st.error("Please select a Beneficiary")

            # map data and download
            if st.session_state.deposit_release_step == 'step4':

                tenants_all_deposit_release = st.session_state.tenants_all_deposit_release
                payments_deposit_release = st.session_state.payments_deposit_release

    # filter tenants all to remove tenant deposit balance == 0
                tenants_all_deposit_release['DepBalance'] = pd.to_numeric(tenants_all_deposit_release['DepBalance'], errors='coerce')
                tenants_all_deposit_release = tenants_all_deposit_release[tenants_all_deposit_release['DepBalance'] != 0]

    # clear paymwnts df
                payments_deposit_release = payments_deposit_release.iloc[0:0]
    # delete unnamed columns  from payments
                payments_deposit_release = payments_deposit_release.loc[:, ~payments_deposit_release.columns.str.contains('^Unnamed')]

    # populate payments data
                payments_deposit_release['Property'] = tenants_all_deposit_release["PropertyName"] + " [" + tenants_all_deposit_release["PropertyID"] + "]"
                payments_deposit_release['Category'] = st.session_state.deposit_release_category
                payments_deposit_release['Beneficiary'] = st.session_state.deposit_release_beneficiary
                payments_deposit_release['Gross amount'] = tenants_all_deposit_release ["DepBalance"]
                payments_deposit_release['Frequency'] = "Single"
                payments_deposit_release['Description'] = "Deposit release from PayProp"
                payments_deposit_release['Use money from'] = tenants_all_deposit_release ["PayorName"] + " [" + tenants_all_deposit_release["No"] + "]"
                payments_deposit_release['No commission'] = "Y"
                payments_deposit_release['No commission amount'] = payments_deposit_release['Gross amount']
                payments_deposit_release['Enabled'] = "N"

                payments_deposit_release['No commission amount'] = payments_deposit_release['No commission amount'].astype(float)


                st.session_state.payments_deposit_release = payments_deposit_release


                transform_and_download_deposit_release(payments_deposit_release,"payments_deposit_release")

















