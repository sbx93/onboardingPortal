import streamlit as st
from helper_functions import shorten_names

st.set_page_config(page_title="Resources",layout="wide")

st.title("Onboarder Resources")
st.write("Articles, guides and useful resources")

resources = [
    {
        "title":"Acessing extra useful scripts",
        "content": " for later",

    }
]

for resource in resources:
    with st.expander(resource["title"],expanded=False):
        st.markdown(resource["content"])