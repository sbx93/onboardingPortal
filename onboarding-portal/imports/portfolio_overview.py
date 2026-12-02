import pandas as pd
import streamlit as st
import io

@st.fragment
def portfolio_overview():
    master_df = st.session_state['master_df']
    launch_date = st.session_state['launch_date']
    agent_name = st.session_state['agent_name']

    # Number of Properties
    number_of_properties = master_df['Property Name'].dropna().str.strip()
    number_of_properties = number_of_properties[number_of_properties != ''].nunique()
    # Number of Tenants

    tenant_columns = ['Tenant First Name', 'Tenant Last Name','Tenant(s) Name']
    existing_cols = [col for col in tenant_columns if col in master_df.columns]

    if existing_cols:
        mask = master_df[existing_cols].notna().any(axis=1)
    else:
        mask = pd.Series([False] * len(master_df))
    number_of_tenants = mask.sum()

    # Number of Owners

    landlord_columns = ['Landlord First Name', 'Landlord Last Name','Landlord(s) Name']
    existing_landlord_cols = [col for col in landlord_columns if col in master_df.columns]

    if existing_landlord_cols:
        mask = master_df[existing_landlord_cols].notna().any(axis=1)
    else:
        mask = pd.Series([False] * len(master_df))
    number_of_owners = mask.sum()

    # Projected RR
    master_df['Rent Amount'] = pd.to_numeric(master_df['Rent Amount'], errors='coerce')
    # Filter invoices with all frequencies except 'Single'
    recurring_invoices = master_df[master_df['Rent Frequency'] != 'Single']

    def normalize_gross_amount(row):
        if row['Rent Frequency'] == 'Weekly':
            return row['Rent Amount'] / 4.33
        elif row['Rent Frequency'] == 'Every 2 weeks':
            return row['Rent Amount'] / 2
        elif row['Rent Frequency'] == 'Every 4 weeks':
            return row['Rent Amount'] / 4
        elif row['Rent Frequency'] == 'Monthly':
            return row['Rent Amount']
        elif row['Rent Frequency'] == 'Every 2 months':
            return row['Rent Amount'] / 2
        elif row['Rent Frequency'] == 'Every 3 months':
            return row['Rent Amount'] / 3
        elif row['Rent Frequency'] == 'Every 6 months':
            return row['Rent Amount'] / 6
        elif row['Rent Frequency'] == 'Annually':
            return row['Rent Amount'] / 12
        else:
            return 0

    # Apply the normalization function
    recurring_invoices['Normalized Gross amount'] = recurring_invoices.apply(normalize_gross_amount, axis=1)

    # Calculate the projected monthly rent roll
    projected_monthly_rent_roll = recurring_invoices['Normalized Gross amount'].sum().astype(float)

    max_rent = master_df['Rent Amount'].max().astype(int)
    avg_rent = master_df['Rent Amount'].mean().astype(int)

    column = 'Withhold Non-resident landlord tax?'

    if column in master_df.columns:
        num_nrl = master_df[master_df[column] == 'Y'].shape[0]
    else:
        num_nrl = 0

    def clean_name(name):
        name = str(name or '').strip()
        if name.lower() == 'nan':
            return ''
        return name

    def combine_landlord_names(row):
        first = clean_name(row.get('Landlord First Name'))
        last = clean_name(row.get('Landlord Last Name'))
        company = clean_name(row.get('Landlord(s) Name'))

        combined_first_last = ""
        if first:
            combined_first_last = (first + " " + last).strip()

        if company:
            if combined_first_last:
                combined = combined_first_last + " - " + company
            else:
                combined = company
        else:
            combined = combined_first_last

        return combined

    # Apply only if 'Landlord First Name' exists in master_df columns
    if 'Landlord First Name' in master_df.columns:
        master_df['Combined Landlord Name'] = master_df.apply(combine_landlord_names, axis=1)
    else:
        master_df['Combined Landlord Name'] = master_df['Landlord(s) Name'].fillna('').astype(str).str.strip()

    # Drop rows where no landlord name could be formed
    master_df_filtered = master_df.dropna(subset=['Combined Landlord Name'])


    # Now group by combined landlord name and count unique properties
    landlord_property_count = master_df_filtered.groupby('Combined Landlord Name')['Property Name'].nunique()

    # Step 2: Filter for beneficiaries linked to 2 or more properties
    beneficiaries_with_multiple_properties = landlord_property_count[landlord_property_count >= 2]
    # Step 3: Count how many beneficiaries meet the condition
    portfolio_owner = beneficiaries_with_multiple_properties.shape[0]




    master_df['Commission/Management Percentage'] = pd.to_numeric(master_df['Commission/Management Percentage'],
                                                                  errors='coerce')
    master_df['Commission'] = (master_df['Commission/Management Percentage'] / 100) * master_df['Rent Amount']

    # Step 2: Group by Landlord(s) and sum the commissions

    landlord_commission = master_df_filtered.groupby('Combined Landlord Name')['Commission/Management Percentage'].sum()
    landlord_commission = pd.to_numeric(landlord_commission, errors='coerce')
    landlord_commission = landlord_commission.dropna()
    top_5_landlords = landlord_commission.sort_values(ascending=False).head(5)
    top_5_landlord_names = top_5_landlords.index
    landlord_list = '\n'.join([f"   - {landlord}" for landlord in top_5_landlord_names])

    st.markdown(
        f"<h3 style='font-size: 22px;'>Portfolio overview for {agent_name}</h3>",
        unsafe_allow_html=True
    )

    st.markdown(
        f"<h3 style='font-size: 16px;'>Launch date {launch_date}:</h3>",
        unsafe_allow_html=True
    )

    st.info(f""" 

___

- Number Of Properties: {number_of_properties}
- Number Of Beneficiaries: {number_of_owners}
- Number Of Tenants: {number_of_tenants}

___ 


"""
            )

    st.info(f"""
___

- Projected Monthly Rent Roll: £{projected_monthly_rent_roll:,.2f}
- Highest Rent: £{max_rent}
- Average Rent: £{avg_rent}

___

""")

    if st.session_state.logged_in_uk:
            st.info(f"""
___
- Owners set to withhold 20% NRL tax: {num_nrl}
- Number of portfolio landlords (2+ properties): {portfolio_owner}
- Top 5 Landlords:
    {landlord_list}
___

        """)
    elif st.session_state.logged_in_za:
        st.info(f"""
___
- Number of portfolio landlords (2+ properties): {portfolio_owner}
- Top 5 Landlords:
    {landlord_list}
___
    
        """)

    ######################

    # def create_pdf(agent_name, launch_date, number_of_properties, number_of_owners,
    #                projected_monthly_rent_roll, max_rent, avg_rent,
    #                num_nrl, portfolio_owner, logo_path):
    #     buffer = io.BytesIO()
    #
    #     c = canvas.Canvas(buffer, pagesize=letter)
    #
    #     c.drawImage(logo_path, 30, 700, width=50, height=50)
    #
    #     text = f"Portfolio Overview for {agent_name}"
    #     text_width = c.stringWidth(text, "Helvetica-Bold", 16)
    #
    #     x_position = (letter[0] - text_width) / 2
    #
    #     c.setFont("Helvetica-Bold", 16)
    #     c.drawString(x_position, 700, text)
    #
    #     c.setFont("Helvetica-Bold", 12)
    #     c.drawString(100, 655, f"Launch date: {launch_date}:")
    #
    #     c.setFont("Helvetica", 10)
    #     c.drawString(100, 620, f"- Properties Boarded: {number_of_properties}")
    #     c.drawString(100, 600, f"- Owners Boarded: {number_of_owners}")
    #
    #     c.drawString(100, 540, f"- Projected Monthly Rent Roll: £{projected_monthly_rent_roll:,.2f}")
    #     c.drawString(100, 520, f"- Highest Rent: £{max_rent}")
    #     c.drawString(100, 500, f"- Average Rent: £{avg_rent}")
    #
    #     c.drawString(100, 460, f"- Owners set to withhold 20% NRL tax: {num_nrl}")
    #     c.drawString(100, 440, f"- Number of portfolio landlords (2+ properties): {portfolio_owner}")
    #     c.drawString(100, 420, f"- Top 5 Landlords:")
    #
    #     y_position = 420
    #     for landlord in top_5_landlord_names:
    #         y_position -= 20
    #         c.drawString(120, y_position, f"- {landlord}")
    #
    #     footer_text = "Powered by PayProp Data Portal"
    #
    #     c.setFont("Helvetica", 8)
    #     c.setFillColorRGB(0.5, 0.5, 0.5)
    #
    #     c.drawString(100, 30, footer_text)
    #
    #     c.showPage()
    #     c.save()
    #
    #     buffer.seek(0)
    #     return buffer
    #
    # logo_path = "pp-icon.png"
    #
    # pdf_buffer = create_pdf(agent_name, launch_date, number_of_properties, number_of_owners,
    #                         projected_monthly_rent_roll, max_rent, avg_rent,
    #                         num_nrl, portfolio_owner, logo_path)
    #
    # st.write("\n")
    # st.download_button(
    #     label="Download Portfolio Overview",
    #     data=pdf_buffer,
    #     file_name="portfolio_overview.pdf",
    #     mime="application/pdf"
    #     , use_container_width=True)

