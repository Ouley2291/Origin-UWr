import pytest

from origin_uwr.ui.icons import ICONS_DIR, load_icon


@pytest.mark.parametrize("name", [path.stem for path in ICONS_DIR.glob("*.svg")])
def test_icon_is_drawn_in_given_color(qapp, name):
    image = load_icon(name, "#ff0000").pixmap(96, 96).toImage()

    center = image.pixelColor(image.width() // 2, image.height() // 2)
    assert center.name() == "#ff0000"
    assert image.pixelColor(0, 0).alpha() == 0
