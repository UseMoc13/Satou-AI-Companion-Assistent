"""CPM-01B metadata catalog tests; no runtime authorization is granted here."""
import unittest
from dataclasses import FrozenInstanceError

from satou.tools.permission_catalog_cpm01b import (
    EffectivePermissionState,
    OwnerPermissionState,
    PermissionAvailability,
    PermissionCatalog,
    PermissionKind,
    PermissionRecord,
    PermissionCategory,
    PermissionRisk,
)


class PermissionCatalogTests(unittest.TestCase):
    def test_catalog_ids_are_unique_and_exact(self):
        catalog = PermissionCatalog()
        ids = [item.permission_id for item in catalog.list_permissions()]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(item == item.strip() and " " not in item for item in ids))
        with self.assertRaises(KeyError):
            catalog.get("SATOU.TOOL.LOCAL.SYSTEM_STATUS")
        with self.assertRaises(KeyError):
            catalog.get("unknown.permission")

    def test_catalog_records_are_immutable_and_default_off(self):
        catalog = PermissionCatalog()
        for record in catalog.list_permissions():
            self.assertFalse(record.default_enabled)
            self.assertFalse(record.bulk_eligible)
            with self.assertRaises(FrozenInstanceError):
                record.default_enabled = True

    def test_one_shot_approval_cannot_be_configured_as_standing_grant(self):
        with self.assertRaisesRegex(ValueError, "one-shot"):
            PermissionCatalog(records=(PermissionRecord(
                "test.one_shot", "Test", "Test permission",
                PermissionCategory.LOCAL_INFORMATION, PermissionRisk.LOW,
                PermissionKind.ONE_SHOT_APPROVAL, "test.owner", "one call",
                configurable=True,
            ),))

    def test_invalid_duplicate_or_enabled_records_are_rejected(self):
        record = PermissionRecord(
            "test.permission", "Test", "Test permission",
            PermissionCategory.LOCAL_INFORMATION, PermissionRisk.LOW,
            PermissionKind.CAPABILITY_GATE, "test.owner", "test scope",
        )
        with self.assertRaisesRegex(ValueError, "duplicate"):
            PermissionCatalog(records=(record, record))
        with self.assertRaisesRegex(ValueError, "default OFF"):
            PermissionCatalog(records=(PermissionRecord(
                "test.enabled", "Test", "Test permission",
                PermissionCategory.LOCAL_INFORMATION, PermissionRisk.LOW,
                PermissionKind.CAPABILITY_GATE, "test.owner", "test scope",
                default_enabled=True,
            ),))

    def test_missing_owner_reader_fails_closed_and_is_not_known(self):
        states = PermissionCatalog().snapshot()
        self.assertTrue(states)
        for state in states:
            self.assertFalse(state.configured_enabled)
            self.assertFalse(state.runtime_available)
            self.assertFalse(state.effective_enabled)
            self.assertFalse(state.state_known)

    def test_owner_state_separates_configured_from_runtime_availability(self):
        record = PermissionCatalog().get("capri.cloud.local.system_status")
        catalog = PermissionCatalog(state_readers={
            record.permission_id: lambda: OwnerPermissionState(True, False, True)
        })
        state = catalog.snapshot()[0]
        self.assertTrue(state.configured_enabled)
        self.assertFalse(state.runtime_available)
        self.assertFalse(state.effective_enabled)
        self.assertTrue(state.restart_required)
        self.assertTrue(state.state_known)

    def test_owner_reader_failure_fails_closed(self):
        def broken():
            raise RuntimeError("owner unavailable")
        catalog = PermissionCatalog(state_readers={
            "capri.cloud.local.system_status": broken
        })
        state = catalog.snapshot()[0]
        self.assertFalse(state.configured_enabled)
        self.assertFalse(state.runtime_available)
        self.assertFalse(state.effective_enabled)
        self.assertFalse(state.state_known)

    def test_malformed_owner_state_fails_closed(self):
        catalog = PermissionCatalog(state_readers={
            "capri.cloud.local.system_status": lambda: {"enabled": True}
        })
        self.assertFalse(catalog.snapshot()[0].effective_enabled)

    def test_invalid_metadata_enum_types_are_rejected(self):
        with self.assertRaisesRegex(TypeError, "category"):
            PermissionCatalog(records=(PermissionRecord(
                "test.invalid", "Test", "Test permission",
                "local_information", PermissionRisk.LOW,
                PermissionKind.CAPABILITY_GATE, "test.owner", "test scope",
            ),))

    def test_state_reader_cannot_be_registered_for_unknown_id(self):
        with self.assertRaises(ValueError):
            PermissionCatalog(state_readers={"unknown.permission": lambda: None})

    def test_no_mutation_or_execution_api_is_exposed(self):
        catalog = PermissionCatalog()
        for name in ("grant", "revoke", "allow_all", "remove_all", "execute", "approve"):
            self.assertFalse(hasattr(catalog, name))
        self.assertTrue(all(item.bulk_eligible is False
                            for item in catalog.list_permissions()))

    def test_availability_metadata_is_not_runtime_readiness(self):
        catalog = PermissionCatalog()
        conditional = catalog.get("capri.cloud.local.agent_desktop_status")
        self.assertIs(conditional.availability, PermissionAvailability.CONDITIONAL)
        state = next(item for item in catalog.snapshot()
                     if item.permission_id == conditional.permission_id)
        self.assertFalse(state.runtime_available)
        self.assertFalse(state.effective_enabled)


if __name__ == "__main__":
    unittest.main()
