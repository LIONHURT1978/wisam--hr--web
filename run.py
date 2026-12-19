from app import app
import extras  # noqa: F401 - registers the additional HR API routes

if __name__ == "__main__":
    import os
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))
