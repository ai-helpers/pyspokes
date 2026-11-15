import shutil

import pytest


@pytest.fixture
def clean_tmp_path(tmp_path):
    """Remove the test's temporary directory immediately after the test finishes."""
    yield tmp_path
    shutil.rmtree(tmp_path)
