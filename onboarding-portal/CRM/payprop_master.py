from io import BytesIO
import global_functions as gf
import streamlit as st
import pandas as pd
import time


def build_payprop_master():
    if "properties_payprop_df" in st.session_state:
        properties_export_df = st.session_state.properties_payprop_df
    if "beneficiaries_payprop_df" in st.session_state:
        beneficiaries_export_df = st.session_state.beneficiaries_payprop_df
    if "tenants_payprop_df" in st.session_state:
        tenants_export_df = st.session_state.tenants_payprop_df

    payments_export_df = st.session_state.payments_payprop_df
    invoices_export_df = st.session_state.invoices_payprop_df
    master_template = st.session_state.master_df

    #Clear examples from template i.e drop rows
    master_template_df = pd.DataFrame(columns=master_template.columns)

    gf.find_payments_lists(payments_export_df)

    st.session_state.agent_name = st.session_state.agent_predefined_pp_master

    if 'Owner' not in payments_export_df['Category'].values:
        owner = st.selectbox("Select Owner category",options=st.session_state.payment_categories)
    else:
        owner = 'Owner'
    if 'Commission' not in payments_export_df['Category'].values:
        commission = st.selectbox("Select Commission category",options=st.session_state.payment_categories)
    else:
        commission = 'Commission'


# Filter and separate payments
    owners_df = payments_export_df[(payments_export_df['Category'] == owner) & (payments_export_df['Gross percentage'].notna())]
    owners_df = owners_df.reset_index(drop=True)

    commission_df = payments_export_df[payments_export_df['Category'] == commission]
    commission_df = commission_df.reset_index(drop=True)


#merge properties, owners, commission

    master_template_df['Properties With PayProp ID'] = owners_df['Property']
    merged_owner_df = pd.merge(master_template_df, owners_df,left_on='Properties With PayProp ID', right_on='Property', how='left')
    master_template_df['Owners With PayProp ID'] = merged_owner_df['Beneficiary']

    master_template_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = merged_owner_df['Gross percentage']
    master_template_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = pd.to_numeric(
    master_template_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'],errors='coerce')
    master_template_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] = master_template_df['Are The Rent Proceeds Split Between Multiple Bank Accounts? (100% Or 50/50, Etc.)'] * 100

    master_template_df['Beneficiary Reference'] = merged_owner_df['Beneficiary reference']
    merged_commission_df = pd.merge(master_template_df,commission_df[['Property','Gross percentage','Gross amount','VAT']],left_on='Properties With PayProp ID', right_on='Property', how='left')
    master_template_df['Commission/Management Percentage'] = merged_commission_df['Gross percentage']
    master_template_df['Commission/Management Percentage'] = pd.to_numeric(
    master_template_df['Commission/Management Percentage'], errors='coerce')
    master_template_df['Commission/Management Percentage'] = master_template_df['Commission/Management Percentage'] * 100
    master_template_df['Or Fixed Management Fee'] = merged_commission_df['Gross amount']
    master_template_df['VAT Included?'] = merged_commission_df['VAT']


    merged_invoices_df = pd.merge(master_template_df,invoices_export_df, left_on='Properties With PayProp ID',right_on='Property',how="left")
    master_template_df['Tenants With PayProp ID'] = merged_invoices_df['Tenant']
    master_template_df['Rent Amount'] = merged_invoices_df['Gross amount']
    master_template_df['Rent Frequency'] = merged_invoices_df['Frequency']
    master_template_df = master_template_df.rename(columns={'Next Due Date (If Not Monthly)':'Invoice Start Date'})
    master_template_df['Invoice Start Date'] = merged_invoices_df['From date']
    master_template_df['Tenancy End Date'] = merged_invoices_df['To date']
    master_template_df['Rent Due Date'] = merged_invoices_df['Payment day']
    master_template_df['Invoice - Customer Reference'] = merged_invoices_df['Customer reference']

    #Split ID's
    master_template_df['Property Name'] = master_template_df['Properties With PayProp ID'].str.replace(r'\s*\[.*?\]','', regex=True)
    master_template_df['Property ID'] = master_template_df['Properties With PayProp ID'].str.replace(r'.*\[([^\]]+)\]', r'\1', regex=True)
    master_template_df['Tenant(s) Name'] = master_template_df['Tenants With PayProp ID'].str.replace(r'\s*\[.*?\]','', regex=True)
    master_template_df['Tenant ID'] = master_template_df['Tenants With PayProp ID'].str.replace(r'.*\[([^\]]+)\]', r'\1', regex=True)
    master_template_df['Landlord(s) Name'] = master_template_df['Owners With PayProp ID'].str.replace(r'\s*\[.*?\]','', regex=True)
    master_template_df['Owner ID'] = master_template_df['Owners With PayProp ID'].str.replace(r'.*\[([^\]]+)\]', r'\1', regex=True)

    if "properties_payprop_df" in st.session_state:
        merged_property_df = pd.merge(master_template_df,properties_export_df,left_on='Property ID',right_on='ID',how="left")
        master_template_df['Agent/Branch'] = merged_property_df['Agent']
        master_template_df['Service Level'] = merged_property_df['Service level']
        master_template_df['Agreed Float Amount'] = merged_property_df['Prop. acc. minimum balance']
        master_template_df['Hold owner funds'] = merged_property_df['Hold owner funds']
        master_template_df['Address 1'] = merged_property_df['Address 1_y']
        master_template_df['Address 2'] = merged_property_df['Address 2_y']
        master_template_df['Address 3'] = merged_property_df['Address 3_y']
        master_template_df['City'] = merged_property_df['City_y']
        master_template_df['County'] = merged_property_df['County_y']
        master_template_df['Postcode'] = merged_property_df['Postcode_y']
        master_template_df['Country'] = merged_property_df['Country_y']
        master_template_df['Property Customer reference'] = merged_property_df['Customer reference']
        master_template_df['Property Tags'] = merged_property_df['Tags']

    if "beneficiaries_payprop_df" in st.session_state:
        merged_beneficiary_df = pd.merge(master_template_df,beneficiaries_export_df,left_on='Owner ID',right_on='ID',how="left")
        master_template_df['Landlord E-Mail Address'] = merged_beneficiary_df['E-mail address']
        master_template_df['Additional Landlord E-Mail CC'] = merged_beneficiary_df['E-mail CC']
        master_template_df['Landlord Mobile Number'] = merged_beneficiary_df['Mobile number']
        master_template_df['Landlord Additional Phone Number'] = merged_beneficiary_df['Phone number']
        master_template_df['Notify Landlord E-mail'] = merged_beneficiary_df['Notify e-mail']
        master_template_df['Notify Landlord Text'] = merged_beneficiary_df['Notify text']
        master_template_df['Notify Landlord Payment Advice'] = merged_beneficiary_df['PaymentAdvice']
        master_template_df['Landlord Contact Address 1'] = merged_beneficiary_df['Address 1_y']
        master_template_df['Landlord Contact Address 2'] = merged_beneficiary_df['Address 2_y']
        master_template_df['Landlord Contact Address 3'] = merged_beneficiary_df['Address 3_y']
        master_template_df['Landlord Contact City'] = merged_beneficiary_df['City_y']
        master_template_df['Landlord Contact County'] = merged_beneficiary_df['County_y']
        master_template_df['Landlord Contact Postcode'] = merged_beneficiary_df['Postcode_y']
        master_template_df['Landlord Contact Country'] = merged_beneficiary_df['Country_y']
        master_template_df['Landlord Account Name'] = merged_beneficiary_df['Account name']
        master_template_df['Landlord Sort Code (6 Digits No Spaces/Dashes)'] = merged_beneficiary_df['Sort code']
        master_template_df['Landlord Account Number / IBAN Number'] = merged_beneficiary_df['Account number']
        if 'SWIFT code' in merged_beneficiary_df:
            master_template_df['Landlord Swift code'] = merged_beneficiary_df['SWIFT code']
            master_template_df['Bank Country'] = merged_beneficiary_df['Bank country']
        master_template_df['Beneficiary Tags'] = merged_beneficiary_df['Tags']
        master_template_df['Beneficiary Customer reference'] = merged_beneficiary_df['Customer reference']

    if "tenants_payprop_df" in st.session_state:
        merged_tenant_df = pd.merge(master_template_df,tenants_export_df,left_on='Tenant ID',right_on='ID',how="left")
        master_template_df['Tenant E-Mail Address'] = merged_tenant_df['E-mail address']
        master_template_df['Additional Tenant E-Mail CC'] = merged_tenant_df['E-mail CC']
        master_template_df['Tenant Mobile Number'] = merged_tenant_df['Mobile number']
        master_template_df['Tenant Additional Phone Number'] = merged_tenant_df['Phone number']
        master_template_df['Invoice lead days'] = merged_tenant_df['Invoice lead days']
        master_template_df['Notify Tenant E-mail'] = merged_tenant_df['Notify e-mail']
        master_template_df['Notify Tenant Text'] = merged_tenant_df['Notify text']
        master_template_df['Tenant Address 1 (Same as Property Address. Leave blank)'] = merged_tenant_df['Address 1_y']
        master_template_df['Tenant Address 2'] = merged_tenant_df['Address 2_y']
        master_template_df['Tenant Address 3'] = merged_tenant_df['Address 3_y']
        master_template_df['Tenant City'] = merged_tenant_df['City_y']
        master_template_df['Tenant County'] = merged_tenant_df['County_y']
        master_template_df['Tenant Postcode'] = merged_tenant_df['Postcode_y']
        master_template_df['Tenant Country'] = merged_tenant_df['Country_y']
        master_template_df['Tenant Tags'] = merged_tenant_df['Tags']
        master_template_df['Tenant Customer reference'] = merged_tenant_df['Customer reference']



    agent_predefined = st.session_state.agent_predefined_pp_master

    gf.download_master()
