import pandas as pd

from pipeline import transform, validate

MOVIE = {
    "id": 27205,
    "title": "Inception",
    "original_language": "en",
    "release_date": "2010-07-15",
    "genre_ids": [28, 878],
    "popularity": 120.5,
    "vote_average": 8.4,
    "vote_count": 36000,
}
GENRES = {28: "Action", 878: "Science Fiction"}


def test_validate_rejects_bad_record_with_reason():
    bad = {**MOVIE, "id": 1, "vote_average": 11}
    valid, rejected = validate([MOVIE, bad])
    assert len(valid) == 1
    assert len(rejected) == 1
    assert "vote_average" in rejected.loc[0, "error"]


def test_transform_dedupes_and_adds_genre_and_decade():
    valid, _ = validate([MOVIE, MOVIE])
    clean = transform(valid, GENRES)
    assert len(clean) == 1
    assert clean.loc[0, "primary_genre"] == "Action"
    assert clean.loc[0, "genres"] == "Action|Science Fiction"
    assert clean.loc[0, "decade"] == 2010


def test_transform_handles_missing_genres():
    valid, _ = validate([{**MOVIE, "genre_ids": []}])
    clean = transform(valid, GENRES)
    assert clean.loc[0, "primary_genre"] == "Unknown"
    assert isinstance(clean, pd.DataFrame)
