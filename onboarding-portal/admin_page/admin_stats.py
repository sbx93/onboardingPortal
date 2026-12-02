import streamlit as st
import mysql.connector
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, timedelta
import pytz
import global_functions as gf

st.set_page_config(layout="wide")
sns.set_style("whitegrid")


def run_query(query, params=None):
    conn = gf.get_mysql_conn()
    try:
        with conn.cursor(dictionary=True) as cur:
            cur.execute(query, params or ())
            return cur.fetchall()
    finally:
        if conn.is_connected():
            conn.close()


def render_title(text, margin_top=20, margin_bottom=20):
    st.markdown(
        f"<h3 style='font-size:20px; text-align:left; margin-top:{margin_top}px; margin-bottom:{margin_bottom}px;'>{text}</h3>",
        unsafe_allow_html=True
    )


# --- Activity Overview ---
render_title("Activity Overview")
event_count = run_query("SELECT COUNT(*) AS cnt FROM events")[0]['cnt']
session_count = run_query("SELECT COUNT(*) AS cnt FROM sessions")[0]['cnt']

col1, col2 = st.columns(2)
metric_style = "background-color:#f9f9f9; padding:15px; border-radius:8px; text-align:center;"
col_style = lambda border: f"{metric_style} border-left:4px solid {border};"

with col1:
    st.markdown(f"<div style='{col_style('#2196F3')}'>"
                f"<h4 style='margin:0; font-size:16px; color:#333;'>Files</h4>"
                f"<h2 style='margin:5px 0; font-size:32px; color:#2196F3;'>{event_count}</h2>"
                f"<p style='margin:0; font-size:13px; color:#666;'>Total Files Created</p></div>",
                unsafe_allow_html=True)
with col2:
    st.markdown(f"<div style='{col_style('#FF9800')}'>"
                f"<h4 style='margin:0; font-size:16px; color:#333;'>Sessions</h4>"
                f"<h2 style='margin:5px 0; font-size:32px; color:#FF9800;'>{session_count}</h2>"
                f"<p style='margin:0; font-size:13px; color:#666;'>Total User Sessions</p></div>",
                unsafe_allow_html=True)

# --- Number of Active Users by Group ---
render_title("Number of Active Users by Group", margin_top=0, margin_bottom=20)
user_groups = run_query("""
    SELECT u.user_group, COUNT(DISTINCT u.email) AS user_count
    FROM users u
    INNER JOIN sessions s ON u.email = s.email
    GROUP BY u.user_group
""")

if user_groups:
    cols = st.columns(len(user_groups))
    for idx, row in enumerate(user_groups):
        with cols[idx]:
            st.markdown(f"""
            <div style='background-color:#f0f2f6; padding:12px; border-radius:8px;
                        border-left:4px solid #4CAF50; text-align:center;'>
                <h5 style='margin:0; font-size:16px; color:#333;'>{row['user_group']}</h5>
                <h3 style='margin:5px 0; font-size:28px; color:#4CAF50;'>{row['user_count']}</h3>
                <p style='margin:0; font-size:13px; color:#666;'>Users</p>
            </div>
            """, unsafe_allow_html=True)

# --- Users who Logged In Today & Top 5 Active Users ---
render_title("Session Analytics & User Trends", margin_top=20, margin_bottom=20)

today_start = datetime.now(pytz.utc).replace(hour=0, minute=0, second=0, microsecond=0)
today_end = today_start + timedelta(days=1)

today_logins = pd.DataFrame(run_query("""
    SELECT DISTINCT u.email, u.user_group, COUNT(s.id) AS session_count
    FROM users u
    JOIN sessions s ON u.email = s.email
    WHERE s.start_time >= %s AND s.start_time < %s
    GROUP BY u.email, u.user_group
    ORDER BY session_count DESC
""", (today_start, today_end)))

active_users = pd.DataFrame(run_query("""
    SELECT email, COUNT(*) AS session_count
    FROM sessions GROUP BY email ORDER BY session_count DESC LIMIT 5
"""))

col1, col2 = st.columns(2)

with col1:
    st.markdown("<h3 style='font-size:18px; margin-bottom:10px;'>Users Who Logged In Today</h3>", unsafe_allow_html=True)
    if not today_logins.empty:
        st.dataframe(today_logins.rename(columns={
            'email': 'Email',
            'user_group': 'User Group',
            'session_count': 'Session Count'
        }))
    else:
        st.info("No users logged in today.")

with col2:
    st.markdown("<h3 style='font-size:18px; margin-bottom:10px;'>Top 5 Active Users</h3>", unsafe_allow_html=True)
    st.dataframe(active_users.rename(columns={'email': 'Email', 'session_count': 'Session Count'}))

# --- Users with is_admin Permission & First Time Logins ---
render_title("User Permissions & Onboarding")

admin_users = pd.DataFrame(run_query("""
    SELECT u.email, u.user_group
    FROM users u
    JOIN user_permissions up ON u.id = up.user_id
    JOIN permissions p ON up.permission_id = p.id
    WHERE p.permission_name = 'is_admin'
"""))

one_month_ago = datetime.now(pytz.utc) - timedelta(days=30)

first_time_logins = pd.DataFrame(run_query("""
    SELECT u.email, u.user_group, MIN(s.start_time) AS first_session
    FROM users u
    JOIN sessions s ON u.email = s.email
    GROUP BY u.email, u.user_group
    HAVING first_session >= %s
""", (one_month_ago,)))

col1, col2 = st.columns(2)

with col1:
    st.markdown("<h3 style='font-size:18px; margin-bottom:10px;'>Users with Admin Permission</h3>", unsafe_allow_html=True)
    if not admin_users.empty:
        st.dataframe(admin_users.rename(columns={'email': 'Email', 'user_group': 'User Group'}))
    else:
        st.info("No users with is_admin permission found.")

with col2:
    st.markdown("<h3 style='font-size:18px; margin-bottom:10px;'>First Logins in the Past Month</h3>", unsafe_allow_html=True)
    if not first_time_logins.empty:
        first_time_logins['first_session'] = pd.to_datetime(first_time_logins['first_session'])
        st.dataframe(first_time_logins.rename(columns={
            'email': 'Email',
            'user_group': 'User Group',
            'first_session': 'First Session Date'
        }))
    else:
        st.info("No users logged in for the first time in the last month.")

# GRAPHS


monthly_counts = pd.DataFrame()
hourly_counts_uk = pd.DataFrame()
hourly_counts_za = pd.DataFrame()

six_months_ago = datetime.now(pytz.utc) - timedelta(days=180)
df_sessions = pd.DataFrame(run_query("""
    SELECT start_time, environment
    FROM sessions WHERE start_time >= %s
""", (six_months_ago,)))

if not df_sessions.empty:
    df_sessions['start_time'] = pd.to_datetime(df_sessions['start_time'])
    # Sessions per month
    df_sessions['month'] = df_sessions['start_time'].dt.to_period('M').astype(str)
    monthly_counts = df_sessions.groupby('month').size().reset_index(name='count')
    # Peak usage hours - UK
    df_sessions_uk = df_sessions[df_sessions['environment'] == 'UK']
    df_sessions_uk['hour'] = df_sessions_uk['start_time'].dt.hour
    hourly_counts_uk = df_sessions_uk.groupby('hour').size().reset_index(name='count')
    # Peak usage hours - ZA
    df_sessions_za = df_sessions[df_sessions['environment'] == 'ZA']
    df_sessions_za['hour'] = df_sessions_za['start_time'].dt.hour
    hourly_counts_za = df_sessions_za.groupby('hour').size().reset_index(name='count')

if not monthly_counts.empty:
    st.markdown(
        "<h3 style='font-size:20px; text-align:center; margin-top:20px; margin-bottom:10px;'>Sessions per Month</h3>",
        unsafe_allow_html=True)
    fig, ax = plt.subplots(figsize=(10, 4))
    sns.barplot(data=monthly_counts, x='month', y='count', hue='month', palette="Blues_d", ax=ax, legend=False)
    ax.set_xlabel("")
    ax.set_ylabel("Sessions")
    plt.xticks(rotation=45)
    st.pyplot(fig)

if not hourly_counts_uk.empty or not hourly_counts_za.empty:
    st.markdown(
        "<h3 style='font-size:20px; text-align:center; margin-top:20px; margin-bottom:10px;'>Peak Usage Hours by Environment</h3>",
        unsafe_allow_html=True)
    c1, c2 = st.columns(2)

    with c1:
        st.markdown(
            "<h4 style='font-size:16px; text-align:center; margin-top:0; margin-bottom:10px;'>UK Peak Usage Hours</h4>",
            unsafe_allow_html=True)
        if not hourly_counts_uk.empty:
            fig, ax = plt.subplots(figsize=(5, 3))
            sns.barplot(data=hourly_counts_uk, x='hour', y='count', hue='hour', palette="Blues_d", ax=ax, legend=False)
            ax.set_xlabel("Hour of Day")
            ax.set_ylabel("Sessions")
            st.pyplot(fig)
        else:
            st.info("No UK session data available.")

    with c2:
        st.markdown(
            "<h4 style='font-size:16px; text-align:center; margin-top:0; margin-bottom:10px;'>ZA Peak Usage Hours</h4>",
            unsafe_allow_html=True)
        if not hourly_counts_za.empty:
            fig, ax = plt.subplots(figsize=(5, 3))
            sns.barplot(data=hourly_counts_za, x='hour', y='count', hue='hour', palette="Oranges_d", ax=ax,
                        legend=False)
            ax.set_xlabel("Hour of Day")
            ax.set_ylabel("Sessions")
            st.pyplot(fig)
        else:
            st.info("No ZA session data available.")

# --- Sessions by User Group & Event Counts by Type ---
render_title("Sessions by User Group & Event Counts by Type")

sessions_by_group = pd.DataFrame(run_query("""
    SELECT u.user_group, COUNT(s.id) AS session_count
    FROM users u
    LEFT JOIN sessions s ON u.email = s.email
    GROUP BY u.user_group
    ORDER BY session_count DESC
"""))

event_types = pd.DataFrame(run_query("""
   SELECT event_type, COUNT(*) AS event_count
FROM (
    SELECT 
        event_type,
        CASE 
            WHEN event_type = 'Build PayProp Import' 
            THEN CONCAT(session_id, '::', event_data)
            ELSE id
        END AS unique_event_key
    FROM events
    WHERE event_data NOT LIKE '%original%'
) AS deduped
GROUP BY event_type
ORDER BY event_count DESC;

"""))

col1, col2 = st.columns(2)

with col1:
    st.markdown("<h3 style='font-size:20px; margin-bottom:10px;'>Sessions per User Group</h3>", unsafe_allow_html=True)
    if not sessions_by_group.empty:
        fig, ax = plt.subplots(figsize=(6, 4))
        sns.barplot(x='user_group', y='session_count', hue='user_group', data=sessions_by_group, palette="Set2", ax=ax,
                    legend=False)
        ax.set_xlabel("User Group")
        ax.set_ylabel("Number of Sessions")
        ax.set_title("Sessions per User Group")
        plt.xticks(rotation=45)
        st.pyplot(fig)
    else:
        st.write("No session data by user group available.")

with col2:
    st.markdown("<h3 style='font-size:20px; margin-bottom:10px;'>Event Counts by Type</h3>", unsafe_allow_html=True)
    if not event_types.empty:
        fig, ax = plt.subplots(figsize=(6, 4))
        sns.barplot(x='event_type', y='event_count', hue='event_type', data=event_types, palette="coolwarm", ax=ax,
                    legend=False)
        ax.set_xlabel("Event Type")
        ax.set_ylabel("Number of Events")
        ax.set_title("Event Counts by Type")
        plt.xticks(rotation=45)
        st.pyplot(fig)
    else:
        st.write("No event type data available.")