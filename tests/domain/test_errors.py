import inspect

import pytest

from exec_server.domain import errors

ALL_DOMAIN_ERRORS = [cls for _, cls in inspect.getmembers(errors, inspect.isclass) if issubclass(cls, Exception)]


@pytest.mark.parametrize("error_class", ALL_DOMAIN_ERRORS, ids=lambda cls: cls.__name__)
def test_every_domain_error_shares_the_base_class(error_class):
    assert issubclass(error_class, errors.ExecServerError)


def test_domain_error_keeps_its_message():
    with pytest.raises(errors.ExecServerError, match="kernel is gone"):
        raise errors.KernelDiedError("kernel is gone")
