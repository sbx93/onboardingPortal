import global_functions as gf
import streamlit as st
import mysql.connector
import pandas as pd
import re
from io import BytesIO


def safe_identifier(name: str) -> str:
    """
    Validate and sanitize SQL identifiers (table/column names).
    Only allows alphanumeric characters and underscores.
    """
    if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_]*$', name):
        raise ValueError(f"Invalid identifier: '{name}'. Only alphanumeric and underscores allowed.")
    return name


def add_column_to_table(table_name: str, column_name: str, data_type: str):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        # Validate input
        if not all([table_name, column_name, data_type]):
            st.error("Missing input data.")
            return

        # Sanitize identifiers
        table_name = safe_identifier(table_name)
        column_name = safe_identifier(column_name)

        # Validate data_type against allowed types
        allowed_types = ["VARCHAR(255)", "INT", "TEXT", "DATETIME", "LONGBLOB", "BOOLEAN"]
        if data_type not in allowed_types:
            st.error(f"Invalid data type: {data_type}")
            return

        # Safe SQL with validated identifiers
        alter_sql = f"ALTER TABLE `{table_name}` ADD COLUMN `{column_name}` {data_type};"
        cursor.execute(alter_sql)
        conn.commit()
        st.toast(f"Column `{column_name}` added to `{table_name}`.")
    except ValueError as e:
        st.error(str(e))
    except mysql.connector.Error as e:
        st.error(f"MySQL error: {e}")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def delete_column_from_table(table_name: str, column_name: str):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        if not column_name:
            st.error("No column selected for deletion.")
            return

        # Prevent dropping primary key or important columns
        if column_name.lower() == "id":
            st.error("Dropping primary key column 'id' is not allowed.")
            return

        # Sanitize identifiers
        table_name = safe_identifier(table_name)
        column_name = safe_identifier(column_name)

        alter_sql = f"ALTER TABLE `{table_name}` DROP COLUMN `{column_name}`;"
        cursor.execute(alter_sql)
        conn.commit()
        st.toast(f"Column `{column_name}` deleted from `{table_name}`.")
    except ValueError as e:
        st.error(str(e))
    except mysql.connector.Error as e:
        st.error(f"MySQL error: {e}")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def create_new_table(table_name: str, columns: list, foreign_keys: list, unique_constraints: list):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        if not table_name or not columns:
            st.error("Missing table name or columns.")
            return

        # Sanitize table name
        table_name = safe_identifier(table_name)

        column_defs = []
        primary_keys = []

        for col in columns:
            col_name = safe_identifier(col['name'])
            col_type = col['type']

            # Validate data type
            allowed_types = ["VARCHAR(255)", "INT", "TEXT", "DATETIME", "LONGBLOB", "BOOLEAN"]
            if col_type not in allowed_types:
                st.error(f"Invalid data type: {col_type}")
                return

            col_def = f"`{col_name}` {col_type}"
            if col.get("not_null"):
                col_def += " NOT NULL"
            if col.get("unique"):
                col_def += " UNIQUE"
            if col.get("auto_increment"):
                col_def += " AUTO_INCREMENT"
            if col.get("primary_key"):
                primary_keys.append(col_name)
            column_defs.append(col_def)

        # Primary Key SQL
        pk_sql = ""
        if primary_keys:
            pk_cols = ", ".join([f"`{pk}`" for pk in primary_keys])
            pk_sql = f", PRIMARY KEY ({pk_cols})"

        # Foreign Key Constraints - sanitize all identifiers
        fk_sql_list = []
        for fk in foreign_keys:
            fk_col = safe_identifier(fk['column'])
            fk_ref_table = safe_identifier(fk['ref_table'])
            fk_ref_col = safe_identifier(fk['ref_column'])
            fk_sql_list.append(
                f"FOREIGN KEY (`{fk_col}`) REFERENCES `{fk_ref_table}`(`{fk_ref_col}`)"
            )

        # Unique Constraints (Composite Keys) - sanitize column names
        unique_sql_list = []
        for uc in unique_constraints:
            cols = ", ".join([f"`{safe_identifier(col)}`" for col in uc])
            unique_sql_list.append(f"UNIQUE KEY ({cols})")

        # Combine constraints
        constraints_sql = ""
        if fk_sql_list or unique_sql_list:
            constraints_sql = ",\n  " + ",\n  ".join(fk_sql_list + unique_sql_list)

        # Final SQL
        create_sql = f"""
        CREATE TABLE `{table_name}` (
            {", ".join(column_defs)}
            {pk_sql}
            {constraints_sql}
        );
        """

        cursor.execute(create_sql)
        conn.commit()
        st.toast(f"Table `{table_name}` created successfully.")
    except ValueError as e:
        st.error(str(e))
    except mysql.connector.Error as e:
        st.error(f"MySQL error: {e}")
    finally:
        if cursor:
            cursor.close()
        if conn:
            conn.close()


def get_existing_tables():
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()
        cursor.execute("SHOW TABLES;")
        tables = [row[0] for row in cursor.fetchall()]
        return tables
    except mysql.connector.Error as e:
        st.error(f"Failed to fetch tables: {e}")
        return []
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


def get_table_columns(table_name):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        # Sanitize table name
        table_name = safe_identifier(table_name)
        cursor.execute(f"SHOW COLUMNS FROM `{table_name}`;")
        return cursor.fetchall()
    except ValueError as e:
        st.error(str(e))
        return []
    except mysql.connector.Error as e:
        st.error(f"Error fetching columns for `{table_name}`: {e}")
        return []
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


def get_foreign_keys(table_name):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT CONSTRAINT_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME
            FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_NAME = %s AND REFERENCED_TABLE_NAME IS NOT NULL;
        """
        cursor.execute(query, (table_name,))
        return cursor.fetchall()
    except mysql.connector.Error as e:
        st.error(f"Error fetching foreign keys: {e}")
        return []
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


def get_indexes(table_name):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor(dictionary=True)
        query = """
            SELECT INDEX_NAME, COLUMN_NAME, SEQ_IN_INDEX, NON_UNIQUE
            FROM information_schema.STATISTICS
            WHERE TABLE_NAME = %s AND TABLE_SCHEMA = DATABASE()
            ORDER BY INDEX_NAME, SEQ_IN_INDEX;
        """
        cursor.execute(query, (table_name,))
        return cursor.fetchall()
    except mysql.connector.Error as e:
        st.error(f"Error fetching indexes: {e}")
        return []
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


def get_table_create_statement(table_name):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        # Sanitize table name
        table_name = safe_identifier(table_name)
        cursor.execute(f"SHOW CREATE TABLE `{table_name}`;")
        result = cursor.fetchone()
        return result[1] if result else ""
    except ValueError as e:
        st.error(str(e))
        return ""
    except mysql.connector.Error as e:
        st.error(f"Error fetching create statement: {e}")
        return ""
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


def drop_foreign_key(table_name, constraint_name):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        # Sanitize identifiers
        table_name = safe_identifier(table_name)
        constraint_name = safe_identifier(constraint_name)

        cursor.execute(f"ALTER TABLE `{table_name}` DROP FOREIGN KEY `{constraint_name}`;")
        conn.commit()
        st.toast(f"Foreign key `{constraint_name}` dropped from `{table_name}`.")
    except ValueError as e:
        st.error(str(e))
    except mysql.connector.Error as e:
        st.error(f"MySQL error dropping FK: {e}")
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


def add_foreign_key(table, column, ref_table, ref_column, constraint_name=None):
    try:
        conn = gf.get_mysql_conn()
        cursor = conn.cursor()

        # Sanitize all identifiers
        table = safe_identifier(table)
        column = safe_identifier(column)
        ref_table = safe_identifier(ref_table)
        ref_column = safe_identifier(ref_column)

        if not constraint_name:
            constraint_name = f"fk_{table}_{column}"
        else:
            constraint_name = safe_identifier(constraint_name)

        cursor.execute(
            f"ALTER TABLE `{table}` ADD CONSTRAINT `{constraint_name}` FOREIGN KEY (`{column}`) REFERENCES `{ref_table}`(`{ref_column}`);"
        )
        conn.commit()
        st.toast(f"Foreign key `{constraint_name}` added to `{table}`.")
    except ValueError as e:
        st.error(str(e))
    except mysql.connector.Error as e:
        st.error(f"MySQL error adding FK: {e}")
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


st.subheader("Database Schema Editor")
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

tab_add_col, tab_del_col, tab_create_table, tab_update_fk, tab_schema_report = st.tabs([
    "Add Column to Table",
    "Delete Column from Table",
    "Create New Table",
    "Update Foreign Keys",
    "Schema Report"
])

# ---------------- Add Column to Table ----------------
with tab_add_col:
    tables = get_existing_tables()
    if tables:
        selected_table = st.selectbox("Select Existing Table", options=tables)
        columns = get_table_columns(selected_table)
        col_names = [col[0] for col in columns]

        with st.expander("Current columns"):
            st.table(
                [{"Field": col[0], "Type": col[1], "Null": col[2], "Key": col[3], "Default": col[4], "Extra": col[5]}
                 for col in columns]
            )

        column = st.text_input("New Column Name")
        col_type = st.selectbox("Column Data Type", ["VARCHAR(255)", "INT", "TEXT", "DATETIME", "LONGBLOB", "BOOLEAN"])

        if st.button("Add Column"):
            if column in col_names:
                st.warning(f"Column '{column}' already exists.")
            else:
                add_column_to_table(selected_table, column, col_type)

# ---------------- Delete Column from Table ----------------
with tab_del_col:
    tables = get_existing_tables()
    if tables:
        selected_table = st.selectbox("Select Table", options=tables)
        columns = get_table_columns(selected_table)
        col_names = [col[0] for col in columns]

        with st.expander("Current Columns"):
            st.table(
                [{"Field": col[0], "Type": col[1], "Null": col[2], "Key": col[3], "Default": col[4], "Extra": col[5]}
                 for col in columns]
            )

        column_to_delete = st.selectbox("Select Column to Delete", options=[col for col in col_names if col != "id"])
        if st.button("Delete Column"):
            delete_column_from_table(selected_table, column_to_delete)

# ---------------- Create New Table ----------------
with tab_create_table:
    new_table = st.text_input("New Table Name")
    num_cols = st.number_input("Number of Columns", min_value=1, max_value=20, value=2)

    new_columns = []
    for i in range(num_cols):
        st.markdown(f"---\n**Column {i + 1}**")
        col_name = st.text_input(f"Name", key=f"col_name_{i}")
        col_type = st.selectbox("Type", ["VARCHAR(255)", "INT", "TEXT", "DATETIME", "LONGBLOB", "BOOLEAN"],
                                key=f"col_type_{i}")
        pk = st.checkbox("Primary Key", key=f"pk_{i}")
        uq = st.checkbox("Unique", key=f"uq_{i}")
        nn = st.checkbox("Not Null", key=f"nn_{i}")
        ai = st.checkbox("Auto Increment", key=f"ai_{i}")

        if col_name:
            new_columns.append({
                "name": col_name,
                "type": col_type,
                "primary_key": pk,
                "unique": uq,
                "not_null": nn,
                "auto_increment": ai
            })

    foreign_keys = []
    if new_columns:
        st.markdown("---\n### Foreign Keys")
        tables = get_existing_tables()
        for i, col in enumerate(new_columns):
            if st.checkbox(f"Is FK? (`{col['name']}`)", key=f"fk_chk_{i}"):
                ref_table = st.selectbox("Ref Table", options=tables, key=f"fk_tbl_{i}")
                ref_cols = get_table_columns(ref_table)
                ref_col = st.selectbox("Ref Column", options=[c[0] for c in ref_cols], key=f"fk_col_{i}")
                foreign_keys.append({
                    "column": col['name'],
                    "ref_table": ref_table,
                    "ref_column": ref_col
                })

    composite_uniq = st.multiselect("Composite Unique Keys", [col['name'] for col in new_columns])
    unique_constraints = [composite_uniq] if composite_uniq else []

    if st.button("Create Table"):
        for col in new_columns:
            if col["auto_increment"] and (not col["primary_key"] or not col["type"].upper().startswith("INT")):
                st.error(f"AUTO_INCREMENT only allowed on integer primary key: `{col['name']}`.")
                st.stop()
        create_new_table(new_table, new_columns, foreign_keys, unique_constraints)

# ---------------- Update Foreign Keys ----------------
with tab_update_fk:
    tables = get_existing_tables()
    if tables:
        table = st.selectbox("Select Table to Manage Foreign Keys", options=tables)

        if table:
            fks = get_foreign_keys(table)

            st.divider()
            st.write("Existing Foreign Keys")
            if fks:
                for fk in fks:
                    with st.expander(f"{fk['CONSTRAINT_NAME']}"):
                        st.write(
                            f"Column: `{fk['COLUMN_NAME']}` → `{fk['REFERENCED_TABLE_NAME']}`.`{fk['REFERENCED_COLUMN_NAME']}`")
                        if st.button(f"Drop {fk['CONSTRAINT_NAME']}", key=f"drop_fk_{fk['CONSTRAINT_NAME']}"):
                            drop_foreign_key(table, fk['CONSTRAINT_NAME'])
                            st.rerun()
            else:
                st.info("No foreign keys found.")

            st.markdown("---")
            st.write("Add New Foreign Key")

            column = st.selectbox("Column in this table", [col[0] for col in get_table_columns(table)])
            ref_table = st.selectbox("Reference Table", options=tables)
            ref_column = st.selectbox("Reference Column", [col[0] for col in get_table_columns(ref_table)])

            constraint_name = st.text_input("Constraint Name (optional)")

            if st.button("Add Foreign Key"):
                add_foreign_key(table, column, ref_table, ref_column, constraint_name)

# ---------------- Schema Report ----------------
with tab_schema_report:
    st.write(
        "This report contains all table structures, columns, constraints, foreign keys, and indexes for database recovery.")

    tables = get_existing_tables()

    if tables:
        # Create comprehensive dataframes for export
        all_tables_info = []
        all_columns_info = []
        all_fks_info = []
        all_indexes_info = []
        all_create_statements = []

        for table in tables:
            # Table info
            all_tables_info.append({
                "Table Name": table,
                "Total Columns": len(get_table_columns(table))
            })

            # Columns info
            columns = get_table_columns(table)
            for col in columns:
                all_columns_info.append({
                    "Table": table,
                    "Column Name": col[0],
                    "Type": col[1],
                    "Null": col[2],
                    "Key": col[3],
                    "Default": col[4],
                    "Extra": col[5]
                })

            # Foreign keys info
            fks = get_foreign_keys(table)
            for fk in fks:
                all_fks_info.append({
                    "Table": table,
                    "Constraint Name": fk['CONSTRAINT_NAME'],
                    "Column": fk['COLUMN_NAME'],
                    "Referenced Table": fk['REFERENCED_TABLE_NAME'],
                    "Referenced Column": fk['REFERENCED_COLUMN_NAME']
                })

            # Indexes info
            indexes = get_indexes(table)
            for idx in indexes:
                all_indexes_info.append({
                    "Table": table,
                    "Index Name": idx['INDEX_NAME'],
                    "Column": idx['COLUMN_NAME'],
                    "Sequence": idx['SEQ_IN_INDEX'],
                    "Non-Unique": idx['NON_UNIQUE']
                })

            # Create statements
            create_stmt = get_table_create_statement(table)
            all_create_statements.append({
                "Table": table,
                "Create Statement": create_stmt
            })

        # Display visually
        col1, col2 = st.columns([2, 1])
        with col1:
            st.subheader("Tables Overview")
        with col2:
            # Create Excel download
            excel_buffer_bytes = BytesIO()
            with pd.ExcelWriter(excel_buffer_bytes, engine='openpyxl') as writer:
                pd.DataFrame(all_tables_info).to_excel(writer, sheet_name='Tables', index=False)
                pd.DataFrame(all_columns_info).to_excel(writer, sheet_name='Columns', index=False)
                if all_fks_info:
                    pd.DataFrame(all_fks_info).to_excel(writer, sheet_name='Foreign Keys', index=False)
                if all_indexes_info:
                    pd.DataFrame(all_indexes_info).to_excel(writer, sheet_name='Indexes', index=False)
                pd.DataFrame(all_create_statements).to_excel(writer, sheet_name='Create Statements', index=False)
            excel_buffer_bytes.seek(0)

            st.download_button(
                label="Download Schema Report",
                data=excel_buffer_bytes,
                file_name="database_schema_report.xlsx",
                mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            )

        # Display Tables
        st.dataframe(pd.DataFrame(all_tables_info), use_container_width=True)

        st.divider()
        st.subheader("Columns by Table")
        st.dataframe(pd.DataFrame(all_columns_info), use_container_width=True)

        st.divider()
        st.subheader("Foreign Keys")
        if all_fks_info:
            st.dataframe(pd.DataFrame(all_fks_info), use_container_width=True)
        else:
            st.info("No foreign keys found.")

        st.divider()
        st.subheader("Indexes")
        if all_indexes_info:
            st.dataframe(pd.DataFrame(all_indexes_info), use_container_width=True)
        else:
            st.info("No indexes found.")

        st.divider()
        st.subheader("Create Statements")
        st.write("Use these statements to recreate your tables:")
        for item in all_create_statements:
            with st.expander(f"CREATE TABLE {item['Table']}"):
                st.code(item['Create Statement'], language='sql')
                st.download_button(
                    label=f"📥 Download {item['Table']} SQL",
                    data=item['Create Statement'],
                    file_name=f"create_{item['Table']}.sql",
                    mime="text/plain",
                    key=f"download_{item['Table']}"
                )
    else:
        st.info("No tables found in database.")