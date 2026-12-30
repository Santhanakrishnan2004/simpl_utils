"""The extra options on the existing tools."""
import io
import json
import uuid
import zipfile

import pytest

import simplutils as eu
from simplutils import ToolError, interactive
from simplutils.cli import main


def test_encoding_options():
    assert eu.b64_encode("hello", no_padding=True) == "aGVsbG8"
    assert eu.b64_encode("hello", wrap=4) == "aGVs\nbG8="
    assert eu.url_encode("a/b c", safe="/") == "a/b%20c"
    assert eu.hex_encode("hi", upper=True, sep=":") == "68:69"
    assert eu.hex_decode("0x68, 0x69") == eu.hex_decode("68:69") == "hi"
    assert eu.html_escape("é<", ascii_only=True) == "&#233;&lt;"


def test_hash_options():
    digest = eu.hash_text("abc")
    assert eu.hash_text("abc", verify=digest.upper()) == "match"
    assert eu.hash_text("abd", verify=digest) == "no match"
    assert eu.hash_text("abc", upper=True) == digest.upper()
    signature = eu.hmac_text("abc", key="k", encoding="base64")
    assert eu.hmac_text("abc", key="k", encoding="base64", verify=signature) == "match"
    assert len(eu.hash_text("abc", algo="sha3_256")) == 64


def test_json_lines_and_convert_options():
    assert eu.json_minify('[{"b":2,"a":1}]', sort_keys=True, to_lines=True) == '{"a":1,"b":2}'
    assert eu.json_minify('{"a":1}\n\n{"a":2}', from_lines=True) == '[{"a":1},{"a":2}]'
    assert eu.json_to_csv('[{"a":1,"b":2}]', delimiter="tab", columns="b,a", no_header=True) == "2\t1"
    assert eu.csv_to_json("a,b\n1,2\n3,4", lines=True, columns="b") == '{"b": "2"}\n{"b": "4"}'
    with pytest.raises(ToolError):
        eu.csv_to_json("a,b\n1,2", columns="z")
    pytest.importorskip("yaml")
    assert eu.yaml_to_json("b: 2\na: 1", minify=True, sort_keys=True) == '{"a":1,"b":2}'
    assert "👍" in eu.json_to_yaml('{"a":"👍"}')


def test_generator_options():
    first, second = (uuid.UUID(x) for x in eu.uuid_gen(2, version="7").splitlines())
    assert first.version == 7 and first.variant == uuid.RFC_4122
    assert first.int >> 80 <= second.int >> 80
    assert len(eu.uuid_gen(no_hyphens=True)) == 32
    words = eu.password(12, count=20, no_ambiguous=True, require_all=True).splitlines()
    assert len(words) == 20
    for word in words:
        assert not set(word) & set("lI1O0|")
        assert any(c.isdigit() for c in word) and any(c.isupper() for c in word)


def test_time_zones_and_formats():
    assert eu.ts_to_date("0", tz="+05:30") == "1970-01-01T05:30:00+05:30"
    assert eu.ts_to_date("0", fmt="%Y/%m/%d") == "1970/01/01"
    assert eu.date_to_ts("1970-01-01 05:30", tz="+0530").startswith("seconds: 0")
    assert eu.now(fmt="%Y").isdigit()
    with pytest.raises(ToolError):
        eu.now(tz="Mars/Base")


def test_regex_options():
    assert eu.regex_test("a1 b22", pattern=r"\d+", show="matches") == "1\n22"
    assert json.loads(eu.regex_test("a1", pattern=r"(\d)", show="json"))[0]["groups"] == ["1"]
    assert "1 more" in eu.regex_test("11", pattern="1", limit=1)
    assert eu.regex_replace("aaa", pattern="a", replacement="b", count=2) == "bba"


def test_text_options():
    assert eu.case_convert("Hello World\nFoo Bar", "dot", lines=True) == "hello.world\nfoo.bar"
    assert eu.case_convert("hello_world", "sentence") == "Hello world"
    assert eu.slugify("The quick brown fox", separator="_", max_length=12) == "the_quick"
    assert eu.slugify("தமிழ் மொழி!", keep_unicode=True) == "தமிழ்-மொழி"
    out = eu.count("Hi there. Hi!", detailed=True, top=1)
    assert "sentences: 2" in out and "unique words: 2" in out and "  hi: 2" in out


def test_diff_options():
    assert eu.text_diff([b"A\n\nb\n", b"a\nb\n"], ignore_case=True, ignore_blank_lines=True) == "No differences."
    assert eu.text_diff([b"a\n", b"b\n"], summary=True) == "added: 1\nremoved: 1"
    a, b = b'{"l":[{"x":1},2],"t":1}', b'{"l":[2,{"x":1}],"t":2}'
    assert eu.json_diff([a, b], ignore="t", ignore_order=True) == "No differences."
    assert eu.json_diff([b"[1,1,2]", b"[2,1]"], ignore_order=True) == "- [1]: 1"
    assert eu.json_diff([a, b], summary=True).endswith("changed: 3")


def test_jwt_signature():
    head = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0"
    import base64
    import hashlib
    import hmac
    sig = base64.urlsafe_b64encode(hmac.new(b"k", head.encode(), hashlib.sha256).digest()).decode().rstrip("=")
    assert json.loads(eu.jwt_decode(f"{head}.{sig}", key="k"))["signature_valid"] is True
    assert json.loads(eu.jwt_decode(f"{head}.{sig}", key="x"))["signature_valid"] is False


def test_pii_options():
    assert eu.pii_redact("a@b.com", replace_with="X") == "X"
    assert json.loads(eu.pii_scan("hi a@b.com", as_json=True)) == [{"type": "email", "start": 3, "end": 10}]
    assert "line 3 " in eu.pii_scan("x\ny\na@b.com")


def test_image_options():
    Image = pytest.importorskip("PIL.Image")
    buf = io.BytesIO()
    Image.new("RGB", (40, 20), (200, 10, 10)).save(buf, "PNG")
    png = buf.getvalue()

    def opened(result):
        return Image.open(io.BytesIO(result.data))

    turned = opened(eu.image_convert(png, rotate=90, grayscale=True, flip="horizontal"))
    assert turned.size == (20, 40) and turned.mode == "L"
    assert opened(eu.image_resize(png, width=400, no_upscale=True)).size == (40, 20)
    assert opened(eu.image_compress(png, max_height=10)).size == (20, 10)
    assert eu.image_to_pdf([png], page_size="a4").data.startswith(b"%PDF")


def test_pdf_options():
    pypdf = pytest.importorskip("pypdf")
    writer = pypdf.PdfWriter()
    for _ in range(5):
        writer.add_blank_page(100, 200)
    buf = io.BytesIO()
    writer.write(buf)
    pdf = buf.getvalue()
    parts = zipfile.ZipFile(io.BytesIO(eu.pdf_split(pdf, every=2).data))
    assert parts.namelist() == ["part_01.pdf", "part_02.pdf", "part_03.pdf"]
    out = pypdf.PdfReader(io.BytesIO(eu.pdf_extract(pdf, pages="1", rotate=90).data))
    assert out.pages[0].rotation == 90
    assert "--- page" not in eu.pdf_text(pdf, no_markers=True)


def test_qr_options():
    pytest.importorskip("segno")
    assert b"#ff0000" in eu.qr_generate("x", kind="svg", dark="#ff0000").data or \
        b"red" in eu.qr_generate("x", kind="svg", dark="#ff0000").data
    with pytest.raises(ToolError):
        eu.qr_generate("x", dark="nope")


def test_cli_int_choice_and_menu_more_options(tmp_path, capsys, monkeypatch):
    assert main(["uuid", "--version", "7", "--upper"]) == 0
    assert main(["hash", "abc", "--algo", "md5", "--upper"]) == 0
    assert "900150983CD24FB0" in capsys.readouterr().out
    answers = iter(["b64-encode", "hello", "n", "y", "y", "0", "", "", "q"])
    monkeypatch.setattr("builtins.input", lambda prompt="": next(answers))
    assert interactive.start() == 0
    assert "aGVsbG8\n" in capsys.readouterr().out
