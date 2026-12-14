import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
import io
import os
import hashlib

# ==================================================
# PAGE CONFIGURATION
# ==================================================

st.set_page_config(
    page_title="Texture Analyser Plotter",
    layout="wide"
)

st.title("Texture Analyser - Multiple Curve Plotter")

st.write(
    "Upload Texture Analyser measurements, overlay curves, "
    "and highlight selected experiments."
)

# ==================================================
# SESSION STATE
# ==================================================

if "datasets" not in st.session_state:
    st.session_state.datasets = {}

if "selected_files" not in st.session_state:
    st.session_state.selected_files = []

if "highlighted_files" not in st.session_state:
    st.session_state.highlighted_files = []

if "uploader_version" not in st.session_state:
    st.session_state.uploader_version = 0


# ==================================================
# DATA EXTRACTION
# ==================================================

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
        "No valid Force, Distance and Time table found."
    )


# ==================================================
# FILE UPLOAD
# ==================================================

uploaded_files = st.file_uploader(
    "Add Texture Analyser files",
    type=["xls", "xlsx"],
    accept_multiple_files=True,
    key=f"uploader_{st.session_state.uploader_version}"
)

if uploaded_files:

    for uploaded_file in uploaded_files:

        filename = uploaded_file.name
        file_bytes = uploaded_file.getvalue()

        file_hash = hashlib.sha256(file_bytes).hexdigest()

        # Avoid importing the same file twice
        existing_hashes = [
            item["hash"]
            for item in st.session_state.datasets.values()
        ]

        if file_hash in existing_hashes:
            continue

        try:

            data = extract_data(
                file_bytes,
                filename
            )

            # Handle duplicate filenames
            display_name = filename
            counter = 2

            while display_name in st.session_state.datasets:

                base, ext = os.path.splitext(filename)

                display_name = f"{base} ({counter}){ext}"

                counter += 1

            st.session_state.datasets[display_name] = {
                "data": data,
                "hash": file_hash
            }

            st.session_state.selected_files.append(display_name)

        except Exception as error:

            st.error(
                f"Could not read {filename}: {error}"
            )


# ==================================================
# MAIN INTERFACE
# ==================================================

if st.session_state.datasets:

    available_files = list(
        st.session_state.datasets.keys()
    )

    st.success(
        f"{len(available_files)} measurements loaded."
    )

    # --------------------------------------------------
    # SELECT CURVES
    # --------------------------------------------------

    st.subheader("1. Select Measurements")

    selected_files = st.multiselect(
        "Curves to display",
        options=available_files,
        default=[
            name
            for name in st.session_state.selected_files
            if name in available_files
        ],
        key="curve_selection"
    )

    st.session_state.selected_files = selected_files

    # --------------------------------------------------
    # HIGHLIGHT CURVES
    # --------------------------------------------------

    st.subheader("2. Highlight Measurements")

    enable_highlight = st.checkbox(
        "Enable curve highlighting",
        value=False
    )

    highlighted_files = []

    if enable_highlight:

        highlighted_files = st.multiselect(
            "Select curves to highlight",
            options=selected_files,
            default=[
                name
                for name in st.session_state.highlighted_files
                if name in selected_files
            ]
        )

        st.session_state.highlighted_files = highlighted_files

        grey_opacity = st.slider(
            "Background curve visibility",
            min_value=0.05,
            max_value=0.50,
            value=0.15,
            step=0.05
        )

    else:

        grey_opacity = 1.0

    # --------------------------------------------------
    # AXIS SETTINGS
    # --------------------------------------------------

    st.subheader("3. Plot Settings")

    col1, col2, col3 = st.columns(3)

    with col1:

        x_axis = st.radio(
            "X-axis",
            ["Distance (mm)", "Time (s)"],
            horizontal=False
        )

    with col2:

        show_markers = st.checkbox(
            "Show data points",
            value=False
        )

    with col3:

        line_width = st.slider(
            "Line thickness",
            min_value=1.0,
            max_value=5.0,
            value=2.0,
            step=0.5
        )

    # --------------------------------------------------
    # X-AXIS LIMITS
    # --------------------------------------------------

    st.write("**X-axis range**")

    col1, col2 = st.columns(2)

    with col1:

        x_min = st.number_input(
            "X-axis minimum",
            value=-0.5 if x_axis == "Distance (mm)" else 0.0,
            step=0.5
        )

    with col2:

        x_max_values = []

        for filename in selected_files:

            df = st.session_state.datasets[filename]["data"]

            x_max_values.append(df[x_axis].max())

        default_x_max = (
            float(max(x_max_values))
            if x_max_values
            else 5.0
        )

        x_max = st.number_input(
            "X-axis maximum",
            value=default_x_max+0.5,
            step=0.5
        )

    # --------------------------------------------------
    # PLOT
    # --------------------------------------------------

    st.subheader("4. Overlay Plot")

    fig = go.Figure()

    colors = px.colors.qualitative.Dark24

    color_map = {
        name: colors[i % len(colors)]
        for i, name in enumerate(available_files)
    }

    # Draw grey background curves first
    if enable_highlight and highlighted_files:

        for filename in selected_files:

            if filename in highlighted_files:
                continue

            df = st.session_state.datasets[filename]["data"]

            fig.add_trace(
                go.Scatter(
                    x=df[x_axis],
                    y=df["Force (N)"],
                    mode="lines",
                    name=filename,
                    line=dict(
                        color="rgba(140,140,140,1)",
                        width=1.2
                    ),
                    opacity=grey_opacity,
                    hovertemplate=(
                        f"{filename}<br>"
                        "%{x:.3f}<br>"
                        "Force: %{y:.3f} N"
                        "<extra></extra>"
                    )
                )
            )

    # Draw colored curves
    for filename in selected_files:

        if (
            enable_highlight
            and highlighted_files
            and filename not in highlighted_files
        ):
            continue

        df = st.session_state.datasets[filename]["data"]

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
                line=dict(
                    color=color_map[filename],
                    width=(
                        line_width + 1
                        if enable_highlight and highlighted_files
                        else line_width
                    )
                ),
                marker=dict(size=3),
                hovertemplate=(
                    f"{filename}<br>"
                    "%{x:.3f}<br>"
                    "Force: %{y:.3f} N"
                    "<extra></extra>"
                )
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

    # Apply axis limits
    if x_max > x_min:

        fig.update_xaxes(
            range=[x_min, x_max],
            autorange=False
        )

    else:

        st.warning(
            "X-axis maximum must be greater than minimum."
        )

    fig.update_yaxes(
        rangemode="tozero"
    )

    st.plotly_chart(
        fig,
        use_container_width=True
    )

    # --------------------------------------------------
    # DOWNLOAD PLOT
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
    # MEASUREMENT SUMMARY
    # --------------------------------------------------

    st.subheader("5. Measurement Summary")

    summary = []

    for filename in selected_files:

        df = st.session_state.datasets[filename]["data"]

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

        csv_data = summary_df.to_csv(index=False)

        st.download_button(
            "Download Summary CSV",
            data=csv_data,
            file_name="TA_Measurement_Summary.csv",
            mime="text/csv"
        )

    # --------------------------------------------------
    # REMOVE FILES
    # --------------------------------------------------

    st.divider()

    st.subheader("6. Manage Files")

    files_to_remove = st.multiselect(
        "Select measurements to remove",
        options=available_files
    )

    if st.button("Remove Selected Files"):

        for filename in files_to_remove:

            st.session_state.datasets.pop(filename, None)

            if filename in st.session_state.selected_files:
                st.session_state.selected_files.remove(filename)

            if filename in st.session_state.highlighted_files:
                st.session_state.highlighted_files.remove(filename)

        st.session_state.uploader_version += 1

        st.rerun()

    if st.button("Clear All Measurements"):

        st.session_state.datasets = {}
        st.session_state.selected_files = []
        st.session_state.highlighted_files = []

        st.session_state.uploader_version += 1

        st.rerun()

else:

    st.info(
        "Upload one or more Texture Analyser files to begin."
    )
