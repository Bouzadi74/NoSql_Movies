import os
import re
from typing import Any, Optional
from urllib.parse import quote_plus

import requests
import streamlit as st


st.set_page_config(
    page_title="CineVault",
    page_icon="CV",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_URL = os.getenv("BACKEND_URL", "http://backend:8000")
PLACEHOLDER_POSTER = "https://via.placeholder.com/300x450/10131a/d8dee9?text=No+Poster"


st.markdown(
    """
    <style>
    :root {
        --bg: #0a0c10;
        --surface: #12161f;
        --surface-2: #191f2b;
        --line: rgba(255,255,255,.10);
        --text: #f4f7fb;
        --muted: #aab4c4;
        --accent: #f6c453;
        --accent-2: #4cc9a6;
        --danger: #ff6b6b;
    }
    .stApp {
        background:
            radial-gradient(900px 420px at 18% 0%, rgba(246,196,83,.16), transparent 55%),
            radial-gradient(780px 420px at 90% 8%, rgba(76,201,166,.13), transparent 52%),
            linear-gradient(180deg, #080a0f 0%, #0d1118 45%, #0a0c10 100%);
        color: var(--text);
    }
    section[data-testid="stSidebar"] {
        background: rgba(18,22,31,.92);
        border-right: 1px solid var(--line);
    }
    .block-container {
        padding-top: 1.4rem;
        padding-bottom: 3rem;
        max-width: 1280px;
    }
    .hero {
        border: 1px solid var(--line);
        background: linear-gradient(135deg, rgba(25,31,43,.92), rgba(18,22,31,.72));
        border-radius: 8px;
        padding: 28px;
        margin-bottom: 18px;
    }
    .hero h1 {
        margin: 0;
        font-size: clamp(2rem, 5vw, 4.4rem);
        line-height: .95;
        letter-spacing: 0;
    }
    .hero p {
        color: var(--muted);
        font-size: 1.05rem;
        max-width: 760px;
        margin: 12px 0 0 0;
    }
    .section-title {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 12px;
        margin: 20px 0 12px 0;
    }
    .section-title h2 {
        margin: 0;
        font-size: 1.35rem;
        letter-spacing: 0;
    }
    .movie-card {
        border: 1px solid var(--line);
        background: rgba(18,22,31,.82);
        border-radius: 8px;
        padding: 10px;
        min-height: 100%;
    }
    .poster {
        width: 100%;
        aspect-ratio: 2 / 3;
        border-radius: 6px;
        overflow: hidden;
        background: #090b10;
        border: 1px solid rgba(255,255,255,.08);
    }
    .poster img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        display: block;
    }
    .movie-title {
        min-height: 42px;
        margin-top: 10px;
        color: var(--text);
        font-weight: 700;
        line-height: 1.25;
        overflow-wrap: anywhere;
    }
    .meta-row {
        display: flex;
        justify-content: space-between;
        gap: 8px;
        color: var(--muted);
        font-size: .86rem;
        margin: 7px 0 9px 0;
    }
    .badge {
        display: inline-flex;
        align-items: center;
        border: 1px solid rgba(246,196,83,.35);
        background: rgba(246,196,83,.12);
        color: #ffe39a;
        border-radius: 999px;
        padding: 3px 8px;
        font-weight: 700;
        font-size: .82rem;
    }
    .suggestion {
        border: 1px solid var(--line);
        background: rgba(18,22,31,.72);
        padding: 10px 12px;
        border-radius: 8px;
        margin-bottom: 8px;
    }
    div.stButton > button {
        border-radius: 6px !important;
        min-height: 38px;
        border: 1px solid rgba(255,255,255,.12) !important;
        background: rgba(255,255,255,.05) !important;
    }
    div.stButton > button:hover {
        border-color: rgba(246,196,83,.55) !important;
        color: #ffe39a !important;
    }
    div[data-testid="stMetric"] {
        border: 1px solid var(--line);
        background: rgba(18,22,31,.72);
        border-radius: 8px;
        padding: 12px;
    }
    hr { border-color: var(--line); }
    </style>
    """,
    unsafe_allow_html=True,
)


def init_session_state() -> None:
    defaults = {
        "token": None,
        "user": None,
        "page": "home",
        "last_error": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


init_session_state()


def parse_validation_errors(response: requests.Response) -> dict[str, str]:
    try:
        data = response.json()
        if response.status_code != 422 or "detail" not in data:
            return {}

        errors = {}
        for item in data["detail"]:
            loc = item.get("loc", [])
            field = str(loc[-1]) if loc else "form"
            errors[field] = item.get("msg", "Invalid value")
        return errors
    except (ValueError, KeyError, TypeError):
        return {}


def validate_registration(username: str, email: str, password: str) -> dict[str, str]:
    errors = {}
    if len(username.strip()) < 3:
        errors["username"] = "Username must be at least 3 characters."
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email.strip()):
        errors["email"] = "Please enter a valid email address."
    if len(password) < 8:
        errors["password"] = "Password must be at least 8 characters."
    return errors


def make_request(method: str, endpoint: str, show_error: bool = True, **kwargs) -> Optional[Any]:
    try:
        headers = kwargs.pop("headers", {})
        if st.session_state.token:
            headers["Authorization"] = f"Bearer {st.session_state.token}"
        kwargs["headers"] = headers
        kwargs.setdefault("timeout", 18)

        response = requests.request(method, f"{API_URL}{endpoint}", **kwargs)

        if response.status_code == 401:
            st.session_state.token = None
            st.session_state.user = None
            if show_error:
                st.warning("Session expired. Please sign in again.")
            return None

        if response.status_code >= 400:
            field_errors = parse_validation_errors(response)
            if show_error:
                if field_errors:
                    for message in field_errors.values():
                        st.error(message)
                else:
                    try:
                        detail = response.json().get("detail", response.text)
                    except ValueError:
                        detail = response.text
                    st.error(str(detail))
            return None

        if response.status_code == 204 or not response.content:
            return {}
        return response.json()
    except requests.exceptions.RequestException as exc:
        if show_error:
            st.error(f"Could not reach the API at {API_URL}. {exc}")
        return None


def get_trending_movies() -> list[dict]:
    return make_request("GET", "/api/movies/trending?time_window=week&page=1") or []


def search_movies(query: str) -> list[dict]:
    return make_request("GET", f"/api/movies/search?query={quote_plus(query)}&page=1") or []


def search_suggestions(query: str) -> list[dict]:
    if len(query.strip()) < 3:
        return []
    return make_request("GET", f"/api/movies/search/suggest?query={quote_plus(query.strip())}") or []


def get_movie_details(movie_id: int) -> Optional[dict]:
    return make_request("GET", f"/api/movies/{movie_id}")


def get_movie_recommendations(movie_id: int) -> list[dict]:
    return make_request("GET", f"/api/recommendations/{movie_id}") or []


def get_personalized_recommendations() -> list[dict]:
    return make_request("GET", "/api/recommendations/me/personalized?limit=12", show_error=False) or []


def add_to_watchlist(movie_id: int) -> Optional[dict]:
    return make_request("POST", "/api/activity/watchlist", json={"movie_id": movie_id})


def add_to_vault(movie_id: int) -> Optional[dict]:
    return make_request("POST", "/api/activity/favorites", json={"movie_id": movie_id})


def remove_from_vault(movie_id: int) -> Optional[dict]:
    return make_request("DELETE", f"/api/activity/favorites/{movie_id}")


def mark_watched(movie_id: int) -> Optional[dict]:
    return make_request("POST", "/api/activity/watched", json={"movie_id": movie_id})


def rate_movie(movie_id: int, rating: str) -> Optional[dict]:
    return make_request("POST", "/api/activity/rate", json={"movie_id": movie_id, "rating": rating})


def add_review(movie_id: int, review_text: str, rating: str) -> Optional[dict]:
    return make_request(
        "POST",
        "/api/activity/review",
        json={"movie_id": movie_id, "review_text": review_text, "rating": rating},
    )


def get_vault() -> list[dict]:
    return make_request("GET", "/api/activity/vault", show_error=False) or []


def get_profile_movies(kind: str) -> list[dict]:
    return make_request("GET", f"/api/activity/{kind}", show_error=False) or []


def register_user(username: str, email: str, password: str, full_name: str):
    errors = validate_registration(username, email, password)
    if errors:
        return None, errors

    result = make_request(
        "POST",
        "/api/users/register",
        show_error=False,
        json={
            "username": username.strip(),
            "email": email.strip(),
            "password": password,
            "full_name": full_name.strip(),
        },
    )
    if result and "access_token" in result:
        st.session_state.token = result["access_token"]
        st.session_state.user = result["user"]
        return result, {}
    return None, {"form": "Registration failed. Check that HBase is healthy and try again."}


def login_user(email: str, password: str) -> Optional[dict]:
    result = make_request("POST", "/api/users/login", json={"email": email, "password": password})
    if result and "access_token" in result:
        st.session_state.token = result["access_token"]
        st.session_state.user = result["user"]
    return result


def resolve_poster_url(poster_path: Optional[str]) -> str:
    if not poster_path or not isinstance(poster_path, str):
        return PLACEHOLDER_POSTER
    poster_path = poster_path.strip()
    if poster_path.startswith(("http://", "https://")):
        return poster_path
    return f"https://image.tmdb.org/t/p/w500{poster_path if poster_path.startswith('/') else '/' + poster_path}"


def page_header(title: str, subtitle: str) -> None:
    st.markdown(
        f"""
        <div class="hero">
            <h1>{title}</h1>
            <p>{subtitle}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def section_title(title: str, aside: str = "") -> None:
    st.markdown(
        f"""<div class="section-title"><h2>{title}</h2><span>{aside}</span></div>""",
        unsafe_allow_html=True,
    )


def movie_card(movie: dict, key_prefix: str, show_actions: bool = True) -> None:
    movie_id = int(movie.get("id") or movie.get("movie_id"))
    title = movie.get("title") or f"Movie {movie_id}"
    year = (movie.get("release_date") or "")[:4] or "TBA"
    rating = float(movie.get("vote_average") or movie.get("score") or 0)

    st.markdown('<div class="movie-card">', unsafe_allow_html=True)
    st.markdown(
        f'<div class="poster"><img src="{resolve_poster_url(movie.get("poster_path"))}" alt="{title} poster"></div>',
        unsafe_allow_html=True,
    )
    st.markdown(f'<div class="movie-title">{title}</div>', unsafe_allow_html=True)
    st.markdown(
        f'<div class="meta-row"><span>{year}</span><span class="badge">{rating:.1f}</span></div>',
        unsafe_allow_html=True,
    )
    if movie.get("reason"):
        st.caption(movie["reason"])

    if st.button("Details", key=f"{key_prefix}_details_{movie_id}", use_container_width=True):
        st.session_state.page = f"movie_{movie_id}"
        st.rerun()

    if show_actions and st.session_state.token:
        c1, c2, c3 = st.columns(3)
        with c1:
            if st.button("Vault", key=f"{key_prefix}_vault_{movie_id}", use_container_width=True):
                if add_to_vault(movie_id):
                    st.toast("Saved to vault")
        with c2:
            if st.button("List", key=f"{key_prefix}_list_{movie_id}", use_container_width=True):
                if add_to_watchlist(movie_id):
                    st.toast("Added to watchlist")
        with c3:
            if st.button("Seen", key=f"{key_prefix}_seen_{movie_id}", use_container_width=True):
                if mark_watched(movie_id):
                    st.toast("Marked as watched")
    st.markdown("</div>", unsafe_allow_html=True)


def movie_grid(movies: list[dict], key_prefix: str, columns: int = 4, show_actions: bool = True) -> None:
    if not movies:
        st.info("No movies to show yet.")
        return

    cols = st.columns(columns)
    for idx, movie in enumerate(movies):
        with cols[idx % columns]:
            movie_card(movie, f"{key_prefix}_{idx}", show_actions=show_actions)


def display_auth_sidebar() -> None:
    with st.sidebar:
        st.title("CineVault")
        st.caption("Track, save, and discover films.")
        st.divider()

        if not st.session_state.token:
            auth_tab, register_tab = st.tabs(["Sign in", "Register"])
            with auth_tab:
                email = st.text_input("Email", key="login_email")
                password = st.text_input("Password", type="password", key="login_password")
                if st.button("Sign in", use_container_width=True):
                    if login_user(email, password):
                        st.rerun()
            with register_tab:
                username = st.text_input("Username", key="reg_username")
                email = st.text_input("Email", key="reg_email")
                password = st.text_input("Password", type="password", key="reg_password")
                full_name = st.text_input("Full name", key="reg_fullname")
                if st.button("Create account", use_container_width=True):
                    result, errors = register_user(username, email, password, full_name)
                    if result:
                        st.rerun()
                    else:
                        for message in errors.values():
                            st.error(message)
        else:
            user = st.session_state.user
            st.success(f"Signed in as {user['username']}")
            if st.button("Sign out", use_container_width=True):
                st.session_state.token = None
                st.session_state.user = None
                st.session_state.page = "home"
                st.rerun()

        st.divider()
        nav_items = [("home", "Home"), ("search", "Search")]
        if st.session_state.token:
            nav_items.extend([("vault", "Vault"), ("profile", "Profile")])

        for page, label in nav_items:
            if st.button(label, use_container_width=True, type="primary" if st.session_state.page == page else "secondary"):
                st.session_state.page = page
                st.rerun()

        st.divider()
        health = make_request("GET", "/health", show_error=False)
        if health:
            status = "online" if health.get("hbase_connected") else "database offline"
            st.caption(f"API {health.get('status')} - HBase {status}")
        else:
            st.caption("API offline")


def home_page() -> None:
    page_header(
        "CineVault",
        "A focused movie dashboard for tracking your watchlist, vault, watched films, and personal recommendations.",
    )

    if st.session_state.token:
        section_title("Recommended for You", "Based on your watched and liked movies")
        with st.spinner("Building your recommendations..."):
            recs = get_personalized_recommendations()
        if recs:
            movie_grid(recs[:8], "personal", show_actions=True)
        else:
            st.info("Save, rate, or watch a few movies to unlock personalized recommendations.")

    section_title("Trending This Week")
    with st.spinner("Loading trending movies..."):
        movie_grid(get_trending_movies()[:12], "trend", show_actions=True)


def search_page() -> None:
    page_header("Search", "Find films, open details, and add them directly to your vault or watchlist.")
    query = st.text_input("Movie title", placeholder="Type at least 3 characters")

    if query and len(query.strip()) >= 3:
        suggestions = search_suggestions(query)
        if suggestions:
            section_title("Suggestions")
            for movie in suggestions[:6]:
                year = (movie.get("release_date") or "")[:4] or "TBA"
                with st.container():
                    st.markdown(
                        f'<div class="suggestion"><strong>{movie["title"]}</strong> <span style="color:#aab4c4;">{year}</span></div>',
                        unsafe_allow_html=True,
                    )
                    if st.button("Open", key=f"suggest_{movie['id']}", use_container_width=True):
                        st.session_state.page = f"movie_{movie['id']}"
                        st.rerun()

        section_title("Results")
        with st.spinner("Searching..."):
            movie_grid(search_movies(query.strip())[:16], "search", show_actions=True)
    elif query:
        st.info("Keep typing to search.")


def movie_detail_page(movie_id: int) -> None:
    with st.spinner("Loading movie details..."):
        movie = get_movie_details(movie_id)

    if not movie:
        st.error("Could not load this movie.")
        return

    title = movie.get("title") or f"Movie {movie_id}"
    col1, col2 = st.columns([1, 2.1])
    with col1:
        st.image(resolve_poster_url(movie.get("poster_path")), use_column_width=True)
    with col2:
        st.title(title)
        st.caption(" / ".join(filter(None, [(movie.get("release_date") or "")[:4], ", ".join(movie.get("genres") or [])])))
        st.metric("TMDB rating", f"{float(movie.get('vote_average') or 0):.1f}/10")
        if movie.get("runtime"):
            st.write(f"Runtime: {movie['runtime']} minutes")
        st.write(movie.get("overview") or "No overview available.")

        if st.session_state.token:
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("Save to Vault", use_container_width=True):
                    if add_to_vault(movie_id):
                        st.success("Saved to your vault.")
            with c2:
                if st.button("Add to Watchlist", use_container_width=True):
                    if add_to_watchlist(movie_id):
                        st.success("Added to your watchlist.")
            with c3:
                if st.button("Mark Watched", use_container_width=True):
                    if mark_watched(movie_id):
                        st.success("Added to watched movies.")

            rating = st.select_slider("Your rating", options=["1", "2", "3", "4", "5"], key=f"rate_{movie_id}")
            if st.button("Submit Rating", use_container_width=True):
                if rate_movie(movie_id, rating):
                    st.success("Rating saved.")

            review = st.text_area("Review", height=110)
            review_rating = st.select_slider("Review rating", options=["1", "2", "3", "4", "5"], key=f"review_{movie_id}")
            if st.button("Publish Review", use_container_width=True):
                if review.strip() and add_review(movie_id, review.strip(), review_rating):
                    st.success("Review saved.")
        else:
            st.info("Sign in to save, rate, and review movies.")

    section_title("More Like This")
    if st.session_state.token:
        with st.spinner("Finding recommendations..."):
            movie_grid(get_movie_recommendations(movie_id)[:8], f"movie_recs_{movie_id}", show_actions=True)
    else:
        st.info("Sign in to see recommendations.")


def vault_page() -> None:
    if not st.session_state.token:
        st.error("Please sign in to view your vault.")
        return

    page_header("Vault", "Your saved favorites from HBase.")
    movies = get_vault()
    section_title("Saved Movies", f"{len(movies)} total")
    if not movies:
        st.info("Your vault is empty.")
        return

    cols = st.columns(4)
    for idx, movie in enumerate(movies):
        with cols[idx % 4]:
            movie_card(movie, f"vault_{idx}", show_actions=False)
            if st.button("Remove", key=f"remove_{movie['id']}_{idx}", use_container_width=True):
                if remove_from_vault(int(movie["id"])):
                    st.rerun()


def profile_page() -> None:
    if not st.session_state.token:
        st.error("Please sign in to view your profile.")
        return

    user = st.session_state.user
    page_header("Profile", f"{user['username']} - {user['email']}")
    c1, c2 = st.columns(2)
    c1.metric("User ID", user["user_id"])
    c2.metric("Account", user.get("full_name") or user["username"])

    watch_tab, watched_tab, activity_tab, rec_tab = st.tabs(["Watchlist", "Watched", "Activity", "Recommendations"])
    with watch_tab:
        movies = get_profile_movies("watchlist")
        section_title("Watchlist", f"{len(movies)} total")
        movie_grid(movies, "profile_watchlist", show_actions=True)
    with watched_tab:
        movies = get_profile_movies("watched")
        section_title("Watched Movies", f"{len(movies)} total")
        movie_grid(movies, "profile_watched", show_actions=True)
    with activity_tab:
        history = make_request("GET", "/api/activity/history", show_error=False) or []
        if history:
            st.dataframe(history, use_container_width=True)
        else:
            st.info("No activity yet.")
    with rec_tab:
        recs = get_personalized_recommendations()
        section_title("Personal Recommendations", f"{len(recs)} picks")
        movie_grid(recs, "profile_recs", show_actions=True)


def main() -> None:
    display_auth_sidebar()

    page = st.session_state.page
    if page == "home":
        home_page()
    elif page == "search":
        search_page()
    elif page == "vault":
        vault_page()
    elif page == "profile":
        profile_page()
    elif page.startswith("movie_"):
        movie_detail_page(int(page.split("_", 1)[1]))
    else:
        st.session_state.page = "home"
        home_page()


if __name__ == "__main__":
    main()
