from dotenv import load_dotenv

from client_app.app import create_app


load_dotenv()
app = create_app()


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=app.config.get("DEBUG", False))