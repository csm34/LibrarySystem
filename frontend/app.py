import base64
import html
import io
import os
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import httpx
import pandas as pd
import streamlit as st
from PIL import Image

# Arayüz servislere değil, yalnızca API Gateway'e bağlanır
API = os.getenv("API_URL", "http://localhost:8080/api")
TR = timezone(timedelta(hours=3))  # Türkiye: UTC+3

st.set_page_config(page_title="Kütüphane Yönetim Sistemi", page_icon="📚", layout="wide")



def bookcase():
    """Sayfa arka planı: kodla çizilen, yan yana tekrarlanan bir kitaplık (SVG)."""
    rnd = random.Random(7)
    colors = ["#5b2a2e", "#27485c", "#6f4c1f", "#37325a", "#2b5049", "#5a3a24", "#33475f", "#7a6a4a"]
    w, row, parts = 720, 150, []
    for k in range(4):
        base = (k + 1) * row - 14
        x = 4
        while x < w - 14:
            bw = min(rnd.randint(15, 32), w - 4 - x)
            if rnd.random() < 0.06:
                x += bw + 12
                continue
            bh = rnd.randint(84, 122)
            c = rnd.choice(colors)
            parts.append(f'<rect x="{x}" y="{base - bh}" width="{bw}" height="{bh}" rx="2" fill="{c}"/>'
                         f'<rect x="{x}" y="{base - bh + 14}" width="{bw}" height="3" fill="#c9a75d" opacity=".55"/>'
                         f'<rect x="{x}" y="{base - 20}" width="{bw}" height="3" fill="#c9a75d" opacity=".55"/>'
                         f'<rect x="{x}" y="{base - bh}" width="3" height="{bh}" fill="#fff" opacity=".1"/>')
            x += bw + 2
        parts.append(f'<rect y="{base}" width="{w}" height="14" fill="#6b4a32"/>'
                     f'<rect y="{base + 14}" width="{w}" height="7" fill="#000" opacity=".3"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{4 * row}">'
           f'<rect width="100%" height="100%" fill="#2c1e15"/>{"".join(parts)}</svg>')
    return base64.b64encode(svg.encode()).decode()


@st.cache_data(show_spinner=False)
def background():
    """arka-plan.jpg / .jpeg / .png / .webp varsa fotoğraf, yoksa çizilmiş kitaplık kullanılır."""
    for path in sorted(Path(__file__).parent.glob("arka-plan.*")):
        try:
            img = Image.open(path).convert("RGB")
        except OSError:
            continue
        img.thumbnail((1920, 1920))  # büyük fotoğraf sayfayı yavaşlatmasın
        buf = io.BytesIO()
        img.save(buf, "JPEG", quality=80)
        data = base64.b64encode(buf.getvalue()).decode()
        return f'url("data:image/jpeg;base64,{data}") center top / cover no-repeat'
    return f'url("data:image/svg+xml;base64,{bookcase()}")'


st.markdown(f"<style>.stApp {{background:#1b2226;}} .stMain, section.main {{background:{background()};}}</style>", unsafe_allow_html=True)

st.markdown(
    """
<style>
@import url('https://fonts.googleapis.com/css2?family=Bitter:wght@500;700&display=swap');
:root {--duvar:#14453d; --raf:#93c572; --ceviz:#6b4a32; --murekkep:#1c2b2a; --damga:#b3262e; --fis:#e9eef0;}
h1,h2,h3,.raf-baslik,.fis b {font-family:'Bitter',Georgia,serif !important; color:var(--murekkep);}
h2,h3 {font-size:1.25rem !important;}
header[data-testid="stHeader"] {background:transparent;}
.stMainBlockContainer, .block-container {background:#fff; max-width:1180px; width:calc(100% - 5rem);
       margin:6rem auto 4rem; padding:1.4rem 1.6rem 2rem; border-radius:6px; box-shadow:0 10px 40px rgba(0,0,0,.45);}
@media (max-width:700px) {.stMainBlockContainer, .block-container {width:calc(100% - 1.2rem); padding:.8rem .8rem 1.5rem;}}
.raf-baslik svg {height:1.9rem; width:auto; vertical-align:-.35rem; margin-right:.7rem;}
.raf {background:var(--raf); border-radius:6px 6px 0 0; padding:1.3rem 1.6rem 0;}
.raf-baslik {color:var(--murekkep); font-size:2rem; font-weight:700; line-height:1.2;}
.raf-alt {color:#24382b; margin:.2rem 0 1rem;}
.kitaplar {display:flex; align-items:flex-end; gap:5px; min-height:210px; overflow-x:auto;}
.sirt {flex:0 0 auto; width:46px; color:#fff; border-radius:3px 3px 0 0; padding:.6rem 0 .45rem;
       display:flex; flex-direction:column; align-items:center; justify-content:space-between;
       box-shadow:inset 5px 0 0 rgba(255,255,255,.14), inset -5px 0 0 rgba(0,0,0,.16);}
.sirt span {writing-mode:vertical-rl; transform:rotate(180deg); font:500 .86rem 'Bitter',Georgia,serif;
       overflow:hidden; text-overflow:ellipsis; white-space:nowrap; max-height:150px;}
.sirt i {font-style:normal; font-size:.75rem; font-weight:700;}
.sirt.bos {background:transparent !important; box-shadow:none; border:1.5px dashed #2f4a2c;
       border-bottom:none; color:#1c2b2a;}
.raf-bos {color:#1c2b2a; align-self:center; padding:1rem 0;}
.tahta {height:15px; background:var(--ceviz); border-radius:0 0 4px 4px; margin-bottom:.45rem;}
.raf-not {color:#55656a; font-size:.86rem; margin-bottom:.8rem;}
.pill {padding:.1rem .6rem; border-radius:4px; font-size:.8rem; font-weight:600;}
.pill.ok {background:#dcefe6; color:#14613f;}
.pill.down {background:var(--damga); color:#fff;}
.svc {display:flex; justify-content:space-between; align-items:center; padding:.42rem 0;
      border-bottom:1px solid #d3dbde;}
div[data-testid="stMetric"] {border-left:4px solid var(--duvar); padding:.1rem 0 .1rem .8rem;}
.fisler {display:grid; grid-template-columns:repeat(auto-fill,minmax(235px,1fr)); gap:12px; margin:.3rem 0 1rem;}
.fis {background:var(--fis); border-top:7px solid var(--duvar); padding:.7rem .9rem .8rem; position:relative;}
.fis.gec {border-top-color:var(--damga);}
.fis small {display:block; color:#47575b; margin-top:.15rem;}
.damga {display:inline-block; margin-top:.55rem; border:2px solid var(--duvar); color:var(--duvar);
        font-weight:700; padding:.05rem .5rem; transform:rotate(-2deg);}
.gec .damga {border-color:var(--damga); color:var(--damga);}
.notif {border-bottom:1px solid #d3dbde; padding:.55rem 0;}
.notif small {color:#55656a;}
</style>
""",
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------- yardımcılar
def call(method, path, **kwargs):
    """Gateway'e istek atar. Her zaman bir sözlük döner, hata fırlatmaz."""
    try:
        r = httpx.request(method, f"{API}{path}", timeout=5, **kwargs)
    except httpx.RequestError:
        return {"ok": False, "status": None, "data": None, "headers": {},
                "error": "Gateway'e ulaşılamıyor"}
    try:
        data = r.json()
    except ValueError:
        data = None
    error = None
    if r.status_code >= 400:
        if isinstance(data, dict) and "detail" in data:
            error = f"Hata {r.status_code}: {data['detail']}"
        elif r.status_code in (502, 503, 504):
            error = f"Hata {r.status_code}: ilgili servise şu an ulaşılamıyor"
        else:
            error = f"Hata {r.status_code}: {r.text[:120]}"
    return {"ok": r.status_code < 400, "status": r.status_code, "data": data,
            "headers": {k.lower(): v for k, v in r.headers.items()}, "error": error}


def rows(res):
    return res["data"] if res["ok"] and isinstance(res["data"], list) else []


def flash(kind, msg):
    st.session_state["flash"] = (kind, msg)


def local_time(iso):
    try:
        dt = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        return dt.astimezone(TR).strftime("%d.%m.%Y %H:%M")
    except (ValueError, AttributeError):
        return iso or ""


# ---------------------------------------------------------------- veri (tek seferde)
res = {
    "books": call("GET", "/books"),
    "members": call("GET", "/members"),
    "inventory": call("GET", "/inventory"),
    "loans": call("GET", "/loans"),
    "notifications": call("GET", "/notifications"),
}
books, members = rows(res["books"]), rows(res["members"])
inventory, loans = rows(res["inventory"]), rows(res["loans"])
notifications = rows(res["notifications"])

book_by_id = {b["id"]: b for b in books}
member_by_id = {m["id"]: m for m in members}
inv_by_book = {i["book_id"]: i for i in inventory}
today = date.today().isoformat()
active = [l for l in loans if l["status"] == "ACTIVE"]
overdue = [l for l in active if l["due_date"] < today]


def title_of(book_id):
    b = book_by_id.get(book_id)
    return b["title"] if b else f"Kitap #{book_id}"


def name_of(member_id):
    m = member_by_id.get(member_id)
    return m["name"] if m else f"Üye #{member_id}"


# ---------------------------------------------------------------- başlık ve durum paneli
RENKLER = ["#8c2f39", "#1f5f8b", "#a8691b", "#4a3f78", "#2f7268", "#7a4b2a", "#375a7f", "#6d2e5b"]


def shelf():
    """Her kitap bir sırt. Tüm kopyaları ödünçteyse rafta yeri boş görünür."""
    if not res["books"]["ok"]:
        return '<div class="raf-bos">Raf gösterilemiyor: Book Service yanıt vermiyor.</div>'
    if not books:
        return '<div class="raf-bos">Raf boş. Kitaplar sekmesinden ilk kitabı ekleyin.</div>'
    out = []
    for b in books[:24]:
        inv = inv_by_book.get(b["id"])
        count = f"{inv['available_copies']}/{inv['total_copies']}" if inv else "?"
        empty = "bos" if inv and inv["available_copies"] == 0 else ""
        height = 176 + (b["id"] * 13) % 31
        t = html.escape(b["title"], quote=True)
        out.append(f'<div class="sirt {empty}" title="{t}" style="height:{height}px;'
                   f'background:{RENKLER[b["id"] % len(RENKLER)]}"><span>{t}</span><i>{count}</i></div>')
    return "".join(out)


st.markdown(
    '<div class="raf"><div class="raf-baslik"><svg viewBox="0 0 48 36" aria-hidden="true"><path d="M24 7C19 2 10 1 2 3v27c8-2 17-1 22 4 5-5 14-6 22-4V3C38 1 29 2 24 7z" fill="#fff8ea"/><path d="M24 7v27M7 10c4-.6 8 0 12 2M7 17c4-.6 8 0 12 2M41 10c-4-.6-8 0-12 2M41 17c-4-.6-8 0-12 2" fill="none" stroke="#6b4a32" stroke-width="2" stroke-linecap="round"/></svg>Kütüphane Yönetim Sistemi</div>'
    '<div class="raf-alt">Beş bağımsız mikroservis, tek arayüz</div>'
    f'<div class="kitaplar">{shelf()}</div></div><div class="tahta"></div>'
    '<div class="raf-not">Sırttaki sayı müsait / toplam kopyayı gösterir. '
    "Kesik çizgili yer, tüm kopyaları ödünçte olan kitaptır.</div>",
    unsafe_allow_html=True,
)

if "flash" in st.session_state:
    kind, msg = st.session_state.pop("flash")
    {"ok": st.success, "warn": st.warning}.get(kind, st.error)(msg)

SERVICES = [("Book Service", "books"), ("Member Service", "members"),
            ("Inventory Service", "inventory"), ("Loan Service", "loans"),
            ("Notification Service", "notifications")]

with st.sidebar:
    st.header("Sistem durumu")
    for label, key in SERVICES:
        pill = ('<span class="pill ok">çalışıyor</span>' if res[key]["ok"]
                else '<span class="pill down">kapalı</span>')
        st.markdown(f'<div class="svc"><span>{label}</span>{pill}</div>', unsafe_allow_html=True)
    served = res["books"]["headers"].get("x-served-by")
    st.markdown("&nbsp;")
    if served:
        st.caption("Son kitap isteğini yanıtlayan Book Service kopyası:")
        st.code(served, language=None)
    if st.button("Yenile", use_container_width=True):
        st.rerun()
    st.caption(f"Arayüz yalnızca API Gateway'e bağlanır:\n`{API}`")

if not any(res[k]["ok"] for _, k in SERVICES):
    st.error("Hiçbir servise ulaşılamıyor. Sistem çalışıyor mu? (`docker compose up`)")

tab_dash, tab_books, tab_members, tab_stock, tab_loans, tab_notif = st.tabs(
    ["Panel", "Kitaplar", "Üyeler", "Stok", "Ödünç / İade", "Bildirimler"]
)

# ---------------------------------------------------------------- Panel
with tab_dash:
    c = st.columns(6)
    c[0].metric("Kitap", len(books))
    c[1].metric("Üye", len(members))
    c[2].metric("Aktif ödünç", len(active))
    c[3].metric("Geciken", len(overdue))
    c[4].metric("Toplam ceza", f"{sum(l['fine_amount'] for l in loans)} TL")
    c[5].metric("Bildirim", len(notifications))

    left, right = st.columns([3, 2], gap="large")
    with left:
        st.subheader("Sistem haritası")

        def node(name, label, up):
            fill, font = ("#dcefe6", "#14453d") if up else ("#b3262e", "#ffffff")
            state = "" if up else "\\nkapalı"
            return f'{name} [label="{label}{state}", fillcolor="{fill}", fontcolor="{font}"];'

        gw_up = any(res[k]["status"] is not None for _, k in SERVICES)
        nodes = "".join(node(k, label.replace(" Service", ""), res[k]["ok"]) for label, k in SERVICES)
        st.graphviz_chart(
            'digraph { bgcolor="transparent"; rankdir=TB; nodesep=0.3; ranksep=0.5;'
            'node [shape=box, style="filled", color="#14453d", fontname="Arial", fontsize=12, margin="0.18,0.1"];'
            'edge [color="#6d7f84", arrowsize=0.7];'
            + node("gateway", "API Gateway", gw_up) + nodes +
            'mq [label="RabbitMQ", fillcolor="#f3e3cf", color="#6b4a32"];'
            "gateway -> {books inventory loans members notifications};"
            '{rank=same; books; inventory; loans; members; notifications}'
            'inventory -> books [color="#1f5f8b"]; loans -> inventory [color="#1f5f8b"];'
            'loans -> members [color="#1f5f8b"];'
            'loans -> mq [style=dashed, color="#a8691b"]; mq -> notifications [style=dashed, color="#a8691b"]; }',
            use_container_width=True)
        st.caption("Mavi: REST çağrısı. Kesik çizgi: RabbitMQ olayı. Kapalı servis kırmızı görünür.")
    with right:
        st.subheader("Son bildirimler")
        for n in notifications[:5]:
            st.markdown(f'<div class="notif">{html.escape(n["message"])}<br>'
                        f'<small>{local_time(n["created_at"])}</small></div>', unsafe_allow_html=True)
        if not notifications:
            st.info("Bir kitap ödünç verdiğinizde bildirimi burada görünür.")

    st.subheader("Son ödünç işlemleri")
    recent = sorted(loans, key=lambda l: l["id"], reverse=True)[:5]
    if recent:
        st.dataframe(pd.DataFrame([{
            "No": l["id"], "Üye": name_of(l["member_id"]), "Kitap": title_of(l["book_id"]),
            "Son iade": l["due_date"], "Durum": ("🔴 Gecikmiş" if l in overdue else "🟢 Aktif") if l["status"] == "ACTIVE" else "⚪ İade edildi",
            "Ceza (TL)": l["fine_amount"]} for l in recent]),
            use_container_width=True, hide_index=True)

# ---------------------------------------------------------------- Kitaplar
with tab_books:
    q = st.text_input("Kitap ara (ad ya da yazar)", placeholder="Örn. Hugo")
    shown = rows(call("GET", "/books", params={"search": q})) if q else books
    table = []
    for b in shown:
        inv = inv_by_book.get(b["id"])
        if inv is None:
            status, copies = "⚪ Stok tanımsız", "-"
        else:
            status = "🟢 Müsait" if inv["available_copies"] > 0 else "🔴 Tükendi"
            copies = f"{inv['available_copies']} / {inv['total_copies']}"
        table.append({"ID": b["id"], "Kitap": b["title"], "Yazar": b["author"],
                      "ISBN": b["isbn"] or "", "Müsait / Toplam": copies, "Durum": status})
    if table:
        st.dataframe(pd.DataFrame(table), use_container_width=True, hide_index=True)
    else:
        st.info("Kayıt yok.")

    with st.container(border=True):
        st.subheader("Yeni kitap")
        with st.form("add_book", clear_on_submit=True):
            c1, c2 = st.columns(2)
            title = c1.text_input("Kitap adı")
            author = c2.text_input("Yazar")
            c3, c4 = st.columns(2)
            isbn = c3.text_input("ISBN (isteğe bağlı)")
            copies = c4.number_input("Kopya sayısı", min_value=1, value=1, step=1)
            if st.form_submit_button("Kitabı ekle", type="primary"):
                if not title.strip() or not author.strip():
                    st.warning("Kitap adı ve yazar boş bırakılamaz.")
                else:
                    r = call("POST", "/books", json={"title": title.strip(),
                                                      "author": author.strip(), "isbn": isbn.strip() or None})
                    if not r["ok"]:
                        st.error(r["error"])
                    else:
                        book_id = r["data"]["id"]
                        s = call("POST", "/inventory", json={"book_id": book_id, "total_copies": int(copies)})
                        if s["ok"]:
                            flash("ok", f"Kitap eklendi (#{book_id}) ve {int(copies)} kopya tanımlandı.")
                        else:
                            flash("warn", f"Kitap eklendi (#{book_id}) ancak stok tanımlanamadı: {s['error']}")
                        st.rerun()

# ---------------------------------------------------------------- Üyeler
with tab_members:
    if members:
        st.dataframe(pd.DataFrame([{"ID": m["id"], "Ad Soyad": m["name"], "E-posta": m["email"],
                                    "Aktif ödünç": sum(1 for l in active if l["member_id"] == m["id"])}
                                   for m in members]), use_container_width=True, hide_index=True)
    else:
        st.info("Kayıt yok.")
    with st.container(border=True):
        st.subheader("Yeni üye")
        with st.form("add_member", clear_on_submit=True):
            c1, c2 = st.columns(2)
            name = c1.text_input("Ad Soyad")
            email = c2.text_input("E-posta")
            if st.form_submit_button("Üyeyi ekle", type="primary"):
                if not name.strip() or not email.strip():
                    st.warning("Ad ve e-posta boş bırakılamaz.")
                else:
                    r = call("POST", "/members", json={"name": name.strip(), "email": email.strip()})
                    if r["ok"]:
                        flash("ok", f"Üye eklendi (#{r['data']['id']}).")
                        st.rerun()
                    else:
                        st.error(r["error"])

# ---------------------------------------------------------------- Stok
with tab_stock:
    if inventory:
        st.dataframe(pd.DataFrame([{
            "Kitap ID": i["book_id"], "Kitap": title_of(i["book_id"]),
            "Toplam": i["total_copies"], "Müsait": i["available_copies"],
            "Ödünçte": i["total_copies"] - i["available_copies"]} for i in inventory]),
            use_container_width=True, hide_index=True)
    else:
        st.info("Kayıt yok.")
    without_stock = [b for b in books if b["id"] not in inv_by_book]
    with st.container(border=True):
        st.subheader("Kitaba stok tanımla")
        if not without_stock:
            st.caption("Stok tanımı olmayan kitap yok.")
        else:
            with st.form("add_inventory", clear_on_submit=True):
                chosen = st.selectbox("Kitap", [b["id"] for b in without_stock],
                                      format_func=lambda i: f"{title_of(i)} (#{i})")
                total = st.number_input("Kopya sayısı", min_value=1, value=1, step=1)
                if st.form_submit_button("Kaydet", type="primary"):
                    r = call("POST", "/inventory", json={"book_id": chosen, "total_copies": int(total)})
                    if r["ok"]:
                        flash("ok", "Stok kaydı oluşturuldu.")
                        st.rerun()
                    else:
                        st.error(r["error"])

# ---------------------------------------------------------------- Ödünç / İade
with tab_loans:
    col1, col2 = st.columns(2)
    with col1, st.container(border=True):
        st.subheader("Ödünç ver")
        if not members or not books:
            st.info("Önce en az bir üye ve bir kitap ekleyin.")
        else:
            with st.form("borrow", clear_on_submit=True):
                member_id = st.selectbox("Üye", [m["id"] for m in members],
                                         format_func=lambda i: f"{name_of(i)} (#{i})")

                def book_label(i):
                    inv = inv_by_book.get(i)
                    left = f"müsait: {inv['available_copies']}" if inv else "stok yok"
                    return f"{title_of(i)} ({left})"

                book_id = st.selectbox("Kitap", [b["id"] for b in books], format_func=book_label)
                demo_late = st.checkbox("Demo: 3 gün gecikmiş ödünç ver (ceza testi)")
                if st.form_submit_button("Ödünç ver", type="primary"):
                    r = call("POST", "/loans", json={"member_id": member_id, "book_id": book_id,
                                                      "due_days": -3 if demo_late else 14})
                    if r["ok"]:
                        flash("ok", f"Ödünç verildi (kayıt #{r['data']['id']}), son iade: {r['data']['due_date']}.")
                        st.rerun()
                    else:
                        st.error(r["error"])
    with col2, st.container(border=True):
        st.subheader("İade al")
        if not active:
            st.info("İade bekleyen ödünç yok.")
        else:
            with st.form("return", clear_on_submit=True):
                loan_id = st.selectbox(
                    "Aktif ödünç", [l["id"] for l in active],
                    format_func=lambda i: next(
                        f"#{l['id']} · {name_of(l['member_id'])} · {title_of(l['book_id'])} · son iade {l['due_date']}"
                        for l in active if l["id"] == i))
                if st.form_submit_button("İade al", type="primary"):
                    r = call("POST", f"/loans/{loan_id}/return")
                    if r["ok"]:
                        fine = r["data"]["fine_amount"]
                        flash("ok" if not fine else "warn",
                              f"İade alındı. Gecikme cezası: {fine} TL")
                        st.rerun()
                    else:
                        st.error(r["error"])

    if active:
        st.subheader("Dışarıdaki kitaplar")
        slips = "".join(
            f'<div class="fis {"gec" if l in overdue else ""}"><b>{html.escape(title_of(l["book_id"]))}</b>'
            f'<small>{html.escape(name_of(l["member_id"]))}, kayıt {l["id"]}</small>'
            f'<div class="damga">{"Gecikti" if l in overdue else "Son iade"} {l["due_date"]}</div></div>'
            for l in active)
        st.markdown(f'<div class="fisler">{slips}</div>', unsafe_allow_html=True)

    st.subheader("Ödünç kayıtları")
    view = st.radio("Göster", ["Tümü", "Aktif", "Geciken", "İade edilmiş"], horizontal=True)
    pick = {"Tümü": loans, "Aktif": active, "Geciken": overdue,
            "İade edilmiş": [l for l in loans if l["status"] == "RETURNED"]}[view]
    if pick:
        st.dataframe(pd.DataFrame([{
            "No": l["id"], "Üye": name_of(l["member_id"]), "Kitap": title_of(l["book_id"]),
            "Ödünç tarihi": l["borrowed_date"], "Son iade": l["due_date"],
            "İade tarihi": l["returned_date"] or "",
            "Durum": ("🔴 Gecikmiş" if l in overdue else "🟢 Aktif") if l["status"] == "ACTIVE" else "⚪ İade edildi",
            "Ceza (TL)": l["fine_amount"]} for l in sorted(pick, key=lambda x: x["id"], reverse=True)]),
            use_container_width=True, hide_index=True)
    else:
        st.info("Kayıt yok.")

# ---------------------------------------------------------------- Bildirimler
with tab_notif:
    st.caption("Bildirimler Loan Service'in yayınladığı olaylardan, RabbitMQ üzerinden "
               "Notification Service tarafından üretilir.")
    if not notifications:
        st.info("Henüz bildirim yok.")
    for n in notifications:
        kind = "İade" if n["event_type"] == "BookReturned" else "Ödünç"
        st.markdown(f'<div class="notif"><b>{kind}</b>: {html.escape(n["message"])}<br>'
                    f'<small>{local_time(n["created_at"])}, olay: {html.escape(n["event_type"])}</small></div>',
                    unsafe_allow_html=True)
