from services.api.app import create_app
from shared.broker import build_producer

app = create_app(build_producer())
