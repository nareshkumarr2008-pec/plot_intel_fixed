import _targets  # noqa: F401
from services.tamil import to_english_name


def test_to_english_name_initials():
    assert to_english_name("ச. குமார்") == "S. Kumaar"
    assert to_english_name("சி. ராமசாமி") == "C. Raamachaami"
    assert to_english_name("சீ. முருகன்") == "C. Murukan"
    assert to_english_name("க. செல்வம்") == "K. Chelvam"
