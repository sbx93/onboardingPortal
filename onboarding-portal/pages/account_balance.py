import datetime
import time
from operator import index
import pandas as pd
import streamlit as st
import global_functions as gf
import io
from io import BytesIO
import re
from collections import defaultdict
from difflib import SequenceMatcher
from session_tracking import log_event_with_attachment, log_event

st.markdown("<h2 style='text-align: center; font-family: Arial, sans-serif;'>Account Balance</h2>", unsafe_allow_html=True)
st.write("\n")
st.write("\n")

all_payments_df = st.session_state.get('all_payments_df')
icdn_df = st.session_state.get('icdn_df')
dd_movement_df = st.session_state.get('dd_movement_df')
arrears_analysis_df = st.session_state.get('arrears_analysis_df')


@st.dialog("Save")
def save_property_selection():
    """
    Show a dialog-like UI to save the selected properties with a custom name.
    Stores the selection as an event using log_event().
    """

    with st.container():
        st.markdown("### Do you want to save this property selection for next time?")

        col1, col2 = st.columns([1, 1], gap="large")

        if "save_selection" not in st.session_state:
            st.session_state.save_selection = None

        with col1:
            if st.button("✅ Yes", use_container_width=True):
                st.session_state.save_selection = "Yes"

        with col2:
            if st.button("❌ No", use_container_width=True):
                st.session_state.save_selection = "No"

        # Use the session state variable
        if st.session_state.save_selection == "Yes":
            selection_name = st.text_input("Enter a name for this property selection", value="My Selection")

            if st.button("Save Selection"):
                if not selection_name.strip():
                    st.warning("⚠️ Please provide a name for your property selection.")
                else:

                    log_event_with_attachment(
                        event_type="Account Balance",
                        event_data=f"Saved Property Selection - {selection_name}",
                        df_key="selected_properties_df",file_type="xlsx"                    )
                    st.toast(f"✅ Property selection '{selection_name}' saved!")
                    st.session_state.save_selection = None
                    st.session_state.acc_balance_step = "select_property_groups"
                    st.rerun()

        elif st.session_state.save_selection == "No":
            st.toast("Property selection not saved.")
            st.session_state.acc_balance_step = "select_property_groups"
            st.rerun()


def normalize_property(p):
    """Remove numbers, special characters, lowercase."""
    p = str(p).lower()
    p = re.sub(r'\d+', '', p)                  # remove digits
    p = re.sub(r'[^a-z\s]', '', p)            # remove non-alphabetic characters
    p = re.sub(r'\s+', ' ', p)                # normalize spaces
    return p.strip()
def auto_detect_property_groups(df, similarity_threshold=0.6):
    """
    Cluster properties by similarity using SequenceMatcher.
    Returns dict: {group_name: [properties]}
    """
    props = list(df["Property"])
    normalized = [normalize_property(p) for p in props]
    used = set()
    groups = defaultdict(list)

    for i, p in enumerate(props):
        if i in used:
            continue
        groups[p].append(p)
        used.add(i)
        for j in range(i+1, len(props)):
            if j in used:
                continue
            ratio = SequenceMatcher(None, normalized[i], normalized[j]).ratio()
            if ratio >= similarity_threshold:
                groups[p].append(props[j])
                used.add(j)
    # Only keep groups with more than 1 property
    return {k: v for k, v in groups.items() if len(v) > 1}

def property_groups_ui():
    """
    Unified UI with suggested groups wizard + manual group creation.
    Properties already assigned are removed from further selections.
    Suggested group names can be manually edited.
    Manual creation now uses tabs for either adding to existing or creating new group.
    """


    STOP_WORDS = {"unit", "road", "avenue", "street", "drive", "lane", "blvd",
                  "close", "crescent", "place", "court"}

    def suggest_group_name_from_properties(properties):
        """
        Suggest a group name based on common words in the property names,
        ignoring common stop words like 'unit', 'road', 'avenue', etc.
        """
        if not properties:
            return ""

        # Split each property into words and lowercase
        split_props = [
            set(w.lower() for w in re.findall(r'\b\w+\b', p) if w.lower() not in STOP_WORDS)
            for p in properties
        ]

        # Intersection of all property word sets
        common_words = set.intersection(*split_props)

        if not common_words:
            return ""

        # Preserve order based on first property
        first_property_words = [w for w in re.findall(r'\b\w+\b', properties[0]) if w.lower() in common_words]
        return " ".join(first_property_words)

    # -----------------------------
    # Initialize session state
    # -----------------------------
    if "property_groups" not in st.session_state:
        st.session_state.property_groups = {}
    if "current_suggested_index" not in st.session_state:
        st.session_state.current_suggested_index = 0
    if "suggested_groups_list" not in st.session_state:
        df = st.session_state.selected_properties_df
        suggested = auto_detect_property_groups(df)  # your fuzzy group detection function
        st.session_state.suggested_groups_list = list(suggested.items())  # list of (first_prop, [props])
    if "available_properties" not in st.session_state:
        st.session_state.available_properties = list(st.session_state.selected_properties_df["Property"].unique())

    # -----------------------------
    # Radio: Report on and create property groups?
    # -----------------------------
    st.info("Do you want to report on and create property groups?")
    choice = st.radio(
        "\n",
        ["No", "Yes"],
        horizontal=True,
        index=None
    )

    if choice == "No":
        st.toast("Skipping property group creation.")
        st.session_state.acc_balance_step = "filter_dd_movement"
        st.rerun()


    elif choice == "Yes":

        # -----------------------------
        # Suggested Groups Wizard
        # -----------------------------
        suggestions = st.session_state.suggested_groups_list
        idx = st.session_state.current_suggested_index

        if idx < len(suggestions):
            _, props = suggestions[idx]

            # Only include properties that haven't been assigned yet
            selectable_props = [p for p in props if p in st.session_state.available_properties]

            if not selectable_props:
                st.session_state.current_suggested_index += 1
                st.rerun()
                return

            st.markdown(f"### Suggested Group {idx + 1} of {len(suggestions)}")

            # Auto-suggest group name
            suggested_name = suggest_group_name_from_properties(selectable_props)
            group_name = st.text_input(
                "Enter a property group name",
                value="",
                placeholder=suggested_name,
                key=f"group_name_input_{idx}"
            )

            selected_props = st.multiselect(
                "Adjust properties:",
                options=selectable_props,
                default=selectable_props,
                key=f"suggested_props_{idx}"
            )

            col1, col2 = st.columns(2)
            with col1:
                if st.button("💾 Save Group", key=f"save_{idx}"):
                    if not selected_props:
                        st.warning("⚠️ Please select at least one property.")
                    else:
                        group_name_to_save = group_name.strip() if group_name.strip() else suggested_name
                        st.session_state.property_groups[group_name_to_save] = selected_props
                        # Remove assigned properties
                        st.session_state.available_properties = [
                            p for p in st.session_state.available_properties if p not in selected_props
                        ]
                        st.success(f"Saved group **{group_name_to_save}**")
                        st.session_state.current_suggested_index += 1
                        st.rerun()

            with col2:
                if st.button("❌ Skip Group", key=f"skip_{idx}"):
                    st.info(f"Skipped group **{suggested_name}**")
                    st.session_state.current_suggested_index += 1
                    st.rerun()
            return  # Stop here to show only the current suggestion

        # -----------------------------
        # Manual Group Creation (after suggestions)
        # -----------------------------
        st.markdown("### ➕ Create or Augment a Group Manually")

        if not st.session_state.available_properties:
            st.toast("✅  Property groups saved.")
            group_list = []
            for gname, props in st.session_state.property_groups.items():
                for p in props:
                    group_list.append({"GroupName": gname, "Property": p})

            st.session_state.groups_df = pd.DataFrame(group_list)

            log_event_with_attachment(
                event_type="Account Balance",
                event_data="Saved Property Groups Mapping",
                df_key="groups_df",
                file_type="xlsx",
                file_name=f"Property Groups Mapping {st.session_state.agent_name}"
            )
            st.session_state.acc_balance_step = "filter_dd_movement"
            st.rerun()

        # Tabs: add to existing vs create new
        tab1, tab2 = st.tabs(["Add to Existing Group", "Create New Group"])

        with tab1:
            existing_groups = list(st.session_state.property_groups.keys())
            if existing_groups:
                group_to_add = st.selectbox("Select an existing group", options=existing_groups)
                manual_props_existing = st.multiselect(
                    "Select properties to add",
                    options=st.session_state.available_properties,
                    key="manual_props_existing"
                )
                if st.button("💾 Add to Existing Group"):
                    if not manual_props_existing:
                        st.warning("⚠️ Please select at least one property.")
                    else:
                        st.session_state.property_groups[group_to_add].extend(manual_props_existing)
                        st.session_state.property_groups[group_to_add] = list(set(st.session_state.property_groups[group_to_add]))
                        # Remove used properties
                        st.session_state.available_properties = [
                            p for p in st.session_state.available_properties if p not in manual_props_existing
                        ]
                        st.success(f"Added properties to **{group_to_add}**")
            else:
                st.info("No existing groups available to add to.")

        with tab2:
            new_group_name = st.text_input(
                "Enter name for the new group",
                value="",
                placeholder="e.g., London Road",
                key="manual_name_new_group"
            )
            manual_props_new = st.multiselect(
                "Select properties for the new group",
                options=st.session_state.available_properties,
                key="manual_props_new"
            )
            if st.button("💾 Save New Group"):
                if not new_group_name.strip():
                    st.warning("⚠️ Please enter a group name.")
                elif not manual_props_new:
                    st.warning("⚠️ Please select at least one property.")
                else:
                    st.session_state.property_groups[new_group_name.strip()] = manual_props_new
                    # Remove used properties
                    st.session_state.available_properties = [
                        p for p in st.session_state.available_properties if p not in manual_props_new
                    ]
                    st.success(f"Saved manual group **{new_group_name.strip()}**")

        st.markdown("---")

        # -----------------------------
        # Finish and Save All Groups
        # -----------------------------
        if st.button("✅ Finish and Save All Groups"):
            if not st.session_state.property_groups:
                st.warning("⚠️ No groups created.")
                return

            group_list = []
            for gname, props in st.session_state.property_groups.items():
                for p in props:
                    group_list.append({"GroupName": gname, "Property": p})

            st.session_state.groups_df = pd.DataFrame(group_list)

            log_event_with_attachment(
                event_type="Account Balance",
                event_data="Saved Property Groups Mapping",
                df_key="groups_df",
                file_type="xlsx"
            )

            st.toast("✅  Property groups saved.")
            st.session_state.acc_balance_step = "filter_dd_movement"
            st.rerun()


if "acc_balance_step" not in st.session_state:
    st.session_state.acc_balance_step = "upload_files"
if st.session_state.acc_balance_step == "upload_files":
    st.write("\n")


    st.write("\n")

    st.info("""
    Please export and upload the following reports.

     - All Payments  
     - Arrears Analysis
     - Damage Deposit Movement
     - ICD Report
    """)

    st.write("\n")

    gf.process_uploaded_files(
        file_mappings={
            "all_payments": "all_payments_df",
            "icdn": "icdn_df",
            "damage__deposits__movement": "dd_movement_df",
            "arrearsanalysis": "arrears_analysis_df",
        },
        session_step_key="acc_balance_step",
        next_step_value="select_properties"
    )

    # st.write(all_payments_df,icdn_df,dd_movement_df)


if st.session_state.acc_balance_step == "select_properties":

    # ------------------------
    # Build unique property list
    # ------------------------
    df_all = all_payments_df[['PropertyID', 'Property']]
    df_dd = dd_movement_df[['Property ID', 'Property']].rename(columns={'Property ID': 'PropertyID'})
    df_icdn = icdn_df[['PropertyID', 'Property']]

    combined_df = pd.concat([df_all, df_dd, df_icdn], ignore_index=True)
    selected_df = combined_df.drop_duplicates(subset=['PropertyID', 'Property']).reset_index(drop=True)
    st.session_state.selected_df = selected_df

    # ------------------------
    # 1. Extract Agent Name
    # ------------------------
    # Check if any BeneficiaryType contains 'C'
    mask_c = all_payments_df['BeneficiaryType'].str.contains('C', na=False)
    if mask_c.any():
        # Take the first BeneficiaryName where condition is True
        st.session_state.agent_name = all_payments_df.loc[mask_c, 'BeneficiaryName'].iloc[0]
    else:
        st.session_state.agent_name = ""

    st.info("Filter to selected properties or select all")
    action = st.radio(
        "\n",
        options=['All Properties', 'Select Properties','Load from Archives'],
        index=None,horizontal=True
    )

    # ------------------------
    # Select manually
    # ------------------------
    if action == "Select Properties":
        selected_properties = st.multiselect(
            "Select all properties to be reported",
            options=selected_df["Property"],
            default=None
        )
        if st.button("Submit"):
            if not selected_properties:
                st.warning("⚠️ Please select at least one property.")
            else:
                st.session_state.selected_properties_df = selected_df[
                    selected_df['Property'].isin(selected_properties)
                ].reset_index(drop=True)
                save_property_selection()

    # ------------------------
    # Select all
    # ------------------------
    elif action == "All Properties":
        st.toast(f"✅ All properties selected.")
        st.session_state.selected_properties_df = selected_df.copy()
        st.session_state.acc_balance_step = "select_property_groups"
        st.rerun()

    # ------------------------
    # Load from archives
    # ------------------------
    elif action == "Load from Archives":
        try:
            conn = gf.get_mysql_conn()
            cur = conn.cursor()
            # Fetch all saved property selections attachments
            cur.execute("""
                SELECT id, event_data, file_name, attachment_data
                FROM events
                WHERE session_id = %s
                  AND event_type = 'Account Balance'
                  AND event_data LIKE 'Saved Property Selection%'
                ORDER BY timestamp DESC
            """, (st.session_state.session_id,))
            rows = cur.fetchall()
            cur.close()
            conn.close()

            if not rows:
                st.info("No saved property selections found.")
            else:
                # Extract names from event_data (after "Saved Property Selection - ")
                selection_names = [row[1].split(" - ")[-1] for row in rows]
                selection_mapping = {row[1].split(" - ")[-1]: row for row in rows}

                selected_name = st.selectbox(
                    "Select a saved property selection to load",
                    options=selection_names
                )

                if st.button("Load Selection"):
                    # Load the DataFrame from the attachment
                    row = selection_mapping[selected_name]
                    buffer = io.BytesIO(row[3])  # attachment_data
                    loaded_df = pd.read_excel(buffer, engine='openpyxl')

                    # Ensure PropertyID comparison is consistent as strings
                    loaded_property_ids = loaded_df['PropertyID'].astype(str)
                    current_property_ids = st.session_state.selected_df['PropertyID'].astype(str)

                    # Check for at least one match
                    if not any(pid in current_property_ids.values for pid in loaded_property_ids):
                        st.error("❌ Selected property records not found in uploaded file for this agent.")
                    else:

                        st.session_state.selected_properties_df = loaded_df
                        st.toast(f"✅ Loaded property selection '{selected_name}'")
                        # st.write(    st.session_state.selected_properties_df)
                        st.session_state.acc_balance_step = "select_property_groups"
                        st.rerun()

        except Exception as e:
            st.error(f"Failed to load saved property selections: {e}")
if st.session_state.acc_balance_step == "select_property_groups":
    property_groups_ui()
if st.session_state.acc_balance_step == "filter_dd_movement":
    st.toast(f"🔄 Building Damage Deposit Movement Report.")

    # Start with the selected properties
    filtered_dd_movement_df = st.session_state.selected_df.copy()

    # Prepare movement data
    movement_copy = dd_movement_df.rename(columns={"Property ID": "PropertyID"})

    # Drop the 'Property' column from movement_copy to avoid _x/_y duplication
    movement_copy = movement_copy.drop(columns=['Property'])

    # Merge on PropertyID
    filtered_dd_movement_df = filtered_dd_movement_df.merge(
        movement_copy,
        on="PropertyID",
        how="left"
    )

    # Drop rows where all movement/balance columns are None
    movement_columns = ['Opening Balance', 'In', 'Out', 'Interest', 'Fees', 'Closing Balance']
    filtered_dd_movement_df = filtered_dd_movement_df.dropna(subset=movement_columns, how='all')

    st.session_state.filtered_dd_movement_df = filtered_dd_movement_df


    st.session_state.acc_balance_step = "filter_icdn"
    # st.write(filtered_dd_movement_df)
if st.session_state.acc_balance_step == "filter_icdn":
    st.toast(f"🔄 Building Invoices, Credits and Debits Reports.")


    def build_icdn_df(filtered_icdn_df, selected_df, icdn_type, session_state_key):
        """
        Build a MultiIndex DataFrame for Invoices, Debits, or Credits and save to Streamlit session_state.

        Args:
            filtered_icdn_df (pd.DataFrame): The ICDN data filtered to selected properties.
            selected_df (pd.DataFrame): DataFrame containing PropertyID and Property for selected properties.
            icdn_type (str): One of 'Invoice', 'Debit note', 'Credit note'.
            session_state_key (str): The key under which to save the resulting DataFrame in st.session_state.
        """
        # Filter to the specific type
        icdn_data = filtered_icdn_df[filtered_icdn_df['Type'] == icdn_type].copy()

        # Get unique InvoiceType values for this type
        unique_types = icdn_data['InvoiceType'].dropna().unique()

        # Create MultiIndex columns
        columns = [('PropertyID', ''), ('Property', '')]
        for inv_type in unique_types:
            columns.append((inv_type, 'Vat Inc'))
            columns.append((inv_type, 'VAT'))

        # Create empty DataFrame with MultiIndex columns
        df = pd.DataFrame(columns=pd.MultiIndex.from_tuples(columns))

        # Fill PropertyID and Property
        df[('PropertyID', '')] = selected_df['PropertyID']
        df[('Property', '')] = selected_df['Property']

        # Group by PropertyID and InvoiceType
        grouped = icdn_data.groupby(['PropertyID', 'InvoiceType'])[['Amount', 'VAT']].sum().reset_index()

        # Map values into the MultiIndex DataFrame
        for inv_type in unique_types:
            subset = grouped[grouped['InvoiceType'] == inv_type]

            if subset.empty:
                df[(inv_type, 'Vat Inc')] = 0
                df[(inv_type, 'VAT')] = 0
                continue

            df[(inv_type, 'Vat Inc')] = df[('PropertyID', '')].map(
                dict(zip(subset['PropertyID'], subset['Amount']))
            )
            df[(inv_type, 'VAT')] = df[('PropertyID', '')].map(
                dict(zip(subset['PropertyID'], subset['VAT']))
            )

            # Fill missing with 0
            df[(inv_type, 'Vat Inc')] = df[(inv_type, 'Vat Inc')].fillna(0)
            df[(inv_type, 'VAT')] = df[(inv_type, 'VAT')].fillna(0)

        # Drop rows where all value columns are 0
        value_columns = [col for col in df.columns if col[0] not in ('PropertyID', 'Property')]
        df = df[(df[value_columns] != 0).any(axis=1)].reset_index(drop=True)

        # Save directly to session_state
        st.session_state[session_state_key] = df


    # Filter ICDN to selected properties
    filtered_icdn_df = icdn_df[icdn_df['PropertyID'].isin(st.session_state.selected_df['PropertyID'])].copy()

    # Build and save directly to session_state
    build_icdn_df(filtered_icdn_df, st.session_state.selected_df, icdn_type='Invoice', session_state_key='invoices_df')
    build_icdn_df(filtered_icdn_df, st.session_state.selected_df, icdn_type='Debit note', session_state_key='debits_df')
    build_icdn_df(filtered_icdn_df, st.session_state.selected_df, icdn_type='Credit note',session_state_key='credits_df')


    # st.write("invoices",st.session_state.invoices_df)
    # st.write("dd",st.session_state.debits_df)
    # st.write("Cd",st.session_state.credits_df)


    st.session_state.acc_balance_step = "cash_flow_statement"
if st.session_state.acc_balance_step == "cash_flow_statement":
    st.toast(f"🔄 Building Cash Flow Statement")

    # ------------------------
    # 0. Ensure numeric columns are floats
    # ------------------------
    all_payments_df['PaidAmount'] = pd.to_numeric(all_payments_df['PaidAmount'], errors='coerce').fillna(0.0)
    all_payments_df['AfterSplitAmount'] = pd.to_numeric(all_payments_df['AfterSplitAmount'], errors='coerce').fillna(0.0)
    all_payments_df['AfterSplitAmountVAT'] = pd.to_numeric(all_payments_df['AfterSplitAmountVAT'], errors='coerce').fillna(0.0)

    # ------------------------
    # 1. Deduplicate and filter Payments Received
    # ------------------------
    payments_received_df = all_payments_df.drop_duplicates(subset=['ID', 'PaidAmount']).copy()
    payments_received_df = payments_received_df[
        (payments_received_df['RemitStatus'] == 'Paid') | (payments_received_df['RemitStatus'].isna())
    ].copy()

    # ------------------------
    # 2. Failures df
    # ------------------------
    failures_df = all_payments_df[all_payments_df['RemitStatus'] == 'Failed'].copy()

    st.session_state.payments_received_df = payments_received_df
    st.session_state.failures_df = failures_df

    # ------------------------
    # 3. Sum calculations for Opening Balance
    # ------------------------
    pr_sum = payments_received_df.groupby('PropertyID')['PaidAmount'].sum()
    failures_sum = failures_df.groupby('PropertyID')['PaidAmount'].sum()
    all_payments_flagged_sum = all_payments_df.loc[all_payments_df['PartOfAmount'] == 1].groupby('PropertyID')['AfterSplitAmount'].sum()

    # ------------------------
    # 4. Define MultiIndex columns
    # ------------------------
    columns = pd.MultiIndex.from_tuples([
        ('Property', ''),
        ('Property ID', ''),
        ('Opening balance', ''),
        ('Payments Received', 'Tenant'),
        ('Payments Received', 'Property account'),
        ('Payments Received', 'Damage deposit'),
        ('Payments Received', 'Total')
    ])

    # Create empty DataFrame
    cashflow_df = pd.DataFrame(columns=columns)
    cashflow_df[('Property', '')] = st.session_state.selected_df['Property']
    cashflow_df[('Property ID', '')] = st.session_state.selected_df['PropertyID']

    # ------------------------
    # 5. Calculate Opening Balance
    # ------------------------
    cashflow_df[('Opening balance', '')] = (
        cashflow_df[('Property ID', '')].map(pr_sum).fillna(0.0)
        - cashflow_df[('Property ID', '')].map(failures_sum).fillna(0.0)
        - cashflow_df[('Property ID', '')].map(all_payments_flagged_sum).fillna(0.0)
    )

    # ------------------------
    # 6. Payments Received Sub-columns
    # ------------------------
    tenant_payments = payments_received_df.loc[
        ~payments_received_df['PaymentType'].isin(['Property account', 'Damage deposit'])
    ].groupby('PropertyID')['PaidAmount'].sum()

    property_account_payments = payments_received_df.loc[
        payments_received_df['PaymentType'] == 'Property account'
    ].groupby('PropertyID')['PaidAmount'].sum()

    damage_deposit_payments = payments_received_df.loc[
        payments_received_df['PaymentType'] == 'Damage deposit'
    ].groupby('PropertyID')['PaidAmount'].sum()

    cashflow_df[('Payments Received', 'Tenant')] = cashflow_df[('Property ID', '')].map(tenant_payments).fillna(0.0)
    cashflow_df[('Payments Received', 'Property account')] = cashflow_df[('Property ID', '')].map(property_account_payments).fillna(0.0)
    cashflow_df[('Payments Received', 'Damage deposit')] = cashflow_df[('Property ID', '')].map(damage_deposit_payments).fillna(0.0)

    cashflow_df[('Payments Received', 'Total')] = (
        cashflow_df[('Payments Received', 'Tenant')] +
        cashflow_df[('Payments Received', 'Property account')] +
        cashflow_df[('Payments Received', 'Damage deposit')]
    )

    # ------------------------
    # 7. Add BeneficiaryType columns
    # ------------------------
    unique_beneficiaries = all_payments_df['BeneficiaryType'].dropna().unique()

    for ben_type in unique_beneficiaries:
        cashflow_df[(ben_type, 'Vat Inc')] = 0.0
        cashflow_df[(ben_type, 'VAT')] = 0.0

        subset = all_payments_df[all_payments_df['BeneficiaryType'] == ben_type]
        if not subset.empty:
            grouped = subset.groupby('PropertyID')[['AfterSplitAmount', 'AfterSplitAmountVAT']].sum().reset_index()
            cashflow_df[(ben_type, 'Vat Inc')] = cashflow_df[('Property ID', '')].map(
                dict(zip(grouped['PropertyID'], grouped['AfterSplitAmount']))
            ).fillna(0.0)
            cashflow_df[(ben_type, 'VAT')] = cashflow_df[('Property ID', '')].map(
                dict(zip(grouped['PropertyID'], grouped['AfterSplitAmountVAT']))
            ).fillna(0.0)

    # ------------------------
    # 8. Round all numeric columns to 2 decimals
    # ------------------------
    for col in cashflow_df.columns:
        if col[0] not in ('Property', 'Property ID'):
            cashflow_df[col] = cashflow_df[col].astype(float).round(2)

    # ------------------------
    # Should we drop rows where all values are 0?
    st.session_state.cashflow_df = cashflow_df
    # st.write(cashflow_df)
    st.session_state.acc_balance_step = "debtor_statement"
if st.session_state.acc_balance_step == "debtor_statement":
        st.toast("🔄 Building Debtor Statement")

        # ------------------------
        # 0. Ensure numeric columns in ICDN are floats
        # ------------------------
        icdn_df['Amount'] = pd.to_numeric(icdn_df['Amount'], errors='coerce').fillna(0.0)
        icdn_df['VAT'] = pd.to_numeric(icdn_df['VAT'], errors='coerce').fillna(0.0)

        # ------------------------
        # 1. Ensure PropertyID types are consistent
        # ------------------------
        prop_ids = st.session_state.selected_df['PropertyID'].astype(str)
        icdn_df['PropertyID'] = icdn_df['PropertyID'].astype(str)

        payments_received_df = st.session_state.payments_received_df.copy()
        failures_df = st.session_state.failures_df.copy()

        payments_received_df['PropertyID'] = payments_received_df['PropertyID'].astype(str)
        failures_df['PropertyID'] = failures_df['PropertyID'].astype(str)

        # ------------------------
        # 2. Unique invoice types for columns
        # ------------------------
        filtered_icdn_df = icdn_df[icdn_df['PropertyID'].isin(prop_ids)].copy()
        unique_icdn_types = filtered_icdn_df['InvoiceType'].dropna().unique()

        # ------------------------
        # 3. Build columns for debtor_df
        # ------------------------
        columns = [('Property', ''), ('Property ID', ''), ('Opening balance', '')]
        for inv_type in unique_icdn_types:
            columns.append((inv_type, 'Vat Inc'))
            columns.append((inv_type, 'VAT'))

        debtor_df = pd.DataFrame(columns=pd.MultiIndex.from_tuples(columns))
        debtor_df[('Property', '')] = st.session_state.selected_df['Property']
        debtor_df[('Property ID', '')] = prop_ids

        # ------------------------
        # 4. Calculate Opening Balance
        # ------------------------
        prior_icdn_sum = icdn_df.groupby('PropertyID')['Amount'].sum()
        payments_sum = payments_received_df.groupby('PropertyID')['PaidAmount'].sum()
        failures_sum = failures_df.groupby('PropertyID')['PaidAmount'].sum()

        debtor_df[('Opening balance', '')] = (
                -debtor_df[('Property ID', '')].map(prior_icdn_sum).fillna(0.0)
                + debtor_df[('Property ID', '')].map(payments_sum).fillna(0.0)
                - debtor_df[('Property ID', '')].map(failures_sum).fillna(0.0)
        ).round(2)

        # ------------------------
        # 5. Populate VAT Inc / VAT per InvoiceType
        # ------------------------
        for inv_type in unique_icdn_types:
            subset = filtered_icdn_df[filtered_icdn_df['InvoiceType'] == inv_type].copy()
            grouped = subset.groupby('PropertyID')[['Amount', 'VAT']].sum().reset_index()
            debtor_df[(inv_type, 'Vat Inc')] = debtor_df[('Property ID', '')].map(
                dict(zip(grouped['PropertyID'], grouped['Amount']))
            ).fillna(0.0).round(2)
            debtor_df[(inv_type, 'VAT')] = debtor_df[('Property ID', '')].map(
                dict(zip(grouped['PropertyID'], grouped['VAT']))
            ).fillna(0.0).round(2)

        st.session_state.debtor_df = debtor_df
        # st.write(debtor_df)
        st.session_state.acc_balance_step = "arrears_analysis"
if st.session_state.acc_balance_step == "arrears_analysis":
        st.toast(f"🔄 Building Arrears Analysis.")

        # Start with the selected properties
        filtered_arrears_analysis = st.session_state.selected_df.copy()
        # Merge on Property
        filtered_arrears_analysis = filtered_arrears_analysis.merge(
            st.session_state.arrears_analysis_df,
            on="Property",
            how="left"
        )

        arrears_columns = [
            'ID',
            'TenantName',
            'Agent',
            'Phone',
            'Mobile phone',
            'E-mail',
            '0 - 30',
            '31 - 60',
            '61 - 90',
            '90 - 120',
            '> 120',
            'Total'
        ]
        filtered_arrears_analysis = filtered_arrears_analysis.dropna(subset=arrears_columns, how='all')

        st.session_state.filtered_arrears_analysis =filtered_arrears_analysis

        # st.write(filtered_arrears_analysis)



        def download_xlsx():
            output = BytesIO()

            with pd.ExcelWriter(output, engine='openpyxl') as writer:

                # For all DFs in session_state
                for key, sheet in [
                    ("filtered_dd_movement_df", "DD Movement"),
                    ("invoices_df", "Invoices"),
                    ("debits_df", "Debits"),
                    ("credits_df", "Credits"),
                    ("cashflow_df", "Cashflow"),
                    ("debtor_df", "Debtor"),
                    ("filtered_arrears_analysis","Arrears Analysis")
                ]:
                    if key in st.session_state:
                        df = st.session_state[key]
                        # Use index=True if MultiIndex columns
                        if isinstance(df.columns, pd.MultiIndex):
                            df.to_excel(writer, sheet_name=sheet, index=True)
                        else:
                            df.to_excel(writer, sheet_name=sheet, index=False)

            output.seek(0)
            return output


        excel_file = download_xlsx()

        st.session_state["account_balance_excel"] = excel_file

        if st.download_button(
            label="Download",
            data=excel_file,
            file_name=f"Account Balance {st.session_state.agent_name} .xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",width="stretch"
        ):
            log_event_with_attachment(
                event_type="Account Balance",
                event_data="Account Balance Downloaded",
                df_key="account_balance_excel",
                file_type="xlsx",
                file_name=f"Account Balance {st.session_state.agent_name}",
            )








