from operator import index

import streamlit as st
import pandas as pd
import re
import plotly.express as px
import plotly.graph_objects as go
import global_functions as gf
from session_tracking import log_event, log_event_with_attachment
import io
import time
import gspread
from google.oauth2.service_account import Credentials
import requests

from datetime import datetime, timedelta, date

# Page config

st.markdown(
    "<h1 style='text-align: center;'>Processor Events</h1>",
    unsafe_allow_html=True
)

st.write("\n")
st.write("\n")
# Initialize session state
if 'payment_dashboard_step' not in st.session_state:
    st.session_state.payment_dashboard_step = None

# ============================================
# GOOGLE SHEETS CONFIGURATION
# ============================================

# Replace with your Sheet ID (from the URL between /d/ and /edit)
# GOOGLE_SHEET_ID = "1yC82Ab_JtFoM1zcuxrZ2WefKihsULms-k_3rkgFT2Xc"
#
# # Name of the tab in your Google Sheet (usually "Sheet1")
# GOOGLE_SHEET_NAME = "Sheet1"
# import json
# from google.oauth2.service_account import Credentials
#
# with open("service_account.json") as f:
#     GOOGLE_CREDENTIALS = json.load(f)
#
# creds = Credentials.from_service_account_info(GOOGLE_CREDENTIALS)

# ============================================

@st.cache_data(ttl=300)  # Cache for 5 minutes
def fetch_processing_notifications():
    """Load payment data from Google Sheets"""
    try:
        scopes = [
            'https://www.googleapis.com/auth/spreadsheets.readonly',
            'https://www.googleapis.com/auth/drive.readonly'
        ]

        creds = Credentials.from_service_account_info(GOOGLE_CREDENTIALS, scopes=scopes)
        client = gspread.authorize(creds)

        # Open the sheet
        sheet = client.open_by_key(GOOGLE_SHEET_ID)
        worksheet = sheet.worksheet(GOOGLE_SHEET_NAME)

        # Get all data
        data = worksheet.get_all_records()
        df = pd.DataFrame(data)

        if df.empty:
            st.warning("Google Sheet is empty")
            return df

        # Validate required columns
        if 'date' not in df.columns or 'message' not in df.columns:
            st.error("Google Sheet must have 'date' and 'message' columns")
            return pd.DataFrame()

        return df

    except Exception as e:
        st.error(f"Error loading from Google Sheets: {str(e)}")
        st.error("Make sure you've shared the sheet with the service account email")
        return pd.DataFrame()
def old_parse_payment_message(row):
    """Parse payment message into structured data for UK, ZA, US, and Canada"""
    import re

    message = row['message']
    date = row['date']

    parsed = {
        'timestamp': date,
        'raw_message': message,
        'territory': None,
        'bank': None,
        'event_id': None,
        'amount': None,
        'currency': None,
        'status': None,
        'payment_type': None,
        'credits': None,
        'debits': None,
        'location': None,
        'sub_events': None
    }

    # Skip system messages
    system_keywords = [
        'has been added to', 'has rebooted', 'System Warning', 'PayProp System Warning',
        'MT940 file', 'Please check', 'overdue', 'payments that have not been settled',
        'batches that have not yet been processed', 'cron is running'
    ]
    if any(keyword in message for keyword in system_keywords):
        return parsed

    # --- Detect territory from start of message ---
    if message.startswith("United Kingdom"):
        parsed['territory'] = 'UK'
        parsed['currency'] = 'GBP'
    elif message.startswith("South Africa"):
        parsed['territory'] = 'South Africa'
        parsed['currency'] = 'ZAR'
    elif message.startswith("Canada"):
        parsed['territory'] = 'Canada'
        parsed['currency'] = 'CAD'
    elif message.startswith("America") or "United States" in message:
        parsed['territory'] = 'United States'
        parsed['currency'] = 'USD'

    # --- Detect bank ---
    if parsed['territory'] == 'UK' and 'RBS:' in message:
        parsed['bank'] = 'RBS'
    elif parsed['territory'] == 'South Africa' and 'ABSA:' in message:
        parsed['bank'] = 'ABSA'
    elif parsed['territory'] == 'Canada':
        if 'CIBC:' in message:
            parsed['bank'] = 'CIBC'
        elif 'Bambora' in message:
            parsed['bank'] = 'Bambora'
    elif parsed['territory'] == 'United States':
        if 'Bank of America' in message:
            parsed['bank'] = 'Bank of America'
            location_match = re.search(r'Bank of America \(([^)]+)\)', message)
            if location_match:
                parsed['location'] = location_match.group(1)
        elif 'CheckPrint' in message:
            parsed['bank'] = 'CheckPrint'
            location_match = re.search(r'CheckPrint \(([^)]+)\)', message)
            if location_match:
                parsed['location'] = location_match.group(1)

    # --- Extract status ---
    if 'ACCEPTED' in message:
        parsed['status'] = 'ACCEPTED'
    elif 'REJECTED' in message:
        parsed['status'] = 'REJECTED'
    elif 'Scheduled' in message:
        parsed['status'] = 'SCHEDULED'
    else:
        parsed['status'] = 'UNKNOWN'

    # --- Extract event details ---
    if parsed['territory'] == 'UK' and parsed['bank'] == 'RBS':
        match = re.search(r'batch (\d+):\s*£([\d,]+\.\d{2})', message)
        if match:
            parsed['event_id'] = f"batch_{match.group(1)}"
            parsed['amount'] = float(match.group(2).replace(',', ''))

    elif parsed['territory'] == 'South Africa' and parsed['bank'] == 'ABSA':
        # Find all TR and sub-events
        tr_match = re.findall(r'TR (\d+)|(\d{6})\s+(\w+):\s*R([\d,]+\.\d{2})', message)
        if tr_match:
            sub_trans = []
            for match in tr_match:
                if match[0]:
                    parsed['event_id'] = f"TR_{match[0]}"
                if match[1]:
                    sub_trans.append({
                        'id': match[1],
                        'type': match[2],
                        'amount': float(match[3].replace(',', ''))
                    })
            if sub_trans:
                parsed['sub_events'] = len(sub_trans)
                parsed['payment_type'] = ', '.join([s['type'] for s in sub_trans])
                parsed['amount'] = sum(s['amount'] for s in sub_trans)

    elif parsed['territory'] == 'Canada':
        if parsed['bank'] == 'CIBC':
            match = re.search(r'batch ([\d/]+):\s*\$([\d,]+\.\d{2})', message)
            if match:
                parsed['event_id'] = f"batch_{match.group(1)}"
                parsed['amount'] = float(match.group(2).replace(',', ''))
        elif parsed['bank'] == 'Bambora':
            match = re.search(r'batch (\d+):\s*\$([\d,]+\.\d{2})', message)
            if match:
                parsed['event_id'] = f"batch_{match.group(1)}"
                parsed['amount'] = float(match.group(2).replace(',', ''))

    elif parsed['territory'] == 'United States':
        if parsed['bank'] == 'Bank of America':
            match = re.search(r'file (\d+):\s*\$([\d,]+\.\d{2}) credits,\s*\$([\d,]+\.\d{2}) debits', message)
            if match:
                parsed['event_id'] = f"file_{match.group(1)}"
                parsed['credits'] = float(match.group(2).replace(',', ''))
                parsed['debits'] = float(match.group(3).replace(',', ''))
                parsed['amount'] = parsed['credits'] - parsed['debits']
        elif parsed['bank'] == 'CheckPrint':
            match = re.search(r'file (\d+):\s*\$([\d,]+\.\d{2})', message)
            if match:
                parsed['event_id'] = f"file_{match.group(1)}"
                parsed['amount'] = float(match.group(2).replace(',', ''))

    return parsed
def old_process_payment_data(df):
    """Process raw payment messages into structured DataFrame for dashboard"""

    if df.empty:
        return pd.DataFrame()

    # Ensure 'date' column is datetime
    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'], errors='coerce')

    # Apply parsing function
    parsed_data = df.apply(parse_payment_message, axis=1)
    parsed_df = pd.DataFrame(parsed_data.tolist())

    # Filter out messages without amounts
    parsed_df = parsed_df[parsed_df['amount'].notna()].copy()
    if parsed_df.empty:
        return parsed_df

    # Add time-based columns
    parsed_df['date'] = parsed_df['timestamp'].dt.date
    parsed_df['time'] = parsed_df['timestamp'].dt.strftime('%H:%M')
    parsed_df['hour'] = parsed_df['timestamp'].dt.hour
    parsed_df['day_of_week'] = parsed_df['timestamp'].dt.day_name()
    parsed_df['week'] = parsed_df['timestamp'].dt.isocalendar().week
    parsed_df['month'] = parsed_df['timestamp'].dt.month
    parsed_df['year'] = parsed_df['timestamp'].dt.year

    # Add success/failure flags
    parsed_df['is_success'] = parsed_df['status'] == 'ACCEPTED'
    parsed_df['is_failure'] = parsed_df['status'].isin(['REJECTED', 'UNKNOWN'])

    # Add state column for US messages
    def extract_state(message):
        if 'United States' in message or message.startswith('America'):
            match = re.search(r'\(([^)]+)\)', message)
            if match:
                return match.group(1)
        return None

    parsed_df['state'] = parsed_df['raw_message'].apply(extract_state)

    # Expand sub-events if any (for ABSA-like messages)
    expanded_rows = []
    for _, row in parsed_df.iterrows():
        if row['sub_events'] and row['sub_events'] > 0 and 'payment_type' in row and row['payment_type']:
            # Split combined payment types into separate rows
            payment_types = row['payment_type'].split(', ')
            if row['amount'] and len(payment_types) == row['sub_events']:
                # Distribute amounts proportionally if needed
                sub_amount = row['amount'] / row['sub_events']
                for pt in payment_types:
                    new_row = row.copy()
                    new_row['payment_type'] = pt
                    new_row['amount'] = sub_amount
                    expanded_rows.append(new_row)
            else:
                expanded_rows.append(row)
        else:
            expanded_rows.append(row)

    expanded_df = pd.DataFrame(expanded_rows)

    return expanded_df.reset_index(drop=True)


# ============================================
# HELPER FUNCTIONS
# ============================================
def parse_payment_message_south_africa(message, parsed):
    """Handle South Africa ABSA parsing"""

    # Look for the TR reference
    tr_match = re.search(r'TR (\d+)', message)
    if tr_match:
        parsed['event_id'] = f"TR_{tr_match.group(1)}"

    # Count how many payment items (ID PAYMENTTYPE: Amount patterns)
    payment_items = re.findall(r'\d{6}\s+\w+:\s*R[\d,]+\.?\d*', message)

    if len(payment_items) > 1:
        # Multiple payment types - mark for expansion
        parsed['sub_events'] = len(payment_items)
        parsed['payment_type'] = 'Multiple'
        # Sum all amounts for now
        amounts = re.findall(r'R([\d,]+\.?\d*)', message)
        if amounts:
            parsed['amount'] = sum(float(a.replace(',', '')) for a in amounts)
    elif len(payment_items) == 1:
        # Single payment
        match = re.search(r'(\d{6})\s+(\w+):\s*R([\d,]+\.?\d*)', message)
        if match:
            parsed['event_id'] = match.group(1)
            parsed['payment_type'] = match.group(2)
            parsed['amount'] = float(match.group(3).replace(',', ''))
            parsed['sub_events'] = 1

    return parsed
def expand_south_africa_events(parsed_df):
    """
    South Africa ABSA events often have multiple payment types, each with its own status.
    Expand these into separate rows (one per payment type), preserving individual statuses.

    Example input:
    ACCEPTED TR 0012548 REJECTED  106060 PRENT: R347,859.37 ACCEPTED  106061 PPAYMENT: R112,156,340.02

    Creates separate rows:
    - 106060 | PRENT | R347,859.37 | REJECTED
    - 106061 | PPAYMENT | R112,156,340.02 | ACCEPTED
    """
    expanded_rows = []

    for idx, row in parsed_df.iterrows():
        # Only expand South Africa ABSA events with multiple sub-events
        if (row['territory'] == 'South Africa' and
                row['bank'] == 'ABSA' and
                pd.notna(row.get('sub_events')) and
                row['sub_events'] > 1):

            message = row['raw_message']

            # Extract each payment item with its individual status
            # Pattern: (STATUS) ... (ID PAYMENTTYPE: Amount)
            # We need to find the status that appears before each payment ID

            payment_items = re.findall(r'(\d{6})\s+(\w+):\s*R([\d,]+\.?\d*)', message)

            if payment_items:
                # Now find the status for each ID
                for item_id, payment_type, amount_str in payment_items:
                    # Find what status precedes this ID in the message
                    # Look backwards from the ID to find ACCEPTED/REJECTED/Scheduled
                    id_pos = message.find(item_id)
                    if id_pos > 0:
                        # Get the text before this ID (last 50 chars to be safe)
                        before_text = message[max(0, id_pos - 50):id_pos]
                        # Find the last occurrence of a status
                        status_match = None
                        for status in ['ACCEPTED', 'REJECTED', 'Scheduled']:
                            if status in before_text:
                                # Check if this is the rightmost status
                                pos = before_text.rfind(status)
                                if status_match is None or pos > status_match[0]:
                                    status_match = (pos, status)

                        status = status_match[1] if status_match else 'UNKNOWN'
                    else:
                        status = 'UNKNOWN'

                    # Create new row for this payment item
                    new_row = row.copy()
                    new_row['event_id'] = item_id
                    new_row['payment_type'] = payment_type
                    new_row['amount'] = float(amount_str.replace(',', ''))
                    new_row['status'] = status
                    new_row['is_success'] = (status == 'ACCEPTED')
                    new_row['is_failure'] = (status in ['REJECTED', 'UNKNOWN'])
                    new_row['sub_events'] = 1
                    expanded_rows.append(new_row)
            else:
                # No items found, keep original
                expanded_rows.append(row)
        else:
            # Not a multi-payment South Africa event
            expanded_rows.append(row)

    return pd.DataFrame(expanded_rows).reset_index(drop=True)
def parse_payment_message(row):
    """Parse payment message from single-column DataFrame"""
    try:
        # Extract the message value
        if isinstance(row, pd.Series):
            message = row.iloc[0]
        else:
            message = row[0]

        # CRITICAL: Convert to string and handle any object type (datetime.time, etc)
        message = str(message).strip()

        # Skip if message is empty or null-like
        if not message or message.lower() in ['none', 'nan', 'null', '']:
            return {
                'timestamp': None,
                'raw_message': None,
                'territory': None,
                'bank': None,
                'event_id': None,
                'amount': None,
                'currency': None,
                'status': None,
                'payment_type': None,
                'credits': None,
                'debits': None,
                'location': None,
                'time_str': None
            }
    except Exception as e:
        # If we can't extract the message at all, return empty parsed dict
        return {
            'timestamp': None,
            'raw_message': None,
            'territory': None,
            'bank': None,
            'event_id': None,
            'amount': None,
            'currency': None,
            'status': None,
            'payment_type': None,
            'credits': None,
            'debits': None,
            'location': None,
            'time_str': None
        }

    parsed = {
        'timestamp': None,
        'raw_message': message,
        'territory': None,
        'bank': None,
        'event_id': None,
        'amount': None,
        'currency': None,
        'status': None,
        'payment_type': None,
        'credits': None,
        'debits': None,
        'location': None,
        'time_str': None
    }

    # Extract time from message (HH:MM format)
    # Try to find time anywhere in the message (could be on its own line)
    time_match = re.search(r'(\d{1,2}:\d{2})', message)
    if time_match:
        # Get the first occurrence (should be the event time)
        parsed['time_str'] = time_match.group(1)

    # Detect territory - check anywhere in message, not just start
    if re.search(r'United Kingdom', message):
        parsed['territory'] = 'UK'
        parsed['currency'] = 'GBP'
    elif re.search(r'South Africa', message):
        parsed['territory'] = 'South Africa'
        parsed['currency'] = 'ZAR'
    elif re.search(r'Canada', message):
        parsed['territory'] = 'Canada'
        parsed['currency'] = 'CAD'
    elif re.search(r'America|United States', message):
        parsed['territory'] = 'United States'
        parsed['currency'] = 'USD'

    # Detect bank & location
    if parsed['territory'] == 'UK' and 'RBS:' in message:
        parsed['bank'] = 'RBS'
    elif parsed['territory'] == 'South Africa' and 'ABSA:' in message:
        parsed['bank'] = 'ABSA'
    elif parsed['territory'] == 'Canada':
        if 'CIBC:' in message:
            parsed['bank'] = 'CIBC'
        elif 'Bambora' in message:
            parsed['bank'] = 'Bambora'
    elif parsed['territory'] == 'United States':
        if 'Bank of America' in message:
            parsed['bank'] = 'Bank of America'
            location_match = re.search(r'Bank of America \(([^)]+)\)', message)
            if location_match:
                parsed['location'] = location_match.group(1)
        elif 'CheckPrint' in message:
            parsed['bank'] = 'CheckPrint'
            location_match = re.search(r'CheckPrint \(([^)]+)\)', message)
            if location_match:
                parsed['location'] = location_match.group(1)

    # Extract status
    if 'ACCEPTED' in message:
        parsed['status'] = 'ACCEPTED'
    elif 'REJECTED' in message:
        parsed['status'] = 'REJECTED'
    elif 'Scheduled' in message:
        parsed['status'] = 'SCHEDULED'
    else:
        parsed['status'] = 'UNKNOWN'

    # --- Extract event details ---
    if parsed['territory'] == 'UK' and parsed['bank'] == 'RBS':
        match = re.search(r'batch (\d+):\s*£([\d,]+\.\d{2})', message)
        if match:
            parsed['event_id'] = f"batch_{match.group(1)}"
            parsed['amount'] = float(match.group(2).replace(',', ''))

    elif parsed['territory'] == 'South Africa' and parsed['bank'] == 'ABSA':
        # Find all TR and sub-events
        tr_match = re.findall(r'TR (\d+)|(\d{6})\s+(\w+):\s*R([\d,]+\.\d{2})', message)
        if tr_match:
            sub_trans = []
            for match in tr_match:
                if match[0]:
                    parsed['event_id'] = f"TR_{match[0]}"
                if match[1]:
                    sub_trans.append({
                        'id': match[1],
                        'type': match[2],
                        'amount': float(match[3].replace(',', ''))
                    })
            if sub_trans:
                parsed['sub_events'] = len(sub_trans)
                parsed['payment_type'] = ', '.join([s['type'] for s in sub_trans])
                parsed['amount'] = sum(s['amount'] for s in sub_trans)

    elif parsed['territory'] == 'Canada':
        if parsed['bank'] == 'CIBC':
            match = re.search(r'batch ([\d/]+):\s*\$([\d,]+\.\d{2})', message)
            if match:
                parsed['event_id'] = f"batch_{match.group(1)}"
                parsed['amount'] = float(match.group(2).replace(',', ''))
        elif parsed['bank'] == 'Bambora':
            match = re.search(r'batch (\d+):\s*\$([\d,]+\.\d{2})', message)
            if match:
                parsed['event_id'] = f"batch_{match.group(1)}"
                parsed['amount'] = float(match.group(2).replace(',', ''))

    elif parsed['territory'] == 'United States':

        if parsed['bank'] == 'Bank of America':
            match = re.search(r'file (\d+):\s*\$([\d,]+\.?\d*) credits,\s*\$([\d,]+\.?\d*) debits', message)

            if match:
                parsed['event_id'] = f"file_{match.group(1)}"

                credits = float(match.group(2).replace(',', ''))
                debits = float(match.group(3).replace(',', ''))

                # Store both separately
                parsed['credits'] = credits
                parsed['debits'] = debits
                # Set total amount to debits only (outgoing payments)
                parsed['amount'] = debits

        elif parsed['bank'] == 'CheckPrint':
            match = re.search(r'file (\d+):\s*\$([\d,]+\.?\d*)', message)

            if match:
                parsed['event_id'] = f"file_{match.group(1)}"
                parsed['amount'] = float(match.group(2).replace(',', ''))

    return parsed
def assign_dates_by_time(df, start_date):
    """
    Assign timestamps to events based on extracted time and start date.
    If time goes backwards, roll over to next day (chronological assumption).
    """
    current_date = pd.to_datetime(start_date).date()
    last_time = None
    timestamps = []

    for idx, row in df.iterrows():
        time_str = row.get('time_str')

        if not time_str or pd.isna(time_str):
            timestamps.append(None)
            continue

        try:
            # If already a time object (shouldn't happen), convert to string first
            if hasattr(time_str, 'strftime'):  # It's a time/datetime object
                time_str = time_str.strftime('%H:%M')

            # Ensure it's a string
            time_str = str(time_str).strip()

            # Parse time string to time object
            t = datetime.strptime(time_str, "%H:%M").time()

            # If time goes backwards, assume next day
            if last_time and t < last_time:
                current_date += timedelta(days=1)

            # Combine date and time into datetime
            dt = datetime.combine(current_date, t)
            timestamps.append(dt)
            last_time = t

        except Exception as e:
            timestamps.append(None)

    df['timestamp'] = pd.to_datetime(timestamps)
    return df
def normalize_parsed_dict(parsed_dict):
    """Ensure all parsed dicts have all required keys"""
    template = {
        'timestamp': None,
        'raw_message': None,
        'territory': None,
        'bank': None,
        'event_id': None,
        'amount': None,
        'currency': None,
        'status': None,
        'payment_type': None,
        'credits': None,
        'debits': None,
        'location': None,
        'time_str': None
    }
    # Fill in missing keys with None
    for key in template:
        if key not in parsed_dict:
            parsed_dict[key] = template[key]
    return parsed_dict
def reconstruct_events(raw_df):
    """
    Reconstruct multi-line events from single-column Excel/CSV.

    Process row-by-row sequentially:
    - Build event blocks by accumulating rows
    - Split when we hit webhook header, time, or territory name
    """
    # Convert all values to strings, handling datetime.time objects and NaN
    rows = []
    for val in raw_df.iloc[:, 0]:
        # Convert to string
        if pd.isna(val):
            continue  # Skip NaN rows

        # Handle datetime.time objects
        if hasattr(val, 'strftime'):  # It's a time object
            val_str = val.strftime('%H:%M')
        else:
            val_str = str(val).strip()

        # Remove non-breaking spaces
        val_str = val_str.replace('\xa0', ' ')

        if val_str and val_str.lower() not in ['none', 'nan', 'null']:
            rows.append(val_str)

    print(f"DEBUG: After cleaning, have {len(rows)} rows")
    print(f"DEBUG: First 10 rows:")
    for i, r in enumerate(rows[:10]):
        print(f"  {i}: {r}")

    # Now build event blocks
    events = []
    current_tx = []

    for idx, row in enumerate(rows):
        # Check what type of row this is
        is_webhook = 'incoming-webhookAPP' in row
        is_territory = bool(re.search(r'^(United Kingdom|Canada|America|South Africa)$', row))
        is_time_only = bool(re.match(r'^\d{1,2}:\d{2}$', row))  # EXACTLY HH:MM, nothing else
        is_status = bool(re.search(r'^(ACCEPTED|REJECTED|Scheduled)', row))
        is_bank = bool(re.search(r'(RBS|ABSA|CIBC|Bambora|Bank of America|CheckPrint)', row))
        is_amount = bool(re.search(r'[£$R]\d', row))

        print(
            f"Row {idx}: {row[:50]:<50} | webhook={is_webhook}, territory={is_territory}, time={is_time_only}, status={is_status}, bank={is_bank}, amount={is_amount}")

        # If we have accumulated an event and this starts a new one, save the old one
        # Split ONLY on: webhook OR time-only (NOT territory - that's part of the tx)
        if current_tx and (is_webhook or is_time_only):
            tx_str = '\n'.join(current_tx)
            if bool(re.search(r'[£$R]\d', tx_str)):  # Has amount
                events.append(tx_str)
                print(f"  ✓ SAVED event (has amount)")
            else:
                print(f"  ✗ DISCARDED event (no amount)")
            current_tx = []

        # Add this row to current event
        current_tx.append(row)

    # Don't forget the last event
    if current_tx:
        tx_str = '\n'.join(current_tx)
        if bool(re.search(r'[£$R]\d', tx_str)):  # Has amount
            events.append(tx_str)
            print(f"FINAL: ✓ SAVED event (has amount)")
        else:
            print(f"FINAL: ✗ DISCARDED event (no amount)")

    print(f"DEBUG: Reconstructed {len(events)} events")
    for idx, tx in enumerate(events):
        print(f"\n--- Event {idx} ---")
        print(tx[:150] + ("..." if len(tx) > 150 else ""))

    return events
def process_payment_data(raw_df, start_date):
    """
    Process single-column payment messages with start date.

    Args:
        raw_df: DataFrame with single unnamed column containing all message data
        start_date: Starting date to anchor event timestamps

    Returns:
        Processed DataFrame with parsed and enriched event data
    """
    if raw_df.empty:
        return pd.DataFrame()

    # Reconstruct multi-line events from single-column CSV format
    events = reconstruct_events(raw_df)


    # Parse each event block
    parsed_list = []
    for idx, tx_text in enumerate(events):
        # Create a pseudo-row from the event text
        pseudo_row = pd.Series([tx_text])
        parsed = parse_payment_message(pseudo_row)
        # Normalize to ensure all keys exist
        parsed = normalize_parsed_dict(parsed)
        # Ensure time_str is always a string (not datetime.time object)
        if parsed['time_str'] is not None:
            parsed['time_str'] = str(parsed['time_str'])

        parsed_list.append(parsed)

    if not parsed_list:
        st.error("No events were successfully parsed from the data.")
        return pd.DataFrame()

    parsed_df = pd.DataFrame(parsed_list)
    parsed_df = expand_south_africa_events(parsed_df)

    # Verify we have amount column
    if 'amount' not in parsed_df.columns:
        st.error("Error: 'amount' column missing from parsed dataframe")
        st.write(f"Available columns: {list(parsed_df.columns)}")
        return pd.DataFrame()

    # Ensure time_str column is object (string) type, not datetime
    if 'time_str' in parsed_df.columns:
        parsed_df['time_str'] = parsed_df['time_str'].astype('object')

    # Assign timestamps based on times in messages and start date
    if start_date:
        parsed_df = assign_dates_by_time(parsed_df, start_date)

    # Validate that we have the expected columns
    required_cols = ['amount', 'timestamp', 'status', 'territory', 'bank']
    missing_cols = [col for col in required_cols if col not in parsed_df.columns]

    if missing_cols:
        st.error(f"Missing columns after parsing: {missing_cols}")
        st.write(f"Available columns: {list(parsed_df.columns)}")
        return pd.DataFrame()

    # Filter out invalid events (no amount extracted)
    amount_count = parsed_df['amount'].notna().sum()


    if amount_count == 0:
        st.error("❌ No amounts were extracted from any events!")
        return pd.DataFrame()

    parsed_df = parsed_df[parsed_df['amount'].notna()].copy()

    if parsed_df.empty:
        return parsed_df

    # Add time-based columns (convert time to string format to avoid serialization issues)
    parsed_df['date'] = parsed_df['timestamp'].dt.date
    parsed_df['time'] = parsed_df['timestamp'].dt.strftime('%H:%M:%S')  # String format
    parsed_df['hour'] = parsed_df['timestamp'].dt.hour
    parsed_df['day_of_week'] = parsed_df['timestamp'].dt.day_name()
    parsed_df['week'] = parsed_df['timestamp'].dt.isocalendar().week
    parsed_df['month'] = parsed_df['timestamp'].dt.month
    parsed_df['year'] = parsed_df['timestamp'].dt.year

    # Add success/failure flags

    parsed_df.loc[parsed_df['status'] == 'SCHEDULED', 'status'] = 'ACCEPTED'

    parsed_df['is_success'] = parsed_df['status'] == 'ACCEPTED'
    parsed_df['is_failure'] = parsed_df['status'].isin(['REJECTED', 'UNKNOWN'])

    # Extract state for US events
    parsed_df['state'] = parsed_df['raw_message'].apply(
        lambda msg: re.search(r'\(([^)]+)\)', msg).group(1)
        if ('United States' in msg or msg.startswith('America')) and re.search(r'\(([^)]+)\)', msg)
        else None
    )

    return parsed_df.reset_index(drop=True)


# ============================================
# STEP 1: LOAD OR UPLOAD PAYMENT DATA
# ============================================

if st.session_state.payment_dashboard_step is None:
    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor(dictionary=True)

        # Fetch all events with event_type = 'Processor notifications' that have attachments
        cur.execute(
            """
            SELECT id, file_name, timestamp, attachment_data
            FROM events
            WHERE event_type = %s
              AND attachment_data IS NOT NULL
            ORDER BY timestamp DESC
            """,
            ("Processor notifications",)
        )

        archived_events = cur.fetchall()
        cur.close()
        conn.close()

        if archived_events:
            st.info(
                "Archived processing data available. "
                "Choose one of the options below:\n\n"
                "• **Existing data** – Load an existing archived file. "
                "You can either work with it as is or append new data to it.\n\n"
                "• **New focused data** – Upload a new file and focus on that data."
            )

            # Tabs: Load from Archives vs Upload New
            tabs = st.tabs(['Existing data', 'New focused data'])
            tab1, tab2 = tabs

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


            # ============================================
            # TAB 1: LOAD FROM ARCHIVES & APPEND NEW DATA
            # ============================================
            with tab1:
                st.write("\n")

                options = {
                    f"{e['file_name']} ({e['timestamp'].strftime('%Y-%m-%d %H:%M:%S')})": e
                    for e in archived_events
                }

                selected = st.selectbox(
                    "Select archived file to load:",
                    list(options.keys()),
                    index=None,
                    key="archived_file_select"
                )

                if selected:
                    event = options[selected]
                    buffer = io.BytesIO(event["attachment_data"])

                    # Load the archived file
                    archived_df = pd.read_excel(buffer, engine="openpyxl")


                    st.session_state.archived_df = archived_df
                    st.toast(f"✅ Fetched {event['file_name']}", duration=3)
                    time.sleep(1)
                    st.write("\n")
                    st.write("\n")
                    st.info("Optionally upload new file to append:")
                    st.write("\n")

                    # Use gf.process_uploaded_files for append flow
                    uploaded_file = st.file_uploader(
                        "Upload new payment data to append in xlsx format:",
                        type=["xlsx"],
                        key="append_file_uploader"
                    )

                    if uploaded_file:
                        new_df = pd.read_excel(uploaded_file, engine="openpyxl", header=None)



                        st.session_state["new_data"] = new_df
                        st.session_state["uploaded_filename"] = uploaded_file.name
                        st.session_state["processing_data_source"] = "archived_appended"
                        st.session_state["payment_raw_data"] = new_df
                        st.session_state["payment_dashboard_step"] = "date_selection"

                        st.rerun()

                    st.write("\n")
                    st.write("\n")
                    st.write("\n")

                    if st.button("Proceed without appending data", use_container_width=True, type="primary"):
                        st.session_state["payment_raw_data"] = archived_df
                        st.session_state["processing_data_source"] = "archived"
                        st.session_state["payment_dashboard_step"] = "load"
                        st.rerun()

            # ============================================
            # TAB 2: UPLOAD NEW FILE (NO APPEND)
            # ============================================
            with tab2:
                st.info("Upload a new file with all payment data in column 1 in xlsx format.")
                st.write("\n")
                st.write("\n")

                uploaded_file = st.file_uploader(
                    "Upload payment data file:",
                    type=["xlsx"],
                    key="fresh_file_uploader"
                )

                if uploaded_file:
                    df = pd.read_excel(uploaded_file, engine="openpyxl", header=None)

                    st.session_state["payment_raw_data"] = df
                    st.session_state["uploaded_filename"] = uploaded_file.name
                    st.session_state["processing_data_source"] = "fresh_upload"
                    st.session_state["payment_dashboard_step"] = "date_selection"

                    st.rerun()

        else:
            # NO archived data — just show upload
            st.info("Upload a new file with all payment data in column 1 in xlsx format.")
            st.write("\n")
            st.write("\n")

            uploaded_file = st.file_uploader(
                "Upload payment data file:",
                type=["xlsx"],
                key="first_file_uploader"
            )

            if uploaded_file:
                df = pd.read_excel(uploaded_file, engine="openpyxl", header=None)

                st.session_state["payment_raw_data"] = df
                st.session_state["uploaded_filename"] = uploaded_file.name
                st.session_state["processing_data_source"] = "fresh_upload"
                st.session_state["payment_dashboard_step"] = "date_selection"

                st.rerun()

    except Exception as e:
        st.error(f"Error loading archived payment data: {e}")

# ============================================
# STEP 1.5: SELECT START DATE
# ============================================

if st.session_state.payment_dashboard_step == "date_selection":
    if "payment_raw_data" in st.session_state:
        st.write("\n")
        st.write("\n")
        st.info(
            "Select date of first event to calculate dates."
        )

        st.write("\n")

        start_date = st.date_input(
            "Date Of First Event",
            value=None,
            help="Dates will be automatically calculated from this start date using the timestamps in the notifications."
        )

        st.session_state["payment_start_date"] = start_date

        st.write("\n")
        st.write("\n")
        if st.button("Confirm", use_container_width=True, type="primary", key="confirm_date"):
            st.session_state["payment_dashboard_step"] = "process"
            st.rerun()


# ============================================
# STEP 2: PROCESS DATA
# ============================================

if st.session_state.payment_dashboard_step == "process":

    st.toast("🔄 Processing payment data...", duration=3)
    time.sleep(1)

    if "payment_raw_data" in st.session_state:
        start_date = st.session_state.get("payment_start_date", date.today())

        raw_df = st.session_state["payment_raw_data"]

        try:
            processed_df = process_payment_data(raw_df, start_date=start_date)

            if processed_df.empty:
                st.warning("⚠️ No valid payment events found in the data.")
                gf.confirm_reset_button()
                st.stop()

            # Save processed data
            st.session_state["payment_processed_data"] = processed_df


            st.session_state.payment_dashboard_step = "load"
            st.rerun()

        except Exception as e:
            st.error(f"Error while processing payment data: {str(e)}")
            gf.confirm_reset_button()
            st.stop()

if st.session_state.payment_dashboard_step == "load":

    if st.session_state["processing_data_source"] == "archived_appended":
        # # Combine for preview only; start date will only affect new data
        df = pd.concat([st.session_state.archived_df, st.session_state.payment_processed_data], ignore_index=True)
        st.session_state.df  = df
        log_event_with_attachment(
            event_type="Processor notifications",
            event_data="Processor notifications appended",
            df_key="df",
            file_type="xlsx",
            file_name=st.session_state.uploaded_filename + "_appended" + " - " + st.session_state.user_name
        )
    elif st.session_state["processing_data_source"] == "fresh_upload":
        df = st.session_state.get("payment_processed_data")
        log_event_with_attachment(
            event_type="Processor notifications",
            event_data="Processor notifications uploaded",
            df_key="payment_processed_data",
            file_type="xlsx",
            file_name=st.session_state.uploaded_filename + " - " + st.session_state.user_name
        )

    else:
        df = st.session_state.get("archived_df")
        log_event("Processor notifications", "Processor notifications loaded from archives")

    st.session_state.df = df

    # Rename transaction_id to event_id if it exists (for backwards compatibility)
    if 'transaction_id' in df.columns:
        df.rename(columns={'transaction_id': 'event_id'}, inplace=True)
        st.session_state.df = df

    if 'date' in df.columns:
        df['date'] = pd.to_datetime(df['date'])
    if 'timestamp' in df.columns:
        df['timestamp'] = pd.to_datetime(df['timestamp'])


    if df is None or df.empty:
        st.warning("No processed data available")
        gf.confirm_reset_button()
        st.stop()



    st.session_state.payment_dashboard_step = "dashboard"
    st.rerun()

if st.session_state.payment_dashboard_step == "dashboard":

    df = st.session_state.df

    st.markdown(
        """
        <div style='text-align: right; color: gray; font-size: 0.9rem;'>
            Showing data for the period:
        </div>
        """,
        unsafe_allow_html=True
    )

    # --- GLOBAL DATE RANGE FILTER ---
    # Inject CSS for right-aligned captions
    st.markdown("""
        <style>
        .right-align {
            text-align: right;
            font-weight: 600;
            color: #444;
        }
        </style>
    """, unsafe_allow_html=True)



    today = pd.Timestamp.now().normalize()
    default_start = today - pd.Timedelta(days=30)
    default_end = today

    col2, col3, col4, col5 = st.columns([0.3, 0.05, 0.02, 0.05])



    with col2:
        st.markdown('<p class="right-align">From</p>', unsafe_allow_html=True)

    with col3:
        from_date = st.date_input(
            "From",
            value=default_start,
            max_value=today,
            key="from_date",
            label_visibility="collapsed"
        )

    with col4:
        st.markdown('<p class="right-align">To</p>', unsafe_allow_html=True)

    with col5:
        to_date = st.date_input(
            "To",
            value=default_end,
            max_value=today,
            key="to_date",
            label_visibility="collapsed"
        )


        # Ensure valid range
        if from_date > to_date:
            st.toast("⚠️ 'From' date cannot be after 'To' date.", duration=10)
            time.sleep(2)
            st.toast("🔄️ Swapping dates", duration=10)
            time.sleep(1)
            st.toast(f"✅ Showing dates: From {to_date} To {from_date}", duration=10)
            from_date, to_date = to_date, from_date



        # Apply the global filter
        df = df[
            (df['timestamp'].dt.date >= from_date) &
            (df['timestamp'].dt.date <= to_date)
            ]


    st.write("\n")
    st.write("\n")

    tab_labels = [
        "Overview",  # New first tab
        "Territory Comparison",
        "Territory Details",
        "Time Trends",
        "Report Manager",
        "Reports"
    ]

    tabs = st.tabs(tab_labels)
    tab_overview, tab1, tab2, tab3,tab4, tab5, = tabs

    # Tabs for different views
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
    # Update 'amount' where territory is 'United States' to take value from 'credits'
    # df.loc[df['territory'] == 'United States', 'amount'] = df.loc[df['territory'] == 'United States', 'credits']

    # --- Overview Tab ---
    with tab_overview:
        st.write("\n")
        st.write("\n")

        # --- SUMMARY METRICS ---
        col1, col2, col3 = st.columns(3)

        with col2:
            accepted = len(df[df['status'] != 'REJECTED'])
            accepted_rate = (accepted / len(df)) * 100 if len(df) > 0 else 0

            gf.custom_metric_box(
                "Accepted",
                f"{accepted_rate:.1f}%",
                "#d4edda",
                "#155724"
            )

        with col3:
            rejected = len(df[df['status'] == 'REJECTED'])
            reject_rate = (rejected / len(df)) * 100 if len(df) > 0 else 0

            # Dynamic color for rejection
            if reject_rate == 0:
                bg_color = "#d4edda"  # green when no rejects
                text_color = "#155724"
            else:
                bg_color = "#f8d7da"  # red when rejects exist
                text_color = "#721c24"

            gf.custom_metric_box(
                "Rejected",
                f"{reject_rate:.1f}%",
                bg_color,
                text_color
            )

        with col1:
            total_events = len(df)
            gf.custom_metric_box(
                "Events",
                total_events,
                "#d1ecf1",
                "#0c5460"
            )

        st.write("\n")
        st.markdown("---")

        gf.custom_metric_box(
            "Total Events For All Territories Converted To Each Currency",
            "",  # no value
            "#ffffff",
            "#0c5460"
        )


        # --- FETCH EXCHANGE RATES ---
        def get_exchange_rate(from_currency, to_currency):
            url = f"https://open.er-api.com/v6/latest/{from_currency}"
            try:
                response = requests.get(url, timeout=5)
                response.raise_for_status()
                data = response.json()
                if data['result'] == 'success' and to_currency in data['rates']:
                    return data['rates'][to_currency]
                else:
                    st.warning(f"Could not get rate for {from_currency} → {to_currency}, using 1.0")
                    return 1.0
            except Exception as e:
                st.error(f"Error fetching exchange rate: {e}")
                return 1.0


        # --- Exchange Rates ---
        usd_to_gbp = get_exchange_rate("USD", "GBP")
        zar_to_gbp = get_exchange_rate("ZAR", "GBP")
        gbp_to_zar = get_exchange_rate("GBP", "ZAR")
        usd_to_zar = get_exchange_rate("USD", "ZAR")
        gbp_to_usd = get_exchange_rate("GBP", "USD")
        zar_to_usd = get_exchange_rate("ZAR", "USD")

        # CAD rates
        usd_to_cad = get_exchange_rate("USD", "CAD")
        gbp_to_cad = get_exchange_rate("GBP", "CAD")
        zar_to_cad = get_exchange_rate("ZAR", "CAD")
        cad_to_usd = get_exchange_rate("CAD", "USD")
        cad_to_gbp = get_exchange_rate("CAD", "GBP")
        cad_to_zar = get_exchange_rate("CAD", "ZAR")


        # --- Conversion Helper ---
        def convert_amount(row, target_currency):
            curr = row['currency']
            amt = row['amount']

            if target_currency == 'GBP':
                if curr == 'GBP':
                    return amt
                elif curr == 'USD':
                    return amt * usd_to_gbp
                elif curr == 'ZAR':
                    return amt * zar_to_gbp
                elif curr == 'CAD':
                    return amt * cad_to_gbp

            elif target_currency == 'ZAR':
                if curr == 'GBP':
                    return amt * gbp_to_zar
                elif curr == 'USD':
                    return amt * usd_to_zar
                elif curr == 'ZAR':
                    return amt
                elif curr == 'CAD':
                    return amt * cad_to_zar

            elif target_currency == 'USD':
                if curr == 'GBP':
                    return amt * gbp_to_usd
                elif curr == 'USD':
                    return amt
                elif curr == 'ZAR':
                    return amt * zar_to_usd
                elif curr == 'CAD':
                    return amt * cad_to_usd

            elif target_currency == 'CAD':
                if curr == 'GBP':
                    return amt * gbp_to_cad
                elif curr == 'USD':
                    return amt * usd_to_cad
                elif curr == 'ZAR':
                    return amt * zar_to_cad
                elif curr == 'CAD':
                    return amt

            return amt


        # --- Total conversions for selected data range ---
        total_in_gbp = df.apply(lambda row: convert_amount(row, 'GBP'), axis=1).sum()
        total_in_zar = df.apply(lambda row: convert_amount(row, 'ZAR'), axis=1).sum()
        total_in_usd = df.apply(lambda row: convert_amount(row, 'USD'), axis=1).sum()
        total_in_cad = df.apply(lambda row: convert_amount(row, 'CAD'), axis=1).sum()

        # --- Show Exchange Rates ---
        col1, col2, col3, col4, col5, col6, col7, col8, col9 = st.columns(9)
        with col1:
            st.caption(f"USD → GBP: {usd_to_gbp:.4f}")
        with col2:
            st.caption(f"ZAR → GBP: {zar_to_gbp:.4f}")
        with col3:
            st.caption(f"GBP → ZAR: {gbp_to_zar:.2f}")
        with col4:
            st.caption(f"USD → ZAR: {usd_to_zar:.2f}")
        with col5:
            st.caption(f"GBP → USD: {gbp_to_usd:.2f}")
        with col6:
            st.caption(f"ZAR → USD: {zar_to_usd:.4f}")
        with col7:
            st.caption(f"USD → CAD: {usd_to_cad:.4f}")
        with col8:
            st.caption(f"GBP → CAD: {gbp_to_cad:.4f}")
        with col9:
            st.caption(f"ZAR → CAD: {zar_to_cad:.4f}")

        # --- TOTALS ---
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            gf.custom_metric_box("Total Processed (GBP)", f"£{total_in_gbp:,.2f}", "#f5f5f5", "#0c5460")
        with col2:
            gf.custom_metric_box("Total Processed (ZAR)", f"R{total_in_zar:,.2f}", "#f5f5f5", "#0c5460")
        with col3:
            gf.custom_metric_box("Total Processed (USD)", f"${total_in_usd:,.2f}", "#f5f5f5", "#0c5460")
        with col4:
            gf.custom_metric_box("Total Processed (CAD)", f"C${total_in_cad:,.2f}", "#f5f5f5", "#0c5460")

        st.write("\n")
        st.markdown("---")

        # --- Additional Summary Info ---
        col1, col2 = st.columns(2)
        with col1:
            territories = df['territory'].nunique()
            gf.custom_metric_box("Active Territories", territories, "#f5f5f5", "#0c5460")
        with col2:
            banks = df['bank'].nunique()
            gf.custom_metric_box("Active Banks", banks, "#f5f5f5", "#0c5460")
        # ============================================
        # TERRITORY COLOR MAPPING (Soft Colors)
        # ============================================
        territory_colors = {
            'UK': '#E63946',
            'South Africa': '#F4A9B8',
            'Canada': '#1F4E78',
            'United States': '#6BA3D4'
        }

    with tab1:
    # Territory Comparison

        st.write("\n")
        st.write("\n")

        df_filtered = df[df['status'].isin(['ACCEPTED', 'REJECTED'])]

        # Crosstab: counts per territory and status
        territory_stats = pd.crosstab(
            df_filtered['territory'],
            df_filtered['status']
        ).reindex(columns=['ACCEPTED', 'REJECTED'], fill_value=0)

        # Total events per territory
        territory_stats['Total Events'] = territory_stats.sum(axis=1)

        # Add metrics
        territory_stats['Success Rate %'] = (
                    territory_stats['ACCEPTED'] / territory_stats['Total Events'] * 100).round(
            2)
        territory_stats['Failure Rate %'] = (
                    territory_stats['REJECTED'] / territory_stats['Total Events'] * 100).round(
            2)

        # Rename columns for display
        territory_stats = territory_stats.rename(columns={'ACCEPTED': 'Accepted', 'REJECTED': 'Rejected'})

        # Reorder columns: Territory index stays, then Total Events, then Accepted, Rejected, Success/Failure Rate
        territory_stats = territory_stats[
            ['Total Events', 'Accepted', 'Rejected', 'Success Rate %', 'Failure Rate %']]

        # Sort by Total Events descending
        territory_stats = territory_stats.sort_values(by='Total Events', ascending=False)

        # Display

        # Sum totals per territory directly
        st.write("**Total processed per territory for the period**")
        totals_per_territory = df_filtered.groupby('territory')['amount'].sum().to_dict()

        col1, col2, col3, col4 = st.columns(4)

        with col1:
            gf.custom_metric_box(
                "Total Processed - UK",
                f"£{totals_per_territory.get('UK', 0):,.2f}",
                "#f5f5f5",
                "#0c5460"
            )

        with col2:
            gf.custom_metric_box(
                "Total Processed - SA",
                f"R{totals_per_territory.get('South Africa', 0):,.2f}",
                "#f5f5f5",
                "#0c5460"
            )

        with col3:
            gf.custom_metric_box(
                "Total Processed - CA",
                f"${totals_per_territory.get('Canada', 0):,.2f}",
                "#f5f5f5",
                "#0c5460"
            )

        with col4:
            gf.custom_metric_box(
                "Total Debits - US",
                f"${totals_per_territory.get('United States', 0):,.2f}",
                "#f5f5f5",
                "#0c5460"
            )
        st.write("\n")
        st.markdown("---")

        col1, col2 = st.columns(2)

        with col1:
            # Event count comparison
            fig = px.bar(
                territory_stats.reset_index(),
                x='territory',
                y='Total Events',
                title='Event count by territory',
                labels={'Total Events': 'Number of events'},
                color='territory',
                color_discrete_map=territory_colors
            )
            # Set white background
            fig.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white'
            )
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            # Success rate comparison
            fig = px.bar(
                territory_stats.reset_index(),
                x='territory',
                y='Success Rate %',
                title='Success rate by territory',
                labels={'Success Rate %': 'Success rate (%)', 'territory': 'Territory'},
                color='territory',
                color_discrete_map=territory_colors
            )
            # Set white background
            fig.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                showlegend=False
            )
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

        st.write("**Event volume per territory**")
        territory_stats['Success Rate %'] = territory_stats['Success Rate %'].map("{:.2f}%".format)
        territory_stats['Failure Rate %'] = territory_stats['Failure Rate %'].map("{:.2f}%".format)
        st.table(territory_stats)
    with tab2:
        st.write("\n")
        st.write("\n")

        # Select territory for detailed view
        selected_territory = st.selectbox(
            "Select territory:",
            options=sorted(df['territory'].unique()), index=None
        )

        if selected_territory:
            territory_df = df[df['territory'] == selected_territory]

            # --- US: drill-down by state/region ---
            selected_location = None
            if selected_territory == 'United States':
                us_locations = sorted(territory_df['location'].dropna().unique())
                selected_location = st.selectbox(
                    "Filter by state:",
                    options=['All'] + us_locations,
                    index=0
                )
                if selected_location != 'All':
                    territory_df = territory_df[territory_df['location'] == selected_location]

            # --- South Africa: drill-down by payment_type ---
            selected_payment_type = None
            if selected_territory == 'South Africa':
                sa_payment_types = sorted(territory_df['payment_type'].dropna().unique())
                selected_payment_type = st.selectbox(
                    "Filter by payment type:",
                    options=['All'] + sa_payment_types,
                    index=0
                )
                if selected_payment_type != 'All':
                    territory_df = territory_df[territory_df['payment_type'] == selected_payment_type]

            st.write("\n")
            st.write("\n")

            # ------------------ Metrics ------------------
            col1, col2, col3 = st.columns(3)
            with col1:
                gf.custom_metric_box(
                    "Total Number Of Events",
                    f"{len(territory_df):,}",
                    "#f5f5f5",
                    "#0c5460"
                )

            with col2:
                total_value = territory_df['amount'].sum()
                currency = territory_df['currency'].iloc[0]
                currency_symbol = '£' if currency == 'GBP' else 'R' if currency == 'ZAR' else '$'
                avg_value = territory_df['amount'].mean()
                gf.custom_metric_box(
                    "Avg Event",
                    f"{currency_symbol}{avg_value:,.2f}",
                    "#f5f5f5",
                    "#0c5460"
                )

            with col3:
                gf.custom_metric_box(
                    f"Total Value ({currency})",
                    f"{currency_symbol}{total_value:,.2f}",
                    "#f5f5f5",
                    "#0c5460"
                )

            # ------------------ South Africa Quick Stats ------------------
            if selected_territory == 'South Africa' and selected_payment_type == 'All':
                st.write("**By payment type**")

                sa_payment_stats = territory_df.groupby('payment_type').agg(
                    Total_Events=('event_id', 'count'),
                    Total_Value=('amount', 'sum'),
                    Avg_Event=('amount', 'mean')
                ).reset_index()

                # Sort by Total_Value descending
                sa_payment_stats = sa_payment_stats.sort_values(by='Total_Value', ascending=False).reset_index(
                    drop=True)

                # Show metrics for each payment type
                for idx, row in sa_payment_stats.iterrows():
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        gf.custom_metric_box(
                            f"{row['payment_type']} - Total Events",
                            f"{row['Total_Events']:,}",
                            "#f5f5f5",
                            "#0c5460"
                        )
                    with col2:
                        gf.custom_metric_box(
                            f"{row['payment_type']} - Avg Event",
                            f"R{row['Avg_Event']:,.2f}",
                            "#f5f5f5",
                            "#0c5460"
                        )
                    with col3:
                        gf.custom_metric_box(
                            f"{row['payment_type']} - Total Value",
                            f"R{row['Total_Value']:,.2f}",
                            "#f5f5f5",
                            "#0c5460"
                        )

            # ------------------ US State Quick Stats ------------------
            if selected_territory == 'United States' and selected_location == 'All':
                st.write("**By state**")
                us_state_stats = territory_df.groupby('location').agg(
                    Total_Events=('event_id', 'count'),
                    Total_Value=('amount', 'sum'),
                    Avg_Event=('amount', 'mean')
                ).reset_index()
                us_state_stats = us_state_stats.sort_values(by='Total_Value', ascending=False).reset_index(
                    drop=True)

                for idx, row in us_state_stats.iterrows():
                    col1, col2, col3 = st.columns(3)
                    with col1:
                        gf.custom_metric_box(
                            f"{row['location']} - Total Events",
                            f"{row['Total_Events']:,}",
                            "#f5f5f5",
                            "#0c5460"
                        )
                    with col2:
                        gf.custom_metric_box(
                            f"{row['location']} - Avg Event",
                            f"${row['Avg_Event']:,.2f}",
                            "#f5f5f5",
                            "#0c5460"
                        )
                    with col3:
                        gf.custom_metric_box(
                            f"{row['location']} - Total Value / Debits",
                            f"${row['Total_Value']:,.2f}",
                            "#f5f5f5",
                            "#0c5460"
                        )

            st.markdown("---")
            # ------------------ Status Pie Chart ------------------
            # Count statuses
            status_breakdown = territory_df['status'].value_counts()

            # Ensure all possible statuses are included
            all_statuses = ['ACCEPTED', 'REJECTED']
            for s in all_statuses:
                if s not in status_breakdown:
                    status_breakdown[s] = 0

            # Soft colors
            status_colors = {
                'ACCEPTED': 'd4edda',
                'REJECTED': 'f8d7da'
            }

            # Create pie chart
            fig = px.pie(
                values=status_breakdown.values,
                names=status_breakdown.index,
                title=f'{selected_territory} - Status',
                color=status_breakdown.index,
                color_discrete_map=status_colors,
                category_orders={"status": all_statuses}  # ensures order Accepted, Rejected
            )

            # Legend/key
            fig.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                legend_title_text='Status',
                legend=dict(
                    orientation="v",
                    yanchor="top",
                    y=1,
                    xanchor="left",
                    x=1.05
                )
            )

            st.plotly_chart(fig, use_container_width=True)

            st.markdown("---")
            # ------------------ Bank Breakdown ------------------

            if selected_territory == 'United States':
                us_df = territory_df.copy()

                # === END DIAGNOSTIC ===
                bank_state_stats = us_df.groupby(['location', 'bank']).agg({
                    'event_id': 'count',
                    'amount': ['sum', 'mean'],
                    'debits': 'sum',
                    'credits': 'sum',
                    'is_success': 'sum'
                })
                bank_state_stats.columns = ['Events', 'Total Value', 'Avg Value', 'Total Debits', 'Total Credits',
                                            'Successful']
                bank_state_stats = bank_state_stats.round(
                    {'Total Value': 2, 'Avg Value': 2, 'Total Debits': 2, 'Total Credits': 2})
                bank_state_stats['Events'] = bank_state_stats['Events'].astype(int)
                bank_state_stats['Successful'] = bank_state_stats['Successful'].astype(int)
                bank_state_stats['Success Rate %'] = (
                    (bank_state_stats['Successful'] / bank_state_stats['Events'] * 100).round(2))
                bank_state_stats = bank_state_stats.reset_index()

                if selected_location == 'All':
                    boa_total = bank_state_stats[bank_state_stats['bank'] == 'Bank of America'][
                        ['Events', 'Total Value', 'Avg Value', 'Total Debits', 'Total Credits',
                         'Successful']].sum()
                    boa_total['Success Rate %'] = round((boa_total['Successful'] / boa_total['Events'] * 100), 2)
                    boa_total['location'] = 'All States'
                    boa_total['bank'] = 'Bank of America'
                    bank_state_stats = pd.concat([bank_state_stats, pd.DataFrame([boa_total])], ignore_index=True)

                st.table(
                    bank_state_stats.style.format({
                        'Events': '{:,.0f}',
                        'Successful': '{:,.0f}',
                        'Total Value': '{:,.2f}',
                        'Avg Value': '{:,.2f}',
                        'Total Debits': '{:,.2f}',
                        'Total Credits': '{:,.2f}',
                        'Success Rate %': '{:.2f}%'
                    })
                )

            elif selected_territory == 'South Africa':
                sa_df = territory_df.copy()
                bank_payment_stats = sa_df.groupby(['payment_type', 'bank']).agg({
                    'event_id': 'count',
                    'amount': ['sum', 'mean'],
                    'is_success': 'sum'
                })
                bank_payment_stats.columns = ['Events', 'Total Value', 'Avg Value', 'Successful']
                bank_payment_stats = bank_payment_stats.round({'Total Value': 2, 'Avg Value': 2})
                bank_payment_stats['Events'] = bank_payment_stats['Events'].astype(int)
                bank_payment_stats['Successful'] = bank_payment_stats['Successful'].astype(int)
                bank_payment_stats['Success Rate %'] = (
                    (bank_payment_stats['Successful'] / bank_payment_stats['Events'] * 100).round(2))
                bank_payment_stats = bank_payment_stats.reset_index()

                if selected_payment_type == 'All':
                    absa_total = bank_payment_stats[bank_payment_stats['bank'] == 'ABSA'][
                        ['Events', 'Total Value', 'Avg Value', 'Successful']].sum()
                    absa_total['Success Rate %'] = round(
                        (absa_total['Successful'] / absa_total['Events'] * 100), 2)
                    absa_total['payment_type'] = 'All Payment Types'
                    absa_total['bank'] = 'ABSA'
                    bank_payment_stats = pd.concat([bank_payment_stats, pd.DataFrame([absa_total])],
                                                   ignore_index=True)

                st.table(
                    bank_payment_stats.style.format({
                        'Events': '{:,.0f}',
                        'Successful': '{:,.0f}',
                        'Total Value': '{:,.2f}',
                        'Avg Value': '{:,.2f}',
                        'Success Rate %': '{:.2f}%'
                    })
                )

            else:
                bank_stats = territory_df.groupby('bank').agg({
                    'event_id': 'count',
                    'amount': ['sum', 'mean'],
                    'is_success': 'sum'
                })
                bank_stats.columns = ['Events', 'Total Value', 'Avg Value', 'Successful']
                bank_stats = bank_stats.round({'Total Value': 2, 'Avg Value': 2})
                bank_stats['Events'] = bank_stats['Events'].astype(int)
                bank_stats['Successful'] = bank_stats['Successful'].astype(int)
                bank_stats['Success Rate %'] = (
                    (bank_stats['Successful'] / bank_stats['Events'] * 100).round(2))

                st.table(
                    bank_stats.style.format({
                        'Events': '{:,.0f}',
                        'Successful': '{:,.0f}',
                        'Total Value': '{:,.2f}',
                        'Avg Value': '{:,.2f}',
                        'Success Rate %': '{:.2f}%'
                    })
                )
    with tab3:
        st.write("\n")
        st.write("\n")

        # --- Ensure timestamp is datetime ---
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        df['amount_gbp'] = df.apply(lambda row: convert_amount(row, 'GBP'), axis=1)

        # --- User Selection for Time Granularity ---
        period = st.radio(
            "Select period:",
            options=["Daily", "Weekly", "Monthly", "Quarterly", "Annually"],
            index=2,
            horizontal=True
        )

        # --- Determine grouping key based on user selection ---
        if period == "Daily":
            df['period'] = df['timestamp'].dt.to_period('D').dt.start_time
        elif period == "Weekly":
            df['period'] = df['timestamp'].dt.to_period('W').dt.start_time
        elif period == "Monthly":
            df['period'] = df['timestamp'].dt.to_period('M').dt.start_time
        elif period == "Quarterly":
            df['period'] = df['timestamp'].dt.to_period('Q').apply(
                lambda p: f"FY{p.year % 100} Q{p.quarter}"
            )
            st.caption("""
    Q1: Jan–Mar,
    Q2: Apr–Jun,
    Q3: Jul–Sep,
    Q4: Oct–Dec """)
        elif period == "Annually":
            df['period'] = df['timestamp'].dt.to_period('Y').dt.start_time

        # --- Aggregate total event value per territory per selected period (in GBP) ---
        agg_value = (
            df.groupby(['period', 'territory'], as_index=False)['amount_gbp']
            .sum()
            .rename(columns={'amount_gbp': 'total_value_gbp'})
            .sort_values('period')
        )

        # --- Aggregate EVENT COUNT per territory per selected period ---
        agg_count = (
            df.groupby(['period', 'territory'], as_index=False)['event_id']
            .count()
            .rename(columns={'event_id': 'event_count'})
            .sort_values('period')
        )

        # --- Create two columns for charts ---
        col1, col2 = st.columns(2)

        with col1:
            fig = px.bar(
                agg_value,
                x='period',
                y='total_value_gbp',
                color='territory',
                barmode='group',
                title=f"Total value per territory per period (in GBP)",
                labels={'total_value_gbp': 'Total value (GBP)', 'period': period, 'territory': 'Territory'},
                color_discrete_map=territory_colors
            )

            fig.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                xaxis=dict(showgrid=True, gridcolor='white'),
                yaxis=dict(showgrid=True, gridcolor='lightgrey')
            )

            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig_count = px.bar(
                agg_count,
                x='period',
                y='event_count',
                color='territory',
                barmode='group',
                title=f"Number of events per territory per period",
                labels={
                    'event_count': 'Number of events',
                    'period': period,
                    'territory': 'Territory'
                },
                color_discrete_map=territory_colors
            )

            fig_count.update_layout(
                plot_bgcolor='white',
                paper_bgcolor='white',
                xaxis=dict(showgrid=True, gridcolor='white'),
                yaxis=dict(showgrid=True, gridcolor='lightgrey')
            )

            st.plotly_chart(fig_count, use_container_width=True)

        st.write("\n")
        st.write("\n")

        st.markdown("---")

        # --- Create two columns for tables ---
        table_col1, table_col2 = st.columns(2)
        # Remove time from 'period' column
        if pd.api.types.is_datetime64_any_dtype(agg_value['period']):
            agg_value['period'] = agg_value['period'].dt.date
            agg_count['period'] = agg_count['period'].dt.date
        with table_col1:
            st.write("**Total value per territory per period (in GBP)**")

            table_value = agg_value.pivot(index='period', columns='territory', values='total_value_gbp').fillna(0)
            table_value = table_value.sort_index(ascending=False)
            st.table(table_value.style.format("£{:,.2f}"))

        with table_col2:
            st.write("**Number of events per territory per period**")
            table_count = agg_count.pivot(index='period', columns='territory', values='event_count').fillna(0)
            table_count = table_count.sort_index(ascending=False)
            st.table(table_count.style.format("{:,.0f}"))

    with tab4:
        st.write("\n")
        st.write("\n")
        col1, col2, col3, col4, col5, col6 = st.columns(6)

        with col1:
            territory_filter = st.multiselect(
                "Filter by territory",
                options=sorted(df['territory'].unique())
            )

        with col2:
            bank_filter = st.multiselect(
                "Filter by bank",
                options=sorted(df['bank'].unique())
            )

        with col3:
            status_filter = st.multiselect(
                "Filter by status",
                options=sorted(df['status'].unique())
            )

        with col4:
            currency_filter = st.multiselect(
                "Filter by currency",
                options=sorted(df['currency'].unique())
            )

        with col5:
            location_filter = st.multiselect(
                "Filter by state",
                options=sorted(df['location'].dropna().unique())
            )

        with col6:
            payment_type_filter = st.multiselect(
                "Filter by payment type (sa)",
                options=sorted(df['payment_type'].dropna().unique())
            )

        # Start with empty DataFrame
        filtered_df = pd.DataFrame(columns=df.columns)

        # Add rows that match any filter
        for col, values in [
            ('territory', territory_filter),
            ('bank', bank_filter),
            ('status', status_filter),
            ('currency', currency_filter),
            ('location', location_filter),
            ('payment_type', payment_type_filter)
        ]:
            if values:
                filtered_df = pd.concat([filtered_df, df[df[col].isin(values)]], ignore_index=True)

        # If no filters selected, show full DF
        if filtered_df.empty:
            filtered_df = df.copy()

        st.write(f"**Showing {len(filtered_df):,} of {len(df):,} events**")

        st.dataframe(
            filtered_df[[
                'timestamp', 'territory', 'bank', 'event_id',
                'amount','credits','debits', 'currency', 'status', 'payment_type', 'location'
            ]].sort_values('timestamp', ascending=False),
            use_container_width=True,
            height=400
        )

    with tab5:
        st.write("\n")
        st.write("\n")
        report_type = st.selectbox("Select report type:", [
            "Full Event Report",
            "Territory Comparison Report",
            "Bank Performance Report",
            "Failed Events Report"
        ], index=None)

        if report_type is not None:
            st.write("\n")

            if report_type == "Full Event Report":
                export_df = df[[
                    'timestamp', 'territory', 'bank', 'event_id',
                    'amount', 'currency', 'status', 'payment_type', 'location'
                ]].sort_values('timestamp', ascending=False)

                st.dataframe(export_df, use_container_width=True, height=400)

                csv = export_df.to_csv(index=False)
                st.write("\n")

                if st.download_button("Download CSV", csv, "full_event_report.csv", "text/csv",
                                      use_container_width=True):
                    st.session_state.df_key = export_df
                    log_event_with_attachment(
                        event_type="Payment Processing Reports",
                        event_data="Full Event Report Downloaded",
                        df_key="df_key",
                        file_name="full_event_report.csv"
                    )


            elif report_type == "Territory Comparison Report":

                export_df = df.groupby('territory').agg({

                    'event_id': 'count',

                    'amount': 'sum',  # Total event value

                    'is_success': 'sum',

                    'is_failure': 'sum',

                    'bank': 'nunique'

                })

                export_df.columns = ['Total Events', 'Total Value', 'Successful', 'Failed', 'Unique Banks']

                export_df['Success Rate %'] = (export_df['Successful'] / export_df['Total Events'] * 100).round(2)

                export_df['Failure Rate %'] = (export_df['Failed'] / export_df['Total Events'] * 100).round(2)

                export_df = export_df.reset_index()

                st.dataframe(export_df, use_container_width=True, height=400)

                csv = export_df.to_csv(index=False)

                st.write("\n")

                if st.download_button("Download CSV", csv, "territory_comparison.csv", "text/csv",

                                      use_container_width=True):
                    st.session_state.df_key = export_df

                    log_event_with_attachment(

                        event_type="Payment Processing Reports",

                        event_data="Territory Comparison Report Downloaded",

                        df_key="df_key",

                        file_name="territory_comparison.csv"

                    )


            elif report_type == "Bank Performance Report":

                export_df = df.groupby(['territory', 'bank']).agg({

                    'event_id': 'count',

                    'amount': 'sum',  # Total event value

                    'is_success': 'sum',

                    'is_failure': 'sum'

                })

                export_df.columns = ['Total Events', 'Total Value', 'Successful', 'Failed']

                export_df['Success Rate %'] = (export_df['Successful'] / export_df['Total Events'] * 100).round(2)

                export_df = export_df.reset_index()

                st.dataframe(export_df, use_container_width=True, height=400)

                csv = export_df.to_csv(index=False)

                st.write("\n")

                if st.download_button("Download CSV", csv, "bank_performance.csv", "text/csv",

                                      use_container_width=True):
                    st.session_state.df_key = export_df

                    log_event_with_attachment(

                        event_type="Payment Processing Reports",

                        event_data="Bank Performance Report Downloaded",

                        df_key="df_key",

                        file_name="bank_performance.csv"

                    )

            elif report_type == "Failed Events Report":
                export_df = df[df['status'].isin(['REJECTED', 'UNKNOWN'])][[
                    'timestamp', 'territory', 'bank', 'event_id',
                    'amount', 'currency', 'status', 'raw_message'
                ]].sort_values('timestamp', ascending=False)

                st.dataframe(export_df, use_container_width=True, height=400)

                csv = export_df.to_csv(index=False)
                st.write("\n")

                if st.download_button("Download CSV", csv, "failed_events.csv", "text/csv",
                                      use_container_width=True):
                    st.session_state.df_key = export_df
                    log_event_with_attachment(
                        event_type="Payment Processing Reports",
                        event_data="Failed Events Report Downloaded",
                        df_key="df_key",
                        file_name="failed_events.csv"
                    )