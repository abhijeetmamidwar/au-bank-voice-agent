from fastapi.testclient import TestClient

from aureka.console.server import create_app
from aureka.evalset.world import World


def test_pages_and_css_are_served(tmp_path):
    c = TestClient(create_app("http://nowhere:1"))
    for path in ("/", "/team", "/phone", "/common.css"):
        assert c.get(path).status_code == 200
    assert c.get("/nope").status_code == 404
