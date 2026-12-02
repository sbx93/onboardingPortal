import streamlit as st
import global_functions as gf


def updated_master():
    st.write('\n')
    st.write('\n')
    if "master_df" in st.session_state:
        st.dataframe(st.session_state.master_df)
        # st.dataframe(st.session_state.master_df_original)


        gf.download_master()

