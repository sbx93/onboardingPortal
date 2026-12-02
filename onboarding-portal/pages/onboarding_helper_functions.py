import streamlit as st
from helper_functions import shorten_names

st.set_page_config(page_title="Helper Functions",layout="wide")

st.title("Helper Functions")

st.write("Name Shortener")
st.write("import any spreadsheet with tenants and/or landlord name as the header name and it will find the column and shorten the names to 50 chracters or under")

uploaded_file = st.file_uploader("Upload Excel File",
                                 type="xlsx",
                                 key="name_shortener"

                                 )
if uploaded_file:
    if st.button("Shorten names"):
        excel_file = shorten_names(uploaded_file)

        st.download_button(
            "Download Excel",
            data=excel_file,
            file_name="processed.xlsx",
            mime="application/vnd.openxmlformats-officedocument.spreadsheeetml.sheet"
        )