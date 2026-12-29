import hashlib

import tomlkit.items
import pytest

from plette import models


def test_hash_from_hash():
    v = hashlib.md5(b"foo")
    h = models.Hash.from_hash(v)
    assert h.name == "md5"
    assert h.value == "acbd18db4cc2f85cedef654fccc4a4d8"


def test_hash_from_line():
    h = models.Hash.from_line("md5:acbd18db4cc2f85cedef654fccc4a4d8")
    assert h.name == "md5"
    assert h.value == "acbd18db4cc2f85cedef654fccc4a4d8"
    assert h.as_line() == "md5:acbd18db4cc2f85cedef654fccc4a4d8"


@pytest.mark.parametrize("name", ["sha256", "sha512"])
def test_hash_line_matches_computed_hash(name):
    value = hashlib.new(name, b"foo")
    computed = models.Hash.from_hash(value)
    parsed = models.Hash.from_line(computed.as_line())
    assert parsed.name == name
    assert parsed.value == value.hexdigest()
    assert parsed.as_line() == computed.as_line()
    assert computed in [parsed]
    assert parsed == models.Hash({name: value.hexdigest()})


def test_hash_from_bare_digest_defaults_to_sha256():
    digest = hashlib.sha256(b"foo").hexdigest()
    parsed = models.Hash.from_line(digest)
    assert parsed.as_line() == "sha256:" + digest
    assert parsed == models.Hash({"sha256": digest})


def test_hash_as_line():
    h = models.Hash({"md5": "acbd18db4cc2f85cedef654fccc4a4d8"})
    assert h.as_line() == "md5:acbd18db4cc2f85cedef654fccc4a4d8"


def test_source_from_data():
    s = models.Source(
        {
            "name": "devpi",
            "url": "https://$USER:$PASS@mydevpi.localhost",
            "verify_ssl": False,
        }
    )
    assert s.name == "devpi"
    assert s.url == "https://$USER:$PASS@mydevpi.localhost"
    assert s.verify_ssl is False


def test_source_as_data_expanded(monkeypatch):
    monkeypatch.setattr("os.environ", {"USER": "user", "PASS": "pa55"})
    s = models.Source(
        {
            "name": "devpi",
            "url": "https://$USER:$PASS@mydevpi.localhost",
            "verify_ssl": False,
        }
    )
    assert s.url_expanded == "https://user:pa55@mydevpi.localhost"


def test_source_as_data_expanded_partial(monkeypatch):
    monkeypatch.setattr("os.environ", {"USER": "user"})
    s = models.Source(
        {
            "name": "devpi",
            "url": "https://$USER:$PASS@mydevpi.localhost",
            "verify_ssl": False,
        }
    )
    assert s.url_expanded == "https://user:$PASS@mydevpi.localhost"


def test_source_from_data_file_url_no_verify_ssl():
    # verify_ssl is meaningless for local file:// indexes, so it is
    # optional and may be omitted entirely.
    s = models.Source(
        {
            "name": "local",
            "url": "file:///home/user/local-index",
        }
    )
    assert s.name == "local"
    assert s.url == "file:///home/user/local-index"
    assert s.verify_ssl is None


def test_source_file_url_verify_ssl_settable():
    s = models.Source(
        {
            "name": "local",
            "url": "file:///home/user/local-index",
        }
    )
    s.verify_ssl = False
    assert s.verify_ssl is False


def test_requires_python_version():
    r = models.Requires({"python_version": "8.19"})
    assert r.python_version == "8.19"


def test_requires_python_version_no_full_version():
    r = models.Requires({"python_version": "8.19"})
    with pytest.raises(AttributeError) as ctx:
        r.python_full_version
    assert str(ctx.value) == "python_full_version"


def test_requires_python_full_version():
    r = models.Requires({"python_full_version": "8.19"})
    assert r.python_full_version == "8.19"


def test_requires_python_full_version_no_version():
    r = models.Requires({"python_full_version": "8.19"})
    with pytest.raises(AttributeError) as ctx:
        r.python_version
    assert str(ctx.value) == "python_version"


def test_allows_python_version_and_full():
    r = models.Requires({"python_version": "8.1", "python_full_version": "8.1.9"})
    assert r.python_version == "8.1"
    assert r.python_full_version == "8.1.9"


def test_package_str():
    p = models.Package("*")
    p.version == "*"


def test_package_dict():
    p = models.Package({"version": "*"})
    p.version == "*"


def test_package_wrong_key():
    p = models.Package({"path": ".", "editable": True})
    assert p.editable is True
    with pytest.raises(AttributeError) as ctx:
        p.version
    assert str(ctx.value) == "version"


def test_package_with_wrong_specfiers():
    with pytest.raises(models.base.DataValidationError) as ctx:
        _ = models.Package(1.2)
    assert str(ctx.value) == "invalid type for package data: <class 'float'>"


def test_package_with_specfiers():
    value = 1.2
    float_value = tomlkit.items.Float(value, tomlkit.items.Trivia(), str(value))
    p = models.Package(float_value)
    assert p.version == float_value


def test_package_with_wrong_extras():
    with pytest.raises(models.base.DataValidationError):
        _ = models.Package({"version": "==1.20.0", "extras": "broker"})


def test_package_with_extras():
    p = models.Package({"version": "==1.20.0", "extras": ["broker", "tests"]})
    assert p.extras == ['broker', 'tests']


HASH = "9aaf3dbaf8c4df3accd4606eb2275d3b91c9db41be4fd5a97ecc95d79a12cfe6"


def test_meta():
    m = models.Meta(
        {
            "hash": {"sha256": HASH},
            "pipfile-spec": 6,
            "requires": {},
            "sources": [
                {
                    "name": "pypi",
                    "url": "https://pypi.org/simple",
                    "verify_ssl": True,
                },
            ],
        }
    )
    assert m.hash.name == "sha256"


@pytest.fixture()
def sources():
    return models.SourceCollection(
        [
            {
                "name": "pypi",
                "url": "https://pypi.org/simple",
                "verify_ssl": True,
            },
            {
                "name": "devpi",
                "url": "http://127.0.0.1:$DEVPI_PORT/simple",
                "verify_ssl": True,
            },
        ]
    )


def test_get_slice(sources):
    sliced = sources[:1]
    assert isinstance(sliced, models.SourceCollection)
    assert len(sliced) == 1
    assert sliced[0] == models.Source(
        {
            "name": "pypi",
            "url": "https://pypi.org/simple",
            "verify_ssl": True,
        }
    )


def test_set_slice(sources):
    sources[1:] = [
        {
            "name": "localpi-4433",
            "url": "https://127.0.0.1:4433/simple",
            "verify_ssl": False,
        },
        {
            "name": "localpi-8000",
            "url": "http://127.0.0.1:8000/simple",
            "verify_ssl": True,
        },
    ]
    assert sources._data == [
        {
            "name": "pypi",
            "url": "https://pypi.org/simple",
            "verify_ssl": True,
        },
        {
            "name": "localpi-4433",
            "url": "https://127.0.0.1:4433/simple",
            "verify_ssl": False,
        },
        {
            "name": "localpi-8000",
            "url": "http://127.0.0.1:8000/simple",
            "verify_ssl": True,
        },
    ]


def test_del_slice(sources):
    del sources[:1]
    assert sources._data == [
        {
            "name": "devpi",
            "url": "http://127.0.0.1:$DEVPI_PORT/simple",
            "verify_ssl": True,
        },
    ]


def test_validation_error():
    data = {"name": "test", "url": "https://pypi.org/simple", "verify_ssl": 1}
    with pytest.raises(models.base.DataValidationError) as exc_info:
        models.Source.validate(data)

    error_message = str(exc_info.value)
    assert "Invalid type for field verify_ssl: <class 'int'>" in error_message

    data = {"name": "test", "verify_ssl": False}
    with pytest.raises(models.base.DataValidationError) as exc_info:
        models.Source.validate(data)

    error_message = str(exc_info.value)
    assert "Missing required field: url" in error_message
