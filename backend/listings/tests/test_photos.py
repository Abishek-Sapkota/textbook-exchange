from io import BytesIO

import pytest
from django.core.cache import cache
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageOps

from listings import photos, services, views

pytestmark = pytest.mark.django_db


def image_file(size=(40, 20), kind="JPEG", mode="RGB", **extra):
    output = BytesIO()
    Image.new(mode, size).save(output, kind, **extra)
    return SimpleUploadedFile("../me at home.jpg", output.getvalue())


def stored(listing):
    listing.refresh_from_db()
    with listing.photo.open() as file:
        image = Image.open(file)
        image.load()
    return image


@pytest.fixture(autouse=True)
def fresh_rate_limits():
    cache.clear()


@pytest.fixture
def patch(client_for, seller, listing, django_capture_on_commit_callbacks):
    def send(data, format="multipart", user=seller):
        with django_capture_on_commit_callbacks(execute=True):
            return client_for(user).patch(f"/api/listings/{listing.pk}/", data, format=format)

    return send


def test_create_with_and_without_a_photo(client_for, seller, book):
    body = {"book_id": book.pk, "condition": "good", "price_npr": 300}
    url = "/api/listings/"
    assert client_for(seller).post(url, body, format="json").data["photo"] is None
    response = client_for(seller).post(url, body | {"photo": image_file()}, format="multipart")
    assert response.status_code == 201
    path = response.data["photo"]
    assert path.startswith("/media/listings/") and "home" not in path
    assert client_for().get(url).data["results"][0]["photo"] == path


def test_photo_is_cleaned_turned_upright_and_shrunk(patch, listing):
    exif = Image.Exif()
    exif[0x0112] = 6  # Taken with the phone on its side.
    exif.get_ifd(0x8825)[1] = "N"  # GPS
    upload = image_file((3000, 1500), exif=exif, comment=b"secret", xmp=b"<x>secret</x>")
    assert patch({"photo": upload}).status_code == 200
    image = stored(listing)
    assert (image.format, image.size) == ("JPEG", (600, 1200))
    assert not image.getexif()
    assert not {"exif", "xmp", "comment"} & image.info.keys()


@pytest.mark.parametrize(
    ("kind", "mode"),
    [("PNG", "RGBA"), ("PNG", "P"), ("PNG", "L"), ("WEBP", "RGB"), ("JPEG", "CMYK")],
)
def test_other_formats(patch, listing, kind, mode):
    assert patch({"photo": image_file(kind=kind, mode=mode)}).status_code == 200
    assert stored(listing).format == "JPEG"


def test_bad_files_are_refused(patch, listing, monkeypatch):
    whole = image_file((400, 400)).read()
    svg = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    for content in (b"not a photo", svg, whole[: len(whole) // 2]):
        response = patch({"photo": SimpleUploadedFile("a.jpg", content)})
        assert response.status_code == 400
        assert "can't read" in str(response.data["photo"])
    assert patch({"photo": image_file(kind="GIF", mode="P")}).status_code == 400
    assert patch({"photo": "/etc/passwd"}, format="json").status_code == 400

    monkeypatch.setattr(photos, "MAX_JPEG_PIXELS", 100)
    assert "pixels" in str(patch({"photo": image_file()}).data["photo"])
    monkeypatch.setattr(photos, "MAX_BYTES", 10)
    assert "10 MB" in str(patch({"photo": image_file()}).data["photo"])
    listing.refresh_from_db()
    assert not listing.photo


def test_replacing_and_removing_deletes_the_old_file(patch, listing):
    patch({"photo": image_file()})
    listing.refresh_from_db()
    first = listing.photo.name
    patch({"photo": image_file()})
    listing.refresh_from_db()
    second = listing.photo.name
    assert not default_storage.exists(first)

    # Changing something else leaves the photo alone.
    assert patch({"price_npr": 100}, format="json").data["photo"] == f"/media/{second}"
    assert default_storage.exists(second)

    assert patch({"photo": None}, format="json").data["photo"] is None
    assert not default_storage.exists(second)


def test_a_refused_change_keeps_the_photo(patch, listing, buyer):
    patch({"photo": image_file()})
    assert patch({"photo": None}, format="json", user=buyer).status_code == 403
    services.reserve(listing.pk, buyer)
    assert patch({"photo": None}, format="json").status_code == 409
    listing.refresh_from_db()
    assert default_storage.exists(listing.photo.name)


def test_deleting_the_seller_deletes_the_file(
    patch, listing, seller, django_capture_on_commit_callbacks
):
    patch({"photo": image_file()})
    listing.refresh_from_db()
    with django_capture_on_commit_callbacks(execute=True):
        seller.delete()
    assert not default_storage.exists(listing.photo.name)


def test_moderator_can_remove_a_photo(
    patch, listing, client, admin_user, buyer, django_capture_on_commit_callbacks
):
    patch({"photo": image_file()})
    listing.refresh_from_db()
    name = listing.photo.name
    services.reserve(listing.pk, buyer)
    client.force_login(admin_user)
    data = {"action": "remove_photos", "_selected_action": [listing.pk]}
    with django_capture_on_commit_callbacks(execute=True):
        assert client.post("/admin/listings/listing/", data).status_code == 302
    listing.refresh_from_db()
    assert (bool(listing.photo), listing.status) == (False, "reserved")
    assert not default_storage.exists(name)


@pytest.mark.parametrize("orientation", range(1, 9))
def test_every_orientation_ends_up_the_right_way(patch, listing, orientation):
    # Red in the top left corner once upright. Undo the turn to get what the camera stored.
    image = Image.new("RGB", (80, 40), "white")
    image.paste("red", (0, 0, 20, 20))
    turn = photos.TURNS.get(orientation)
    undo = {
        Image.Transpose.ROTATE_90: Image.Transpose.ROTATE_270,
        Image.Transpose.ROTATE_270: Image.Transpose.ROTATE_90,
    }.get(turn, turn)
    exif = Image.Exif()
    exif[photos.ORIENTATION] = orientation
    output = BytesIO()
    (image if undo is None else image.transpose(undo)).save(output, "PNG", exif=exif)

    # Pillow's own reading of the file has to agree.
    assert ImageOps.exif_transpose(Image.open(output)).getpixel((5, 5)) == (255, 0, 0)
    assert patch({"photo": SimpleUploadedFile("a.png", output.getvalue())}).status_code == 200
    result = stored(listing)
    red, green, _ = result.getpixel((5, 5))
    assert result.size == (80, 40)
    assert red > 200 and green < 60


def test_broken_metadata_does_not_spoil_the_photo(patch, monkeypatch):
    def broken(self):
        raise TypeError("bad tag")

    monkeypatch.setattr(Image.Image, "getexif", broken)
    assert patch({"photo": image_file(kind="PNG")}).status_code == 200


def test_line_breaks_count_once(patch, listing):
    text = "a\n" * 500
    data = {"photo": image_file(), "description": text.replace("\n", "\r\n")[:-2]}
    assert patch(data).status_code == 200
    listing.refresh_from_db()
    assert listing.description == text[:-1]


def test_uploads_are_rate_limited_but_other_edits_are_not(patch, monkeypatch):
    monkeypatch.setattr(views.PhotoThrottle, "THROTTLE_RATES", {"photo": "1/hour"})
    assert patch({"photo": image_file()}).status_code == 200
    assert patch({"photo": image_file()}).status_code == 429
    assert patch({"price_npr": 5}, format="json").status_code == 200
