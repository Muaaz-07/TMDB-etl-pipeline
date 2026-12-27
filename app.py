import pandas as pd
import plotly.express as px
import requests
import streamlit as st

from config import Settings
from pipeline import extract, transform, validate

THEME = {
    "bg": "#101010",
    "bg2": "#1B1B1B",
    "surface": "#202020",
    "surface2": "#2C2C2C",
    "border": "#555555",
    "text": "#F2F2F2",
    "muted": "#C9C9C9",
    "accent": "#E85D4F",
    "accent2": "#C7C7C7",
    "on_accent": "#1D0703",
    "font": "'Helvetica Neue', Arial, system-ui, sans-serif",
    "heading_font": "'Helvetica Neue', Arial, sans-serif",
}
LABELS = {
    "primary_genre": "Primary genre",
    "decade": "Decade",
    "original_language": "Original language",
    "vote_average": "Vote average",
    "vote_count": "Vote count",
    "popularity": "Popularity",
    "release_year": "Release year",
}
CSS = """
.stApp { background: linear-gradient(160deg, #1B1B1B, #101010 55%); color: #F2F2F2;
    font-family: 'Helvetica Neue', Arial, system-ui, sans-serif; }
[data-testid="stSidebar"] { background: #202020; border-right: 1px solid #555555; }
h1, h2, h3 { font-family: 'Helvetica Neue', Arial, sans-serif; color: #F2F2F2; letter-spacing: .2px; }
[data-testid="stMetric"] { background: #202020; border: 1px solid #555555;
    border-radius: 14px; padding: 14px 16px; box-shadow: 0 8px 24px rgba(0,0,0,.35); }
[data-testid="stMetricLabel"] { color: #C9C9C9; }
[data-testid="stMetricValue"] { color: #E85D4F; font-family: 'Helvetica Neue', Arial, sans-serif; }
.stButton button, .stDownloadButton button { background: #E85D4F; color: #1D0703;
    border: 1px solid #E85D4F; border-radius: 10px; font-weight: 600; }
.stButton button:hover, .stDownloadButton button:hover { background: #C7C7C7;
    color: #1D0703; border-color: #C7C7C7; }
[data-baseweb="tab-list"], [role="tablist"] { gap: 6px; border-bottom: 1px solid #555555; }
[data-baseweb="tab"], [role="tab"] { color: #C9C9C9; border-radius: 10px 10px 0 0; padding: 8px 14px; }
[aria-selected="true"][data-baseweb="tab"], [role="tab"][aria-selected="true"] { color: #E85D4F; background: #202020; }
[data-baseweb="tag"], [data-baseweb="tag"] svg { background: #E85D4F; color: #1D0703; fill: #1D0703; }
[data-testid="stCaptionContainer"], .stCaption { color: #C9C9C9; }
hr { border-color: #555555; }
"""


def style(fig, height=340, integer_x=False):
    fig.update_layout(
        template="plotly_dark",
        height=height,
        margin=dict(l=10, r=10, t=36, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=THEME["text"], family=THEME["font"]),
        showlegend=False,
        colorway=[THEME["accent"], THEME["accent2"]],
        modebar=dict(bgcolor="rgba(0,0,0,0)", color=THEME["muted"], activecolor=THEME["accent"]),
    )
    fig.update_xaxes(gridcolor=THEME["border"], zerolinecolor=THEME["border"],
                     linecolor=THEME["border"], tickcolor=THEME["border"])
    fig.update_yaxes(gridcolor=THEME["border"], zerolinecolor=THEME["border"],
                     linecolor=THEME["border"], tickcolor=THEME["border"])
    if integer_x:
        fig.update_xaxes(tickformat="d")
    return fig


def counts_chart(series, label, top=None, horizontal=False):
    counts = series.value_counts()
    if top:
        counts = counts.head(top)
    data = counts.rename_axis(label).reset_index(name="Movies")
    if horizontal:
        data = data.sort_values("Movies")
        fig = px.bar(data, x="Movies", y=label, orientation="h",
                     color_discrete_sequence=[THEME["accent"]])
    else:
        data = data.sort_values(label)
        fig = px.bar(data, x=label, y="Movies",
                     color_discrete_sequence=[THEME["accent"]])
    return style(fig, integer_x=(label == "Decade"))


def clean_token(value):
    if not isinstance(value, str):
        return ""
    value = value.strip()
    return value[7:].strip() if value.lower().startswith("bearer ") else value


def get_token():
    try:
        token = clean_token(st.secrets.get("TMDB_TOKEN"))
    except Exception:
        token = ""
    if not token or token.lower().startswith("your-"):
        try:
            token = clean_token(Settings().tmdb_token)
        except Exception:
            token = ""
    if not token or token.lower().startswith("your-"):
        return None
    return token


@st.cache_data(ttl=3600, show_spinner="Fetching the 500 most-voted movies from TMDB...")
def load_data(token):
    movies, genres = extract(Settings(tmdb_token=token))
    valid, rejected = validate(movies)
    if valid.empty:
        return valid, len(movies), len(rejected)
    return transform(valid, genres), len(movies), len(rejected)


st.set_page_config(page_title="TMDB Most-Voted Movies", layout="wide")
st.markdown(f"<style>{CSS}</style>", unsafe_allow_html=True)
st.title("TMDB Most-Voted Movies")
st.caption("The 500 most-voted movies on TMDB, fetched live from the TMDB API, "
           "validated with Pydantic and transformed with pandas.")

token = get_token()
if token is None:
    st.error("No TMDB token found, so the app cannot call the TMDB API.")
    st.markdown("Locally, copy `.env.example` to `.env` and put your API Read "
                "Access Token in it:")
    st.code("TMDB_TOKEN=your-tmdb-read-access-token", language=None)
    st.markdown("Deployed on Streamlit Community Cloud, add `TMDB_TOKEN` under "
                "App settings, then Secrets. Get a free token from your TMDB "
                "account under Settings, then API. Never commit the token.")
    st.stop()

try:
    df, extracted, rejected = load_data(token)
except requests.RequestException as error:
    status = error.response.status_code if error.response is not None else None
    if status in (401, 403):
        st.error(f"TMDB rejected the token (HTTP {status}). Check that `.env` or "
                 "Streamlit secrets holds the long API Read Access Token, not "
                 "the short API key, then rerun the app.")
    elif status == 429:
        st.error("TMDB rate limit reached (HTTP 429). Wait a minute and rerun.")
    else:
        st.error("Could not fetch data from the TMDB API"
                 + (f" (HTTP {status})" if status else "")
                 + ". Check your connection and rerun the app.")
    st.stop()
except Exception:
    st.error("The TMDB response could not be validated or transformed. "
             "Rerun the app; if it persists, run `python pipeline.py` to see "
             "the pipeline output.")
    st.stop()

if df.empty:
    load_data.clear()
    st.error("TMDB returned no valid movie records. Rerun the app later.")
    st.stop()

genres = sorted(df["primary_genre"].unique())
decades = sorted(df["decade"].unique())
languages = sorted(df["original_language"].unique())


def reset_filters():
    st.session_state["genre_filter"] = genres
    st.session_state["decade_filter"] = decades
    st.session_state["language_filter"] = languages
    st.session_state["rating_filter"] = 0.0
    st.session_state["search_filter"] = ""


with st.sidebar:
    st.header("Filters")
    picked_genres = st.multiselect("Primary genre", genres, default=genres,
                                   key="genre_filter")
    picked_decades = st.multiselect("Decade", decades, default=decades,
                                    key="decade_filter")
    picked_languages = st.multiselect("Original language", languages,
                                      default=languages, key="language_filter")
    min_rating = st.slider("Minimum vote average", 0.0, 10.0, 0.0, step=0.1,
                           format="%.1f", key="rating_filter")
    search = st.text_input("Search title", key="search_filter",
                           placeholder="e.g. Inception")
    st.button("Reset filters", on_click=reset_filters)
    st.divider()
    st.caption(f"Extracted {extracted} records from TMDB. {len(df)} movies "
               f"after validation and dedupe ({rejected} rejected; any "
               "remaining difference is duplicates removed). "
               "Data is cached for one hour.")

filtered = df[
    df["primary_genre"].isin(picked_genres)
    & df["decade"].isin(picked_decades)
    & df["original_language"].isin(picked_languages)
    & (df["vote_average"] >= min_rating)
]
if search.strip():
    filtered = filtered[filtered["title"].str.contains(
        search.strip(), case=False, na=False, regex=False)]

english_share = (filtered["original_language"] == "en").mean() * 100 \
    if len(filtered) else 0
kpis = st.columns(4)
kpis[0].metric("Movies", len(filtered))
kpis[1].metric("Median rating",
               f"{filtered['vote_average'].median():.2f}" if len(filtered) else "-")
kpis[2].metric("Median votes",
               f"{filtered['vote_count'].median():,.0f}" if len(filtered) else "-")
kpis[3].metric("English-language", f"{english_share:.1f}%" if len(filtered) else "-")

if filtered.empty:
    st.warning("No movies match these filters. Widen the genre, decade or "
               "language selections, lower the minimum rating, clear the "
               "search, or use Reset filters in the sidebar.")
    st.stop()

overview, patterns, explorer, data_tab = st.tabs(
    ["Overview", "Patterns", "Explorer", "Data"])

with overview:
    st.subheader("How are ratings distributed?")
    fig = px.histogram(filtered, x="vote_average", nbins=25,
                       color_discrete_sequence=[THEME["accent"]],
                       labels={"vote_average": "Vote average"})
    fig.update_yaxes(title_text="Movies")
    st.plotly_chart(style(fig), width="stretch", key="histogram")
    st.caption(f"Median rating {filtered['vote_average'].median():.2f}, mean "
               f"{filtered['vote_average'].mean():.2f}. Most-voted movies sit "
               "in a narrow, high band because badly received films rarely "
               "gather enough votes to enter this list.")
    st.subheader("What dominates the list?")
    left, middle, right = st.columns(3)
    with left:
        st.markdown("**Movies by decade**")
        st.plotly_chart(counts_chart(filtered["decade"], "Decade"),
                        width="stretch", key="decade_counts")
    with middle:
        st.markdown("**Movies by primary genre (top 10)**")
        st.plotly_chart(counts_chart(filtered["primary_genre"], "Primary genre",
                                     top=10, horizontal=True),
                        width="stretch", key="genre_counts")
    with right:
        st.markdown("**Movies by original language (top 10)**")
        st.plotly_chart(counts_chart(filtered["original_language"],
                                     "Original language", top=10,
                                     horizontal=True),
                        width="stretch", key="language_counts")

with patterns:
    st.subheader("Which genres rate highest?")
    genre_stats = filtered.groupby("primary_genre")["vote_average"].agg(
        median_rating="median", movies="count").reset_index()
    genre_stats = genre_stats.sort_values("median_rating", ascending=False)
    chart_genres = genre_stats[genre_stats["movies"] >= 10]
    if chart_genres.empty:
        st.info("No genre has at least 10 movies under the current filters, "
                "so no genre chart is shown. The table below still lists "
                "every genre with its movie count; widen the filters to "
                "compare genres fairly.")
    else:
        plot_data = chart_genres.sort_values("median_rating")
        fig = px.bar(plot_data, x="median_rating", y="primary_genre",
                     orientation="h",
                     color_discrete_sequence=[THEME["accent"]],
                     labels={"median_rating": "Median vote average",
                             "primary_genre": "Primary genre"})
        st.plotly_chart(style(fig, height=420), width="stretch",
                        key="genre_medians")
        st.caption("Chart shows only genres with at least 10 movies")
    st.dataframe(genre_stats.rename(columns={
        "primary_genre": "Primary genre", "median_rating": "Median rating",
        "movies": "Movies"}).round({"Median rating": 2}),
        hide_index=True, width="stretch")
    st.subheader("How do rating and votes change by decade?")
    decade_stats = filtered.groupby("decade").agg(
        movies=("id", "count"),
        median_rating=("vote_average", "median"),
        median_votes=("vote_count", "median")).reset_index()
    left, right = st.columns(2)
    with left:
        fig = px.line(decade_stats, x="decade", y="median_rating", markers=True,
                      color_discrete_sequence=[THEME["accent"]],
                      labels={"decade": "Decade",
                              "median_rating": "Median vote average"})
        st.plotly_chart(style(fig, integer_x=True), width="stretch",
                        key="decade_rating")
    with right:
        fig = px.line(decade_stats, x="decade", y="median_votes", markers=True,
                      color_discrete_sequence=[THEME["accent2"]],
                      labels={"decade": "Decade",
                              "median_votes": "Median vote count"})
        st.plotly_chart(style(fig, integer_x=True), width="stretch",
                        key="decade_votes")
    st.dataframe(decade_stats.rename(columns={
        "decade": "Decade", "movies": "Movies",
        "median_rating": "Median rating", "median_votes": "Median votes"}
        ).round({"Median rating": 2, "Median votes": 0}),
        hide_index=True, width="stretch")

with explorer:
    st.subheader("Build your own groupby")
    st.caption("Pick a category, a summary and a measure.")
    col1, col2, col3 = st.columns(3)
    category = col1.selectbox("Category", list(LABELS)[:3],
                              format_func=LABELS.get)
    summary = col2.selectbox("Summary", ["median", "mean", "count", "min", "max"])
    measure = col3.selectbox("Measure", list(LABELS)[3:],
                             format_func=LABELS.get,
                             disabled=(summary == "count"))
    if summary == "count":
        result = filtered.groupby(category).size().rename("count").reset_index()
        value_label = "Movies"
        st.caption("Count counts movies in each group, so the measure "
                   "selection does not change the result.")
    else:
        result = filtered.groupby(category)[measure].agg(summary)
        result = result.rename(summary).reset_index()
        value_label = f"{summary.capitalize()} {LABELS[measure].lower()}"
    if summary in ("mean", "median"):
        result[summary] = result[summary].round(2)
    if category == "decade":
        result = result.sort_values(category)
    else:
        result = result.sort_values(summary, ascending=False)
    fig = px.bar(result, x=category, y=summary,
                 color_discrete_sequence=[THEME["accent"]],
                 labels={category: LABELS[category], summary: value_label})
    st.plotly_chart(style(fig, integer_x=(category == "decade")),
                    width="stretch", key="explorer")
    st.dataframe(result.rename(columns={category: LABELS[category],
                                        summary: value_label}),
                 hide_index=True, width="stretch")

with data_tab:
    columns = ["title", "primary_genre", "genres", "original_language",
               "release_date", "release_year", "decade", "vote_average",
               "vote_count", "popularity", "id"]
    table = filtered.sort_values("vote_count", ascending=False)[columns]
    st.caption(f"{len(table)} movies match the current filters, sorted by "
               "vote count. The download contains exactly these rows.")
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        column: st.column_config.NumberColumn(format="%d")
        for column in ("release_year", "decade", "id")})
    st.download_button("Download filtered CSV",
                       table.to_csv(index=False).encode("utf-8"),
                       file_name="movies_filtered.csv", mime="text/csv")

