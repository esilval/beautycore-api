"""AWS Lambda entry point (API Gateway HTTP / Function URL)."""

from mangum import Mangum

from src.app import create_app

app = create_app()
handler = Mangum(app, lifespan="off")
