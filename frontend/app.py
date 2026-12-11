import os

import httpx
import streamlit as st

# Arayuz servislere degil, sadece API Gateway'e baglanir
API = os.getenv("API_URL", "http://localhost:8080/api")

st.set_page_config(page_title="Kutuphane Sistemi", layout="wide")
st.title("Kütüphane Yönetim Sistemi")


def call(method, path, **kwargs):
    """Gateway'e istek atar. Hata olursa ekranda gosterir, None doner."""
    try:
        r = httpx.request(method, f"{API}{path}", timeout=5, **kwargs)
    except httpx.RequestError:
        st.error("Gateway'e ulasilamiyor")
        return None
    if r.status_code >= 400:
        if r.status_code in (502, 503, 504):
            st.error(f"Hata {r.status_code}: ilgili servise su an ulasilamiyor")
        else:
            try:
                detail = r.json().get("detail", r.text)
            except ValueError:
                detail = r.text
            st.error(f"Hata {r.status_code}: {detail}")
        return None
    return r.json()


def show_table(data):
    if data:
        st.dataframe(data, use_container_width=True, hide_index=True)
    elif data is not None:
        st.info("Kayıt yok")


tab_books, tab_members, tab_inventory, tab_loans, tab_notif = st.tabs(
    ["Kitaplar", "Üyeler", "Stok", "Ödünç / İade", "Bildirimler"]
)

with tab_books:
    search = st.text_input("Kitap ara (ad ya da yazar)")
    params = {"search": search} if search else None
    show_table(call("GET", "/books", params=params))
    st.subheader("Yeni kitap")
    with st.form("add_book", clear_on_submit=True):
        title = st.text_input("Kitap adı")
        author = st.text_input("Yazar")
        isbn = st.text_input("ISBN (isteğe bağlı)")
        if st.form_submit_button("Ekle"):
            payload = {"title": title, "author": author, "isbn": isbn or None}
            if call("POST", "/books", json=payload):
                st.success("Kitap eklendi")
                st.rerun()

with tab_members:
    show_table(call("GET", "/members"))
    st.subheader("Yeni üye")
    with st.form("add_member", clear_on_submit=True):
        name = st.text_input("Ad Soyad")
        email = st.text_input("E-posta")
        if st.form_submit_button("Ekle"):
            if call("POST", "/members", json={"name": name, "email": email}):
                st.success("Üye eklendi")
                st.rerun()

with tab_inventory:
    show_table(call("GET", "/inventory"))
    st.subheader("Kitaba stok tanımla")
    with st.form("add_inventory", clear_on_submit=True):
        book_id = st.number_input("Kitap ID", min_value=1, step=1)
        copies = st.number_input("Kopya sayısı", min_value=1, step=1)
        if st.form_submit_button("Kaydet"):
            payload = {"book_id": int(book_id), "total_copies": int(copies)}
            if call("POST", "/inventory", json=payload):
                st.success("Stok kaydı oluşturuldu")
                st.rerun()

with tab_loans:
    show_table(call("GET", "/loans"))
    col1, col2 = st.columns(2)
    with col1:
        st.subheader("Ödünç ver")
        with st.form("borrow", clear_on_submit=True):
            member_id = st.number_input("Üye ID", min_value=1, step=1)
            book_id = st.number_input("Kitap ID", min_value=1, step=1, key="borrow_book")
            due_days = st.number_input("Süre (gün)", min_value=-60, max_value=60, value=14, step=1)
            if st.form_submit_button("Ödünç ver"):
                payload = {
                    "member_id": int(member_id),
                    "book_id": int(book_id),
                    "due_days": int(due_days),
                }
                if call("POST", "/loans", json=payload):
                    st.success("Ödünç verildi")
                    st.rerun()
    with col2:
        st.subheader("İade al")
        with st.form("return", clear_on_submit=True):
            loan_id = st.number_input("Ödünç ID", min_value=1, step=1)
            if st.form_submit_button("İade al"):
                result = call("POST", f"/loans/{int(loan_id)}/return")
                if result:
                    st.success(f"İade alındı. Gecikme cezası: {result['fine_amount']} TL")
                    st.rerun()

with tab_notif:
    show_table(call("GET", "/notifications"))
    st.caption("Bildirimler RabbitMQ üzerinden Notification Service tarafından oluşturulur.")