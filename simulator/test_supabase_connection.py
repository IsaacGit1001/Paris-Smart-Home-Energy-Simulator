import streamlit as st
from supabase_client import get_supabase_client
st.title("Supabase Connection Test")

try:
    supabase = get_supabase_client()
    result = supabase.table("households").select("*").limit(1).execute()

    st.success("Successfully connected to Supabase!")
    st.write("Database connection is working.")

except Exception as error:
    st.error(f"Connection failed: {error}")