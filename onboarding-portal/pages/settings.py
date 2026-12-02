import time
import os
import streamlit as st
import pandas as pd
import global_functions as gf


with st.container():
    st.markdown("<h1 style='text-align: center;'>Settings</h1>", unsafe_allow_html=True)
st.divider()

def clear_cache():
    st.cache_data.clear()
    st.cache_resource.clear()
    st.success("Cache cleared!")

st.markdown("<h4 style='text-align: left;'>Cache:</h4>", unsafe_allow_html=True)
if st.button("Clear Cache", use_container_width=True):
    clear_cache()
