"""Unit tests for scripts/agp: quantities, image matching, request and entity schemas."""

import unittest
from decimal import Decimal
from pathlib import Path

import yaml

from agp import quantity
from agp.config import load_schema, schema_errors
from agp.policy import image_matches, normalize_image, repository_of
from agp.schemas import check_entities

ROOT = Path(__file__).resolve().parents[2]


class QuantityTest(unittest.TestCase):
    def test_parse(self):
        self.assertEqual(quantity.parse("500m"), Decimal("0.5"))
        self.assertEqual(quantity.parse("2"), Decimal(2))
        self.assertEqual(quantity.parse("1Gi"), Decimal(2**30))
        self.assertEqual(quantity.parse("1.5Gi"), Decimal("1.5") * 2**30)
        self.assertEqual(quantity.parse(4), Decimal(4))
        self.assertEqual(quantity.parse("1e3"), Decimal(1000))
        for bad in ("abc", "1 Gi", "", True):
            with self.assertRaises(ValueError):
                quantity.parse(bad)


class ImageTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_image("busybox"), "docker.io/library/busybox")
        self.assertEqual(normalize_image("keinos/sqlite3:latest"), "docker.io/keinos/sqlite3:latest")
        self.assertEqual(normalize_image("quay.io/curl/curl"), "quay.io/curl/curl")
        self.assertEqual(normalize_image("oci://quay.io/a/b:1.0"), "quay.io/a/b:1.0")
        self.assertEqual(normalize_image("localhost:5000/x"), "localhost:5000/x")

    def test_repository(self):
        self.assertEqual(repository_of("registry.redhat.io/a/b@sha256:abc"), "registry.redhat.io/a/b")
        self.assertEqual(repository_of("mirror:8443/a/b:1.0"), "mirror:8443/a/b")
        self.assertEqual(repository_of("mirror:8443/a/b"), "mirror:8443/a/b")

    def test_patterns(self):
        self.assertTrue(image_matches("registry.redhat.io/rhoai/x", "registry.redhat.io/*"))
        self.assertFalse(image_matches("registry.redhat.io.evil.com/x", "registry.redhat.io/*"))
        self.assertTrue(image_matches("docker.io/pgvector/pgvector", "docker.io/pgvector/pgvector"))
        self.assertFalse(image_matches("docker.io/pgvector/pgvector-evil", "docker.io/pgvector/pgvector"))


class RequestSchemaTest(unittest.TestCase):
    def setUp(self):
        self.schema = load_schema("request.schema.json")
        path = ROOT / "examples/deployments-repo/sandbox/hello-golden-paths/request.yaml"
        self.valid = yaml.safe_load(path.read_text())

    def test_example_is_valid(self):
        self.assertEqual(schema_errors(self.valid, self.schema), [])

    def test_rejects_unknown_fields_and_bad_refs(self):
        cases = {
            "extra top-level field": lambda r: r.update(values={"image": "x"}),
            "extra spec field": lambda r: r["spec"].update(namespace="kube-system"),
            "owner is a user": lambda r: r["spec"].update(owner="user:default/alice"),
            "requestedBy is a group": lambda r: r["spec"].update(requestedBy="group:default/team-a"),
            "name with comma": lambda r: r["metadata"].update(name="a,b"),
            "unknown environment": lambda r: r["spec"].update(environment="staging"),
        }
        for label, mutate in cases.items():
            with self.subTest(label):
                r = yaml.safe_load(yaml.safe_dump(self.valid))
                mutate(r)
                self.assertNotEqual(schema_errors(r, self.schema), [], label)


class EntitySchemaTest(unittest.TestCase):
    def test_negative(self):
        bad = ROOT / "build" / "test-bad-entity.yaml"
        bad.parent.mkdir(exist_ok=True)
        bad.write_text("apiVersion: backstage.io/v1alpha1\nkind: Component\nmetadata:\n  name: x\nspec:\n  type: service\n")
        try:
            problems = check_entities([bad])
        finally:
            bad.unlink()
        self.assertTrue(any("owner" in p for p in problems), problems)


if __name__ == "__main__":
    unittest.main()
