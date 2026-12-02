import re
import pandas as pd
import pycountry
import streamlit as st
import global_functions as gf
from session_tracking import log_event_with_attachment
import time


def clean_address(master_df):
    # Find country and remove
    def extract_country(address):
        if not address or not isinstance(address, str):
            # Return None if address is empty or not a string (NaN or None case)
            return None

        words = address.split()

        if len(words) > 1:
            # Try combining the last two words
            country_candidate = words[-2] + " " + words[-1]  # Combine last two words
            try:
                # Check if the combined string matches a valid country
                country = pycountry.countries.get(name=country_candidate)
                if country:
                    return country_candidate
            except:
                pass  # If not a valid country, continue with the next check

            try:
                # Try matching just the last word as a country
                country = pycountry.countries.get(name=words[-1])
                if country:
                    return words[-1]
            except:
                pass  # If not a valid country, continue

        return None  # Return None if no valid country is found

    master_df['Landlord Contact Country'] = master_df['Landlord Contact Address 1'].apply(extract_country)

    def remove_country_from_address(row):
        country = row['Landlord Contact Country']
        address = row['Landlord Contact Address 1']

        # Check if the postcode is present in the address and remove it
        if country and country in address:
            address = address.replace(country, '').strip()  # Remove the postcode and strip any extra spaces

        return address

    master_df['Landlord Contact Address 1'] = master_df.apply(remove_country_from_address, axis=1)

    uk_variants = ['United Kingdom', 'England', 'Great Britain', 'Scotland', 'Wales', 'Northern Ireland']
    master_df['Landlord Contact Country'] = master_df['Landlord Contact Country'].replace(uk_variants, 'UK')

    # Find PO code and remove
    postcode_pattern = r'\b[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}\b'

    def extract_postcode(address):
        if not isinstance(address, str):
            address = str(address)

        match = re.search(postcode_pattern, address)
        if match:
            return match.group()
        return None

    master_df['Landlord Contact Postcode'] = master_df['Landlord Contact Address 1'].apply(extract_postcode)

    def remove_postcode_from_address(row):
        postcode = row['Landlord Contact Postcode']
        address = row['Landlord Contact Address 1']

        if postcode and postcode in address:
            address = address.replace(postcode, '').strip()

        return address

    master_df['Landlord Contact Address 1'] = master_df.apply(remove_postcode_from_address, axis=1)

    # Find County and move
    uk_counties = {
        "Bedfordshire", "Berkshire", "Buckinghamshire", "Cambridgeshire", "Cheshire", "Cornwall",
        "Cumbria", "Derbyshire", "Devon", "Dorset", "Durham", "East Riding of Yorkshire", "East Sussex",
        "Essex", "Gloucestershire", "Hertfordshire", "Humberside", "Isle of Wight", "Kent", "Lancashire",
        "Leicestershire", "Lincolnshire", "Middlesex", "Norfolk", "North Yorkshire", "Northamptonshire",
        "Northumberland", "Nottinghamshire", "Oxfordshire", "Shropshire", "Somerset", "South Yorkshire",
        "Staffordshire", "Suffolk", "Surrey", "Tyne and Wear", "Warwickshire", "West Sussex", "Wiltshire",
        "Worcestershire", "Aberdeen City", "Angus", "Argyll and Bute", "Ayrshire", "Borders", "Clackmannanshire",
        "Dumfries and Galloway", "Edinburgh", "Falkirk", "Fife", "Glasgow City", "Highland", "Inverclyde",
        "Lanarkshire", "Midlothian", "Moray", "North Ayrshire", "North Lanarkshire", "Orkney Islands",
        "Perth and Kinross", "Renfrewshire", "Scottish Borders", "South Ayrshire", "South Lanarkshire",
        "Stirling", "West Dunbartonshire", "West Lothian", "Western Isles", "Anglesey", "Blaenau Gwent",
        "Bridgend", "Caerphilly", "Cardiff", "Carmarthenshire", "Ceredigion", "Clwyd", "Conwy", "Denbighshire",
        "Dyfed", "Flintshire", "Gwynedd", "Isle of Anglesey", "Merthyr Tydfil", "Monmouthshire", "Neath Port Talbot",
        "Pembrokeshire", "Powys", "Rhondda Cynon Taf", "South Glamorgan", "West Glamorgan", "Wrexham",
        "Antrim", "Armagh", "Fermanagh", "Derry", "Down", "Tyrone", "Londonderry", "County Londonderry", "Belfast"
    }

    def move_and_strip_county(row, provinces):
        if isinstance(row['Landlord Contact Address 1'], str):
            for province in provinces:
                if province in row['Landlord Contact Address 1']:
                    row['Landlord Contact Address 1'] = row['Landlord Contact Address 1'].replace(province, '').strip()
                    row['Landlord Contact County'] = province
                    break
        return row

    master_df = master_df.apply(lambda row: move_and_strip_county(row, uk_counties), axis=1)
    master_df.loc[master_df['Landlord Contact County'].isin(uk_counties), 'Landlord Contact Country'] = 'UK'

    # Find Cities and move
    uk_cities = {
        'London', 'Birmingham', 'Manchester', 'Liverpool', 'Leeds', 'Sheffield', 'Bristol',
        'Glasgow', 'Edinburgh', 'Cardiff', 'Belfast', 'Newcastle', 'Nottingham', 'Leicester',
        'Coventry', 'Bradford', 'Hull', 'Stoke-on-Trent', 'Wolverhampton', 'Southampton',
        'Derby', 'Portsmouth', 'Plymouth', 'Reading', 'Swansea', 'Aberdeen', 'Dundee',
        'Newport', 'Luton', 'Milton Keynes', 'Middlesbrough', 'Northampton', 'Norwich',
        'York', 'Peterborough', 'Exeter', 'Oxford', 'Cambridge', 'Bath', 'Chester',
        'Inverness', 'St Albans', 'Winchester', 'Canterbury', 'Carlisle', 'Gloucester',
        'Lancaster', 'Worcester', 'Salisbury', 'Durham', 'Telford', 'Woking', 'Basingstoke',
        'Blackpool', 'Bracknell', 'Harrogate', 'Scunthorpe', 'Stevenage', 'Grimsby', 'Hastings',
        'Cheltenham', 'Maidstone', 'Loughborough', 'Clacton-on-Sea', 'Wakefield', 'Bexley',
        'Ashford', 'Lichfield', 'Rugby', 'Margate', 'St Helens', 'Colchester', 'Poole',
        'Slough', 'Farnborough', 'Eastbourne', 'Solihull', 'Beverley', 'Aylesbury', 'Crawley',
        'Crewe', 'Bridgend', 'Gillingham', 'Nuneaton', 'Cumbernauld', 'Ayr', 'Dundee', 'Perth',
        'Kettering', 'Chatham', 'Harlow', 'Northwich', 'Dover', 'Kilmarnock', 'Bedford', 'Wokingham',
        'Macclesfield', 'Rochdale', 'Tynemouth', 'Warrington', 'Redditch', 'Southend-on-Sea', 'Loughborough',
        'Chesterfield', 'Bromley', 'Harlow', 'Greenock', 'Musselburgh', 'Blackburn', 'Tunbridge Wells',
        'Wallasey', 'Wellingborough', 'Woking', 'Liversedge', 'Peterhead', 'Canterbury', 'Morecambe'
    }

    def move_and_strip_city(row, cities):
        if isinstance(row['Landlord Contact Address 1'], str):
            for city in cities:
                if city in row['Landlord Contact Address 1']:
                    row['Landlord Contact Address 1'] = row['Landlord Contact Address 1'].replace(city, '').strip()
                    row['Landlord Contact City'] = city
                    break
        return row

    master_df = master_df.apply(lambda row: move_and_strip_city(row, uk_cities), axis=1)

    # Find street types and move words after
    uk_street_types = {
        'Road', 'Street', 'Avenue', 'Lane', 'Drive', 'Close', 'Crescent', 'Place',
        'Grove', 'Terrace', 'Square', 'Way', 'Court', 'Gardens', 'Walk', 'Rise',
        'Mews', 'Hill', 'Row', 'View', 'Park', 'Vale', 'Green', 'End', 'Circle'
    }
    street_type_pattern = r'\b(?:' + '|'.join(re.escape(word) for word in uk_street_types) + r')\b'

    def split_address(address):
        if pd.isna(address):
            return address, None
        match = re.search(street_type_pattern, address, flags=re.IGNORECASE)
        if match:
            split_index = match.end()
            return address[:split_index].strip(), address[split_index:].strip()
        return address, None

    master_df[['Landlord Contact Address 1', 'Landlord Contact Address 2']] = master_df[
        'Landlord Contact Address 1'].apply(lambda x: pd.Series(split_address(x)))

    # Shift Property Address to remove blank add 1
    def shift_addresses(row):
        if not row['Address 1']:
            row['Address 1'] = row['Address 2']
            row['Address 2'] = row['Address 3']
            row['Address 3'] = ''
        return row

    master_df = master_df.apply(shift_addresses, axis=1)

def build_sme_master():
    all_tenants_df_og = st.session_state.all_tenants_sme_df
    all_tenants_df = all_tenants_df_og.copy()
    owners_df = st.session_state.owners_sme_df
    properties_and_balances_df_og = st.session_state.properties_and_balances_sme_df
    properties_and_balances_df = properties_and_balances_df_og.copy()
    rent_reminders_df = st.session_state.rent_reminders_sme_df
    master_df = st.session_state.master_df
    master_df = pd.DataFrame(columns=master_df.columns)
    agent_name = "SME"
    st.session_state.agent_name = agent_name


    #trim df
    all_tenants_df = all_tenants_df.applymap(lambda x: x.strip() if isinstance(x, str) else x)
    # trim column names and lower
    all_tenants_df.columns = all_tenants_df.columns.str.strip().str.capitalize()

    # Find rows with 'Fall through' or 'Past tenant'
    if 'Tenant status' in all_tenants_df.columns:
        rows_to_drop = all_tenants_df[all_tenants_df['Tenant status'].isin(["Fall through", "Past tenant"])].index
    # Drop rows
        all_tenants_df = all_tenants_df.drop(rows_to_drop)

    # concat ten names
    all_tenants_df['Full name'] = all_tenants_df['First names'] + ' ' + all_tenants_df['Surname']
    # concat address
    all_tenants_df["Address"] = all_tenants_df['Street name']+all_tenants_df['Street number']+all_tenants_df['Flat number']+all_tenants_df["Area"]
#concat function
    def combine_unique_values(series):
        return ' & '.join(series.dropna().unique())

#IF HMO is NO
    filtered_df = all_tenants_df[all_tenants_df['Hmo'] == 'No']
    # Define the full aggregation mapping
    agg_map = {
        'Full name': combine_unique_values,
        'Personal email one': combine_unique_values,
        'Mobile telephone': combine_unique_values,
        'Tenant id': combine_unique_values,
        'Property id': 'first',
        'Tenant status': 'first',
        'Management type': 'first',
        'Flat number': 'first',
        'Street number': 'first',
        'Street name': 'first',
        'Area': 'first',
        'Location': 'first',
        'Postcode': 'first',
        'Rent': 'first',
        'Property status': 'first',
        'Move in date': 'first',
        'Move out date': 'first',
        'Guarantor name': 'first'
    }

    # Filter the agg_map to only include columns present in the DataFrame
    existing_columns = filtered_df.columns
    filtered_agg_map = {col: agg for col, agg in agg_map.items() if col in existing_columns}

    # Group and merge
    merged_tenants_df = filtered_df.groupby(['Address', 'Move in date'], as_index=False).agg(filtered_agg_map)

    # Identify duplicates
    duplicate_groups = all_tenants_df.groupby(['Address', 'Move in date']).filter(lambda x: len(x) > 1)

    # The remaining tenants that weren't merged (i.e., those not in duplicate_groups)
    remaining_tenants_df = all_tenants_df[~all_tenants_df.index.isin(duplicate_groups.index)]
    #merge both tenant dfs
    clean_all_tenants_df =  pd.concat([remaining_tenants_df, merged_tenants_df], ignore_index=True)

    columns_mapping = {
        'Tenant Customer Reference': 'Tenant id',
        'Property Customer Reference': 'Property id',
        'Tenant status': 'Tenant status',
        'Tenant(s) Name': 'Full name',
        'Service Level': 'Management type',
        'Address 1': 'Flat number',
        'Address 2': 'Street number',
        'Address 3': 'Street name',
        'City': 'Area',
        'County': 'Location',
        'Postcode': 'Postcode',
        'Rent Amount: All_Tenants': 'Rent',
        'Property Status': 'Property status',
        'HMO': 'Hmo',
        'Tenant Mobile Number':'Mobile telephone',
        'Tenant E-Mail Address': 'Personal email one',
        'Move in date': 'Move in date',
        'Move out date': 'Move out date',
        'Guarantor name': 'Guarantor name',

    }
    # map to master
    for master_col, tenancy_col in columns_mapping.items():
        if tenancy_col in clean_all_tenants_df.columns:
            master_df[master_col] = clean_all_tenants_df[tenancy_col]

#Clean Owners
    owners_df.columns = owners_df.columns.str.strip()
    owners_df['Full name'] = owners_df['First names'].fillna('') + ' ' + owners_df['Surname'].fillna('')
    owners_df['Full name'] = owners_df['Full name'].str.strip()
    # st.write(owners_df)

#Merge Owners
    merged_df = master_df.merge(owners_df, left_on='Property Customer Reference', right_on='Property ID', how='left')
    master_df['Beneficiary Customer Reference'] = merged_df['Landlord ID']
    master_df['Landlord(s) Name'] = merged_df['Full name']
    master_df['Landlord Contact Address 1'] = merged_df['Home address']
    master_df['Landlord Mobile Number'] = merged_df['Mobile telephone']
    master_df['Landlord E-Mail Address'] = merged_df['Personal email one']
    master_df['Landlord Sort Code (6 Digits No Spaces/Dashes)'] = merged_df['Sort code']
    master_df['Landlord Account Number / IBAN Number'] = merged_df['Account number']
    master_df['Beneficiary Reference'] = merged_df['Roll number']
    master_df['Landlord Contact Country'] = merged_df['Residency']
    master_df['Rent: From owners'] = merged_df['Rent']
    master_df['Deposit From owners'] = merged_df['Deposit']

#Properties&Balances
    # shit all data to the right by one column as prop Id is auto dropped for some reason
    properties_and_balances_df = properties_and_balances_df.shift(periods=1, axis=1)
    #Set Prop ID to row number
    properties_and_balances_df['PropertyID'] = properties_and_balances_df.index

    #Delete inactive props
    rows_to_drop = properties_and_balances_df[properties_and_balances_df['Status'].isin(["Past property","Void: general"])].index
    properties_and_balances_df = properties_and_balances_df.drop(rows_to_drop)

    master_df['Property Customer Reference'] = master_df['Property Customer Reference'].astype(str)
    properties_and_balances_df['PropertyID'] = properties_and_balances_df['PropertyID'].astype(str)

    merged_df = master_df.merge(properties_and_balances_df, left_on='Property Customer Reference', right_on='PropertyID', how='left')
    master_df['Deposit From properties_and_balances'] = merged_df['Deposit']
    master_df['Rent From properties_and_balances'] = merged_df['Rent']
    master_df['Commission/Management Percentage'] = merged_df['Percentagerate']
    master_df['Rent Due Date From properties_and_balances'] = merged_df['Rentduedate']
#Rent Reminders
    merged_df = master_df.merge(rent_reminders_df, left_on='Property Customer Reference', right_on='Property ID', how='left')
    master_df['Rent assigned amount From rent_reminders'] = merged_df['Rent assigned amount']
    master_df['Rent Frequency'] = merged_df['Payment type']


    # clean_address(master_df)
    def extract_country(address):
        if not address or not isinstance(address, str):
            # Return None if address is empty or not a string (NaN or None case)
            return None

        words = address.split()

        if len(words) > 1:
            # Try combining the last two words
            country_candidate = words[-2] + " " + words[-1]  # Combine last two words
            try:
                # Check if the combined string matches a valid country
                country = pycountry.countries.get(name=country_candidate)
                if country:
                    return country_candidate
            except:
                pass  # If not a valid country, continue with the next check

            try:
                # Try matching just the last word as a country
                country = pycountry.countries.get(name=words[-1])
                if country:
                    return words[-1]
            except:
                pass  # If not a valid country, continue

        return None  # Return None if no valid country is found

    master_df['Landlord Contact Country'] = master_df['Landlord Contact Address 1'].apply(extract_country)

    def remove_country_from_address(row):
        country = row['Landlord Contact Country']
        address = row['Landlord Contact Address 1']

        # Check if the postcode is present in the address and remove it
        if country and country in address:
            address = address.replace(country, '').strip()  # Remove the postcode and strip any extra spaces

        return address

    master_df['Landlord Contact Address 1'] = master_df.apply(remove_country_from_address, axis=1)

    uk_variants = ['United Kingdom', 'England', 'Great Britain', 'Scotland', 'Wales', 'Northern Ireland']
    master_df['Landlord Contact Country'] = master_df['Landlord Contact Country'].replace(uk_variants, 'UK')

    # Find PO code and remove
    postcode_pattern = r'\b[A-Z]{1,2}\d[A-Z\d]? \d[A-Z]{2}\b'

    def extract_postcode(address):
        if not isinstance(address, str):
            address = str(address)

        match = re.search(postcode_pattern, address)
        if match:
            return match.group()
        return None

    master_df['Landlord Contact Postcode'] = master_df['Landlord Contact Address 1'].apply(extract_postcode)

    def remove_postcode_from_address(row):
        postcode = row['Landlord Contact Postcode']
        address = row['Landlord Contact Address 1']

        if postcode and postcode in address:
            address = address.replace(postcode, '').strip()

        return address

    master_df['Landlord Contact Address 1'] = master_df.apply(remove_postcode_from_address, axis=1)

    # Find County and move
    uk_counties = {
        "Bedfordshire", "Berkshire", "Buckinghamshire", "Cambridgeshire", "Cheshire", "Cornwall",
        "Cumbria", "Derbyshire", "Devon", "Dorset", "Durham", "East Riding of Yorkshire", "East Sussex",
        "Essex", "Gloucestershire", "Hertfordshire", "Humberside", "Isle of Wight", "Kent", "Lancashire",
        "Leicestershire", "Lincolnshire", "Middlesex", "Norfolk", "North Yorkshire", "Northamptonshire",
        "Northumberland", "Nottinghamshire", "Oxfordshire", "Shropshire", "Somerset", "South Yorkshire",
        "Staffordshire", "Suffolk", "Surrey", "Tyne and Wear", "Warwickshire", "West Sussex", "Wiltshire",
        "Worcestershire", "Aberdeen City", "Angus", "Argyll and Bute", "Ayrshire", "Borders", "Clackmannanshire",
        "Dumfries and Galloway", "Edinburgh", "Falkirk", "Fife", "Glasgow City", "Highland", "Inverclyde",
        "Lanarkshire", "Midlothian", "Moray", "North Ayrshire", "North Lanarkshire", "Orkney Islands",
        "Perth and Kinross", "Renfrewshire", "Scottish Borders", "South Ayrshire", "South Lanarkshire",
        "Stirling", "West Dunbartonshire", "West Lothian", "Western Isles", "Anglesey", "Blaenau Gwent",
        "Bridgend", "Caerphilly", "Cardiff", "Carmarthenshire", "Ceredigion", "Clwyd", "Conwy", "Denbighshire",
        "Dyfed", "Flintshire", "Gwynedd", "Isle of Anglesey", "Merthyr Tydfil", "Monmouthshire", "Neath Port Talbot",
        "Pembrokeshire", "Powys", "Rhondda Cynon Taf", "South Glamorgan", "West Glamorgan", "Wrexham",
        "Antrim", "Armagh", "Fermanagh", "Derry", "Down", "Tyrone", "Londonderry", "County Londonderry", "Belfast"
    }

    def move_and_strip_county(row, provinces):
        if isinstance(row['Landlord Contact Address 1'], str):
            for province in provinces:
                if province in row['Landlord Contact Address 1']:
                    row['Landlord Contact Address 1'] = row['Landlord Contact Address 1'].replace(province, '').strip()
                    row['Landlord Contact County'] = province
                    break
        return row

    master_df = master_df.apply(lambda row: move_and_strip_county(row, uk_counties), axis=1)
    master_df.loc[master_df['Landlord Contact County'].isin(uk_counties), 'Landlord Contact Country'] = 'UK'

    # Find Cities and move
    uk_cities = {
        'London', 'Birmingham', 'Manchester', 'Liverpool', 'Leeds', 'Sheffield', 'Bristol',
        'Glasgow', 'Edinburgh', 'Cardiff', 'Belfast', 'Newcastle', 'Nottingham', 'Leicester',
        'Coventry', 'Bradford', 'Hull', 'Stoke-on-Trent', 'Wolverhampton', 'Southampton',
        'Derby', 'Portsmouth', 'Plymouth', 'Reading', 'Swansea', 'Aberdeen', 'Dundee',
        'Newport', 'Luton', 'Milton Keynes', 'Middlesbrough', 'Northampton', 'Norwich',
        'York', 'Peterborough', 'Exeter', 'Oxford', 'Cambridge', 'Bath', 'Chester',
        'Inverness', 'St Albans', 'Winchester', 'Canterbury', 'Carlisle', 'Gloucester',
        'Lancaster', 'Worcester', 'Salisbury', 'Durham', 'Telford', 'Woking', 'Basingstoke',
        'Blackpool', 'Bracknell', 'Harrogate', 'Scunthorpe', 'Stevenage', 'Grimsby', 'Hastings',
        'Cheltenham', 'Maidstone', 'Loughborough', 'Clacton-on-Sea', 'Wakefield', 'Bexley',
        'Ashford', 'Lichfield', 'Rugby', 'Margate', 'St Helens', 'Colchester', 'Poole',
        'Slough', 'Farnborough', 'Eastbourne', 'Solihull', 'Beverley', 'Aylesbury', 'Crawley',
        'Crewe', 'Bridgend', 'Gillingham', 'Nuneaton', 'Cumbernauld', 'Ayr', 'Dundee', 'Perth',
        'Kettering', 'Chatham', 'Harlow', 'Northwich', 'Dover', 'Kilmarnock', 'Bedford', 'Wokingham',
        'Macclesfield', 'Rochdale', 'Tynemouth', 'Warrington', 'Redditch', 'Southend-on-Sea', 'Loughborough',
        'Chesterfield', 'Bromley', 'Harlow', 'Greenock', 'Musselburgh', 'Blackburn', 'Tunbridge Wells',
        'Wallasey', 'Wellingborough', 'Woking', 'Liversedge', 'Peterhead', 'Canterbury', 'Morecambe'
    }

    def move_and_strip_city(row, cities):
        if isinstance(row['Landlord Contact Address 1'], str):
            for city in cities:
                if city in row['Landlord Contact Address 1']:
                    row['Landlord Contact Address 1'] = row['Landlord Contact Address 1'].replace(city, '').strip()
                    row['Landlord Contact City'] = city
                    break
        return row

    master_df = master_df.apply(lambda row: move_and_strip_city(row, uk_cities), axis=1)

    # Find street types and move words after
    uk_street_types = {
        'Road', 'Street', 'Avenue', 'Lane', 'Drive', 'Close', 'Crescent', 'Place',
        'Grove', 'Terrace', 'Square', 'Way', 'Court', 'Gardens', 'Walk', 'Rise',
        'Mews', 'Hill', 'Row', 'View', 'Park', 'Vale', 'Green', 'End', 'Circle'
    }
    street_type_pattern = r'\b(?:' + '|'.join(re.escape(word) for word in uk_street_types) + r')\b'

    def split_address(address):
        if pd.isna(address):
            return address, None
        match = re.search(street_type_pattern, address, flags=re.IGNORECASE)
        if match:
            split_index = match.end()
            return address[:split_index].strip(), address[split_index:].strip()
        return address, None

    master_df[['Landlord Contact Address 1', 'Landlord Contact Address 2']] = master_df[
        'Landlord Contact Address 1'].apply(lambda x: pd.Series(split_address(x)))

    # Shift Property Address to remove blank add 1
    def shift_addresses(row):
        if not row['Address 1']:
            row['Address 1'] = row['Address 2']
            row['Address 2'] = row['Address 3']
            row['Address 3'] = ''
        return row

    master_df = master_df.apply(shift_addresses, axis=1)
#Create Prop Name
    master_df['Property Name'] = master_df['Address 1'].fillna('') + ' ' + master_df['Address 2'].fillna('') + ' ' + \
                                 master_df['Address 3'].fillna('')
    master_df['Property Name'] = master_df['Property Name'].str.strip()

    master_df['Country'] = "UK"


    def clean_and_split_emails_v2(df, primary_col, cc_col):
        """
        Cleans a string in the primary_col, splits the first email from the rest
        based ONLY on ' & ', and appends any overflow to the cc_col.
        """

        # 1. Iterate through rows and apply the logic
        for index, row in df.iterrows():
            email_string = row[primary_col]
            existing_cc = row[cc_col]

            if pd.isna(email_string) or not isinstance(email_string, str) or not email_string.strip():
                continue

            # Step 1: Replace ONLY ' & ' with a comma.
            # This prevents splitting valid emails like 'user&name@domain.com'.
            cleaned_string = email_string.replace(' & ', ',')

            # Step 2: Remove all blank spaces around the resulting string content
            # This handles cases like 'email1@test.com, email2@test.com'
            emails_list = [e.strip() for e in cleaned_string.split(',') if e.strip()]

            if not emails_list:
                continue

            # The first email becomes the new primary email
            new_primary_email = emails_list[0]

            # The remaining emails are the new CC additions
            new_cc_emails = emails_list[1:]

            cc_to_append = ','.join(new_cc_emails) if new_cc_emails else None

            # Step 3: Update the DataFrame
            df.loc[index, primary_col] = new_primary_email

            # Step 4: Append to the existing CC column (if data exists to append)
            if cc_to_append:
                # Check if there's already content in the CC column
                if pd.isna(existing_cc) or not existing_cc.strip():
                    df.loc[index, cc_col] = cc_to_append
                else:
                    # Append the new CC emails to the existing ones
                    df.loc[index, cc_col] = f"{existing_cc},{cc_to_append}"

        return df

    def process_email_columns_v2(df):
        # Ensure the CC columns exist before processing, initialize with None/NaN
        if 'Additional Tenant E-Mail CC' not in df.columns:
            df['Additional Tenant E-Mail CC'] = None
        if 'Additional Landlord E-Mail CC' not in df.columns:
            df['Additional Landlord E-Mail CC'] = None

        # --- Tenant Email Processing ---
        df = clean_and_split_emails_v2(df, 'Tenant E-Mail Address', 'Additional Tenant E-Mail CC')

        # --- Landlord Email Processing ---
        df = clean_and_split_emails_v2(df, 'Landlord E-Mail Address', 'Additional Landlord E-Mail CC')

        return df

    master_df  = process_email_columns_v2(master_df.copy())

    def clean_and_split_mobile_v2(df, primary_col, secondary_col):
        """
        Cleans a string in primary_col, splits the first phone from the rest
        based ONLY on ' & ', and appends any overflow to secondary_col.
        """

        for index, row in df.iterrows():
            mobile_string = row[primary_col]
            existing_secondary = row[secondary_col]

            if pd.isna(mobile_string) or not isinstance(mobile_string, str) or not mobile_string.strip():
                continue

            # Replace ONLY ' & ' with commas
            cleaned_string = mobile_string.replace(' & ', ',')

            # Split, trim, and remove blanks
            numbers_list = [n.strip() for n in cleaned_string.split(',') if n.strip()]

            if not numbers_list:
                continue

            # First number becomes primary
            new_primary = numbers_list[0]

            # Remaining numbers become secondary entries
            new_secondary_list = numbers_list[1:]
            secondary_to_append = ','.join(new_secondary_list) if new_secondary_list else None

            # Update the DataFrame
            df.loc[index, primary_col] = new_primary

            # Append to secondary / additional column
            if secondary_to_append:
                if pd.isna(existing_secondary) or not str(existing_secondary).strip():
                    df.loc[index, secondary_col] = secondary_to_append
                else:
                    df.loc[index, secondary_col] = f"{existing_secondary},{secondary_to_append}"

        return df

    def process_mobile_columns_v2(df):

        # Ensure secondary columns exist
        if 'Tenant Additional Phone Number' not in df.columns:
            df['Tenant Additional Phone Number'] = None
        if 'Landlord Additional Phone Number' not in df.columns:
            df['Landlord Additional Phone Number'] = None

        # --- Tenant Mobile Processing ---
        df = clean_and_split_mobile_v2(df,
                                       'Tenant Mobile Number',
                                       'Tenant Additional Phone Number')

        # --- Landlord Mobile Processing ---
        df = clean_and_split_mobile_v2(df,
                                       'Landlord Mobile Number',
                                       'Landlord Additional Phone Number')

        return df

    master_df = process_mobile_columns_v2(master_df.copy())

    def remove_quotes_from_columns(df, columns):
        """
        Removes all double quotes (") from the specified string columns.
        """
        for col in columns:
            if col in df.columns:
                df[col] = df[col].astype(str).str.replace('"', '', regex=False)
        return df

    columns_to_clean = [

        'Tenant(s) Name',
        'Landlord(s) Name',
    ]

    master_df = remove_quotes_from_columns(master_df, columns_to_clean)

    st.session_state.master_df = master_df

    gf.clean_master()

    st.write(master_df)

    if not 'master_toasted' in st.session_state:
        st.toast(f"✅ Master Built", duration=3)
        time.sleep(2)
        st.session_state.master_toasted = True

    gf.download_master()
    log_event_with_attachment(
        event_type="Build Master From CRM",
        event_data=f"SME Master Downloaded",
        df_key="master_df",
        file_type="xlsx",
        file_name=f"Master - {st.session_state.session_id}.xlsx")

    # master_df = st.session_state.master_df
    # st.write(master_df)

