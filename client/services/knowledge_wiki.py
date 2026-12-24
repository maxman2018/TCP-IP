"""Read-only, session-gated wiki for the isolated local demonstration."""
import sqlite3

from flask import abort, redirect, render_template, request, url_for

from ..knowledge_article import article_sections
from ..knowledge_store import browse_catalog, get_entry, keyword_index, related_entries

CATEGORIES = {"tcpip": "TCP/IP 網路技術", "python": "Python 程式設計"}
PAGE_SIZE = 12
INDEX_PAGE = 30


def _filters():
    args = request.args
    if (set(args) - {"category", "q", "keyword", "view", "offset"}
            or any(len(args.getlist(k)) != 1 for k in args)):
        abort(400)
    category = args.get("category")
    query = args.get("q")
    keyword = args.get("keyword")
    view = args.get("view", "topics")
    raw_offset = args.get("offset", "0")
    if (category is not None and category not in CATEGORIES
            or view not in ("topics", "terms")
            or view == "terms" and (query is not None or keyword is not None)
            or not 1 <= len(raw_offset) <= 6 or not raw_offset.isascii()
            or not raw_offset.isdigit()):
        abort(400)
    return category, query, keyword, view, int(raw_offset)


def register_knowledge_wiki(app, path, authenticated):
    """Caller supplies trusted snapshot path and existing session check."""

    @app.get("/ui/knowledge")
    def knowledge_catalog():
        if not authenticated():
            return redirect(url_for("test_ui"))
        category, query, keyword, view, offset = _filters()
        size = INDEX_PAGE if view == "terms" else PAGE_SIZE
        try:
            if view == "terms":
                result = keyword_index(path, category=category, offset=offset, limit=size)
            else:
                result = browse_catalog(path, category=category, query=query,
                                        keyword=keyword, offset=offset, limit=size)
        except ValueError:
            abort(400)
        except (OSError, sqlite3.Error):
            abort(503)
        page_args = {"category": category, "q": query, "keyword": keyword, "view": view}
        previous = (url_for("knowledge_catalog", **page_args, offset=max(0, offset - size))
                    if offset else None)
        following = (url_for("knowledge_catalog", **page_args, offset=offset + size)
                     if offset + size < result["total"] else None)
        return render_template("knowledge_wiki.html", categories=CATEGORIES,
                               active_category=category, query=query, keyword=keyword,
                               view=view, result=result, previous=previous,
                               following=following, article=None)

    @app.get("/ui/knowledge/<ident>")
    def knowledge_article(ident):
        if not authenticated():
            return redirect(url_for("test_ui"))
        if request.args:
            abort(400)
        try:
            article = get_entry(path, ident)
            related = related_entries(path, ident) if article is not None else None
        except ValueError:
            abort(404)
        except (OSError, sqlite3.Error):
            abort(503)
        if article is None:
            abort(404)
        return render_template("knowledge_wiki.html", categories=CATEGORIES,
                               active_category=article["category"], article=article,
                               query=None, keyword=None, view="topics", related=related,
                               sections=article_sections(article["answer"]))
