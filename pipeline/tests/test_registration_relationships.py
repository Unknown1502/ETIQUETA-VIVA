"""N3 typed registration relationships from explicit PPLS fields. Real preserved PPLS records are read only."""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pytest

from ev_pipeline.ppls.relationships import RelationshipError, catalog_audit, relationships_from_item

ROOT = Path(__file__).resolve().parents[2]
LANNATE_RECORD = ROOT / "data" / "source-documents" / "061842-00055-20250729" / "ppls-352-384.json"
PARAQUAT_RECORD = ROOT / "benchmark" / "g1" / "corpus" / "ppls" / "87290-35.json"
ARTIFACT = ROOT / "data" / "registration-relationships" / "relationships.json"
PROV = {"source": "EPA_PPLS", "recordPath": "x", "recordSha256": "0" * 64}


def _item(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))["items"][0]


def _types(rels: list[dict[str, Any]]) -> list[str]:
    return [r["type"] for r in rels]


def test_352_384_is_a_recorded_transfer_to_61842_55_with_its_source_date() -> None:
    rels = relationships_from_item(_item(LANNATE_RECORD), PROV)
    transfers = [r for r in rels if r["type"] == "TRANSFER"]
    assert len(transfers) == 1
    t = transfers[0]
    assert (t["fromRegNo"], t["toRegNo"], t["transferDate"], t["transferDateStatus"], t["previousCompany"]) == (
        "352-384", "61842-55", "2023-01-12", "SOURCE_PROVIDED", "CORTEVA AGRISCIENCE, LLC")
    assert t["provenance"]["field"] == "transfer_history" and len(t["supportingLabelFiles"]) == 26
    assert all(f.startswith("000352-00384-") for f in t["supportingLabelFiles"])
    assert "OLD_REGISTRATION" not in _types(rels)  # the transfer already explains 352-384; it is not listed twice


@pytest.mark.parametrize("date", ["", None, "2023-01-12", "Jan 2023", "January 32, 2023"])
def test_a_missing_or_unparseable_transfer_date_stays_unavailable(date: str | None) -> None:
    item = {"eparegno": "100-1", "transfer_history": [{"previous_eparegno": "200-2", "transferred_date": date}]}
    t = relationships_from_item(item, PROV)[0]
    assert (t["type"], t["transferDate"], t["transferDateStatus"]) == ("TRANSFER", None, "UNAVAILABLE")


def test_alternate_brands_come_only_from_the_ppls_brand_fields() -> None:
    lannate = [r for r in relationships_from_item(_item(LANNATE_RECORD), PROV) if r["type"] == "ALTERNATE_BRAND"]
    assert sorted((r["name"], r["brandStatus"], r["provenance"]["field"]) for r in lannate) == [
        ("DUPONT LANNATE LV", "INACTIVE", "inactive_brand_names"), ("DUPONT LANNATE LV INSECTICIDE", "INACTIVE", "inactive_brand_names"),
        ("Lannate® LV", "ACTIVE", "altbrandnames")]
    paraquat = relationships_from_item(_item(PARAQUAT_RECORD), PROV)
    assert _types(paraquat) == ["ALTERNATE_BRAND"] * 3 and all(r["regNo"] == "87290-35" for r in paraquat)


def test_historical_registration_numbers_come_from_the_records_own_label_files() -> None:
    item = {"eparegno": "100-1", "pdffiles": [{"epa_reg_num": "100-1", "pdffile": "000100-00001-20250101.pdf"},
                                              {"epa_reg_num": "55-5", "pdffile": "000055-00005-20100101.pdf"}]}
    rels = relationships_from_item(item, PROV)
    assert [(r["type"], r["regNo"], r["ofRegNo"], r["labelFiles"]) for r in rels] == [("OLD_REGISTRATION", "55-5", "100-1", ["000055-00005-20100101.pdf"])]


def test_no_relationship_is_inferred_from_similar_names_or_shared_active_ingredients() -> None:
    base = {"productname": "SYNTHETIC LANNATE LV", "active_ingredients": [{"active_ing": "Methomyl"}]}
    a, b = {**base, "eparegno": "100-1"}, {**base, "eparegno": "100-2", "productname": "SYNTHETIC LANNATE SP"}
    assert relationships_from_item(a, PROV) == [] and relationships_from_item(b, PROV) == []
    with pytest.raises(RelationshipError):
        relationships_from_item({"eparegno": "not-a-reg"}, PROV)
    assert relationships_from_item({"eparegno": "100-1", "transfer_history": [{"previous_eparegno": "abc"}, {"previous_eparegno": "100-1"}]}, PROV) == []


def test_collisions_and_unexplained_aliases_are_reported() -> None:
    t = relationships_from_item({"eparegno": "100-1", "transfer_history": [{"previous_eparegno": "9-9", "transferred_date": "May 1, 2020"}]}, PROV)
    u = relationships_from_item({"eparegno": "200-2", "transfer_history": [{"previous_eparegno": "9-9", "transferred_date": ""}]}, PROV)
    audit = catalog_audit([{"productId": "100-1", "aliases": ["100-1", "9-9"]}, {"productId": "200-2", "aliases": ["200-2", "8-8"]}],
                          {"100-1": t, "200-2": u})
    assert audit == {"unexplainedAliases": {"200-2": ["8-8"]}, "collisions": {"9-9": ["100-1", "200-2"]}}


def test_the_derived_artifact_is_reproducible_bound_to_its_records_and_has_no_unexplained_aliases() -> None:
    sys.path.insert(0, str(ROOT / "scripts"))
    from build_registration_relationships import derive

    from ev_pipeline.util import portable_canonical, sha256_text

    stored = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    # Re-derived from the preserved PPLS records. `catalogIndexHash` names the pre-N4 catalog the artifact was derived from; the N4
    # catalog that embeds these relationships has a new index hash, so that field (and the integrity hash over it) is not compared.
    fresh = derive(ROOT)
    keys = ("schemaVersion", "records", "relationships", "audit")
    assert {k: fresh[k] for k in keys} == {k: stored[k] for k in keys}
    assert stored["integritySha256"] == sha256_text(portable_canonical({k: v for k, v in stored.items() if k != "integritySha256"}))
    assert stored["audit"] == {"unexplainedAliases": {}, "collisions": {}}
    for record in stored["records"]:
        assert hashlib.sha256((ROOT / record["recordPath"]).read_bytes()).hexdigest() == record["recordSha256"]
    for rels in stored["relationships"].values():
        assert all(r["provenance"]["source"] == "EPA_PPLS" and r["provenance"]["recordSha256"] for r in rels)


def test_the_published_catalog_and_packages_carry_exactly_the_derived_relationships() -> None:
    """N4: the runtime catalog embeds the N3 relationships unchanged; 352-384 is a dated transfer, never an alias of record."""
    stored = json.loads(ARTIFACT.read_text(encoding="utf-8"))
    public = ROOT / "app" / "public" / "data"
    index = json.loads((public / "index.json").read_text(encoding="utf-8"))
    assert sorted(p["productId"] for p in index["products"]) == sorted(stored["relationships"])
    for product in index["products"]:
        assert product["relationships"] == stored["relationships"][product["productId"]]
        pkg = json.loads((public / product["labels"][0]["path"]).read_text(encoding="utf-8"))
        assert pkg["product"]["relationships"] == stored["relationships"][product["productId"]]
    lannate = next(p for p in index["products"] if p["productId"] == "61842-55")
    (transfer,) = [r for r in lannate["relationships"] if r["type"] == "TRANSFER"]
    assert (transfer["fromRegNo"], transfer["transferDate"], transfer["transferDateStatus"], transfer["previousCompany"]) == (
        "352-384", "2023-01-12", "SOURCE_PROVIDED", "CORTEVA AGRISCIENCE, LLC")
    paraquat = next(p for p in index["products"] if p["productId"] == "87290-35")
    assert {r["name"] for r in paraquat["relationships"] if r["type"] == "ALTERNATE_BRAND" and r["brandStatus"] == "ACTIVE"} >= {"FBN Paraquat 3 SL"}


def test_relationship_extraction_does_not_modify_the_record() -> None:
    item = _item(LANNATE_RECORD)
    before = copy.deepcopy(item)
    relationships_from_item(item, PROV)
    assert item == before
