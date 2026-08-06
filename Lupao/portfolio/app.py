import subprocess
import os

def main():
    """Start the Node.js server for the portfolio Space.
    This thin wrapper satisfies Hugging Face Spaces' requirement for an
    application file while delegating actual request handling to the
    existing Express server located at `server/index.js`.
    """
    cwd = os.path.abspath(os.path.dirname(__file__))
    # Run the server; this will block until the process exits.
    subprocess.run(["node", "server/index.js"], cwd=cwd, check=True)

if __name__ == "__main__":
    main()
