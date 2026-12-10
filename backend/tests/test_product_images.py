import pytest
from pydantic import ValidationError

from app.models import Product

BASE = {"id": "x", "name": "X", "brand": "B", "category": "serum"}


@pytest.mark.parametrize("url", [None, "https://example.com/a.jpg", "/products/x.jpg"])
def test_image_url_accepted(url):
    assert Product(**BASE, image_url=url).image_url == url


@pytest.mark.parametrize("url", ["javascript:alert(1)", "http://example.com/a.jpg", "a.jpg"])
def test_image_url_rejected(url):
    with pytest.raises(ValidationError):
        Product(**BASE, image_url=url)
