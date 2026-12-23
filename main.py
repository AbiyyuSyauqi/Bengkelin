import argparse
from pathlib import Path
from database.repository import Repository
from cli import build_services, demo, run, seed
from services.sample_data import populate

ROOT = Path(__file__).resolve().parent

def main():
    parser = argparse.ArgumentParser(description='Bengkelin | Manajemen Bengkel')
    parser.add_argument('--db', type=Path)
    parser.add_argument('--cli', action='store_true')
    parser.add_argument('--demo', action='store_true')
    parser.add_argument('--sample', action='store_true', help='Database simulasi terpisah')
    parser.add_argument('--demo-clock', action='store_true', help='Jam simulasi khusus database sample')
    args = parser.parse_args()
    if args.demo:
        demo()
        return
    if args.sample and args.db is not None:
        parser.error('--sample menggunakan database sample-v2.db terpisah; jangan gabungkan dengan --db')
    if args.demo_clock and (not args.sample or args.db is not None):
        parser.error('--demo-clock hanya untuk --sample tanpa --db')
    path = args.db or ROOT / 'data' / ('sample-v2.db' if args.sample else 'bengkelin.db')
    path.parent.mkdir(parents=True, exist_ok=True)
    repo = Repository(path)
    try:
        if args.sample:
            populate(repo, history=True)
        if args.cli:
            run(repo)
        else:
            from gui.app import BengkelApp
            BengkelApp(repo, path, demo_clock=args.demo_clock).mainloop()
    finally:
        repo.close()

if __name__ == '__main__':
    main()
