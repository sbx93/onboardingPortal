import webbrowser
import streamlit as st
from docx import Document



def extract_text_from_docx(docx_file):
    doc = Document(docx_file)
    text = []
    for para in doc.paragraphs:
        text.append(para.text)
    return "\n".join(text)



def export_instructions():
    st.markdown("<h1 style='text-align: center;'>Export Instructions</h1>", unsafe_allow_html=True)

    st.write('\n')
    st.write('\n')
    st.write('\n')
    st.info("Select CRM:")
    crm = st.selectbox("\n", [
        "Acquaint", "Alto", "Arthur", "Gnomen", "Jupix",
        "Reapit", "Rentman", "SME", "10ninety"
    ])
    st.write("\n")
    st.write("\n")

    crm_links = {
        "Acquaint": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Vebra%20Alto%20Export%20instructions%202025%20Update.docx?d=wa155e1e06f35478dbcea98e4594ad290&csf=1&web=1&e=DEBxdm",
        "Alto": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Vebra%20Alto%20Export%20instructions%202025%20Update.docx?d=wa155e1e06f35478dbcea98e4594ad290&csf=1&web=1&e=DEBxdm",
        "Arthur": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Arthur%20Export%20Instructions.docx?d=w3588af6d83d84c589e34d9364fdcfb37&csf=1&web=1&e=ekUCIi",
        "Gnomen": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Gnomen.docx?d=wc8416a4105e34bab97db6dd63c6f9f71&csf=1&web=1&e=l62ulF",
        "Jupix": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Jupix.docx?d=w45f07d17eeff42d99654ad3a0b119198&csf=1&web=1&e=w2etan",
        "Reapit": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Requesting%20data%20from%20Reapit.docx?d=w0068051cc38d407099db947ba060a8de&csf=1&web=1&e=oq6HDD",
        "Rentman": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Rentman%20Export.docx?d=w74d09b1a54574fb7b3367b0b6c41a44f&csf=1&web=1&e=DvWoO4",
        "SME_Internal": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Exporting%20Data%20with%20SME%202020.docx?d=w1aedd3ee8ea74e268cc79373ce01a1c1&csf=1&web=1&e=oeIfOe",
        "SME_External": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/Exporting%20Data%20with%20SME%202020%20-%20For%20Agent%20Use.docx?d=wc9c0ef74d02c435785ef335ebfd52fbd&csf=1&web=1&e=bqBfAv",
        "10ninety": "https://reapitglobal.sharepoint.com/:w:/r/sites/PPUKOnboarding/Shared%20Documents/Onboarding%20Training%20+%20Resources%20Folder/Export%20Instructions/10ninety%20export%20instruction.docx?d=w91123d2155204d179b659bfe22823a32&csf=1&web=1&e=lxHbcb"
    }

    def button_link(text, url):
        st.markdown(f"""
            <a href="{url}" target="_blank">
                <button style="
                    background-color: transparent;
                    border: 2px solid black;
                    color: black;
                    padding: 12px 20px;
                    text-align: center;
                    text-decoration: none;
                    display: inline-block;
                    font-size: 16px;
                    border-radius: 8px;
                    cursor: pointer;
                    width: 100%;
                    margin-top: 10px;
                ">
                    {text}
                </button>
            </a>
        """, unsafe_allow_html=True)

    # Render appropriate button(s)
    if crm == "SME":
        if st.link_button("View SME Internal Instructions", crm_links["SME_Internal"],use_container_width=True):
            st.write("\n")
            st.write("\n")

        if st.link_button("View SME External Instructions", crm_links["SME_External"],use_container_width=True):
            st.write("\n")
            st.write("\n")

    else:
        if st.link_button(f"View {crm} Instructions", crm_links[crm],use_container_width=True):
            st.write("\n")
            st.write("\n")

export_instructions()
