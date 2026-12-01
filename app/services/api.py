import os
import requests
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

BASE = os.getenv("API_URL", "http://localhost:8000").rstrip("/")

def call(method, path, **kwargs):
    try:
        response=requests.request(method, f"{BASE}{path}", timeout=30, **kwargs)
        response.raise_for_status()
        return response.json()
    except requests.RequestException as exc:
        detail=exc.response.text if exc.response is not None else str(exc)
        st.error(f"No se pudo completar la solicitud al backend: {detail}")
        return None
