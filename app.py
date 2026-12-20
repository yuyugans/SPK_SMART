import streamlit as st
import pandas as pd
from html import escape
from pathlib import Path
from io import BytesIO
from datetime import datetime
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


BASE_DIR = Path(__file__).resolve().parent
ASSETS_DIR = BASE_DIR / "assets"
TEMPLATES_DIR = BASE_DIR / "templates"


def load_css(filename):
    css = (ASSETS_DIR / filename).read_text(encoding="utf-8")
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_template(filename, values=None):
    template = (TEMPLATES_DIR / filename).read_text(encoding="utf-8")
    for key, value in (values or {}).items():
        template = template.replace("{{ " + key + " }}", str(value))
    st.markdown(template, unsafe_allow_html=True)


# ==========================================
# KONFIGURASI APLIKASI
# ==========================================
st.set_page_config(
    page_title="SPK SMART",
    page_icon=":bar_chart:",
    layout="wide",
    initial_sidebar_state="collapsed"
)

load_css("styles.css")
render_template("app_header.html")


# ==========================================
# SESSION STATE
# ==========================================
DEFAULT_CRITERIA = [
    {"name": "C1: Debit (L/dtk)", "type": "Benefit", "weight": 30},
    {"name": "C2: Pelanggan (KK)", "type": "Benefit", "weight": 25},
    {"name": "C3: Diameter (mm)", "type": "Benefit", "weight": 20},
    {"name": "C4: Biaya (Juta Rp)", "type": "Cost", "weight": 15},
    {"name": "C5: Jarak (km)", "type": "Cost", "weight": 10},
]

DEFAULT_ALTERNATIVES = [
    "Jl. Veteran (Pipa Induk Zona Tengah)",
    "Jl. Sudirman (Pipa Sekunder Zona Barat)",
    "Perum Bukit Indah (Pipa Tersier Zona Selatan)",
    "Jl. Ahmad Yani (Pipa Utama Zona Timur)",
    "Jl. Kartini (Pipa Cabang Zona Kota)",
    "Desa Mekarsari (Pipa Distribusi Zona Utara)",
]

DEFAULT_SCORES = pd.DataFrame(
    {
        "C1: Debit (L/dtk)": [21, 15, 5, 25, 11, 19],
        "C2: Pelanggan (KK)": [420, 300, 100, 500, 220, 380],
        "C3: Diameter (mm)": [200, 150, 50, 250, 100, 150],
        "C4: Biaya (Juta Rp)": [10, 8, 4, 14, 6, 9],
        "C5: Jarak (km)": [3, 5, 10, 6, 2, 12],
    },
    index=pd.Index(DEFAULT_ALTERNATIVES, name="Alternatif"),
)

if "active_page" not in st.session_state:
    st.session_state.active_page = "dashboard"

if "step" not in st.session_state:
    st.session_state.step = 1

if "criteria_count" not in st.session_state:
    st.session_state.criteria_count = 5

if "criteria" not in st.session_state:
    st.session_state.criteria = [
        criterion.copy() for criterion in DEFAULT_CRITERIA
    ]

if "alternative_count" not in st.session_state:
    st.session_state.alternative_count = 6

if "alternatives" not in st.session_state:
    st.session_state.alternatives = DEFAULT_ALTERNATIVES.copy()

if "scores" not in st.session_state:
    st.session_state.scores = DEFAULT_SCORES.copy()


# ==========================================
# FUNGSI BANTU
# ==========================================
def resize_criteria(count):
    """Menyesuaikan jumlah kriteria."""
    current = st.session_state.criteria

    if count > len(current):
        current.extend([
            {"name": "", "type": "Benefit", "weight": 0}
            for _ in range(count - len(current))
        ])
    else:
        current = current[:count]

    st.session_state.criteria = current


def resize_alternatives(count):
    """Menyesuaikan jumlah alternatif."""
    current = st.session_state.alternatives

    if count > len(current):
        current.extend([""] * (count - len(current)))
    else:
        current = current[:count]

    st.session_state.alternatives = current


def align_default_scores(alternative_names, criteria_names):
    """Menjaga nilai default dan mengisi nilai baru dengan nol."""
    if st.session_state.scores is None:
        existing_scores = pd.DataFrame(
            0.0,
            index=alternative_names,
            columns=criteria_names,
        )
    else:
        existing_scores = st.session_state.scores.copy()

    existing_alternatives = set(existing_scores.index)
    existing_criteria = set(existing_scores.columns)

    initial_df = existing_scores.reindex(
        index=alternative_names,
        columns=criteria_names,
        fill_value=0.0,
    )

    for alternative_name in alternative_names:
        if alternative_name not in existing_alternatives:
            if alternative_name in DEFAULT_SCORES.index:
                for criterion_name in criteria_names:
                    if criterion_name in DEFAULT_SCORES.columns:
                        initial_df.loc[alternative_name, criterion_name] = (
                            DEFAULT_SCORES.loc[
                                alternative_name,
                                criterion_name,
                            ]
                        )

    for criterion_name in criteria_names:
        if criterion_name not in existing_criteria:
            if criterion_name in DEFAULT_SCORES.columns:
                for alternative_name in alternative_names:
                    if (
                        alternative_name in DEFAULT_SCORES.index
                        and alternative_name in existing_alternatives
                    ):
                        initial_df.loc[alternative_name, criterion_name] = (
                            DEFAULT_SCORES.loc[
                                alternative_name,
                                criterion_name,
                            ]
                        )

    initial_df.index.name = "Alternatif"
    st.session_state.scores = initial_df.copy()
    return initial_df



def calculate_smart(criteria, alternatives, scores):
    """Perhitungan SMART beserta detail kontribusi."""

    total_weight = sum(c["weight"] for c in criteria)

    if total_weight <= 0:
        raise ValueError("Total bobot harus lebih dari 0.")

    # 1. Normalisasi bobot
    normalized_weights = [
        c["weight"] / total_weight
        for c in criteria
    ]

    utility_data = pd.DataFrame(index=scores.index)
    bounds_data = pd.DataFrame(
        columns=["Kriteria", "Jenis", "Cmin", "Cmax"]
    )

    # 2. Menghitung nilai utility
    for criterion in criteria:
        column = criterion["name"]
        values = scores[column]

        min_value = values.min()
        max_value = values.max()

        bounds_data.loc[len(bounds_data)] = [
            column,
            criterion["type"],
            min_value,
            max_value
        ]

        if max_value == min_value:
            utility = pd.Series(100.0, index=values.index)

        elif criterion["type"] == "Benefit":
            utility = (
                (values - min_value) /
                (max_value - min_value)
            ) * 100

        else:
            utility = (
                (max_value - values) /
                (max_value - min_value)
            ) * 100

        utility_data[column] = utility

    # 3. Menghitung kontribusi utility x bobot
    contribution_data = pd.DataFrame(index=scores.index)

    for i, criterion in enumerate(criteria):
        column = criterion["name"]

        contribution_data[column] = (
            utility_data[column] * normalized_weights[i]
        )

    # 4. Menghitung nilai akhir
    final_scores = contribution_data.sum(axis=1)

    # 5. Membuat hasil perangkingan
    results = pd.DataFrame({
        "Alternatif": scores.index,
        "Nilai Akhir": final_scores.values
    })

    results = results.sort_values(
        by="Nilai Akhir",
        ascending=False
    ).reset_index(drop=True)

    results.insert(
        0,
        "Ranking",
        range(1, len(results) + 1)
    )

    return (
        normalized_weights,
        utility_data,
        contribution_data,
        results,
        bounds_data
    )


def build_pdf_report(results, winner_code, weights):
    """Membuat laporan PDF ranking SMART."""
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=1.2 * cm,
        leftMargin=1.2 * cm,
        topMargin=1.2 * cm,
        bottomMargin=1.2 * cm,
        title="Laporan Hasil Perhitungan SMART",
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Title"],
        fontSize=18,
        textColor=colors.HexColor("#1E3A8A"),
        alignment=1,
        spaceAfter=10,
    )

    story = [
        Paragraph("LAPORAN HASIL PERHITUNGAN SMART", title_style),
        Paragraph(
            f"Tanggal cetak: {datetime.now().strftime('%d %B %Y, %H:%M')}",
            styles["Normal"],
        ),
        Spacer(1, 10),
    ]

    winner = results.iloc[0]
    winner_table = Table(
        [
            ["PILIHAN PALING UNGGUL", f"{winner_code} - {winner['Alternatif']}"],
            ["Nilai Akhir Tertinggi", f"{winner['Nilai Akhir']:.4f}"],
        ],
        colWidths=[5.2 * cm, 17.8 * cm],
    )
    winner_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#DCFCE7")),
        ("TEXTCOLOR", (0, 0), (-1, -1), colors.HexColor("#14532D")),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.6, colors.HexColor("#86EFAC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    story.extend([winner_table, Spacer(1, 12)])

    weight_data = [["Kriteria", "Jenis", "Bobot Awal", "Bobot Normalisasi"]]
    for criterion, normalized_weight in zip(
        st.session_state.criteria,
        weights,
    ):
        weight_data.append([
            criterion["name"],
            criterion["type"],
            f"{criterion['weight']}%",
            f"{normalized_weight:.4f}",
        ])

    weight_table = Table(weight_data, repeatRows=1)
    weight_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#EFF6FF")]),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.extend([
        Paragraph("Bobot Kriteria", styles["Heading3"]),
        weight_table,
        Spacer(1, 12),
        Paragraph("Tabel Perangkingan", styles["Heading3"]),
    ])

    rank_data = [["Ranking", "Kode", "Lokasi / Alternatif", "Nilai Akhir", "Status"]]
    alternative_codes = {
        name: f"A{i}"
        for i, name in enumerate(st.session_state.alternatives, start=1)
    }
    for _, row in results.iterrows():
        rank = int(row["Ranking"])
        rank_data.append([
            str(rank),
            alternative_codes[row["Alternatif"]],
            str(row["Alternatif"]),
            f"{row['Nilai Akhir']:.4f}",
            "Pilihan Paling Unggul" if rank == 1 else "Alternatif",
        ])

    rank_table = Table(
        rank_data,
        colWidths=[1.5 * cm, 1.8 * cm, 13.8 * cm, 3.2 * cm, 4.2 * cm],
        repeatRows=1,
    )
    rank_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1E40AF")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("ALIGN", (0, 1), (0, -1), "CENTER"),
        ("ALIGN", (1, 1), (1, -1), "CENTER"),
        ("ALIGN", (3, 1), (3, -1), "RIGHT"),
        ("BACKGROUND", (0, 1), (-1, 1), colors.HexColor("#DCFCE7")),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#94A3B8")),
        ("ROWBACKGROUNDS", (0, 2), (-1, -1),
         [colors.white, colors.HexColor("#F8FAFC")]),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(rank_table)

    document.build(story)
    buffer.seek(0)
    return buffer.getvalue()

# ==========================================
# NAVIGASI HALAMAN
# ==========================================
nav_dashboard, nav_input, nav_result = st.columns(3)

with nav_dashboard:
    if st.button(
        "Dashboard",
        use_container_width=True,
        type="primary" if st.session_state.active_page == "dashboard" else "secondary",
    ):
        st.session_state.active_page = "dashboard"
        st.rerun()

with nav_input:
    if st.button(
        "Input Kriteria / Alternatif",
        use_container_width=True,
        type="primary" if st.session_state.active_page == "input" else "secondary",
    ):
        st.session_state.active_page = "input"
        st.session_state.step = 1
        st.rerun()

with nav_result:
    if st.button(
        "Hasil Perhitungan",
        use_container_width=True,
        type="primary" if st.session_state.active_page == "result" else "secondary",
    ):
        st.session_state.active_page = "result"
        st.session_state.step = 4
        st.rerun()


if st.session_state.active_page == "dashboard":
    st.markdown("## Dashboard Alternatif")
    st.caption("Data default titik lokasi kebocoran dan nilai setiap kriteria.")

    dashboard_data = pd.DataFrame({
        "Kode": [f"A{i}" for i in range(1, len(DEFAULT_ALTERNATIVES) + 1)],
        "Lokasi / Alternatif Titik Kebocoran": DEFAULT_ALTERNATIVES,
        "C1: Debit\n(L/dtk)": [21, 15, 5, 25, 11, 19],
        "C2: Pelanggan\n(KK)": [420, 300, 100, 500, 220, 380],
        "C3: Diameter\n(mm)": [200, 150, 50, 250, 100, 150],
        "C4: Biaya\n(Juta Rp)": [10, 8, 4, 14, 6, 9],
        "C5: Jarak\n(km)": [3, 5, 10, 6, 2, 12],
    })

    m1, m2, m3 = st.columns(3)
    m1.metric("Jumlah Alternatif", f"{len(DEFAULT_ALTERNATIVES)}")
    m2.metric("Jumlah Kriteria", f"{len(DEFAULT_CRITERIA)}")
    m3.metric("Metode", "SMART")

    with st.container(border=True):
        st.markdown("**Tabel Alternatif dan Nilai Awal**")
        st.dataframe(
            dashboard_data,
            use_container_width=True,
            hide_index=True,
        )

    st.stop()


if st.session_state.active_page == "result":
    st.session_state.step = 4

# ==========================================
# INDIKATOR TAHAP
# ==========================================
if st.session_state.active_page == "input":
    steps = [
        "1. Kriteria",
        "2. Alternatif",
        "3. Penilaian",
        "4. Hasil SMART"
    ]

    step_cols = st.columns(4)
    for idx, label in enumerate(steps, start=1):
        with step_cols[idx - 1]:
            if idx < st.session_state.step:
                st.success(label)
            elif idx == st.session_state.step:
                st.info(f"**{label}**")
            else:
                st.caption(label)

    st.progress(st.session_state.step / 4)


# ==========================================
# TAHAP 1 - INPUT KRITERIA
# ==========================================
if st.session_state.step == 1:

    st.markdown("### Pengaturan Kriteria")

    with st.container(border=True):
        top_left, top_right = st.columns([1.2, 2.8])

        with top_left:
            count = st.number_input(
                "Jumlah Kriteria",
                min_value=1,
                max_value=20,
                step=1,
                value=st.session_state.criteria_count
            )

        with top_right:
            st.write("")
            st.write("")
            st.info(
                "**Benefit:** semakin besar nilai semakin baik. "
                "**Cost:** semakin kecil nilai semakin baik."
            )

    count = int(count)

    if count != st.session_state.criteria_count:
        st.session_state.criteria_count = count
        resize_criteria(count)

    for i in range(count):
        with st.container(border=True):
            st.markdown(f"**Kriteria #{i + 1}**")

            col1, col2, col3 = st.columns([2.4, 1.2, 1.2])

            with col1:
                name = st.text_input(
                    "Nama Kriteria",
                    value=st.session_state.criteria[i]["name"],
                    placeholder=f"Contoh: Pelanggan {i + 1}",
                    key=f"criteria_name_{i}"
                )

            with col2:
                types = ["Benefit", "Cost"]

                current_type = st.session_state.criteria[i]["type"]

                selected_type = st.selectbox(
                    "Jenis Kriteria",
                    types,
                    index=types.index(current_type),
                    key=f"criteria_type_{i}"
                )

            with col3:
                other_weights = sum(
                    st.session_state.criteria[j]["weight"]
                    for j in range(count)
                    if j != i
                )

                max_weight = max(0, 100 - other_weights)

                current_weight = st.session_state.criteria[i]["weight"]

                # Pastikan nilai lama tidak melebihi batas baru
                if current_weight > max_weight:
                    current_weight = max_weight

                weight = st.number_input(
                    f"Bobot (%) — Maks. {max_weight}%",
                    min_value=0,
                    max_value=max_weight,
                    step=1,
                    value=int(current_weight),
                    key=f"criteria_weight_{i}"
                )

            st.session_state.criteria[i] = {
                "name": name,
                "type": selected_type,
                "weight": weight
            }

    total_weight = sum(
        c["weight"] for c in st.session_state.criteria
    )

    with st.container(border=True):
        m1, m2, m3 = st.columns(3)

        with m1:
            st.metric("Total Bobot", f"{total_weight}%")

        with m2:
            st.metric("Sisa Bobot", f"{100 - total_weight}%")

        with m3:
            st.metric("Jumlah Kriteria", f"{count} Kriteria")

        if total_weight == 100:
            st.success("Total bobot sudah mencapai 100% dan siap dilanjutkan.")
        else:
            st.warning("Total bobot harus tepat 100% untuk melanjutkan.")

        valid_names = [
            c["name"].strip().lower()
            for c in st.session_state.criteria
        ]

        valid_criteria = (
            all(valid_names)
            and len(set(valid_names)) == len(valid_names)
        )

        if not valid_criteria:
            st.warning("Nama kriteria wajib diisi dan tidak boleh sama.")

    st.write("")

    if st.button(
        "Lanjut ke Alternatif",
        type="primary",
        disabled=(total_weight != 100 or not valid_criteria),
        use_container_width=True
    ):
        st.session_state.step = 2
        st.rerun()


# ==========================================
# TAHAP 2 - INPUT ALTERNATIF
# ==========================================
elif st.session_state.step == 2:

    st.markdown("### Pengaturan Alternatif")
    st.caption("Masukkan nama setiap kandidat atau alternatif yang akan dievaluasi.")

    with st.container(border=True):
        c_left, c_right = st.columns([1.2, 2.8])

        with c_left:
            count = st.number_input(
                "Jumlah Alternatif",
                min_value=1,
                max_value=100,
                step=1,
                value=st.session_state.alternative_count
            )

        with c_right:
            st.write("")
            st.write("")
            st.info("Pastikan setiap nama alternatif unik dan mudah dikenali pada tabel penilaian.")

    count = int(count)

    if count != st.session_state.alternative_count:
        st.session_state.alternative_count = count
        resize_alternatives(count)

    with st.container(border=True):
        st.markdown("**Daftar Nama Alternatif**")
        grid_cols = st.columns(2)

        for i in range(count):
            with grid_cols[i % 2]:
                name = st.text_input(
                    f"Alternatif #{i + 1}",
                    value=st.session_state.alternatives[i],
                    placeholder=f"Masukkan nama alternatif {i + 1}",
                    key=f"alternative_{i}"
                )
                st.session_state.alternatives[i] = name

    names = [
        name.strip().lower()
        for name in st.session_state.alternatives
    ]

    valid_alternatives = (
        all(names)
        and len(set(names)) == len(names)
    )

    if not valid_alternatives:
        st.warning(
            "Semua nama alternatif wajib diisi dan tidak boleh sama."
        )

    st.write("")

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Kembali ke Kriteria",
            use_container_width=True,
            type="secondary",
            key="back_criteria"
        ):
            st.session_state.step = 1
            st.rerun()

    with col2:
        if st.button(
            "Lanjut ke Penilaian",
            type="primary",
            disabled=not valid_alternatives,
            use_container_width=True
        ):
            st.session_state.step = 3
            st.rerun()


# ==========================================
# TAHAP 3 - INPUT PENILAIAN
# ==========================================
elif st.session_state.step == 3:

    st.markdown("### Input Nilai Alternatif")
    st.caption(
        "Isi nilai mentah setiap alternatif pada kolom kriteria yang tersedia."
    )

    alternative_names = st.session_state.alternatives
    criteria_names = [
        c["name"] for c in st.session_state.criteria
    ]

    # Membuat data awal tabel sambil mempertahankan nilai default
    initial_df = align_default_scores(
        alternative_names,
        criteria_names,
    )

    with st.container(border=True):
        info1, info2 = st.columns([2, 3])
        with info1:
            st.metric(
                "Matriks Penilaian",
                f"{len(alternative_names)} × {len(criteria_names)}"
            )
            st.caption("Alternatif × Kriteria")

        with info2:
            st.markdown("**Referensi Jenis Kriteria:**")
            badges = "  •  ".join(
                f"**{c['name']}** ({c['type']}, {c['weight']}%)"
                for c in st.session_state.criteria
            )
            st.markdown(badges)
            st.caption(
                "Kriteria **Cost** mengutamakan nilai lebih kecil; "
                "**Benefit** mengutamakan nilai lebih besar."
            )

    editor_key = (
        "scores_editor_"
        + str(hash((
            tuple(alternative_names),
            tuple(criteria_names)
        )))
    )

    with st.container(border=True):
        edited_df = st.data_editor(
            initial_df,
            use_container_width=True,
            num_rows="fixed",
            hide_index=False,
            key=editor_key,
            column_config={
                name: st.column_config.NumberColumn(
                    name,
                    min_value=0,
                    step=1,
                    format="%.2f"
                )
                for name in criteria_names
            }
        )


    st.write("")

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Kembali ke Alternatif",
            use_container_width=True,
            type="secondary",
            key="back_alternatives"
        ):
            st.session_state.scores = edited_df.copy()   # simpan sebelum pindah
            st.session_state.step = 2
            st.rerun()

    with col2:
        if st.button(
            "Hitung SMART",
            type="primary",
            use_container_width=True
        ):
            if edited_df.isnull().values.any():
                st.error("Semua nilai penilaian harus diisi.")
            elif (edited_df < 0).values.any():
                st.error("Nilai penilaian tidak boleh negatif.")
            else:
                st.session_state.scores = edited_df.copy()
                st.session_state.step = 4
                st.rerun()


# ==========================================
# TAHAP 4 - HASIL PERHITUNGAN SMART
# ==========================================
elif st.session_state.step == 4:

    st.markdown("### Hasil Perhitungan SMART")
    st.caption("Ringkasan perangkingan, normalisasi bobot, dan nilai utility setiap alternatif.")

    try:
        weights, utility, contribution, results, bounds = calculate_smart(
    st.session_state.criteria,
    st.session_state.alternatives,
    st.session_state.scores
    )

        winner = results.iloc[0]
        winner_code = f"A{st.session_state.alternatives.index(winner['Alternatif']) + 1}"

        render_template(
            "winner.html",
            {
                "alternative": escape(str(winner["Alternatif"])),
                "score": f"{winner['Nilai Akhir']:.4f}",
            }
        )

        st.success(
            f"Pilihan paling unggul: **{winner_code} - {winner['Alternatif']}** "
            f"dengan nilai akhir **{winner['Nilai Akhir']:.4f}**"
        )

        tab_rank, tab_utility, tab_detail, tab_weight = st.tabs([
    "Hasil Perangkingan",
    "Nilai Utility",
    "Detail Perhitungan",
    "Normalisasi Bobot"
])

        with tab_rank:
            with st.container(border=True):
                st.markdown("**Tabel Perangkingan Akhir**")
                rank_display = results.copy()
                rank_display.insert(
                    1,
                    "Kode",
                    rank_display["Alternatif"].map({
                        name: f"A{i}"
                        for i, name in enumerate(
                            st.session_state.alternatives,
                            start=1
                        )
                    })
                )
                rank_display["Status"] = [
                    "Pilihan Paling Unggul"
                    if rank == 1
                    else "Alternatif"
                    for rank in rank_display["Ranking"]
                ]
                rank_display = rank_display[
                    ["Ranking", "Kode", "Alternatif", "Nilai Akhir", "Status"]
                ]
                st.dataframe(
                    rank_display.style.format({
                        "Nilai Akhir": "{:.4f}"
                    }),
                    use_container_width=True,
                    hide_index=True
                )

            with st.container(border=True):
                st.markdown("**Visualisasi Nilai Akhir**")
                chart_df = results.set_index("Alternatif")[["Nilai Akhir"]]
                st.bar_chart(chart_df, use_container_width=True)

        with tab_utility:
            with st.container(border=True):
                st.markdown("**Nilai Cmin dan Cmax Setiap Kriteria**")
                st.dataframe(
                    bounds.style.format({
                        "Cmin": "{:.4f}",
                        "Cmax": "{:.4f}"
                    }),
                    use_container_width=True,
                    hide_index=True
                )

            with st.container(border=True):
                st.markdown("**Matriks Nilai Utility (Skala 0–100)**")
                utility_display = utility.copy()
                utility_display.index.name = "Alternatif"
                st.dataframe(
                    utility_display.round(4),
                    use_container_width=True
                )
        with tab_detail:
            with st.container(border=True):
                st.markdown("**Detail Perkalian Utility × Bobot**")

                detail_display = contribution.copy()
                detail_display.index.name = "Alternatif"

                st.dataframe(
                    detail_display.style.format("{:.4f}"),
                    use_container_width=True
                )

            with st.container(border=True):
                st.markdown("**Rincian Nilai Akhir Setiap Alternatif**")

                detail_final = contribution.copy()
                detail_final["Nilai Akhir"] = contribution.sum(axis=1)
                detail_final.index.name = "Alternatif"

                st.dataframe(
                    detail_final.style.format("{:.4f}"),
                    use_container_width=True
                )

        with tab_weight:
            with st.container(border=True):
                st.markdown("**Bobot Awal & Bobot Ternormalisasi**")
                weight_table = pd.DataFrame({
                    "Kriteria": [
                        c["name"] for c in st.session_state.criteria
                    ],
                    "Jenis": [
                        c["type"] for c in st.session_state.criteria
                    ],
                    "Bobot Awal (%)": [
                        c["weight"] for c in st.session_state.criteria
                    ],
                    "Bobot Normalisasi": weights
                })
                st.dataframe(
                    weight_table.style.format({
                        "Bobot Normalisasi": "{:.4f}"
                    }),
                    use_container_width=True,
                    hide_index=True
                )

        # Download hasil dalam format CSV yang rapi untuk Excel
        export_results = results.copy()
        alternative_codes = {
            name: f"A{i}"
            for i, name in enumerate(st.session_state.alternatives, start=1)
        }
        export_results.insert(
            1,
            "Kode",
            export_results["Alternatif"].map(alternative_codes)
        )
        export_results["Nilai Akhir"] = export_results["Nilai Akhir"].round(4)
        export_results["Status"] = [
            "Pilihan Paling Unggul" if rank == 1 else "Alternatif"
            for rank in export_results["Ranking"]
        ]
        export_results = export_results[
            ["Ranking", "Kode", "Alternatif", "Nilai Akhir", "Status"]
        ]
        csv = export_results.to_csv(
            index=False,
            encoding="utf-8-sig",
            lineterminator="\n",
            float_format="%.4f"
        ).encode("utf-8-sig")

        pdf = build_pdf_report(results, winner_code, weights)

        st.markdown("#### Unduh Laporan")
        csv_col, pdf_col = st.columns(2)

        with csv_col:
            st.download_button(
                "Download Hasil (CSV)",
                data=csv,
                file_name="hasil_perhitungan_smart.csv",
                mime="text/csv",
                use_container_width=True
            )

        with pdf_col:
            st.download_button(
                "Download Laporan (PDF)",
                data=pdf,
                file_name="laporan_hasil_smart.pdf",
                mime="application/pdf",
                use_container_width=True
            )

    except (ValueError, KeyError) as e:
        st.error(f"Terjadi kesalahan: {e}")

    st.write("")

    col1, col2 = st.columns(2)

    with col1:
        if st.button(
            "Kembali ke Penilaian",
            use_container_width=True,
            type="secondary",
            key="back_assessment"
        ):
            st.session_state.step = 3
            st.rerun()

    with col2:
        if st.button(
            "Mulai Perhitungan Baru",
            type="primary",
            use_container_width=True
        ):
            st.session_state.active_page = "dashboard"
            st.session_state.step = 1
            st.session_state.criteria_count = 5
            st.session_state.criteria = [
                criterion.copy() for criterion in DEFAULT_CRITERIA
            ]
            st.session_state.alternative_count = 6
            st.session_state.alternatives = DEFAULT_ALTERNATIVES.copy()
            st.session_state.scores = DEFAULT_SCORES.copy()
            st.rerun()