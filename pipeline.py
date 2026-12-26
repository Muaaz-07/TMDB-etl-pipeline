import time
from pathlib import Path

import pandas as pd
import requests
from pydantic import ValidationError

from config import Settings
from models import Movie

BASE_URL = "https://api.themoviedb.org/3"
OUT_DIR = Path(__file__).parent / "data" / "processed"
RETRY_STATUS = {429, 500, 502, 503, 504}
PAGES = 25


def get(session, path, params=None):
    for attempt in range(4):
        response = session.get(f"{BASE_URL}{path}", params=params, timeout=30)
        if response.status_code not in RETRY_STATUS or attempt == 3:
            response.raise_for_status()
            return response.json()
        try:
            wait = min(float(response.headers.get("Retry-After", 2**attempt)), 30)
        except ValueError:
            wait = 2**attempt
        wait = min(max(wait, 0), 30) if wait == wait else 30
        print(f"HTTP {response.status_code}, retrying in {wait:.0f}s")
        time.sleep(wait)


def extract(settings, pages=PAGES):
    session = requests.Session()
    session.headers.update(
        {"Authorization": f"Bearer {settings.tmdb_token}", "accept": "application/json"}
    )
    genres = {g["id"]: g["name"] for g in get(session, "/genre/movie/list")["genres"]}
    movies = []
    for page in range(1, pages + 1):
        data = get(
            session,
            "/discover/movie",
            params={"sort_by": "vote_count.desc", "page": page, "include_adult": "false"},
        )
        if page == 1:
            print(f"Page 1: {len(data['results'])} movies, total pages {data['total_pages']}")
        movies.extend(data["results"])
    print(f"Extracted {len(movies)} movie records from {pages} pages")
    return movies, genres


def validate(movies):
    valid, rejected = [], []
    for movie in movies:
        try:
            valid.append(Movie.model_validate(movie).model_dump())
        except ValidationError as error:
            first = error.errors()[0]
            rejected.append(
                {
                    "id": movie.get("id"),
                    "title": movie.get("title"),
                    "error": f"{first['loc'][0]}: {first['msg']}",
                }
            )
    return pd.DataFrame(valid, columns=list(Movie.model_fields)), pd.DataFrame(rejected, columns=["id", "title", "error"])


def transform(df, genres):
    df = df.drop_duplicates(subset="id", keep="first").copy()
    df["release_date"] = pd.to_datetime(df["release_date"])
    df["release_year"] = df["release_date"].dt.year
    df["decade"] = df["release_year"] // 10 * 10
    df["primary_genre"] = df["genre_ids"].apply(
        lambda ids: genres.get(ids[0], "Unknown") if ids else "Unknown"
    )
    df["genres"] = df["genre_ids"].apply(
        lambda ids: "|".join(genres.get(i, "Unknown") for i in ids)
    )
    df = df.drop(columns="genre_ids")
    df["release_date"] = df["release_date"].dt.date
    return df.sort_values("vote_count", ascending=False).reset_index(drop=True)


def load(clean, rejected, out_dir=OUT_DIR):
    out_dir.mkdir(parents=True, exist_ok=True)
    clean.to_csv(out_dir / "movies_clean.csv", index=False)
    rejected.to_csv(out_dir / "movies_rejected.csv", index=False)


def main():
    movies, genres = extract(Settings())
    valid, rejected = validate(movies)
    clean = transform(valid, genres)
    print(f"Rows extracted: {len(movies)}, valid: {len(valid)}, after dedupe: {len(clean)}")
    print(f"Missing values in clean data: {int(clean.isna().sum().sum())}")
    load(clean, rejected)
    print(f"Rejected: {len(rejected)}")
    print(f"Wrote {OUT_DIR / 'movies_clean.csv'}")


if __name__ == "__main__":
    main()
