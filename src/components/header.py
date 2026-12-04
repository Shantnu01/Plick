import streamlit as st

def header_home():

  logo = "https://cdn-icons-png.flaticon.com/512/2784/2784445.png"
  
  st.markdown(f"""
        <div style="display:flex; flex-direction:column; align-items:center; justify-content:center; margin-bottom:30px; margin-top:30px">
            <img src='{logo}' style='height:100px;' />
            <h1 style='text-align:center; color:#E0E3FF'>SNAP<br/>CLASS</h1>
        </div>   
                
                """, unsafe_allow_html=True)

def header_dashboard():

    logo = "https://cdn-icons-png.flaticon.com/512/2784/2784445.png"
    
    st.markdown(f"""
        <div style="display:flex; align-items:center; justify-content:center; gap:10px">
            <img src='{logo}' style='height:85px;' />
            <h2 style='text-align:left; color:#5865F2'>SNAP<br/>CLASS</h1>
        </div>   
                
                """, unsafe_allow_html=True)