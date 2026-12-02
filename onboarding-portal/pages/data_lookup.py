from io import BytesIO
import pandas as pd
import streamlit as st

import global_functions as gf

st.markdown(
    "<h1 style='text-align: center;'>Data LookUp</h1>",
    unsafe_allow_html=True
)


def lookup():
    if 'lookup_step' not in st.session_state:
        st.session_state.lookup_step = 'step1'
    if 'left_file' not in st.session_state:
        st.session_state.left_file = None
    if 'right_file' not in st.session_state:
        st.session_state.right_file = None
    if 'merged_df' not in st.session_state:
        st.session_state.merged_df = None

    # Step 1 get left file
    if st.session_state.lookup_step == 'step1':
        st.info("Upload main working file")

        gf.process_uploaded_files(
            file_mappings={"any": "left_file"},
            session_step_key="lookup_step",
            next_step_value=None,
            ignore_filename_check=True
        )

        if isinstance(st.session_state.get("left_file"), pd.DataFrame):
            st.session_state.left_file = st.session_state.left_file.iloc[:39999]
            st.session_state.left_file.dropna(how='all', inplace=True)
            st.session_state.left_file_name = "Uploaded file"
            st.session_state.lookup_step = 'step2'
            st.rerun()


    # Step 2 get left on
    elif st.session_state.lookup_step == 'step2':
        st.info("Select linking column")

        left_headers = [col for col in st.session_state.left_file.columns if 'Unnamed' not in col]
        st.session_state.left_on = st.selectbox("\n",index=None, options=left_headers)

        if st.session_state.left_on is not None:
            st.session_state.lookup_step = 'step3'
            st.rerun()
    # Step 3 get right file
    elif st.session_state.lookup_step == 'step3':
        if st.session_state.right_file is not None:

            st.info("Upload or select source file")
            define = st.selectbox("\n", ["New File", "Existing File"], index=None)

            if define == "New File":
                st.session_state.right_file = None
                st.session_state.right_on = None
                st.session_state.right_file_name = None
                right_file = st.file_uploader("\n", accept_multiple_files=False, type=["csv", "xlsx"])

                if right_file is not None:


                    if right_file.name.endswith('.csv'):
                        st.session_state.right_file = pd.read_csv(right_file)
                    elif right_file.name.endswith('.xlsx'):
                        st.session_state.right_file = pd.read_excel(right_file)

                    st.session_state.right_file.dropna(how='all', inplace=True)
                    st.session_state.right_file_name = right_file.name


                if st.session_state.right_file is not None:
                    st.session_state.lookup_step = 'step4'
                    st.rerun()

            if define == "Existing File":
                if st.session_state.right_file is not None:
                    st.session_state.lookup_step = 'step4'
                    st.rerun()

        else:
            st.info("Upload the source file")
            right_file = st.file_uploader("\n", accept_multiple_files=False, type=["csv", "xlsx"])

            if right_file is not None:

                if right_file.name.endswith('.csv'):
                    st.session_state.right_file = pd.read_csv(right_file)
                elif right_file.name.endswith('.xlsx'):
                    st.session_state.right_file = pd.read_excel(right_file)


                st.session_state.right_file = st.session_state.right_file.iloc[:39999]
                st.session_state.right_file.dropna(how='all', inplace=True)

                st.session_state.right_file_name = right_file.name



            if st.session_state.right_file is not None:
                st.session_state.lookup_step = 'step4'
                st.rerun()
    # Step 4 get right on
    elif st.session_state.lookup_step == 'step4':
        st.info("Select linking column")

        right_headers = [col for col in st.session_state.right_file.columns if 'Unnamed' not in col]
        st.session_state.right_on = st.selectbox("\n", index=None,options=right_headers)

        if st.session_state.right_on is not None:
            st.session_state.lookup_step = 'step5'
            st.rerun()

    # move to final step before columns
    elif st.session_state.lookup_step == 'step5':
        st.info("""
        Choose merge type:

        - Left:   Keeps all rows from the left/main spreadsheet, and adds matches from the right.  *Essentialy a VlookUp*
        - Right:  Keeps all rows from the right/source spreadsheet, adds matches from the left.
        - Inner: 	Keeps only the rows that have matches in both spreadsheets.
        - Outer:  Keeps all rows from both spreadsheets.  *Merges both spreadsheets*



        """)

        with st.form("merge type", border=False):
            merge_type = st.selectbox("\n", options=["Left", "Right", "Inner", "Outer"])

            if st.form_submit_button("Submit", use_container_width=True):
                st.session_state.merge_type = merge_type.lower()
                st.session_state.lookup_step = "step6"
                st.rerun()

    # Step 5 merge, download and reset
    elif st.session_state.lookup_step == 'step6':
        st.info("Select columns to lookup/merge:")
        right_headers_retrieve = [col for col in st.session_state.right_file.columns if
                                  'Unnamed' not in col and st.session_state.right_on not in col]

        st.session_state.retrieve = st.multiselect("\n",
                                                   options= right_headers_retrieve)
        if st.session_state.right_on not in st.session_state.retrieve:
            st.session_state.retrieve.append(st.session_state.right_on)

        if st.session_state.retrieve and st.session_state.retrieve != ["Select at least one..."]:

            st.session_state.left_file[st.session_state.left_on] = st.session_state.left_file[
                st.session_state.left_on].apply(
                lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)).str.strip()
            st.session_state.right_file[st.session_state.right_on] = st.session_state.right_file[
                st.session_state.right_on].apply(
                lambda x: str(int(x)) if isinstance(x, float) and x.is_integer() else str(x)).str.strip()
            if 'Select at least one...' in st.session_state.retrieve:
                st.session_state.retrieve.remove('Select at least one...')

            merged_df = pd.merge(st.session_state.left_file, st.session_state.right_file[st.session_state.retrieve],
                                 left_on=st.session_state.left_on,
                                 right_on=st.session_state.right_on,
                                 how=f"{st.session_state.merge_type}",
                                 suffixes=("_from_main", f"_from_source"))
            merged_df = merged_df.loc[:, ~merged_df.columns.str.contains('^Unnamed')]


            st.session_state.merged_df = merged_df

            st.dataframe(merged_df)
            st.write("\n")
            st.write("\n")

            if st.button(" ➡️ New lookup with new working file columns️", use_container_width=False,type="tertiary"):
                st.session_state.left_file = st.session_state.merged_df
                st.session_state.lookup_step = 'step2'
                st.rerun()


            st.write("\n")
            st.write("\n")

            def download_left_on():
                output = BytesIO()

                with pd.ExcelWriter(output, engine='openpyxl') as writer:
                    merged_df.to_excel(writer, index=False, sheet_name='Sheet1')
                    workbook = writer.book
                    worksheet = workbook['Sheet1']

                output.seek(0)
                xlsx_data = output.read()
                st.session_state.xlsx_data = xlsx_data
                st.download_button(
                    label="Download",
                    data=output,
                    file_name=f"Merged {st.session_state.left_file_name}",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    use_container_width=True,
                    key='lookup_download_button')

            download_left_on()



st.write('\n')
st.write('\n')


lookup()

st.write('\n')
st.write('\n')







