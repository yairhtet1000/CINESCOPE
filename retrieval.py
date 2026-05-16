import csv
from functools import lru_cache

from elasticsearch import Elasticsearch

es = Elasticsearch("http://localhost:9200")
INDEX_NAME = "movies"

SEARCHABLE_FIELDS = {
    "title": "title^3",
    "cast": "cast",
    "director": "director",
    "keywords": "keywords",
    "genres": "genres^2",
    "overview": "overview",
}


def _build_search_query(query=None, search_filter="all", min_rating=None):
    bool_query = {"filter": []}

    cleaned_query = (query or "").strip()
    selected_filter = (search_filter or "all").strip().lower()
    if selected_filter not in SEARCHABLE_FIELDS and selected_filter != "all":
        selected_filter = "all"

    if cleaned_query:
        if selected_filter == "all":
            bool_query["must"] = {
                "multi_match": {
                    "query": cleaned_query,
                    "fields": list(SEARCHABLE_FIELDS.values()),
                    "type": "best_fields",
                    "operator": "and",
                }
            }
        elif selected_filter in SEARCHABLE_FIELDS:
            bool_query["must"] = {
                "match": {
                    SEARCHABLE_FIELDS[selected_filter].split("^")[0]: {
                        "query": cleaned_query,
                        "operator": "and",
                    }
                }
            }

    if min_rating is not None:
        bool_query["filter"].append({"range": {"vote_average": {"gte": min_rating}}})

    if "must" not in bool_query:
        bool_query["must"] = {"match_all": {}}

    return {
        "query": {"bool": bool_query},
        "sort": [{"_score": "desc"}, {"vote_average": "desc"}],
    }


def _normalize_hits(hits):
    movies = []
    for hit in hits:
        movie = dict(hit.get("_source", {}))
        movie["id"] = str(hit.get("_id", ""))
        movies.append(movie)
    return movies


def search_movies(query=None, search_filter="all", min_rating=None, size=10):
    search_query = _build_search_query(query, search_filter, min_rating)
    response = es.search(index=INDEX_NAME, body=search_query, size=size)
    return _normalize_hits(response["hits"]["hits"])


def recommend_movies(movie_title, size=6):
    query = {
        "query": {
            "more_like_this": {
                "fields": ["overview", "genres", "keywords", "cast", "director"],
                "like": movie_title,
                "min_term_freq": 1,
                "max_query_terms": 15,
            }
        },
        "sort": [{"vote_average": "desc"}],
    }

    response = es.search(index=INDEX_NAME, body=query, size=size)
    return _normalize_hits(response["hits"]["hits"])


@lru_cache(maxsize=1)
def _load_clean_movies_map():
    clean_movies_map = {}
    with open("preprocessed-datasets/clean_movies.csv", newline="", encoding="utf-8") as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            movie_id = (row.get("id") or "").strip()
            if movie_id.isdigit() and movie_id not in clean_movies_map:
                clean_movies_map[movie_id] = row
    return clean_movies_map


def get_movie_details(movie_id):
    movie_key = str(movie_id)
    dataset_movie = _load_clean_movies_map().get(movie_key, {})
    if not dataset_movie:
        return None

    display_fields = []
    for key, value in dataset_movie.items():
        if value is None or str(value).strip() == "":
            continue
        display_fields.append((key, value))

    movie = dict(dataset_movie)
    movie["id"] = movie_key
    movie["display_fields"] = display_fields
    return movie


def main():
    print("Movie Search Engine")
    print("Type 'exit' to quit\n")

    available_filters = ["all", "title", "cast", "director", "keywords", "genres", "overview"]

    while True:
        query = input("Search text (optional): ").strip()

        if query.lower() == "exit":
            break

        search_filter = input(
            "Filter field [all/title/cast/director/keywords/genres/overview] (default all): "
        ).strip().lower() or "all"

        if search_filter not in available_filters:
            print("Invalid filter. Falling back to 'all'.")
            search_filter = "all"

        rating = input("Minimum rating (optional, 0-10): ").strip()
        min_rating = float(rating) if rating else None

        results = search_movies(query=query, search_filter=search_filter, min_rating=min_rating)

        print("\nTop Results:\n")
        for i, movie in enumerate(results, start=1):
            print(f"{i}. {movie.get('title', 'Untitled')} (Rating: {movie.get('vote_average', 'N/A')})")
            print(f"   Genres: {movie.get('genres', 'N/A')}")
            print(f"   Director: {movie.get('director', 'N/A')}")
            print()

        if results:
            choice = input("Get recommendations for the first result? (y/n): ").strip().lower()
            if choice == "y":
                recs = recommend_movies(results[0].get("title", ""))
                print("\nRecommended Movies:\n")
                for rec in recs:
                    print(f"- {rec.get('title', 'Untitled')}")

        print("\n" + "-" * 50 + "\n")


if __name__ == "__main__":
    main()
