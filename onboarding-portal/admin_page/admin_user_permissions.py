import streamlit as st
import global_functions as gf
import mysql.connector
import pandas as pd

st.markdown("<h2 style='text-align: center;'>Users & Permissions</h2>", unsafe_allow_html=True)

protected_email = "ryan.burleigh@payprop.co.uk"

if not st.session_state.get('logged_in_admin', False):
    st.warning("⚠️ You must be logged in as an admin to view this page.")
    st.switch_page("pages/home.py")

# --- Helper functions for users and groups ---

def add_user(user_group: str, email: str):
    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor()
        sql = "INSERT INTO users (user_group, email) VALUES (%s, %s);"
        cur.execute(sql, (user_group, email))
        conn.commit()
        cur.close()
        conn.close()
        return True, "User added successfully!"
    except mysql.connector.IntegrityError:
        return False, "This email already exists in the selected user_group."
    except Exception as e:
        return False, f"Error: {e}"

def delete_user(user_group: str, email: str):
    try:
        conn = gf.get_mysql_conn()
        cur = conn.cursor()
        sql = "DELETE FROM users WHERE user_group = %s AND email = %s;"
        cur.execute(sql, (user_group, email))
        if cur.rowcount == 0:
            msg = "No matching user found to delete."
            success = False
        else:
            conn.commit()
            msg = "User deleted successfully!"
            success = True
        cur.close()
        conn.close()
        return success, msg
    except Exception as e:
        return False, f"Error: {e}"

# --- Helper functions for managing permissions ---

def assign_permission_to_user(user_id, permission_id):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM user_permissions WHERE user_id = %s AND permission_id = %s",
            (user_id, permission_id)
        )
        exists = cursor.fetchone()
        if exists:
            st.info("ℹ️ User already has this permission.")
        else:
            cursor.execute(
                "INSERT INTO user_permissions (user_id, permission_id) VALUES (%s, %s)",
                (user_id, permission_id)
            )
            conn.commit()
            st.toast("✅ Permission assigned to user.")
    except Exception as e:
        st.error(f"❌ Error assigning permission: {e}")
    finally:
        cursor.close()
        conn.close()

def remove_permission_from_user(user_id, permission_id):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM user_permissions WHERE user_id = %s AND permission_id = %s", (user_id, permission_id))
        conn.commit()
        st.toast("✅ Permission removed from user.")
    except Exception as e:
        st.error(f"❌ Error removing permission: {e}")
    finally:
        cursor.close()
        conn.close()

# --- Load users and groups data for tabs that need it ---

try:
    conn = gf.get_mysql_conn()
    cur = conn.cursor(dictionary=True)

    cur.execute("SELECT * FROM users;")
    users_rows = cur.fetchall()
    users_df = pd.DataFrame(users_rows)

    cur.execute("""
        SELECT up.user_id, p.permission_name
        FROM user_permissions up
        JOIN permissions p ON up.permission_id = p.id;
    """)
    permissions_rows = cur.fetchall()
    perm_df = pd.DataFrame(permissions_rows)

    if not perm_df.empty:
        perm_grouped = perm_df.groupby('user_id')['permission_name'].apply(lambda x: ', '.join(sorted(set(x)))).reset_index()
        users_df = users_df.merge(perm_grouped, how='left', left_on='id', right_on='user_id')
        users_df.rename(columns={'permission_name': 'permissions'}, inplace=True)
        users_df.drop(columns=['user_id'], inplace=True)
    else:
        users_df['permissions'] = ''

    if users_df.empty:
        user_groups = []
        emails_by_group = {}
    else:
        user_groups = sorted(users_df['user_group'].dropna().unique())
        emails_by_group = {
            g: users_df[(users_df['user_group'] == g) & (users_df['email'].notnull())]['email'].tolist() for g in user_groups
        }

except mysql.connector.Error as e:
    st.error(f"MySQL error: {e}")
    user_groups = []
    emails_by_group = {}
except Exception as e:
    st.error(f"Error: {e}")
    user_groups = []
    emails_by_group = {}
finally:
    if 'cur' in locals():
        cur.close()
    if 'conn' in locals() and conn.is_connected():
        conn.close()

# --- Tabs ---
st.markdown("""
               <style>
               /* Target the tab container */
               [data-baseweb="tab-list"] {
                   justify-content: space-evenly !important;  /* Evenly space tabs */
                   flex-wrap: wrap;  /* Allow wrapping on smaller screens */
               }

               /* Make each tab take equal width */
               [data-baseweb="tab"] {
                   flex: 1 1 auto !important;
                   text-align: center !important;
                   padding: 0.5rem 1rem;
                   white-space: nowrap;
               }
               </style>
               """, unsafe_allow_html=True)
st.write("\n")
st.write("\n")

tabs = st.tabs(["Add User", "Delete User", "Manage User Permissions","User Groups Overview"])

# --- Tab 0: Add User ---
with tabs[0]:
    st.write("Add User")
    if not user_groups:
        st.warning("No user groups available. Please add a user group first.")
    else:
        selected_group = st.selectbox("Select User Group", user_groups, key="add_user_group")
        email_input = st.text_input("Enter Email", key="add_user_email")

        if st.button("Add User"):
            if not email_input:
                st.warning("Please enter an email.")
            else:
                email_input_clean = email_input.strip().lower()
                if any(email_input_clean == e.lower() for e in users_df['email'].dropna().tolist()):
                    st.error(f"Email '{email_input_clean}' already exists in the system.")
                else:
                    success, msg = add_user(selected_group, email_input_clean)
                    if success:
                        st.success(msg)
                        st.rerun()
                    else:
                        st.error(msg)

# --- Tab 1: Delete User ---
with tabs[1]:
    st.write("\n")
    st.write("Delete User")
    st.write("\n")

    if not user_groups:
        st.warning("No user groups available.")
    else:
        selected_group_del = st.selectbox("Select User Group", user_groups, key="delete_user_group",index=None)

        if selected_group_del is not None:
            st.write("\n")

            email_options = emails_by_group.get(selected_group_del, [])
            email_options = [e for e in email_options if e.lower() != protected_email.lower()]

            if not email_options:
                st.warning("No users available to delete in this group.")
            else:
                st.write("\n")

                selected_email_to_delete = st.selectbox("Select Email to Delete", email_options, key="delete_user_email")
                st.write("\n")

                if st.button("Delete User"):
                    if selected_email_to_delete.lower() == protected_email.lower():
                        st.error(f"Cannot delete protected user: {protected_email}")
                    else:
                        success, msg = delete_user(selected_group_del, selected_email_to_delete)
                        if success:
                            st.success(msg)
                            st.rerun()
                        else:
                            st.error(msg)

# --- Tab 2: User Groups Overview ---
with tabs[2]:
    # st.write("\n")
    # st.write("Manage User Permissions")
    # st.write("\n")

    users = gf.get_all_users()
    if not users:
        st.warning("⚠️ No users found in the system.")
        st.stop()

    nested_tabs = st.tabs(["Edit Individual User", "Assign Permissions to Multiple Users"])

    with nested_tabs[0]:
        # st.write("Manage permissions per user:")

        user_options = {f"{u['email']} (ID: {u['id']})": u['id'] for u in users}
        selected_user = st.selectbox("Select a User", options=list(user_options.keys()), key="user_select", index=None)
        st.write("\n")
        st.write("\n")

        if selected_user is not None:
            selected_user_id = user_options[selected_user]

            all_permissions = gf.get_permissions_list()
            assigned_permission_ids = set(gf.get_user_permission_ids(selected_user_id))
            permission_map = {p['id']: p for p in all_permissions}

            with st.form(key="permission_form", border=False):
                st.write("Select permissions for the user:")
                col1, col2 = st.columns(2)
                updated_permissions = []

                perms_list = list(permission_map.items())
                half = (len(perms_list) + 1) // 2

                # Column 1
                for perm_id, perm in perms_list[:half]:
                    checked = col1.checkbox(
                        perm['permission_name'],
                        value=(perm_id in assigned_permission_ids),
                        help=perm.get('description', ''),
                        key=f"perm_{perm_id}"
                    )
                    if checked:
                        updated_permissions.append(perm_id)

                # Column 2
                for perm_id, perm in perms_list[half:]:
                    checked = col2.checkbox(
                        perm['permission_name'],
                        value=(perm_id in assigned_permission_ids),
                        help=perm.get('description', ''),
                        key=f"perm_{perm_id}"
                    )
                    if checked:
                        updated_permissions.append(perm_id)

                st.write("\n")
                st.write("\n")
                submitted = st.form_submit_button("Save Permissions", use_container_width=True)

            if submitted:
                to_add = set(updated_permissions) - assigned_permission_ids
                to_remove = assigned_permission_ids - set(updated_permissions)

                try:
                    conn = gf.get_mysql_conn()
                    cursor = conn.cursor()
                    for perm_id in to_add:
                        cursor.execute(
                            "INSERT INTO user_permissions (user_id, permission_id) VALUES (%s, %s)",
                            (selected_user_id, perm_id)
                        )
                    for perm_id in to_remove:
                        cursor.execute(
                            "DELETE FROM user_permissions WHERE user_id = %s AND permission_id = %s",
                            (selected_user_id, perm_id)
                        )
                    conn.commit()
                    st.success("Permissions updated successfully!")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Error updating permissions: {e}")
                finally:
                    cursor.close()
                    conn.close()
        st.divider()

    with nested_tabs[1]:
        # st.write("Assign permissions to multiple users:")

        user_options_multi = {f"{u['email']} (ID: {u['id']})": u['id'] for u in users}
        selected_users_multi = st.multiselect(
            "Select Users",
            options=list(user_options_multi.keys())
        )

        all_permissions = gf.get_permissions_list()
        permission_map = {p['id']: p for p in all_permissions}
        permission_names_map = {p['permission_name']: p['id'] for p in all_permissions}

        selected_permissions_multi = st.multiselect(
            "Select Permissions",
            options=list(permission_names_map.keys())
        )

        if st.button("Apply Permissions to Selected Users",use_container_width=True):
            if not selected_users_multi:
                st.warning("Please select at least one user.")
            elif not selected_permissions_multi:
                st.warning("Please select at least one permission.")
            else:
                try:
                    conn = gf.get_mysql_conn()
                    cursor = conn.cursor()

                    for user_label in selected_users_multi:
                        user_id = user_options_multi[user_label]
                        for perm_name in selected_permissions_multi:
                            perm_id = permission_names_map[perm_name]
                            cursor.execute(
                                "SELECT 1 FROM user_permissions WHERE user_id=%s AND permission_id=%s",
                                (user_id, perm_id)
                            )
                            if not cursor.fetchone():
                                cursor.execute(
                                    "INSERT INTO user_permissions (user_id, permission_id) VALUES (%s, %s)",
                                    (user_id, perm_id)
                                )
                    conn.commit()
                    st.success("Permissions applied successfully!")
                    st.rerun()
                except Exception as e:
                    st.error(f"❌ Error applying permissions: {e}")
                finally:
                    cursor.close()
                    conn.close()

# --- Tab 3: Manage User Permissions ---
with tabs[3]:
    st.write("\n")
    st.write("User Groups Overview")
    st.write("\n")

    if not user_groups:
        st.info("No users found.")
    else:
        for group in user_groups:
            st.markdown(f"{group}")
            group_df = users_df[users_df['user_group'] == group].copy()
            st.dataframe(group_df.reset_index(drop=True))
            st.write("\n")
            st.write("\n")


