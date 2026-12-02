"""The es-419 region list is the CLDR 419 containment plus US."""
import json
import os

from linguatag import region_members

import scriptconv_copyleft.phonemizers as _pkg

_PATH = os.path.join(os.path.dirname(_pkg.__file__), "espeak_es_419.json")


def _load():
    with open(_PATH, encoding="utf-8") as f:
        return json.load(f)


def test_regions_equal_cldr_419_plus_us():
    regions = _load()["regions"]
    assert len(regions) == len(set(regions))
    assert set(regions) == set(region_members("419")) | {"US"}


def test_json_states_why_us_is_added():
    assert "plus US for es-US" in _load()["source"]
