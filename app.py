import dash
from dash import dcc, html, Input, Output
import plotly.express as px
import plotly.graph_objects as go
import pandas as pd
import psycopg2
from dotenv import load_dotenv
import os

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = os.getenv("DB_PORT", "5432")
DB_NAME = os.getenv("DB_NAME", "postgres")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")


def get_db_connection():
    return psycopg2.connect(
        host=DB_HOST, port=DB_PORT, database=DB_NAME, user=DB_USER, password=DB_PASSWORD
    )


def run_query(query):
    try:
        conn = get_db_connection()
        df = pd.read_sql(query, conn)
        conn.close()
        return df
    except Exception as e:
        print(f"Query error: {e}")
        return pd.DataFrame()


DASHBOARD_1_QUERIES = {
    "total_claims": "SELECT COUNT(*) as total_claims, SUM(total_claimed) as total_kes_paid FROM fact_claims",
    "claims_by_facility": """
        SELECT p.facility_name, COUNT(*) as claim_count, SUM(fc.total_claimed) as total_kes
        FROM fact_claims fc
        JOIN dim_providers p ON fc.provider_id = p.provider_id
        GROUP BY p.facility_name
        ORDER BY total_kes DESC
    """,
    "claims_trend": """
        SELECT d.year, d.month, COUNT(*) as claim_count, SUM(fc.total_claimed) as total_kes
        FROM fact_claims fc
        JOIN dim_date d ON fc.date_id = d.date_id
        GROUP BY d.year, d.month
        ORDER BY d.year, d.month
    """,
}

DASHBOARD_2_QUERIES = {
    "claims_by_care_type": """
        SELECT ct.type_of_care, COUNT(*) as claim_count, AVG(fc.total_claimed) as avg_claimed
        FROM fact_claims fc
        JOIN dim_care_type ct ON fc.care_type_id = ct.care_type_id
        GROUP BY ct.type_of_care
    """,
    "processing_time": """
        SELECT fc.status, COUNT(*) as count, 
               AVG(fc.total_claimed) as avg_claimed,
               SUM(fc.total_claimed) as total_claimed
        FROM fact_claims fc
        GROUP BY fc.status
    """,
    "top_procedures": """
        SELECT cli.procedure_description, 
               SUM(cli.billed_amount) as total_billed,
               SUM(cli.claimed_amount) as total_claimed,
               COUNT(*) as procedure_count
        FROM dim_claim_line_items cli
        GROUP BY cli.procedure_description
        ORDER BY total_claimed DESC
        LIMIT 15
    """,
}

DASHBOARD_3_QUERIES = {
    "amount_distribution": """
        SELECT total_claimed, total_billed, fraud_flag 
        FROM fact_claims
    """,
    "billed_vs_claimed": """
        SELECT cli.procedure_description,
               cli.billed_amount,
               cli.claimed_amount,
               (cli.claimed_amount - cli.billed_amount) as variance
        FROM dim_claim_line_items cli
    """,
    "anomaly_flags": """
        SELECT anomaly_type, fraud_flag, COUNT(*) as count, SUM(total_claimed) as total_claimed
        FROM fact_claims
        WHERE fraud_flag = 1 OR anomaly_type IS NOT NULL
        GROUP BY anomaly_type, fraud_flag
    """,
}


def create_dashboard_1():
    df_total = run_query(DASHBOARD_1_QUERIES["total_claims"])
    df_facility = run_query(DASHBOARD_1_QUERIES["claims_by_facility"])
    df_trend = run_query(DASHBOARD_1_QUERIES["claims_trend"])

    if df_total.empty:
        return html.Div(
            [
                html.H1("Executive Summary Dashboard", className="dashboard-title"),
                html.Div(
                    "No data available. Please check your database connection.",
                    style={
                        "textAlign": "center",
                        "color": "#6c757d",
                        "padding": "50px",
                    },
                ),
            ]
        )

    total_claims = (
        df_total["total_claims"].iloc[0]
        if not df_total.empty and "total_claims" in df_total.columns
        else 0
    )
    total_kes = (
        df_total["total_kes_paid"].iloc[0]
        if not df_total.empty and "total_kes_paid" in df_total.columns
        else 0
    )

    avg_claim = total_kes / total_claims if total_claims > 0 else 0
    facility_count = len(df_facility) if not df_facility.empty else 0

    if not df_facility.empty:
        fig_facility = px.bar(
            df_facility.head(10),
            x="facility_name",
            y="total_kes",
            title="<b>Claims by Facility (Top 10)</b>",
            color="total_kes",
            color_continuous_scale="Blues",
        )
        fig_facility.update_layout(
            xaxis_title="<b>Facility Name</b>",
            yaxis_title="<b>Total KES</b>",
            plot_bgcolor="white",
            paper_bgcolor="white",
            font=dict(family="Segoe UI", size=12),
        )
        fig_facility.update_traces(
            marker_line_color="rgb(30,60,114)", marker_line_width=1.5
        )
    else:
        fig_facility = px.bar(
            pd.DataFrame({"facility_name": ["No Data"], "total_kes": [0]}),
            x="facility_name",
            y="total_kes",
            title="<b>Claims by Facility (Top 10)</b>",
        )

    if (
        not df_trend.empty
        and "year" in df_trend.columns
        and "month" in df_trend.columns
    ):
        df_trend["period"] = (
            df_trend["year"].astype(str)
            + "-"
            + df_trend["month"].astype(str).str.zfill(2)
        )
        fig_trend = go.Figure()
        fig_trend.add_trace(
            go.Scatter(
                x=df_trend["period"],
                y=df_trend["claim_count"] if "claim_count" in df_trend.columns else [0],
                mode="lines+markers",
                name="<b>Claims</b>",
                line=dict(color="#1e3c72", width=3),
                marker=dict(size=8, color="#2a5298"),
                fill="tozeroy",
                fillcolor="rgba(30,60,114,0.1)",
            )
        )
        fig_trend.add_trace(
            go.Scatter(
                x=df_trend["period"],
                y=(df_trend["total_kes"] / 1000)
                if "total_kes" in df_trend.columns
                else [0],
                mode="lines+markers",
                name="<b>KES (thousands)</b>",
                yaxis="y2",
                line=dict(color="#28a745", width=3, dash="dot"),
                marker=dict(size=8, color="#28a745"),
            )
        )
    else:
        fig_trend = go.Figure()
        fig_trend.add_annotation(text="No trend data available", showarrow=False)

    fig_trend.update_layout(
        title="<b>Claims Trend Over Time</b>",
        xaxis_title="<b>Period</b>",
        yaxis_title="<b>Claim Count</b>",
        yaxis2=dict(title="<b>KES (thousands)</b>", overlaying="y", side="right"),
        plot_bgcolor="white",
        paper_bgcolor="white",
        hovermode="x unified",
        font=dict(family="Segoe UI", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )

    return html.Div(
        [
            html.H1("Executive Summary Dashboard", className="dashboard-title"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Div("TOTAL CLAIMS", className="label"),
                            html.Div(f"{total_claims:,}", className="value"),
                            html.Div(
                                f"{facility_count} facilities", className="subtext"
                            ),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("TOTAL KES PAID", className="label"),
                            html.Div(f"{total_kes:,.0f}", className="value"),
                            html.Div("Cumulative total", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("AVG CLAIM VALUE", className="label"),
                            html.Div(f"{avg_claim:,.0f}", className="value"),
                            html.Div("KES per claim", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("ACTIVE FACILITIES", className="label"),
                            html.Div(f"{facility_count}", className="value"),
                            html.Div("Providers", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                ],
                className="kpi-row",
            ),
            html.Div(
                [
                    html.Div(
                        [dcc.Graph(figure=fig_facility)],
                        className="chart-card",
                    ),
                    html.Div(
                        [dcc.Graph(figure=fig_trend)],
                        className="chart-card",
                    ),
                ],
                className="charts-row",
            ),
        ]
    )


def create_dashboard_2():
    df_care_type = run_query(DASHBOARD_2_QUERIES["claims_by_care_type"])
    df_processing = run_query(DASHBOARD_2_QUERIES["processing_time"])
    df_procedures = run_query(DASHBOARD_2_QUERIES["top_procedures"])

    total_claims_2 = df_care_type["claim_count"].sum() if not df_care_type.empty else 0
    avg_claim_2 = df_care_type["avg_claimed"].mean() if not df_care_type.empty else 0
    top_procedure = (
        df_procedures.iloc[0]["procedure_description"]
        if not df_procedures.empty
        else "N/A"
    )

    fig_care = px.pie(
        df_care_type,
        values="claim_count",
        names="type_of_care",
        title="<b>Claims by Care Type</b>",
        color_discrete_sequence=px.colors.sequential.Blues_r,
        hole=0.4,
    )
    fig_care.update_layout(
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Segoe UI", size=12),
    )
    fig_care.update_traces(textposition="inside", textinfo="percent+label")

    fig_proc = px.bar(
        df_procedures.head(10),
        x="procedure_description",
        y="total_claimed",
        title="<b>Top Procedures by Cost</b>",
        color="total_claimed",
        color_continuous_scale="Blues",
    )
    fig_proc.update_layout(
        xaxis_title="<b>Procedure</b>",
        yaxis_title="<b>Total Claimed (KES)</b>",
        xaxis_tickangle=-45,
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Segoe UI", size=11),
    )

    fig_status = px.bar(
        df_processing,
        x="status",
        y="count",
        title="<b>Claims by Status</b>",
        color="count",
        color_continuous_scale="Greens",
    )
    fig_status.update_layout(
        xaxis_title="<b>Status</b>",
        yaxis_title="<b>Count</b>",
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Segoe UI", size=12),
    )

    avg_processing = (
        df_processing["avg_claimed"].mean() if not df_processing.empty else 0
    )

    return html.Div(
        [
            html.H1("Operational Metrics Dashboard", className="dashboard-title"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Div("TOTAL CLAIMS", className="label"),
                            html.Div(f"{total_claims_2:,}", className="value"),
                            html.Div("All care types", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("AVG CLAIM VALUE", className="label"),
                            html.Div(f"{avg_claim_2:,.0f}", className="value"),
                            html.Div("KES average", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("TOP PROCEDURE", className="label"),
                            html.Div(
                                str(top_procedure)[:25] + "..."
                                if len(str(top_procedure)) > 25
                                else str(top_procedure),
                                className="value",
                            ),
                            html.Div("Highest cost", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("PROCESSING AVG", className="label"),
                            html.Div(f"{avg_processing:,.0f}", className="value"),
                            html.Div("KES average", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                ],
                className="kpi-row",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H3(
                                "Claims by Care Type",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            dcc.Graph(figure=fig_care),
                        ],
                        className="chart-card",
                    ),
                    html.Div(
                        [
                            html.H3(
                                "Claims by Status",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            dcc.Graph(figure=fig_status),
                        ],
                        className="chart-card",
                    ),
                    html.Div(
                        [
                            html.H3(
                                "Top Procedures by Cost",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            dcc.Graph(figure=fig_proc),
                        ],
                        className="chart-card",
                    ),
                ],
                className="charts-row",
            ),
        ]
    )


def create_dashboard_3():
    df_dist = run_query(DASHBOARD_3_QUERIES["amount_distribution"])
    df_variance = run_query(DASHBOARD_3_QUERIES["billed_vs_claimed"])
    df_anomalies = run_query(DASHBOARD_3_QUERIES["anomaly_flags"])

    total_claims_3 = len(df_dist) if not df_dist.empty else 0
    flagged_count = len(df_dist[df_dist["fraud_flag"] == 1]) if not df_dist.empty else 0
    anomaly_count = len(df_anomalies) if not df_anomalies.empty else 0
    flagged_amount = (
        df_dist[df_dist["fraud_flag"] == 1]["total_claimed"].sum()
        if not df_dist.empty
        else 0
    )

    fig_hist = px.histogram(
        df_dist,
        x="total_claimed",
        nbins=30,
        title="<b>Claim Amount Distribution</b>",
        color_discrete_sequence=["#1e3c72"],
    )
    fig_hist.update_layout(
        xaxis_title="<b>Claim Amount (KES)</b>",
        yaxis_title="<b>Count</b>",
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Segoe UI", size=12),
    )

    fig_variance = go.Figure()
    fig_variance.add_trace(
        go.Box(
            y=df_variance["billed_amount"], name="<b>Billed</b>", marker_color="#1e3c72"
        )
    )
    fig_variance.add_trace(
        go.Box(
            y=df_variance["claimed_amount"],
            name="<b>Claimed</b>",
            marker_color="#2a5298",
        )
    )
    fig_variance.add_trace(
        go.Box(
            y=df_variance["variance"], name="<b>Variance</b>", marker_color="#28a745"
        )
    )
    fig_variance.update_layout(
        title="<b>Billed vs Claimed Variance</b>",
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Segoe UI", size=12),
        showlegend=False,
    )

    fig_fraud = px.scatter(
        df_dist[df_dist["fraud_flag"] == 1] if flagged_count > 0 else df_dist.head(0),
        x="total_billed",
        y="total_claimed",
        title="<b>Flagged Claims - Billed vs Claimed</b>",
        color="fraud_flag",
        color_discrete_sequence=["red"],
    )
    fig_fraud.update_layout(
        xaxis_title="<b>Billed Amount</b>",
        yaxis_title="<b>Claimed Amount</b>",
        plot_bgcolor="white",
        paper_bgcolor="white",
        font=dict(family="Segoe UI", size=12),
    )

    return html.Div(
        [
            html.H1("ML Data Insights Dashboard", className="dashboard-title"),
            html.Div(
                [
                    html.Div(
                        [
                            html.Div("TOTAL CLAIMS", className="label"),
                            html.Div(f"{total_claims_3:,}", className="value"),
                            html.Div("In dataset", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("FLAGGED CLAIMS", className="label"),
                            html.Div(f"{flagged_count:,}", className="value"),
                            html.Div(
                                f"{flagged_count / total_claims_3 * 100:.1f}%"
                                if total_claims_3 > 0
                                else "0%",
                                className="subtext",
                            ),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("ANOMALY TYPES", className="label"),
                            html.Div(f"{anomaly_count}", className="value"),
                            html.Div("Detected patterns", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                    html.Div(
                        [
                            html.Div("FLAGGED AMOUNT", className="label"),
                            html.Div(f"{flagged_amount:,.0f}", className="value"),
                            html.Div("KES total", className="subtext"),
                        ],
                        className="kpi-card",
                    ),
                ],
                className="kpi-row",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H3(
                                "Claim Amount Distribution",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            dcc.Graph(figure=fig_hist),
                        ],
                        className="chart-card",
                    ),
                    html.Div(
                        [
                            html.H3(
                                "Billed vs Claimed Variance",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            dcc.Graph(figure=fig_variance),
                        ],
                        className="chart-card",
                    ),
                    html.Div(
                        [
                            html.H3(
                                "Flagged Claims Analysis",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            dcc.Graph(figure=fig_fraud),
                        ],
                        className="chart-card",
                    ),
                ],
                className="charts-row",
            ),
            html.Div(
                [
                    html.Div(
                        [
                            html.H4(
                                "Anomaly Detection Results",
                                style={"color": "#1e3c72", "marginBottom": "15px"},
                            ),
                            html.Table(
                                [
                                    html.Tr(
                                        [
                                            html.Th(
                                                "Anomaly Type",
                                                style={
                                                    "background": "#1e3c72",
                                                    "color": "white",
                                                    "padding": "12px",
                                                },
                                            ),
                                            html.Th(
                                                "Count",
                                                style={
                                                    "background": "#1e3c72",
                                                    "color": "white",
                                                    "padding": "12px",
                                                },
                                            ),
                                            html.Th(
                                                "Total KES",
                                                style={
                                                    "background": "#1e3c72",
                                                    "color": "white",
                                                    "padding": "12px",
                                                },
                                            ),
                                        ]
                                    )
                                ]
                                + [
                                    html.Tr(
                                        [
                                            html.Td(
                                                str(row["anomaly_type"])
                                                if pd.notna(row["anomaly_type"])
                                                else "Fraud Flag",
                                                style={
                                                    "padding": "10px",
                                                    "borderBottom": "1px solid #e9ecef",
                                                },
                                            ),
                                            html.Td(
                                                str(row["count"]),
                                                style={
                                                    "padding": "10px",
                                                    "borderBottom": "1px solid #e9ecef",
                                                },
                                            ),
                                            html.Td(
                                                f"{row['total_claimed']:,.0f}",
                                                style={
                                                    "padding": "10px",
                                                    "borderBottom": "1px solid #e9ecef",
                                                },
                                            ),
                                        ]
                                    )
                                    for _, row in df_anomalies.iterrows()
                                ],
                                className="table table-striped",
                            ),
                        ],
                        className="table-card",
                    )
                    if not df_anomalies.empty
                    else html.Div(
                        [
                            html.H4(
                                "Anomaly Detection Results", style={"color": "#1e3c72"}
                            ),
                            html.P(
                                "No anomalies detected - all claims appear normal",
                                style={"color": "#28a745", "fontSize": "1.1rem"},
                            ),
                        ],
                        className="table-card",
                    ),
                ],
                className="row",
            ),
        ]
    )


app = dash.Dash(
    __name__,
    external_stylesheets=[
        "https://cdn.jsdelivr.net/npm/bootstrap@5.3.0/dist/css/bootstrap.min.css"
    ],
)

app.index_string = """
<!DOCTYPE html>
<html>
    <head>
        {%metas%}
        <title>Eden Care Claims Dashboard</title>
        {%favicon%}
        {%css%}
        <style>
            body { font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; margin: 0; padding: 0; background-color: #f8f9fa; }
            .navbar { background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%) !important; padding: 15px 0; }
            .navbar a { color: white !important; font-weight: 500; text-decoration: none; padding: 10px 20px; margin: 0 5px; border-radius: 5px; transition: all 0.3s; }
            .navbar a:hover { background-color: rgba(255,255,255,0.2); }
            .dashboard-title { color: #1e3c72; font-size: 2rem; font-weight: 700; margin-bottom: 30px; text-align: center; }
            .kpi-card { background: white; border-radius: 15px; padding: 25px; margin: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); transition: transform 0.3s; border-left: 5px solid #2a5298; }
            .kpi-card:hover { transform: translateY(-5px); box-shadow: 0 8px 25px rgba(0,0,0,0.15); }
            .kpi-card .label { color: #6c757d; font-size: 0.9rem; text-transform: uppercase; letter-spacing: 1px; }
            .kpi-card .value { color: #1e3c72; font-size: 2rem; font-weight: 700; margin-top: 5px; }
            .kpi-card .subtext { color: #28a745; font-size: 0.85rem; margin-top: 5px; }
            .chart-card { background: white; border-radius: 15px; padding: 20px; margin: 15px 0; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }
            .chart-card h3 { color: #1e3c72; font-size: 1.2rem; margin-bottom: 15px; border-bottom: 2px solid #e9ecef; padding-bottom: 10px; }
            .chart-container { height: 350px; }
            .metrics-row { display: flex; justify-content: center; flex-wrap: wrap; margin-bottom: 20px; }
            .col-metrics { display: flex; justify-content: center; }
            .table-card { background: white; border-radius: 15px; padding: 20px; margin: 15px 0; box-shadow: 0 4px 15px rgba(0,0,0,0.1); }
            .table-card h4 { color: #1e3c72; font-size: 1.1rem; margin-bottom: 15px; }
            .anomaly-table { width: 100%; border-collapse: collapse; }
            .anomaly-table th { background: #1e3c72; color: white; padding: 12px; text-align: left; }
            .anomaly-table td { padding: 10px; border-bottom: 1px solid #e9ecef; }
            .anomaly-table tr:hover { background-color: #f8f9fa; }
            .status-card { background: white; border-radius: 15px; padding: 20px; margin: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); text-align: center; }
            .status-card h4 { color: #6c757d; font-size: 0.9rem; text-transform: uppercase; }
            .status-card .count { color: #1e3c72; font-size: 2rem; font-weight: 700; }
            .nav-container { background: linear-gradient(135deg, #1e3c72 0%, #2a5298 100%); padding: 15px; }
            .nav-link { color: white !important; font-weight: 500; padding: 12px 25px !important; margin: 0 10px; border-radius: 8px; transition: all 0.3s; display: inline-block; text-decoration: none; }
            .nav-link:hover { background-color: rgba(255,255,255,0.25); color: white !important; }
            .nav-link.active { background-color: white; color: #1e3c72 !important; }
            .dashboard-section { max-width: 1400px; margin: 0 auto; padding: 20px; }
            .row-charts { display: flex; flex-wrap: wrap; margin: 0 -15px; }
            .col-chart { flex: 1; min-width: 400px; padding: 0 15px; }
            .highlight-stat { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-radius: 15px; padding: 20px; margin: 10px; }
            .highlight-stat .label { opacity: 0.9; font-size: 0.9rem; }
            .highlight-stat .value { font-size: 2rem; font-weight: 700; }
            .kpi-row { display: flex; justify-content: center; flex-wrap: wrap; gap: 20px; margin-bottom: 30px; }
            .kpi-row .kpi-card { flex: 1; min-width: 200px; max-width: 280px; }
            .charts-row { display: flex; flex-wrap: wrap; gap: 20px; margin: 0 -10px; }
            .charts-row .chart-card { flex: 1; min-width: 450px; }
            @media (max-width: 768px) { .col-chart { min-width: 100%; } .kpi-card .value { font-size: 1.5rem; } .kpi-row .kpi-card { max-width: 100%; } .charts-row .chart-card { min-width: 100%; } }
        </style>
    </head>
    <body>
        {%app_entry%}
        <footer>
            {%config%}
            {%scripts%}
            {%renderer%}
        </footer>
    </body>
</html>
"""

app.layout = html.Div(
    [
        dcc.Location(id="url", refresh=False),
        html.Nav(
            [
                html.A(
                    "Executive Summary", href="/", className="nav-link", id="nav-home"
                ),
                html.A(
                    "Operational Metrics",
                    href="/ops",
                    className="nav-link",
                    id="nav-ops",
                ),
                html.A("ML Insights", href="/ml", className="nav-link", id="nav-ml"),
            ],
            className="nav-container",
        ),
        html.Div(id="page-content", className="dashboard-section"),
    ]
)


@app.callback(Output("page-content", "children"), Input("url", "pathname"))
def display_page(pathname):
    try:
        if pathname == "/ops":
            return create_dashboard_2()
        elif pathname == "/ml":
            return create_dashboard_3()
        else:
            return create_dashboard_1()
    except Exception as e:
        return html.Div(
            [
                html.H2("Error Loading Dashboard", style={"color": "#dc3545"}),
                html.P(f"An error occurred: {str(e)}", style={"color": "#6c757d"}),
                html.P(
                    "Please check your database connection and try again.",
                    style={"color": "#6c757d"},
                ),
            ]
        )


if __name__ == "__main__":
    print("Starting Dash app at http://localhost:8050")
    app.run(debug=True, host="localhost", port=8050)
