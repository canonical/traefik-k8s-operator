# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Scenario tests verifying deterministic CSR ordering and config hashing."""

import hashlib
import json
from unittest.mock import PropertyMock, patch

from scenario import State


@patch("charm.TraefikIngressCharm.version", PropertyMock(return_value="0.0.0"))
def test_cert_requests_are_sorted_deterministically(traefik_ctx, traefik_container):
    """Verify _get_cert_requests returns CSRs in deterministic sorted order."""
    state = State(
        leader=True,
        config={"external_hostname": "testhostname"},
        containers=[traefik_container],
    )

    with traefik_ctx.manager("config_changed", state) as mgr:
        with patch.object(
            mgr.charm,
            "_get_proxied_endpoints",
            return_value={
                "z-app": {"url": "https://zeta.example.com/path"},
                "a-app": {"url": "https://alpha.example.com/path"},
                "m-app": {"url": "https://mu.example.com/path"},
            },
        ):
            csrs = mgr.charm._get_cert_requests()

    assert [csr.common_name for csr in csrs] == [
        "alpha.example.com",
        "mu.example.com",
        "zeta.example.com",
    ]


@patch("charm.TraefikIngressCharm.version", PropertyMock(return_value="0.0.0"))
def test_config_hash_matches_canonical_sha256_digest(traefik_ctx, traefik_container):
    """Verify _config_hash returns a deterministic SHA-256 hex digest across runs."""
    state = State(
        leader=True,
        config={"external_hostname": "testhostname", "routing_mode": "path"},
        containers=[traefik_container],
    )

    certs_order_a = {
        "z.example.com": {"chain": "z-chain", "ca": "z-ca"},
        "a.example.com": {"ca": "a-ca", "chain": "a-chain"},
    }
    certs_order_b = {
        "a.example.com": {"chain": "a-chain", "ca": "a-ca"},
        "z.example.com": {"ca": "z-ca", "chain": "z-chain"},
    }

    with traefik_ctx.manager("config_changed", state) as mgr:
        charm = mgr.charm
        with patch.object(charm, "_get_certs", return_value=certs_order_a):
            digest_a = charm._config_hash
            expected_payload = json.dumps(
                [
                    charm._traefik_external_address,
                    charm.config["routing_mode"],
                    charm._is_forward_auth_enabled,
                    charm._basic_auth_user,
                    charm._is_tls_enabled(),
                    certs_order_a,
                ],
                sort_keys=True,
            )
        with patch.object(charm, "_get_certs", return_value=certs_order_b):
            digest_b = charm._config_hash

    expected_digest = hashlib.sha256(expected_payload.encode("utf-8")).hexdigest()
    assert isinstance(digest_a, str)
    assert len(digest_a) == 64
    assert digest_a == expected_digest
    assert digest_b == expected_digest
