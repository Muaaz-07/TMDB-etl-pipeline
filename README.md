# TMDB Most-Voted Movies - ETL, EDA and Web App

## Description

 the 500 most-voted movies from The Movie Database (TMDB),
fetched from its discover endpoint sorted by vote count.

Loading destination: validated records are loaded to a CSV file,
`data/processed/movies_clean.csv`, overwritten on every pipeline run. Records
that fail validation go to `data/processed/movies_rejected.csv` with the reason.

The Streamlit web app (`app.py`) fetches live from the TMDB API by reusing the
same extract, validate and transform functions as the pipeline, caches the
result for one hour, and lets you filter by primary genre, decade, original
language, minimum rating and title search. Tabs cover an overview, genre and
decade patterns, a groupby explorer, and the filtered data table with a CSV
download. Primary genre is the first genre TMDB lists for a movie. Popularity
is a current engagement snapshot; vote count accumulates over time.

## How it works

1. Extract: `GET https://api.themoviedb.org/3/discover/movie` with query
   parameters `sort_by=vote_count.desc`, `page=1..25` (20 movies per page, 500
   total) and `include_adult=false`, plus `GET /genre/movie/list` to map genre
   IDs to names. The read access token is sent as an `Authorization: Bearer`
   header; without it TMDB returns HTTP 401. HTTP 429, 500, 502, 503 and
   504 responses are retried with capped backoff, honouring `Retry-After`.
2. Validate with Pydantic: every movie must satisfy the `Movie` model and its
   `Field` constraints (rating 0-10, non-negative votes and popularity, real
   release date). Failures are collected with the broken constraint instead of
   crashing the pipeline.
3. Transform with pandas: drop duplicate IDs, parse release dates, derive
   release year and decade, map genre IDs to a primary genre and a joined
   genre list, sort by vote count. Row counts at each stage are printed.
4. Load to CSV with `to_csv(..., index=False)`. Because the file is
   overwritten, rerunning adds no duplicates.
5. Structured EDA in `notebooks/eda.ipynb`, reading only the clean CSV.
   Each question is answered by the statistic or plot under it.

## Setup

TMDB API access is free for non-commercial use. Create a free account at
themoviedb.org, verify your email, then in Settings, API, request a developer
key. Copy the **API Read Access Token** (the long one), not the short v3 API
key.

```bash
pip install -r requirements.txt
cp .env.example .env
```

On Windows cmd, use `copy .env.example .env` instead of `cp`.

Put the token in `.env` as `TMDB_TOKEN=your-tmdb-read-access-token`. Never commit `.env` or paste the
token into chat or code. On Streamlit Community Cloud, add `TMDB_TOKEN` under
App settings, then Secrets instead; the app checks Streamlit secrets first and
falls back to `.env` through pydantic-settings.

## Run

Web app:

```bash
streamlit run app.py
```

Pipeline and tests:

```bash
python pipeline.py
pytest
```

Then open `notebooks/eda.ipynb` and run all cells.

Expected pipeline output: 500 extracted and about 500 valid; the final
count can be slightly below 500 if records are rejected or duplicates are
removed across pages.
The test suite shows a deliberately bad record (rating 11) being rejected with
its reason.

## Files

- `app.py` - Streamlit web app, dark theme, live TMDB API fetch
- `config.py` - pydantic-settings reading `.env`
- `models.py` - `Movie` Pydantic model
- `pipeline.py` - extract, validate, transform, load
- `notebooks/eda.ipynb` - structured EDA
- `tests/test_pipeline.py` - rejection, dedupe and genre-mapping tests
- `.streamlit/config.toml` - dark theme configuration
- `requirements.txt` - dependency version ranges
- `.gitignore` - excludes `.env`, secrets, caches and processed CSVs
- `.env.example` - token placeholder, copy to `.env`


## Attribution

This product uses the TMDB API but is not endorsed or certified by TMDB.
Data source: https://www.themoviedb.org

## Show a rejected record live

If the live data rejects 0 records, you can test rejection by breaking one
field:

```python
from pipeline import validate

movie = {
    "id": 27205, "title": "Inception", "original_language": "en",
    "release_date": "2010-07-15", "genre_ids": [28, 878],
    "popularity": 120.5, "vote_average": 11, "vote_count": 36000,
}
valid, rejected = validate([movie])
print(rejected)
```

Expected: one rejected row, error naming `vote_average` and saying the
input should be less than or equal to 10.
