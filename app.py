import config
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=config.FLASK_DEBUG)
