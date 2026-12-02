import streamlit as st
import global_functions as gf



# ✅ HARD ADMIN GUARD (minimal + correct)
if not st.session_state.get("logged_in_admin", False):
    st.switch_page("pages/home.py")



def update_permission(permission_id, name, description):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute("UPDATE permissions SET permission_name=%s, description=%s WHERE id=%s", (name, description, permission_id))
        conn.commit()
        st.toast(f"✅ Permission '{name}' updated.")
        st.rerun()
    except Exception as e:
        st.error(f"❌ Error updating permission: {e}")
    finally:
        cursor.close()
        conn.close()

def delete_permission(permission_id):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM permissions WHERE id=%s", (permission_id,))
        conn.commit()
        st.toast("🗑️ Permission deleted.")
        st.rerun()

    except Exception as e:
        st.error(f"❌ Error deleting permission: {e}")
    finally:
        cursor.close()
        conn.close()

def add_permission(name, description):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute("INSERT INTO permissions (permission_name, description) VALUES (%s, %s)", (name, description))
        conn.commit()
        st.toast(f"✅ Permission '{name}' added.")
        st.rerun()

    except Exception as e:
        st.error(f"❌ Error adding permission: {e}")
    finally:
        cursor.close()
        conn.close()



# Main UI
st.subheader("🔐 Permissions Management")
st.write("\n")
st.write("\n")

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

tab1, tab2 = st.tabs(["⚙️ Existing Permissions", "➕ Add New Permission"])
st.write("\n")
st.write("\n")

with tab1:
    st.write("\n")
    st.write("\n")
    permissions = gf.get_permissions_list()
    permission_names = [p['permission_name'] for p in permissions]

    for permission in permissions:
        with st.popover(f"{permission['permission_name']}",use_container_width=True):
            new_name = st.text_input("Edit Name", value=permission['permission_name'], key=f"name_{permission['id']}")
            st.write("\n")

            new_desc = st.text_area("Edit Description", value=permission.get('description', ''), key=f"desc_{permission['id']}")
            st.write("\n")

            col1, col2 = st.columns([1, 1])
            with col1:
                if st.button(" Update", key=f"update_{permission['id']}", use_container_width=True):
                    update_permission(permission['id'], new_name.strip(), new_desc.strip())
            with col2:
                if st.button("️ Delete", key=f"delete_{permission['id']}", use_container_width=True):
                    delete_permission(permission['id'])

with tab2:
    st.write("\n")
    st.write("\n")
    new_permission_name = st.text_input("Permission Name")
    st.write("\n")

    new_permission_desc = st.text_area("Description")
    st.write("\n")
    st.write("\n")

    if st.button("➕ Add Permission", use_container_width=True):
        if not new_permission_name.strip():
            st.warning("⚠️ Permission name cannot be empty.")
        elif new_permission_name.strip() in permission_names:
            st.warning("⚠️ Permission already exists.")
        else:
            add_permission(new_permission_name.strip(), new_permission_desc.strip())
