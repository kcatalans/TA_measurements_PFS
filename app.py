import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import io
import zipfile
import os

st.set_page_config(
    page_title="Texture Analyser Plotter",
    layout="wide"
)

st.title("Texture Analyser - Multiple Curve Plotter")

st.write(
    "Upload Texture Analyser files and overlay "
    "Force vs Displacement or Force vs Time curves."
)

# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

if "datasets" not in st.session_state:
    st.session_state.datasets = {}

if "selected_files" not in st.session_state:
    st.session_state.selected_files = []


# --------------------------------------------------
# DATA EXTRACTION
# --------------------------------------------------

def extract_data(file_bytes, filename):

    extension = os.path.splitext(filename)[1].lower()

    engine = "xlrd" if extension == ".xls" else "openpyxl"

    sheets = pd.read_excel(
        io.BytesIO(file_bytes),
        sheet_name=None,
        header=None,
        engine=engine
    )

    for sheet_name, df in sheets.items():

        for i in range(len(df)):

            row = [
                str(value).strip().lower()
                for value in df.iloc[i].values
            ]

            try:
                force_col = row.index("force")
                distance_col = row.index("distance")
                time_col = row.index("time")

            except ValueError:
                continue

            data = df.iloc[
                i + 1:,
                [force_col, distance_col, time_col]
            ].copy()

            data.columns = [
                "Force (N)",
                "Distance (mm)",
                "Time (s)"
            ]

            for column in data.columns:

                data[column] = (
                    data[column]
                    .astype(str)
                    .str.strip()
                    .str.replace(",", ".", regex=False)
                )

                data[column] = pd.to_numeric(
                    data[column],
                    errors="coerce"
                )

            data = data.dropna().reset_index(drop=True)

            if not data.empty:
                return data

    raise ValueError(
        "No Force, Distance and Time data found."
    )


# --------------------------------------------------
# FILE UPLOAD
# --------------------------------------------------

uploaded_files = st.file_uploader(
    "Add Texture Analyser files",
    type=["xls", "xlsx"],
    accept_multiple_files=True,
    key="file_uploader"
)

if uploaded_files:

    for uploaded_file in uploaded_files:

        filename = uploaded_file.name

        if filename not in st.session_state.datasets:

            try:

                data = extract_data(
                    uploaded_file.getvalue(),
                    filename
                )

                st.session_state.datasets[filename] = data

                st.session_state.selected_files.append(filename)

            except Exception as error:

                st.error(
                    f"Error reading {filename}: {error}"
                )


# --------------------------------------------------
# DATASET MANAGEMENT
# --------------------------------------------------

if st.session_state.datasets:

    st.success(
        f"{len(st.session_state.datasets)} files loaded."
    )

    st.subheader("Select measurements")

    available_files = list(
        st.session_state.datasets.keys()
    )

    selected_files = st.multiselect(
        "Curves to display",
        options=available_files,
        default=[
            f for f in st.session_state.selected_files
            if f in available_files
        ]
    )

    st.session_state.selected_files = selected_files

    col1, col2 = st.columns(2)

    with col1:

        x_axis = st.radio(
            "X-axis",
            ["Distance (mm)", "Time (s)"],
            horizontal=True
        )

    with col2:

        show_markers = st.checkbox(
            "Show data points",
            value=False
        )

    # --------------------------------------------------
    # PLOT
    # --------------------------------------------------

    st.subheader("Overlay Plot")

    fig = go.Figure()

    for filename in selected_files:

        df = st.session_state.datasets[filename]

        fig.add_trace(
            go.Scatter(
                x=df[x_axis],
                y=df["Force (N)"],
                mode=(
                    "lines+markers"
                    if show_markers
                    else "lines"
                ),
                name=filename,
                line=dict(width=2)
            )
        )

    fig.update_layout(
        title="Texture Analyser - Force Curves",
        xaxis_title=x_axis,
        yaxis_title="Force (N)",
        template="plotly_white",
        hovermode="closest",
        height=650,
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0
        )
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # --------------------------------------------------
    # DOWNLOAD GRAPH
    # --------------------------------------------------

    html_data = fig.to_html(
        full_html=True,
        include_plotlyjs=True
    )

    st.download_button(
        "Download Interactive Plot",
        data=html_data,
        file_name="TA_Overlay_Plot.html",
        mime="text/html"
    )

    # --------------------------------------------------
    # DATA SUMMARY
    # --------------------------------------------------

    st.subheader("Measurement Summary")

    summary = []

    for filename in selected_files:

        df = st.session_state.datasets[filename]

        summary.append({
            "File": filename,
            "Points": len(df),
            "Maximum Force (N)": df["Force (N)"].max(),
            "Maximum Distance (mm)": df["Distance (mm)"].max(),
            "Duration (s)": df["Time (s)"].max()
        })

    if summary:

        summary_df = pd.DataFrame(summary)

        st.dataframe(
            summary_df,
            use_container_width=True
        )

    # --------------------------------------------------
    # REMOVE FILES
    # --------------------------------------------------

    st.divider()

    st.subheader("Manage Files")

    files_to_remove = st.multiselect(
        "Select files to remove",
        options=available_files,
        key="remove_files"
    )

    if st.button("Remove Selected Files"):

        for filename in files_to_remove:

            st.session_state.datasets.pop(
                filename,
                None
            )

            if filename in st.session_state.selected_files:
                st.session_state.selected_files.remove(filename)

        st.rerun()

    if st.button("Clear All Measurements"):

        st.session_state.datasets = {}
        st.session_state.selected_files = []

        st.rerun()

else:

    st.info(
        "Upload one or more Texture Analyser files to begin."
    )
