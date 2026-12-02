import streamlit as st
import global_functions as gf
import pandas as pd
import json
import zipfile
from io import BytesIO
import calendar
from pathlib import Path
import base64

from session_tracking import log_event_with_attachment, log_event


st.set_page_config(layout="wide")

def df_to_json_safe(df):
    if df is None:
        return "[]"
    df_export = df.copy()
    for col in df_export.select_dtypes(include=["datetime64[ns]", "datetime64[ns, UTC]"]).columns:
        # Replace NaT with None before converting to string
        df_export[col] = df_export[col].apply(
            lambda x: x.strftime('%Y-%m-%d %H:%M:%S') if pd.notna(x) else None)
    return json.dumps(df_export.to_dict(orient='records'))

st.markdown("<h2 style='text-align: center; font-family: Arial, sans-serif;'>iGrow Report</h2>", unsafe_allow_html=True)
st.write("\n")
st.write("\n")

all_properties_df = st.session_state.get('all_properties_df')
invoices_df = st.session_state.get('invoices_df')
tenants_expired_df = st.session_state.get('tenants_expired_df')
arrears_df = st.session_state.get('arrears_df')
tenants_balance_df = st.session_state.get('tenants_balance_df')
occupied_without_utilities = st.session_state.get('occupied_without_utilities')
icdn_df = st.session_state.get('icdn_df')


if "igrow_step" not in st.session_state:
    st.session_state.igrow_step = "select_files"

if st.session_state.igrow_step == "select_files":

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
    tab1, tab2 = st.tabs(["Upload New Files", "Load From Archives And Append"])


    with tab1:
        st.write("\n")
        st.write("\n")

        st.info("""
        Please export and upload the following reports.
    
         - Tenant Balances (Async report - Download first)
         - All Properties
         - Invoices Export
         - Tenants Expired  
         - Invoices, Credit & Debit Notes
    
        """)

        st.write("\n")

        gf.process_uploaded_files(
            file_mappings={
                "all_properties": "all_properties_df",
                "invoices": "invoices_df",
                "tenants_expired": "tenants_expired_df",
                "tenants_with_balance": "tenants_balance_df",
                "icdn": "icdn_df",
            },
            session_step_key="igrow_step",
            next_step_value="select_month"
        )
    with tab2:
        st.write("\n")
        st.write("\n")

        st.write("Build a multi-period dashboard with files from archives")
        st.write("\n")

        # Fetch all iGrow Reports from database
        try:
            conn = gf.get_mysql_conn()
            cursor = conn.cursor(dictionary=True)

            query = """
                SELECT id, event_data, file_name, timestamp, attachment_data, email
                FROM events
                WHERE event_type = %s
                ORDER BY timestamp DESC
            """
            cursor.execute(query, ("iGrow Report",))
            archived_reports = cursor.fetchall()
            cursor.close()
            conn.close()

            if not archived_reports:
                st.warning("No archived iGrow Reports found in the database.")
            else:

                # Display with checkboxes
                selected_reports = []
                for report in archived_reports:
                    col1, col2, col3, col4 = st.columns([1, 3, 2, 2])

                    with col1:
                        include = st.checkbox(
                            "Include",
                            key=f"include_{report['id']}",
                            label_visibility="collapsed"
                        )

                    with col2:
                        st.write(report['file_name'])

                    with col3:
                        st.write(report['timestamp'].strftime('%Y-%m-%d %H:%M:%S'))

                    with col4:
                        st.write(report['email'] if report['email'] else "Unknown")

                    if include:
                        selected_reports.append(report)

                if selected_reports:
                    st.write("\n")

                    st.write(f"**{len(selected_reports)} reports selected**")
                    st.write("\n")

                    if st.button("Build", type="primary", use_container_width=True):
                        log_event("iGrow Report Archives","Loaded dashboard from archives")
                        with st.spinner("Loading archived data and building dashboard...",show_time=True, width="stretch"):
                            try:
                                month_data = {}

                                for report in selected_reports:
                                    file_name = report['file_name']

                                    try:
                                        if 'Dashboard_' in file_name:
                                            month = file_name.replace('Dashboard_', '').replace('.xlsx', '')

                                            excel_bytes = report['attachment_data']
                                            excel_file = BytesIO(excel_bytes)

                                            with pd.ExcelFile(excel_file) as xls:
                                                month_data[month] = {
                                                    'all_properties': pd.read_excel(xls, 'AllProperties'),
                                                    'occupied': pd.read_excel(xls, 'Occupied'),
                                                    'vacant': pd.read_excel(xls, 'Vacant'),
                                                    'lost': pd.read_excel(xls, 'Lost'),
                                                    'occupied_invoices': pd.read_excel(xls, 'OccupiedInvoices'),
                                                    'expired_invoices': pd.read_excel(xls, 'ExpiredInvoices'),
                                                    'renewal_invoices': pd.read_excel(xls, 'RenewalInvoices'),
                                                    'arrears': pd.read_excel(xls, 'Arrears'),
                                                    'occupied_without_utilities': pd.read_excel(xls, 'WithoutUtilities')
                                                }
                                    except Exception as e:
                                        st.error(f"❌ Failed to load {file_name}: {str(e)}")
                                        continue  # Skip this report, continue with others

                                if not month_data:
                                    st.error("❌ No reports could be loaded successfully")
                                else:
                                    # Store in session state
                                    st.session_state.multiperiod_mode = True
                                    st.session_state.loaded_months = list(month_data.keys())
                                    st.session_state.month_data = month_data

                                    # Jump to dashboard
                                    st.session_state.igrow_step = "dashboard"
                                    st.rerun()

                            except Exception as e:
                                st.error(f"Error loading archived data: {str(e)}")
                                st.exception(e)
                else:
                    st.info("👆 Select one or more reports above to build a multi-period dashboard")

        except Exception as e:
            st.error(f"Failed to fetch archived reports: {e}")
            st.exception(e)

if st.session_state.igrow_step == "select_month":
    st.info("Select the month of the data you are uploading")

    st.session_state.selected_month = st.selectbox(
        "\n",
        options=list(calendar.month_name)[1:]
    )
    st.write("\n")
    if st.button("Submit",width='stretch'):
        st.session_state.igrow_step = "process_active_properties"
        st.rerun()

if st.session_state.igrow_step == "process_active_properties":

    columns_to_drop = ['PropAmount', 'PaymentsEnabled', 'PaymentsVerify', 'CustomerRef', 'PostCode']
    # Keep only the columns that exist in the DataFrame
    existing_columns_to_drop = [col for col in columns_to_drop if col in all_properties_df.columns]
    # Drop them
    all_properties_df = all_properties_df.drop(columns=existing_columns_to_drop)

    # Seperate added month and year for later filtering
    all_properties_df['StartDate'] = pd.to_datetime(all_properties_df['StartDate'], dayfirst=True, errors='coerce')
    all_properties_df['StartMonth'] = all_properties_df['StartDate'].dt.month
    all_properties_df['StartYear'] = all_properties_df['StartDate'].dt.year
    st.session_state.all_properties_df = all_properties_df

    # Helper to normalize extracted text (punctuation removal, underscores, lowercase)
    def normalize(x):
        return (
            x.where(x.notna())
             .str.replace(r'[.,/()\-\']', '', regex=True)   # Remove punctuation
             .str.replace(r'\s+', '_', regex=True)          # Convert spaces to underscores
             .str.replace(r'_+', '_', regex=True)           # Collapse multiple underscores
             .str.strip('_')                                # Remove leading/trailing underscores
             .str.lower()                                   # Lowercase for consistency
        )

    # Work off a copy of the full dataset (no row filtering)
    df = st.session_state.all_properties_df.copy()


    # Regex to identify the "Building" tag (case-insensitive with optional spacing/punctuation)
    pattern = r'(?i)\bbuilding\b\s*[:\-]?'

    # Extract building value where available (rows without "Building" remain intact)
    df['building'] = (
        df['Tags']
        .str.extract(r'(?i)\bbuilding\b\s*[:\-]?\s*([^,]+)', expand=False)
        .str.strip()
        .replace("", None)
    )

    df['building'] = normalize(df['building']).fillna("Unassigned")

    # Extract TL (case-insensitive; row remains even if no TL tag exists)
    df['team_leader'] = (
        df['Tags']
        .str.extract(r'(?i)\bTL\b\s*[:\-]?\s*([^,]+)', expand=False)
        .str.strip()
        .replace("", None)
    )
    df['team_leader'] = normalize(df['team_leader'])

    # Extract RM (same rules)
    df['regional_manager'] = (
        df['Tags']
        .str.extract(r'(?i)\bRM\b\s*[:\-]?\s*([^,]+)', expand=False)
        .str.strip()
        .replace("", None)
    )
    df['regional_manager'] = normalize(df['regional_manager'])

    df['Agent'] = df['Agent'].replace("", None)
    df['Agent'] = normalize(df['Agent']).fillna("Unassigned")

    # Fill missing TL/RM/building with "Unassigned" so groupbys work later
    df['team_leader'] = df['team_leader'].fillna("Unassigned")
    df['regional_manager'] = df['regional_manager'].fillna("Unassigned")
    df['building'] = df['building'].fillna("Unassigned")

    # now reclean names for ui
    def recorrect_name(x):
        return (
            x.where(x.notna())
            .str.replace("_", " ", regex=False)
            .str.strip()
            .str.title()
        )


    for col in ['building', 'team_leader', 'regional_manager','Agent']:
        df[col] = recorrect_name(df[col])


    # ensure property id is string
    df['No'] = df['No'].astype(str)


    # All
    st.session_state.all_properties_df = df

    # Active

    active_properties = df[df['Status'] == 'Active']
    st.session_state.active_properties = active_properties

    # Filter for Archived properties with a non-empty EndDate
    archived_properties = all_properties_df[
        (all_properties_df['Status'] == 'Archived') &
        (all_properties_df['EndDate'].notna()) &
        (all_properties_df['EndDate'] != '')
        ]

    # Store in session state
    st.session_state.archived_properties = archived_properties

    st.session_state.igrow_step ="process_occupied_vacant_properties"

if st.session_state.igrow_step == "process_occupied_vacant_properties":

    # --- Drop unnecessary columns ---
    columns_to_drop = ['Description', 'Add invoice period', 'Customer reference']
    existing_columns = [col for col in columns_to_drop if col in invoices_df.columns]
    invoices_df = invoices_df.drop(columns=existing_columns)
    invoices_df = invoices_df.loc[:, ~invoices_df.columns.str.startswith('Unnamed')]

    # --- Process invoices ID;s ---
    invoices_df = gf.split_pp_id(invoices_df, 'Property')
    invoices_df = gf.split_pp_id(invoices_df, 'Tenant')
    invoices_df = invoices_df.loc[:, ~invoices_df.columns.str.contains('^Unnamed')]
    invoices_df['Property ID'] = invoices_df['Property ID'].astype(str)
    invoices_df['Tenant ID'] = invoices_df['Tenant ID'].astype(str)

    # --- Create cleaned name columns ---
    invoices_df['Property Name'] = invoices_df['Property'].str.replace(r'\s*\[.*?\]', '', regex=True).str.strip()
    invoices_df['Tenant Name'] = invoices_df['Tenant'].str.replace(r'\s*\[.*?\]', '', regex=True).str.strip()

    # --- Clean Invoice type ---
    invoices_df['Invoice type'] = invoices_df['Invoice type'].astype(str).str.strip().str.lower()

    # --- Merge relevant property info ---
    properties_info = st.session_state.active_properties[
        ['No', 'Agent', 'team_leader', 'regional_manager', 'building']].copy()
    invoices_df = invoices_df.merge(
        properties_info,
        left_on='Property ID',
        right_on='No',
        how='left'
    )
    invoices_df.drop(columns=['No'], inplace=True)


    # --- Filter occupied invoices (rent or user-selected) ---
    if 'rent' in invoices_df['Invoice type'].values:
        occupied_invoices = invoices_df[invoices_df['Invoice type'] == 'rent'].copy()
    else:
        st.warning("No 'Rent' invoices found. Please select the invoice type to use.")
        available_types = invoices_df['Invoice type'].unique().tolist()
        selected_type = st.selectbox("Select Invoice Type", options=available_types)
        occupied_invoices = invoices_df[invoices_df['Invoice type'] == selected_type].copy()
    st.session_state.occupied_invoices = occupied_invoices

    # --- Identify occupied properties without a 'utilities' invoice ---
    invoice_type_to_check = 'utilities'
    if invoice_type_to_check in invoices_df['Invoice type'].values:
        selected_type = invoice_type_to_check
    else:
        st.warning(f"No '{invoice_type_to_check}' invoices found. Please select the invoice type to use.")
        available_types = invoices_df['Invoice type'].unique().tolist()
        selected_type = st.selectbox("Select Invoice Type", options=available_types)

    utilities_property_ids = invoices_df.loc[
        invoices_df['Invoice type'] == selected_type, 'Property ID'
    ].astype(str).unique()

    occupied_without_utilities = occupied_invoices[
        ~occupied_invoices['Property ID'].isin(utilities_property_ids)
    ].copy()

    # --- Ensure a DataFrame exists even if empty ---
    if occupied_without_utilities.empty:
        occupied_without_utilities = pd.DataFrame(columns=occupied_invoices.columns)

    st.session_state.occupied_without_utilities = occupied_without_utilities

    # --- Filter active_properties by occupied invoices ---
    active_properties_df = st.session_state.active_properties.copy()
    active_properties_df['No'] = active_properties_df['No'].astype(str)

    occupied_properties = active_properties_df[
        active_properties_df['No'].isin(occupied_invoices['Property ID'])
    ].copy()
    st.session_state.occupied_properties = occupied_properties

    # --- Vacant properties = active_properties NOT in occupied ---
    vacant_properties = active_properties_df[
        ~active_properties_df['No'].isin(occupied_invoices['Property ID'])
    ].copy()
    st.session_state.vacant_properties = vacant_properties

    st.session_state.igrow_step = "process_expired_leases"


if st.session_state.igrow_step == "process_expired_leases":
    # Columns to drop
    columns_to_drop = [
        'Currency', 'Balance', 'ContractID', 'EmailAddress', 'Mobile',
        'Address1', 'Address2', 'Address3', 'City', 'Province', 'PostalCode',
        'Country', 'Phone', 'Fax', 'PayerStatus', 'NotifyEmail', 'NotifySMS',
        'DepBalance', 'LastInvoice', 'LastPayment', 'LastReminder',
        'CustomerRefTenant', 'CustomerRefProperty', 'Tag'
    ]
    # Keep only columns that exist in the DataFrame
    existing_columns_to_drop = [col for col in columns_to_drop if col in tenants_expired_df.columns]
    # Drop them
    tenants_expired_df = tenants_expired_df.drop(columns=existing_columns_to_drop)

    # Ensure IDs are strings for robust matching
    tenants_expired_df['PropertyID'] = tenants_expired_df['PropertyID'].astype(str)
    active_property_ids = st.session_state.active_properties['No'].astype(str)

    # Filter tenants_expired_df to only include active properties
    active_properties_with_expired_lease = tenants_expired_df[
        tenants_expired_df['PropertyID'].isin(active_property_ids)
    ].copy()


    # Merge to get team_leader, regional_manager, and Agent from active_properties
    active_properties_with_expired_lease = active_properties_with_expired_lease.merge(
        st.session_state.active_properties[['PropertyName', 'team_leader', 'regional_manager', 'Agent','building']],
        how='left'
    )

    st.session_state.active_properties_with_expired_lease = active_properties_with_expired_lease

    # st.write(active_properties_with_expired_lease)

    st.session_state.igrow_step = 'process_arrears'

if st.session_state.igrow_step == "process_arrears":
    # Columns to drop
    columns_to_drop = [
        'DepositID', 'Currency', 'ContractID', 'EmailAddress', 'Mobile',
        'Address1', 'Address2', 'Address3', 'City', 'Province', 'PostalCode',
        'Country', 'Phone', 'Fax', 'NotifyEmail', 'NotifySMS', 'DepBalance',
        'LastInvoice', 'LastPayment', 'LastReminder',
        'CustomerRefTenant', 'CustomerRefProperty', 'Tags'
    ]
    # Keep only columns that exist in the DataFrame
    existing_columns_to_drop = [col for col in columns_to_drop if col in tenants_balance_df.columns]
    # Drop them
    tenants_balance_df = tenants_balance_df.drop(columns=existing_columns_to_drop)

    tenants_balance_df = tenants_balance_df.rename(columns={'No': 'TenantID'})

    # Ensure columns are strings for matching

    # Columns to bring over
    cols_to_merge = ['No','building', 'regional_manager', 'team_leader']
    # Merge info from active_properties into arrears_df
    arrears_df = tenants_balance_df.merge(
        st.session_state.active_properties[cols_to_merge],
        left_on="PropertyID",
        right_on="No",
        how='left'
    )



    # convert to number then filter to arrears
    arrears_df["Balance"] = pd.to_numeric(arrears_df["Balance"], errors="coerce")
    arrears_df = arrears_df[arrears_df["Balance"] < 0]
    arrears_df["PropTenID"] = arrears_df["TenantID"].astype(str) + "-" + arrears_df["PropertyID"].astype(str)

    st.session_state.arrears_df = arrears_df


    st.session_state.igrow_step = "renewal_invoices"

if st.session_state.igrow_step == "renewal_invoices":
    # Columns to drop
    columns_to_drop = [
        'Description', 'Matched amount', 'RefNo',
        'DepositReference', 'CustomerRefTenant', 'CustomerRefProperty'
    ]
    # Keep only columns that exist in the DataFrame
    existing_columns_to_drop = [col for col in columns_to_drop if col in icdn_df.columns]
    # Drop them
    icdn_df = icdn_df.drop(columns=existing_columns_to_drop)

    # Filter Renewal Fee invoices and exclude Credit notes
    renewal_invoices = icdn_df[
        (icdn_df['InvoiceType'] == 'Renewal Fee') & (icdn_df['Type'] != 'Credit note')
        ].copy()

    if not renewal_invoices.empty:
        # Ensure matching columns are strings
        renewal_invoices['PropertyID'] = renewal_invoices['PropertyID'].astype(str)
        st.session_state.active_properties['No'] = st.session_state.active_properties['No'].astype(str)

        # Select relevant columns from properties
        properties_info = st.session_state.active_properties[
            ['No', 'Agent', 'team_leader', 'regional_manager', 'building']].copy()

        # Merge Renewal Fee invoices with properties info
        renewal_invoices = renewal_invoices.merge(
            properties_info,
            left_on='PropertyID',
            right_on='No',
            how='left'
        )

        # Drop the duplicate 'No' column after merge
        renewal_invoices.drop(columns=['No'], inplace=True)

        # Save back to session state
        st.session_state.renewal_invoices = renewal_invoices
    else:
        # No renewal invoices found - save empty DataFrame and show warning
        st.session_state.renewal_invoices = pd.DataFrame()

    # Continue to dashboard regardless of whether renewal invoices were found
    st.session_state.igrow_step = "dashboard"
    st.rerun()

if st.session_state.get("igrow_step") == "dashboard":




    multiperiod_mode = st.session_state.get("multiperiod_mode", False)

    # ===========================
    # Build dashboard only once
    # ===========================
    if not st.session_state.get("dashboard_built", False):

        # Store month data in session_state
        st.session_state['month_data_dict'] = st.session_state.get('month_data', {})

        if multiperiod_mode:
            # Multi-period mode: prepare monthly Excel data
            monthly_excel_data = {}
            for month, data in st.session_state['month_data_dict'].items():
                excel_buffer = BytesIO()
                with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                    data['all_properties'].to_excel(writer, sheet_name='AllProperties', index=False)
                    data['occupied'].to_excel(writer, sheet_name='Occupied', index=False)
                    data['vacant'].to_excel(writer, sheet_name='Vacant', index=False)
                    data['lost'].to_excel(writer, sheet_name='Lost', index=False)
                    data['occupied_invoices'].to_excel(writer, sheet_name='OccupiedInvoices', index=False)
                    data['occupied_without_utilities'].to_excel(writer, sheet_name='WithoutUtilities', index=False)
                    data['expired_invoices'].to_excel(writer, sheet_name='ExpiredInvoices', index=False)
                    data['renewal_invoices'].to_excel(writer, sheet_name='RenewalInvoices', index=False)
                    data['arrears'].to_excel(writer, sheet_name='Arrears', index=False)
                excel_buffer.seek(0)
                monthly_excel_data[month] = base64.b64encode(excel_buffer.read()).decode('utf-8')

            st.session_state['monthly_excel_data_json'] = json.dumps(monthly_excel_data)

            # Sort months chronologically
            month_options = [
                'January','February','March','April','May','June','July','August',
                'September','October','November','December'
            ]
            month_order = {m:i for i,m in enumerate(month_options)}
            available_months = sorted(st.session_state.loaded_months, key=lambda x: month_order.get(x, 999))
            st.session_state['available_months_json'] = json.dumps(available_months)

            # Use first month for display
            first_month = available_months[0]
            first_data = st.session_state['month_data_dict'][first_month]

        else:
            # Single-month mode
            first_data = {
                'all_properties': st.session_state.get('active_properties'),
                'occupied': st.session_state.get('occupied_properties'),
                'vacant': st.session_state.get('vacant_properties'),
                'lost': st.session_state.get('archived_properties'),
                'occupied_invoices': st.session_state.get('occupied_invoices'),
                'occupied_without_utilities': st.session_state.get('occupied_without_utilities'),
                'expired_invoices': st.session_state.get('active_properties_with_expired_lease'),
                'renewal_invoices': st.session_state.get('renewal_invoices'),
                'arrears': st.session_state.get('arrears_df'),
            }
            st.session_state['monthly_excel_data_json'] = json.dumps({})
            st.session_state['available_months_json'] = json.dumps([])

        # Store dataframes in session_state
        st.session_state['all_properties_df'] = first_data['all_properties']
        st.session_state['occupied_properties'] = first_data['occupied']
        st.session_state['vacant_properties'] = first_data['vacant']
        st.session_state['archived_properties'] = first_data['lost']
        st.session_state['occupied_invoices'] = first_data['occupied_invoices']

        st.session_state['occupied_without_utilities'] = first_data['occupied_without_utilities']
        st.session_state['active_properties_with_expired_lease'] = first_data['expired_invoices']
        st.session_state['renewal_invoices'] = first_data['renewal_invoices']
        st.session_state['arrears_df'] = first_data['arrears']

        # Convert to JSON
        st.session_state['json_data'] = df_to_json_safe(first_data['all_properties'])
        st.session_state['occupied_json'] = df_to_json_safe(first_data['occupied'])
        st.session_state['vacant_json'] = df_to_json_safe(first_data['vacant'])
        st.session_state['archived_json'] = df_to_json_safe(first_data['lost'])
        st.session_state['occupied_invoices_json'] = df_to_json_safe(first_data['occupied_invoices'])
        st.session_state['occupied_without_utilities_json'] = df_to_json_safe(first_data['occupied_without_utilities'])
        st.session_state['active_properties_with_expired_lease_json'] = df_to_json_safe(first_data['expired_invoices'])
        st.session_state['renewal_invoices_json'] = df_to_json_safe(first_data['renewal_invoices'])
        st.session_state['arrears_json'] = df_to_json_safe(first_data['arrears'])

        # Load HTML template
        template_path = Path(__file__).parent / "igrow_dashboard_template.html"
        with open(template_path, 'r', encoding='utf-8') as f:
            html_template = f.read()

        # Replace placeholders
        html_template = html_template.replace('{MONTHLY_EXCEL_DATA_PLACEHOLDER}', st.session_state['monthly_excel_data_json'] or '{}')
        html_template = html_template.replace('{AVAILABLE_MONTHS_PLACEHOLDER}', st.session_state['available_months_json'] or '[]')
        html_template = html_template.replace('{JSON_DATA_PLACEHOLDER}', st.session_state['json_data'])
        html_template = html_template.replace('{OCCUPIED_JSON_PLACEHOLDER}', st.session_state['occupied_json'])
        html_template = html_template.replace('{VACANT_JSON_PLACEHOLDER}', st.session_state['vacant_json'])
        html_template = html_template.replace('{ARCHIVED_JSON_PLACEHOLDER}', st.session_state['archived_json'])
        html_template = html_template.replace('{OCCUPIED_INVOICES_JSON_PLACEHOLDER}', st.session_state['occupied_invoices_json'])
        html_template = html_template.replace('{OCCUPIED_WITHOUT_UTILITIES_JSON_PLACEHOLDER}', st.session_state['occupied_without_utilities_json'])
        html_template = html_template.replace('{ARREARS_JSON_PLACEHOLDER}', st.session_state['arrears_json'])
        html_template = html_template.replace('{EXPIRED_INVOICES_JSON_PLACEHOLDER}', st.session_state['active_properties_with_expired_lease_json'])
        html_template = html_template.replace('{RENEWAL_INVOICES_JSON_PLACEHOLDER}', st.session_state['renewal_invoices_json'])

        st.session_state['html_template'] = html_template


        # commented out for testing remove after
        # st.session_state['dashboard_built'] = True

    # ===========================
    # Retrieve from session_state
    # ===========================
    html_template = st.session_state['html_template']
    all_properties_df = st.session_state['all_properties_df']
    occupied_properties = st.session_state['occupied_properties']
    vacant_properties = st.session_state['vacant_properties']
    archived_properties = st.session_state['archived_properties']
    occupied_invoices = st.session_state['occupied_invoices']
    active_properties_with_expired_lease = st.session_state['active_properties_with_expired_lease']
    renewal_invoices = st.session_state['renewal_invoices']
    occupied_without_utilities = st.session_state['occupied_without_utilities']

    arrears_df = st.session_state['arrears_df']
    month_data_dict = st.session_state['month_data_dict']


    # ===========================
    # Download buttons
    # ===========================
    if not multiperiod_mode:
        # Single-month ZIP
        excel_buffer = BytesIO()
        with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
            all_properties_df.to_excel(writer, sheet_name='AllProperties', index=False)
            occupied_properties.to_excel(writer, sheet_name='Occupied', index=False)
            vacant_properties.to_excel(writer, sheet_name='Vacant', index=False)
            archived_properties.to_excel(writer, sheet_name='Lost', index=False)
            occupied_invoices.to_excel(writer, sheet_name='OccupiedInvoices', index=False)
            occupied_without_utilities.to_excel(writer, sheet_name="WithoutUtilities", index=False)

            active_properties_with_expired_lease.to_excel(writer, sheet_name='ExpiredInvoices', index=False)
            renewal_invoices.to_excel(writer, sheet_name='RenewalInvoices', index=False)
            arrears_df.to_excel(writer, sheet_name='Arrears', index=False)
        excel_buffer.seek(0)

        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, "w") as zf:
            zf.writestr("igrow_dashboard.html", html_template)
            zf.writestr(f"data/{st.session_state.selected_month}.xlsx", excel_buffer.getvalue())
        zip_buffer.seek(0)

        if not 'logged_event' in st.session_state:

            def clean_dataframe(df):
                """Efficiently sanitize DataFrame for Excel writing"""
                if df is None or df.empty:
                    return df

                # Work on a copy to avoid modifying originals
                df = df.copy()

                # 1. Replace inf/-inf with None (vectorized)
                df.replace([float('inf'), float('-inf')], None, inplace=True)

                # 2. Handle Excel error strings only in object columns (faster than checking all)
                error_strings = ['#N/A', '#REF!', '#VALUE!', '#DIV/0!', '#NAME?', '#NULL!', 'nan', 'None']
                object_cols = df.select_dtypes(include=['object']).columns

                if len(object_cols) > 0:
                    # Vectorized replacement for all object columns at once
                    df[object_cols] = df[object_cols].replace(error_strings, None)

                    # Strip whitespace (vectorized)
                    for col in object_cols:
                        if df[col].dtype == 'object':
                            df[col] = df[col].str.strip()

                # 3. Clean column names (single operation)
                df.columns = df.columns.str.strip()

                # 4. Drop completely empty rows (single operation)
                df.dropna(how='all', inplace=True)

                return df


            # Clean all DataFrames in a dictionary comprehension (cleaner code)
            dfs = {
                'AllProperties': all_properties_df,
                'Occupied': occupied_properties,
                'Vacant': vacant_properties,
                'Lost': archived_properties,
                'OccupiedInvoices': occupied_invoices,
                'WithoutUtilities': occupied_without_utilities,
                'ExpiredInvoices': active_properties_with_expired_lease,
                'RenewalInvoices': renewal_invoices,
                'Arrears': arrears_df
            }

            cleaned_dfs = {name: clean_dataframe(df) for name, df in dfs.items()}

            # Create Excel with cleaned data
            excel_buffer = BytesIO()

            with pd.ExcelWriter(excel_buffer, engine='openpyxl') as writer:
                for sheet_name, df in cleaned_dfs.items():
                    df.to_excel(writer, sheet_name=sheet_name, index=False)

            excel_buffer.seek(0)

            # Quick validation (optional - remove if you want maximum speed)
            import zipfile

            if not zipfile.is_zipfile(excel_buffer):
                st.error("❌ Generated Excel file is corrupted - not saving")
                st.session_state.logged_event = True
            else:
                # Save to database
                excel_buffer.seek(0)
                st.session_state["current_month_excel"] = excel_buffer

                log_event_with_attachment(
                    event_type="iGrow Report",
                    event_data=f"Dashboard_{st.session_state.selected_month}",
                    df_key="current_month_excel",
                    file_type="xlsx",
                    file_name=f"Dashboard_{st.session_state.selected_month}.xlsx",
                )

                st.toast("✅ Data saved to archives")
                st.session_state.logged_event = True


        st.download_button(
            label="Download Dashboard",
            data=zip_buffer.getvalue(),
            file_name=f"iGrow_Dashboard_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.zip",
            mime="application/zip",
            use_container_width=True

        )

    else:
        # Multi-period ZIP
        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("igrow_dashboard.html", html_template)

            for month, data in month_data_dict.items():
                excel_buffer = BytesIO()
                with pd.ExcelWriter(excel_buffer, engine="openpyxl") as writer:
                    data["all_properties"].to_excel(writer, sheet_name="AllProperties", index=False)
                    data["occupied"].to_excel(writer, sheet_name="Occupied", index=False)
                    data["vacant"].to_excel(writer, sheet_name="Vacant", index=False)
                    data["lost"].to_excel(writer, sheet_name="Lost", index=False)
                    data["occupied_invoices"].to_excel(writer, sheet_name="OccupiedInvoices", index=False)
                    data["occupied_without_utilities"].to_excel(writer, sheet_name="WithoutUtilities", index=False)
                    data["expired_invoices"].to_excel(writer, sheet_name="ExpiredInvoices", index=False)
                    data["renewal_invoices"].to_excel(writer, sheet_name="RenewalInvoices", index=False)
                    data["arrears"].to_excel(writer, sheet_name="Arrears", index=False)
                excel_buffer.seek(0)
                zf.writestr(f"data/{month}.xlsx", excel_buffer.read())
        zip_buffer.seek(0)

        st.download_button(
            label="Download Dashboard",
            data=zip_buffer.getvalue(),
            file_name=f"iGrow_Dashboard_{pd.Timestamp.now().strftime('%Y%m%d_%H%M%S')}.zip",
            mime="application/zip",
            use_container_width=True
        )

    st.write("\n")
    st.write("\n")
    st.components.v1.html(html_template, height=1000, scrolling=True)


