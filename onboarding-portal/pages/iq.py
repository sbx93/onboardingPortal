import streamlit as st

st.markdown(
    f"<h1 style='text-align: center;'>Portal IQ</h1>",
    unsafe_allow_html=True
)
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

tabs = [
    "Master Data Cleaner",
    "Build PayProp Imports",
    # "Build Master Data File",
    # "Build Templates",
    "Data LookUp",
    # "Portfolio Manager"
]

t1,t2,t3= st.tabs(tabs)
with t1:
        st.markdown("""

        **Function Overview:**  

        This function cleans any Master Data File that has been uploaded or generated within the portal.        
        ___

        **Actions:**  

        - 🧹**Trims and cleans** all necessary columns  
        - 🧹**Cleans email fields**:  
            - Removes trailing commas and semicolons.  
        - 🧹 **Cleans numeric columns**:  
            - Removes non-numeric text like `"Vacant"` from columns like `'Rent Amount'`.
        - 🧹**Merges address**:  
            - If **'Address 1' is empty** and **'Address 2' exists**, it moves Address 2 into Address 1.  
            - If **'Address 1' only contains a number** and Address 2 exists, both are merged into Address 1.  
            - If **both Address 1 and Address 2 are missing**, it fills Address 1 with the **Property Name** (if available).
        - 🧹**Phone cleaner** (UK)  
            - Removes **all non-digit characters**.  
            - Adds country code `'44'` if numbers start with `'07'` or `'7'`.  
            - Moves **non-UK numbers** from the mobile field to the **additional phone number** field.    
        - 🔄 **Sets country fields automatically**:  
            - Assigns `"ZA"` or `"UK"` to the `'Country'` and `'Tenant Country'` columns based on user login territory.  
        - 🔄 Formats all date fields to `YYYY/MM/DD`.  
        - 🔄 **Standardises service levels and rent frequency**  
            - `"managed"` → `"Fully managed"`  
            - `"tenant find"` → `"Let only"`  
            - `"every month"` → `"Monthly"`, etc.  
        - 🔄 **Fills missing 'Beneficiary Reference'**:  
            - If blank, uses the **first 18 characters of the 'Property Name'**.    
        - 🔄 **Applies property address to tenant address if blank**:  
            - If tenant address fields are empty, it fills them with corresponding property address values.  
            - ⚠️ *If the tenant has a separate address (e.g. HMO), make sure this is added on the master file under tenants address before uploading.*  

        ---
        """)

with t2:
    st.markdown("""
      **Overview:**

        This tool helps build and validate PayProp templates using data from an uploaded Master Data File.
            
        ___

      """)
    with st.expander("Build Properties"):


        st.markdown("""
               **Function Overview:**
               - Transfers property data from the master file to the properties template.
               - Flags invalid data.

               **Actions:**
               - 🔄 Automatically removes complete duplicates
               - 🚩 Flags duplicate property names with different values
               - 🚩 Flags missing 'Monthly payment required' amounts
               - 🚩 Flags invalid 'Service level' values
               - ➕ Option to add properties not included in the Master Data File (e.g., Admin Property, Suspense Account)
               - ✅ Validates user input and updates the Master Data File
               - 📝 Logs all changes on the Master Data File

               ---
               **⚠️ Note:** Data will **not** be transferred for rows with an empty 'Property Name'.
           """)
    with st.expander("Build Beneficiaries"):
        st.markdown("""
    **Function Overview:**
    - Transfers Beneficiary data from the master file to the Beneficiary template.
    - Flags invalid data.

    **Actions:**
    - 🔄 Automatically remove complete duplicates
    - 🔄 Add 'Non-resident landlord' system tag to selected beneficiaries
    - 🔄 Automatically updates the beneficiary name to include the last 4 digits of the account number if a duplicate beneficiary with a different account number is found. 
    - 🚩 Flag invalid E-mail addresses
    - 🚩 Flag invalid business name
    - 🚩 Flag duplicate beneficiaries with different values
    - 🚩 Flag invalid/missing bank information
    - 🚩 Flag invalid/missing 'Account Type' (ZA)
    - 🚩 Flag invalid/missing 'Country' codes
    - 🚩 Flag missing address for beneficiaries with international bank account (UK)
    - 🚩 Flag accounts that may require whitelisting
    - ✏️ Allow user to edit invalid/missing notification settings
    - 🔄 User input updates Master Data File 
    - 📝 Logs all changes on the Master Data File


    ---

     **⚠️ Note:** Data will not be transferred for any rows where the Landlord name is empty.

    """)
    with st.expander("Build Tenants"):
        st.markdown("""

         **Function Overview:**
         - Transfers tenant data from the master file to the tenants template.
         - Flags invalid data.

        **Actions:**

        - 🔄 Automatically removes complete duplicates
        - 🚩 Flag invalid E-mail addresses
        - 🚩 Flag invalid business name
        - ✏️ Allow user to edit invalid/missing notification settings
        - 🔄 User input updates Master Data File 
        - 📝 Logs all changes on the Master Data File


            ---

         **⚠️ Note:** Data will not be transferred for any rows where the Tenants name is empty.

        """)
    st.divider()
    with st.expander("Build Payments"):
        st.markdown("""

            **Function Overview:**  
            - Maps the owners and commission to the corresponding records with PayProp ID's onto the payments template.  
            - Flags invalid data.  

            **Actions:**  
            - 🔄 Automatically remove complete duplicates  
            - 🔄 Creates a payment rule for the Property Account at 20% for selected NRL beneficiaries (UK).  
            - 🔄 Automatically populates owner and commission description  
            - 🔄 Populate fixed amount commission rules with a 'Monthly' frequency and a 'Payment day' equivalent to the 'Rent Due Date' minus 7 calendar days.  
            - ✏️ Allow user to edit beneficiary reference / bulk payment settings  
            - 🚩 Flag property and beneficiary records unable to be mapped  
            - 🚩 Flag owner rules that are not equal to 100%.  
            - 🚩 Flags missing commission on gross percentage and gross amount. If percentage and amount are set to '0', row will not be mapped  
            - 🚩 Flags invalid 'To date'  
            - ✅ User input updates the Master Data File  
            - 📝 Logs all changes on the Master Data File  

            ---

            """)
    with st.expander("Build Invoices"):
        st.markdown("""

                   **Function Overview:** 
                   - Maps the property and tenants to the corresponding records with PayProp ID's onto the invoices template.
                   - Flags invalid data.  


                   **Actions:**  

                   - 🔄 Automatically remove complete duplicates  
                   - 🔄 Automatically populates invoice description  
                   - 🔄 Automatically populate the launch date as the From Date.  
                   - 🚩Flag property and tenant records unable to be mapped
                   - 🚩Flags missing 'Gross amount' 
                   - 🚩Flags missing 'Frequency'
                   - 🚩Flags invalid 'To date'   
                   - 🚩Flags missing 'Payment day'
                   - ✅ User input updates the Master Data File  
                   - 📝 Logs all changes on the Master Data File  

                   ---

               """)

with t3:
    st.markdown("""
    
    **Overview**
    
    This tool allows you to **match and merge data** from two spreadsheets (similar to Excel’s VLOOKUP) using a shared column between them.

    ---

    **Upload Your Main Working File**
    - Upload the main file you want to **add data to**.
    - File formats supported: `.csv` or `.xlsx`

    ---

    **Select a Linking Column from the Main File**
    - Choose a column from the main file that uniquely identifies records.  
      *Example: `Property ID`*
    - This will be used to link with the source file.

    ---

    **Upload or Use an Existing Source File**
    - Upload a source file that contains the data you want to **lookup/merge**.

    ---

    **Select a Matching Column from the Source File**
    - Choose the column in the **source file** that corresponds to the **linking column** selected in the main file.

    ---

    **Choose Merge Type**
    Select how the two files should be merged:

    | **Merge Type** | **Description** |
    |----------------|------------------|
    | **Left**       | Keep all rows from the **main file**, add matching records from the source file *(like VLOOKUP)* |
    | **Right**      | Keep all rows from the **source file**, add matches from the main file |
    | **Inner**      | Only keep rows that match in **both files** |
    | **Outer**      | Keep **everything** from both files, merge where matches exist |

    ---

    **Select Columns to Lookup/Merge from Source File**
    - Pick the columns from the source file you want to bring into the main file.
    - Once selected, the merged table is displayed on screen.

    ---

    **New Lookup with New Working File Columns**
    - After a successful merge, this button lets you **start a new lookup** using the **current merged file** (with new columns) as your new main file.
    - This is useful when:
      - You want to **layer multiple datasets** together one step at a time.
      - You need to **perform another lookup** using a newly merged column as a new linking factor to a new file.

    ---

    **Download the Merged File**
    - Click the **Download** button to export the merged data as an **Excel file**.
    - The file is named based on your original working file.

    ---

    **Notes**
    - Blank or `"Unnamed"` columns are automatically excluded.
    - Data is cleaned (e.g., trims whitespace, formats numbers) before merging.
    """)

st.write("\n")

# with st.expander("Build Master Data File"):
#     st.write("Alto")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Alto")
#     st.write("CFP")
#     with st.popover("More Info", use_container_width=True):
#         st.write("CFP")
#
#     st.write("EA")
#     with st.popover("More Info", use_container_width=True):
#         st.write("EA")
#
#     st.write("Jupix")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Jupix")
#
#     st.write("PayProp")
#     with st.popover("More Info", use_container_width=True):
#         st.write("PayProp")
#
#     st.write("Rentman")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Rentman")
#
#     st.write("SME")
#     with st.popover("More Info", use_container_width=True):
#         st.write("SME")
#
#     st.write("10Ninety")
#     with st.popover("More Info", use_container_width=True):
#         st.write("10Ninety")
# with st.expander("Data Tools"):
#     st.write("LookUp")
#     with st.popover("More Info", use_container_width=True):
#         st.write("LookUp")
# with st.expander("Files"):
#     st.write("Launch Day - Float Template")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Launch Day - Float Template")
#     st.write("Launch Day - Arrears Template")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Launch Day - Arrears Template")
#     st.write("Secondary Payments - Commission VAT")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Secondary Payments - Commission VAT")
#     st.write("Master Data File Template")
#     with st.popover("More Info", use_container_width=True):
#         st.write("Master Data File Template")



