import streamlit as st
import pandas as pd
import re
from global_functions import process_uploaded_files, clean_master, g_address_cleaner_w_o_delimeter

# ── Contact parser (from landlord phone column) ──────────────────────────────

UK_POSTCODE = re.compile(r'\b[A-Z]{1,2}\d{1,2}[A-Z]?\s*\d[A-Z]{2}\b', re.IGNORECASE)

def parse_contact(cell):
    if pd.isna(cell) or str(cell).strip() == '':
        return '', '', '', ''

    text = str(cell)
    emails = re.findall(r'[\w\.-]+@[\w\.-]+\.\w+', text)
    numbers_raw = re.findall(r'\b0[\d\s]{9,12}\b', text)
    numbers = [re.sub(r'\s+', '', n).strip() for n in numbers_raw]

    seen = set()
    numbers = [n for n in numbers if not (n in seen or seen.add(n))]

    mobiles = [n for n in numbers if re.match(r'^07\d{9}$', n)]
    phones = [n for n in numbers if not re.match(r'^07\d{9}$', n)]

    email = emails[0] if emails else ''
    email_cc = ', '.join(emails[1:]) if len(emails) > 1 else ''
    mobile = mobiles[0] if mobiles else ''
    phone = ', '.join(phones + mobiles[1:]) if (phones or len(mobiles) > 1) else ''

    return email, email_cc, mobile, phone


def split_address_lines(val):
    if pd.isna(val) or str(val).strip() == '':
        return '', '', ''
    text = UK_POSTCODE.sub('', str(val)).strip().strip(',').strip()
    parts = [p.strip() for p in text.split(',') if p.strip()]
    return (
    parts[0] if len(parts) > 0 else '',
    parts[1] if len(parts) > 1 else '',
    parts[2] if len(parts) > 2 else '',
    )


# ── Page ─────────────────────────────────────────────────────────────────────

st.title("Reapit Branch Export Cleaner")
st.write("Upload your Reapit branch export to clean and map to PayProp format.")

process_uploaded_files(
 file_mappings={"reapit": "master_df"},
 session_step_key="reapit_step",
 next_step_value="uploaded",
 ignore_filename_check=True,
)

if st.session_state.get("reapit_step") == "uploaded":
 df = st.session_state.master_df.copy()

 # ── Step 1: Parse landlord phone column ──────────────────────────────────
 if 'Landlord phone' in df.columns:
    df[['Landlord E-Mail Address',
    'Additional Landlord E-Mail CC',
    'Landlord Mobile Number',
    'Landlord Additional Phone Number']] = df['Landlord phone'].apply(
    lambda x: pd.Series(parse_contact(x))
    )
    df = df.drop(columns=['Landlord phone'])

 # ── Step 2: Parse tenant joint emails into CC ────────────────────────────
 joint_email_cols = [
 'Joint Tenant 1 Email',
 'Joint Tenant 2 Email',
 'Joint Tenant 3 Email',
 'Joint Tenant 4 Email',
 ]
 existing = [c for c in joint_email_cols if c in df.columns]
 if existing:
    df['Additional Tenant E-Mail CC'] = df[existing].apply(
    lambda row: '; '.join([
    str(v).strip() for v in row
    if pd.notna(v) and str(v).strip() != ''
    ]),
    axis=1
    )
    df = df.drop(columns=existing)

 # ── Step 3: Split full property address ──────────────────────────────────
 if 'Full property address' in df.columns:
 # Extract postcode first
    df['Postcode'] = df['Full property address'].apply(
    lambda x: UK_POSTCODE.search(str(x)).group().upper().strip()
    if pd.notna(x) and UK_POSTCODE.search(str(x)) else ''
    )

 # Run Ryan's cleaner for city, county, country
 df['Address 1'] = df['Full property address']
 df = g_address_cleaner_w_o_delimeter(df, ['Address 1'], 'City', entity_type='city')
 df = g_address_cleaner_w_o_delimeter(df, ['Address 1'], 'County', entity_type='county')
 df = g_address_cleaner_w_o_delimeter(df, ['Address 1'], 'Country', entity_type='country')

 # Split remainder into address lines
 df[['Address 1', 'Address 2', 'Address 3']] = df['Address 1'].apply(
    lambda x: pd.Series(split_address_lines(x))
    )
 df = df.drop(columns=['Full property address'])

 # ── Step 4: Rename columns to template names ─────────────────────────────
 rename_map = {
    'All Tenants Names': 'Tenant(s) Name',
    'Main Tenant Email': 'Tenant E-Mail Address',
    'Landlord': 'Landlord(s) Name',
    'LL Account No.': 'Landlord Account Number (8 Digits No Spaces/Dashes)',
    'LL Sort Code': 'Landlord Sort Code (6 Digits No Spaces/Dashes)',
    'Rent Frequency': 'Rent Frequency',
    'Monthly Rent': 'Rent Amount',
    'Management Fee': 'Commission/Management Percentage',
    'Landlords Home Address': 'Landlord Contact Address 1',
    'Rent Due Date': 'Rent Due Date',
    'Tenancy Role': 'Service Type/Branch',
    'LL Bank details': 'Additional Bank Information',
 }
 rename_map = {k: v for k, v in rename_map.items() if k in df.columns}
 df = df.rename(columns=rename_map)

 # ── Step 5: Drop unwanted columns ────────────────────────────────────────
 cols_to_drop = [
    'Tenancy Reference Code',
    'Rent p/w',
    'Mngmnt Fee Freq',
    'Letting Fee',
    'Main Tenant Name',
    'Joint Tenant 1 Name',
    'Joint Tenant 2 Name',
    'Joint Tenant 3 Name',
    'Joint Tenant 4 Name',
 ]
 df = df.drop(columns=[c for c in cols_to_drop if c in df.columns])

 # ── Step 6: Clean and format ──────────────────────────────────────────────
 st.session_state.master_df = df
 st.session_state.logged_in_uk = True
 st.session_state.logged_in_za = False

 clean_master()

 # ── Step 7: Preview and download ─────────────────────────────────────────
 st.success("Data cleaned successfully.")
 st.dataframe(st.session_state.master_df.head(20))

 import io
 output = io.BytesIO()
 st.session_state.master_df.to_excel(output, index=False)
 output.seek(0)

 st.download_button(
 label="Download Cleaned File",
 data=output,
 file_name="cleaned_reapit_export.xlsx",
 mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
 )