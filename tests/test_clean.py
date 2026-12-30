import pytest

import simplutils
from simplutils import ToolError, clean
from simplutils.cli import main


def test_normal_tidies_without_changing_words():
    assert clean("  Hello\u200b   world\u00a0!  \r\n\r\n\r\n\r\nBye\x00 ") == "Hello world !\n\nBye"
    assert clean("def f():\n    return  1") == "def f():\n    return 1"  # indentation kept


def test_normal_keeps_indic_joiners():
    text = "क्\u200dष தமிழ்"
    assert clean(text) == text


@pytest.mark.parametrize("name,value", [
    ("email", "asha@example.com"),
    ("phone", "+91 98765 43210"),
    ("card", "4111 1111 1111 1111"),
    ("cardnumber", "4111-1111-1111-1111"),
    ("ip", "192.168.1.10"),
    ("url", "https://example.com/a?b=1"),
])
def test_remove_each_kind(name, value):
    assert clean(f"before {value} after", remove=name) == "before after"


def test_remove_only_what_was_asked():
    text = "a@b.com or +91 98765 43210"
    assert clean(text, remove="email") == "or +91 98765 43210"
    assert clean(text, remove=["email", "phone"]) == "or"


def test_labels_and_replace_with():
    assert clean("mail a@b.com.", remove="email", labels=True) == "mail [EMAIL]."
    assert clean("mail a@b.com", remove="email", replace_with="<x>") == "mail <x>"


def test_labels_survive_other_removals():
    out = clean("Hi! a@b.com, 42.", remove="email,number,punctuation", labels=True, lowercase=True)
    assert out == "hi [EMAIL] [NUMBER]"


def test_pii_and_secrets_groups():
    text = "a@b.com key AKIAIOSFODNN7EXAMPLE password: hunter22"
    assert clean(text, remove="secrets", labels=True) == "a@b.com key [AWS-KEY] password: [PASSWORD]"
    assert "@" not in clean(text, remove="pii")


def test_words_whole_and_case_insensitive():
    assert clean("Draft: the draft drafting  Top Secret.", words="draft,top secret") == ": the drafting."
    assert clean("C++ rocks", words=["c++"]) == "rocks"


def test_words_respect_combining_marks():
    assert clean("கடல் கட", words="கட") == "கடல்"


def test_punctuation_space_before_is_closed():
    assert clean("Call 98765 43210, please", remove="phone") == "Call, please"


def test_emoji():
    assert clean("ok 👍🏽 done 👨‍👩‍👧 🇮🇳", remove="emoji") == "ok done"


def test_none_preset_keeps_layout():
    assert clean("a    b\n\n\n\nx@y.com  c", preset="none") == "a    b\n\n\n\nx@y.com  c"
    assert clean("a    b x@y.com", preset="none", remove="email") == "a    b"


def test_rag_unwraps_and_dehyphenates():
    text = ("Retrieval augmented generation works best when the docu-\nment text is clean and\n"
            "flows as real sentences.\n\n- first item\n- second item\n\nstate-of-\nthe-art")
    assert clean(text, preset="rag") == (
        "Retrieval augmented generation works best when the document text is clean and "
        "flows as real sentences.\n\n- first item\n- second item\n\nstate-of-the-art")


def test_rag_keeps_headings_and_tables_on_their_own_lines():
    text = "# A heading that is definitely longer than forty characters\nbody\n| a | b |\n| 1 | 2 |"
    assert clean(text, preset="rag") == text


def test_rag_pdf_pages():
    pages = [f"--- page {i} ---\nACME Annual Report\nUnique intro {w}.\nLine two {w}.\nLine three {w}.\n"
             f"Line four {w}.\nPage {i} of 3" for i, w in enumerate(["alpha", "beta", "gamma"], 1)]
    out = clean("\n\n".join(pages), preset="rag")
    assert "ACME" not in out and "Page" not in out and "---" not in out
    assert "Unique intro beta." in out and "Line four gamma." in out


def test_rag_html():
    text = "<html><head><title>t</title></head><body><script>x()</script><p>Fish &amp; chips</p><br>ok</body></html>"
    assert clean(text, preset="rag") == "Fish & chips\n\nok"


def test_rag_leaves_non_html_angle_brackets():
    text = "if a < b and c > d use List<String>"
    assert clean(text, preset="rag") == text


def test_rag_skip_steps():
    text = "He said “hi”"
    assert clean(text, preset="rag") == 'He said "hi"'
    assert clean(text, preset="rag", skip="quotes") == text


def test_code_blocks_keep_layout_but_lose_secrets():
    text = "Intro\n\n```py\nif x:\n    y  =  'a@b.com'\n```"
    assert clean(text, preset="rag", remove="email", lowercase=True) == "intro\n\n```py\nif x:\n    y  =  ''\n```"


def test_markdown():
    text = "# Title\n**bold** and [link](http://x.y) my_var_name `code`"
    assert clean(text, remove="markdown") == "Title\nbold and link my_var_name code"


def test_dedupe_and_one_line():
    assert clean("Hi there\n\nhi  there\n\nbye\nbye", dedupe=True) == "Hi there\n\nbye"
    assert clean("a\n\nb", one_line=True) == "a b"


def test_empty_and_errors():
    assert clean("") == ""
    assert clean("   ", preset="rag") == ""
    for bad in (dict(remove="nope"), dict(skip="nope"), dict(preset="nope")):
        with pytest.raises(ToolError):
            clean("x", **bad)


def test_registry_and_cli(capsys):
    assert simplutils.TOOLS["clean"].run("a  a@b.com", remove="email") == "a"
    assert main(["clean", "hi a@b.com", "--remove", "email", "--labels"]) == 0
    assert capsys.readouterr().out.strip() == "hi [EMAIL]"
    assert main(["clean", "x", "--remove", "nope"]) == 1
