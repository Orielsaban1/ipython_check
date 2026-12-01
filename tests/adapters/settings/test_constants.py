from exec_server.adapters.settings.constants import EXPECTED_VALUE_DESCRIPTION, FALSE_WORDS, TRUE_WORDS
from exec_server.settings import SETTING_VALUE_TYPES


def test_true_and_false_words_do_not_overlap():
    assert not TRUE_WORDS & FALSE_WORDS


def test_every_setting_type_has_an_error_description():
    assert set(SETTING_VALUE_TYPES.values()) <= set(EXPECTED_VALUE_DESCRIPTION)
