"""Run the local rehearsal backend with an explicit optional offline AI mode."""
import argparse
import os


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=18140)
    parser.add_argument('--disable-ai', action='store_true')
    args = parser.parse_args()
    if args.disable_ai:
        # Set in Python: PowerShell versions differ in their empty-env handling.
        os.environ['GROQ_API_KEY'] = ''
        os.environ['GROQ_MODEL'] = ''
    import uvicorn
    uvicorn.run('backend.app.main:app', host='127.0.0.1', port=args.port)


if __name__ == '__main__':
    main()
