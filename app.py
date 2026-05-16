from flask import Flask, abort, render_template, request

from retrieval import get_movie_details, recommend_movies, search_movies

app = Flask(__name__)
app.config["TEMPLATES_AUTO_RELOAD"] = True
app.jinja_env.auto_reload = True

FILTER_OPTIONS = [
    "all",
    "title",
    "cast",
    "director",
    "keywords",
    "genres",
    "overview",
]


@app.route("/", methods=["GET", "POST"])
def index():
    results = []
    recommendations = []
    error_message = None

    form_state = {
        "query": "",
        "search_filter": "all",
        "min_rating": "",
    }

    if request.method == "POST":
        query = (request.form.get("query") or "").strip()
        search_filter = (request.form.get("search_filter") or "all").strip().lower()
        rating_input = (request.form.get("min_rating") or "").strip()

        if search_filter not in FILTER_OPTIONS:
            search_filter = "all"

        min_rating = None
        if rating_input:
            try:
                min_rating = float(rating_input)
            except ValueError:
                min_rating = None

        try:
            results = search_movies(
                query=query,
                search_filter=search_filter,
                min_rating=min_rating,
                size=12,
            )

            if results:
                recommendations = recommend_movies(results[0].get("title", ""), size=6)
        except Exception:
            app.logger.exception("Movie search failed")
            error_message = (
                "Search is unavailable right now. Make sure Elasticsearch is running "
                "at http://localhost:9200 and the movies index has been created."
            )

        form_state = {
            "query": query,
            "search_filter": search_filter,
            "min_rating": rating_input,
        }

    return render_template(
        "index.html",
        results=results,
        recommendations=recommendations,
        filters=FILTER_OPTIONS,
        form=form_state,
        error_message=error_message,
    )


@app.route("/movie/<movie_id>")
def movie_detail(movie_id):
    movie = get_movie_details(movie_id)
    if movie is None:
        abort(404)
    return render_template("movie_detail.html", movie=movie)


if __name__ == "__main__":
    app.run(debug=True)
