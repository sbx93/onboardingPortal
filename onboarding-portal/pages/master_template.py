import streamlit as st
import global_functions as gf
import pandas as pd
from session_tracking import log_event


st.markdown("<h1 style='text-align: center;'>Master Template </h1>", unsafe_allow_html=True)
st.write('\n')
st.write('\n')

if "master_template_step" not in st.session_state:
    st.session_state.master_template_step = 'step1'

if st.session_state.master_template_step == 'step1':

    st.info("""

    Define Master Columns:

    """)

    st.write('\n')
    if 'master_defined' in st.session_state:
        del st.session_state.master_defined
    if st.session_state.logged_in_za:
        master_template = pd.read_excel("za_master_data_file_template.xlsx")
        gf.za_toggle_master_columns()
    else:
        master_template = pd.read_excel("uk_master_data_file_template.xlsx")
        gf.uk_toggle_master_columns()

    if st.session_state.master_defined:
        st.session_state.master_template_step = 'step2'
        st.rerun()


if st.session_state.master_template_step == 'step2':
    st.write("\n")
    st.write("\n")
    gf.back_button()
    st.write("\n")
    st.write("\n")
    gf.download_master()
    log_event("Master Template", "Master Data File Template Downloaded")


    st.write("\n")
    st.write("\n")