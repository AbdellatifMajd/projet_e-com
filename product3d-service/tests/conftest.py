import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(scope="session")
def vase():
    from benchmark.synthetic import make_vase
    return make_vase()


@pytest.fixture(scope="session")
def rig():
    from benchmark.synthetic import capture_rig
    return capture_rig(size=256)


@pytest.fixture(scope="session")
def capture(vase, rig):
    from benchmark.synthetic import render_capture
    return render_capture(vase, rig)
