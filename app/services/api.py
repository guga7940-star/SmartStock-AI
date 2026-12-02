import os
import json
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
        if exc.response is not None:
            try:
                payload=exc.response.json()
                detail=payload.get("detail",detail) if isinstance(payload,dict) else detail
            except (ValueError, json.JSONDecodeError):
                pass
        st.error(str(detail))
        return None
