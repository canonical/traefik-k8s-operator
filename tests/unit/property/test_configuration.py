# Copyright 2026 Canonical Ltd.
# See LICENSE file for licensing details.

"""Properties of generated ingress and static configuration."""

from ipaddress import IPv4Address, IPv6Address
from urllib.parse import urlsplit

import pytest
from charms.traefik_k8s.v2.ingress import IngressRequirerUnitData
from hypothesis import example, given
from hypothesis import strategies as st

from traefik import StaticConfigMergeConflictError, Traefik


def _traefik(static_configs=()):
    return Traefik(
        container=None,
        routing_mode="path",
        tls_enabled=False,
        experimental_forward_auth_enabled=False,
        tcp_entrypoints={},
        udp_entrypoints={},
        traefik_route_static_configs=static_configs,
        topology=None,
    )


@given(
    address=st.ip_addresses(v=4),
    port=st.integers(min_value=1, max_value=65534),
    scheme=st.sampled_from(["http", "https", "h2c"]),
)
def test_ipv4_backend_url_preserves_address_and_port(address, port, scheme):
    """
    property: Ingress backend URLs retain the supplied IPv4 address, port and scheme.
        Generate every valid IPv4 address, supported scheme, and relation port.
    arrange: A per-app ingress target with one IPv4 host.
    act: Generate the workload config and parse its backend URL.
    assert: The URL resolves to the exact requested endpoint.
    """
    config = _traefik().get_per_app_http_config(
        prefix="model-app",
        scheme=scheme,
        hosts=[str(address)],
        port=port,
        strip_prefix=False,
        external_host="example.test",
        forward_auth_app=False,
        forward_auth_config=None,
        healthcheck_params=None,
    )
    url = config["http"]["services"]["juju-model-app-service"]["loadBalancer"]["servers"][0]["url"]
    parsed = urlsplit(url)
    assert parsed.scheme == scheme
    assert IPv4Address(parsed.hostname) == address
    assert parsed.port == port


@given(
    address=st.integers(min_value=1, max_value=2**128 - 1).map(IPv6Address),
    port=st.integers(min_value=1, max_value=65534),
)
@example(address=IPv6Address("::1"), port=1)
def test_ipv6_backend_url_preserves_address_and_port(address, port):
    """
    property: An IPv6 ingress host must remain a valid URL with the intended port.
        Generate non-unspecified IPv6 addresses and valid relation ports. The explicit
        loopback address and port are the Hypothesis-discovered counterexample.
    arrange: An IPv6 host accepted by the ingress unit data model.
    act: Generate and parse a per-app backend URL.
    assert: URL parsing recovers the IPv6 address and port independently.
    """
    unit_data = IngressRequirerUnitData(host=str(address), ip=str(address))
    config = _traefik().get_per_app_http_config(
        prefix="model-app",
        scheme="http",
        hosts=[unit_data.host],
        port=port,
        strip_prefix=False,
        external_host="example.test",
        forward_auth_app=False,
        forward_auth_config=None,
        healthcheck_params=None,
    )
    url = config["http"]["services"]["juju-model-app-service"]["loadBalancer"]["servers"][0]["url"]
    parsed = urlsplit(url)
    assert parsed.hostname is not None, f"Malformed IPv6 backend URL: {url}"
    assert IPv6Address(parsed.hostname) == address
    assert parsed.port == port


@given(value=st.text(min_size=1), later=st.text(min_size=1))
def test_conflicting_route_static_config_rolls_back(value, later):
    """
    property: A conflicting route cannot leak partial settings or erase a later route.
        Generated values are arbitrary strings, including Unicode.
    arrange: A route adds a setting before conflicting with the built-in web address.
    act: Generate static configuration with a subsequent independent route.
    assert: The rejected addition is absent, the built-in address and later route survive,
        and strict mode raises the conflict instead of silently accepting it.
    """
    rejected = {"entryPoints": {"rejected": {"address": value}, "web": {"address": ":1"}}}
    accepted = {"entryPoints": {"later": {"address": later}}}
    traefik = _traefik([rejected, accepted])
    config = traefik.generate_static_config()
    assert "rejected" not in config["entryPoints"]
    assert config["entryPoints"]["web"]["address"] == ":80"
    assert config["entryPoints"]["later"]["address"] == later
    with pytest.raises(StaticConfigMergeConflictError):
        traefik.generate_static_config(_raise=True)
