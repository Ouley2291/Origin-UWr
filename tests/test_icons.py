import pytest

from origin_uwr.ui.icons import ICONS_DIR, load_icon


@pytest.mark.parametrize("name", [path.stem for path in ICONS_DIR.glob("*.svg")])
def test_icon_is_drawn_in_given_color(qapp, name):
    image = load_icon(name, "#ff0000").pixmap(96, 96).toImage()

    pixels = [
        image.pixelColor(x, y)
        for x in range(image.width())
        for y in range(image.height())
    ]
    assert {pixel.name() for pixel in pixels if pixel.alpha() == 255} == {"#ff0000"}
    assert image.pixelColor(0, 0).alpha() == 0
