import argparse
import sys
from datetime import date
from pathlib import Path

from .corpus import build
from .fetch import ACTS, fetch
from .search import connect, history, search

RAW, DB, MODELS = Path("data/raw"), Path("data/stichtag.db"), Path("data/models")
RAW_EN, DB_EN = Path("data/raw-en"), Path("data/stichtag-en.db")


def show(row) -> None:
    paragraph = f" Abs. {row['paragraph']}" if row["paragraph"] else ""
    print(f"\n{row['act']} Art. {row['article']}{paragraph} - {row['title']}")
    print(f"  Fassung {row['valid_from']} bis {row['valid_to'] or 'offen'} ({row['source']})")
    print(f"  {row['text'][:400]}")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(prog="stichtag")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("fetch", help="download all law versions")
    sub.add_parser("build", help="build the searchable timeline")
    s = sub.add_parser("search", help="search the law as of a date")
    s.add_argument("query")
    s.add_argument("--on", type=date.fromisoformat, default=date.today(), help="YYYY-MM-DD")
    s.add_argument("--act", choices=ACTS.values())
    h = sub.add_parser("history", help="show every version of one paragraph")
    h.add_argument("act", choices=ACTS.values())
    h.add_argument("article")
    h.add_argument("paragraph", nargs="?", default="")
    w = sub.add_parser("serve", help="open the web app on this computer")
    w.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.command == "fetch":
        for raw, language in ((RAW, "deu"), (RAW_EN, "eng")):
            failed = fetch(raw, language)
            for celex, reason in failed.items():
                print(f"missing {celex}: {reason}")
            print(f"{language} done, {len(failed)} versions missing")
    elif args.command == "build":
        for raw, db in ((RAW, DB), (RAW_EN, DB_EN)):
            count, missing = build(raw, db)
            print(f"{db}: {count} paragraph versions, {len(missing)} law versions without text: {' '.join(missing)}")
    elif args.command == "serve":
        import uvicorn
        from .web import create_app
        uvicorn.run(create_app(DB, MODELS, DB_EN), port=args.port)
    else:
        con = connect(DB)
        if args.command == "history":
            rows = history(con, args.act, args.article, args.paragraph)
        elif MODELS.exists():
            from .rank import Ranker
            rows = Ranker(con, MODELS).search(args.query, args.on, args.act)
        else:
            print("No trained models in data/models, using keyword search.")
            rows = search(con, args.query, args.on, args.act)
        for row in rows:
            show(row)
        if not rows:
            print("Keine Fassung gefunden.")
