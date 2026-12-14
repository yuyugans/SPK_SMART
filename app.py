import streamlit as st
import pandas as pd


# ==========================================
# KONFIGURASI APLIKASI
# ==========================================
st.set_page_config(
    page_title="SPK SMART",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="collapsed"
)

st.markdown(
    """
    <style>
        .block-container {
            padding-top: 2rem;
            padding-bottom: 3rem;
            max-width: 1180px;
        }
        .app-hero {
            background: linear-gradient(135deg, rgba(37, 99, 235, 0.10), rgba(16, 185, 129, 0.10));
            border: 1px solid rgba(128, 128, 128, 0.22);
            border-radius: 16px;
            padding: 1.4rem 1.6rem;
            margin-bottom: 1.25rem;
        }
        .app-badge {
            display: inline-block;
            font-size: 0.78rem;
            font-weight: 600;
            padding: 0.22rem 0.65rem;
            border-radius: 999px;
            background: rgba(37, 99, 235, 0.14);
            margin-bottom: 0.5rem;
        }
        .winner-box {
            border: 1px solid rgba(16, 185, 129, 0.45);
            background: rgba(16, 185, 129, 0.10);
            border-radius: 14px;
            padding: 1.1rem 1.3rem;
            margin: 0.75rem 0 1.25rem 0;
        }
    </style>
    """,
    unsafe_allow_html=True
)

st.markdown(
    """
    <div class="app-hero">
        <div class="app-badge">Metode SMART • Multi-Attribute Decision Making</div>
        <h1 style="margin: 0; font-size: 1.85rem;">📊 Sistem Pendukung Keputusan - SMART</h1>
    </div>
    """,
    unsafe_allow_html=True
)


# ==========================================
# SESSION STATE
# ==========================================
if "step" not in st.session_state:
    st.session_state.step = 1

if "criteria_count" not in st.session_state:
    st.session_state.criteria_count = 3

if "criteria" not in st.session_state:
    st.session_state.criteria = [
        {"name": "", "type": "Benefit", "weight": 0}
        for _ in range(3)
    ]

if "alternative_count" not in st.session_state:
    st.session_state.alternative_count = 3

if "alternatives" not in st.session_state:
    st.session_state.alternatives = [""] * 3

if "scores" not in st.session_state:
    st.session_state.scores = None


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

# ==========================================
# INDIKATOR TAHAP
# ==========================================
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
            st.success(f"✓ {label}")
        elif idx == st.session_state.step:
            st.info(f"▶ **{label}**")
        else:
            st.caption(f"○ {label}")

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
        st.session_state.scores = None

    for i in range(count):
        with st.container(border=True):
            st.markdown(f"**Kriteria #{i + 1}**")

            col1, col2, col3 = st.columns([2.4, 1.2, 1.2])

            with col1:
                name = st.text_input(
                    "Nama Kriteria",
                    value=st.session_state.criteria[i]["name"],
                    placeholder=f"Contoh: Harga / Kualitas #{i + 1}",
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
        "Lanjut ke Alternatif ➜",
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
        st.session_state.scores = None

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
        if st.button("⬅ Kembali ke Kriteria", use_container_width=True):
            st.session_state.step = 1
            st.rerun()

    with col2:
        if st.button(
            "Lanjut ke Penilaian ➜",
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

    # Membuat data awal tabel
    if st.session_state.scores is None:
        initial_data = {
            "Alternatif": alternative_names
        }

        for name in criteria_names:
            initial_data[name] = [0.0] * len(alternative_names)

        initial_df = pd.DataFrame(initial_data).set_index("Alternatif")

        st.session_state.scores = initial_df

    else:
        initial_df = st.session_state.scores.copy()

    # Menyesuaikan baris alternatif
    initial_df = initial_df.reindex(
        alternative_names,
        fill_value=0
    )

    # Menyesuaikan kolom kriteria
    initial_df = initial_df.reindex(
        columns=criteria_names,
        fill_value=0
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
        if st.button("⬅ Kembali ke Alternatif", use_container_width=True):
            st.session_state.scores = edited_df.copy()   # simpan sebelum pindah
            st.session_state.step = 2
            st.rerun()

    with col2:
        if st.button(
            "Hitung SMART ➜",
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

        st.markdown(
            f"""
            <div class="winner-box">
                <div style="font-size: 0.85rem; opacity: 0.8;">🏆 ALTERNATIF TERBAIK</div>
                <div style="font-size: 1.5rem; font-weight: 700; margin-top: 0.15rem;">
                    {winner['Alternatif']}
                </div>
                <div style="margin-top: 0.25rem; opacity: 0.9;">
                    Memperoleh nilai akhir SMART tertinggi sebesar <strong>{winner['Nilai Akhir']:.4f}</strong>
                </div>
            </div>
            """,
            unsafe_allow_html=True
        )

        tab_rank, tab_utility, tab_detail, tab_weight = st.tabs([
    "🏆 Hasil Perangkingan",
    "📐 Nilai Utility",
    "🧮 Detail Perhitungan",
    "⚖️ Normalisasi Bobot"
])

        with tab_rank:
            with st.container(border=True):
                st.markdown("**Tabel Perangkingan Akhir**")
                st.dataframe(
                    results.style.format({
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

        # Download hasil
        csv = results.to_csv(index=False).encode("utf-8")

        st.download_button(
            "⬇ Download Hasil (CSV)",
            data=csv,
            file_name="hasil_perhitungan_smart.csv",
            mime="text/csv",
            use_container_width=True
        )

    except (ValueError, KeyError) as e:
        st.error(f"Terjadi kesalahan: {e}")

    st.write("")

    col1, col2 = st.columns(2)

    with col1:
        if st.button("⬅ Kembali ke Penilaian", use_container_width=True):
            st.session_state.step = 3
            st.rerun()

    with col2:
        if st.button(
            "🔄 Mulai Perhitungan Baru",
            type="primary",
            use_container_width=True
        ):
            for key in list(st.session_state.keys()):
                del st.session_state[key]

            st.rerun()