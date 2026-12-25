---
myst:
  html_meta:
    "description lang=en": "Learn more about the common security risks and best practices for the Traefik charm."
---

(explanation_security)=

# Security overview

This document outlines common risks and best practices for the Traefik charm. It focuses on configurations and protections available through the charm itself.

## Risks

The following items include descriptions of the risks, their corresponding best practices for mitigation, as well as links to related documentation and configuration guidelines.

### Security vulnerabilities

Running Traefik with one or more weaknesses that can be exploited by attackers.

#### Best practices

- Keep the Juju and the charm updated. See {ref}`how_to_upgrade`, and learn more about Juju updates in the {ref}`documentation <juju:controls-regular-updates>`.

### Unencrypted traffic

If Traefik serves HTTP, the traffic between Traefik and the clients will be unencrypted, risking eavesdropping and tampering.

#### Best practices

- Always enable HTTPS by integrating with a charm providing the [`certificates`](https://charmhub.io/traefik-k8s/integrations#certificates) integration to configure TLS.
- Consider encrypting in-cluster traffic, specially if your cluster is multi-tenant.

### Authentication

The Traefik charm supports [BasicAuth](https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/basicauth/).

With the experimental ForwardAuth integration, Traefik 2.11 forwards selected
headers from a successful authorization check to the protected application.
It drops any `Set-Cookie` headers from that response, so the browser keeps its
old session cookie. When using OAuth2 Proxy, keep cookie refresh disabled. If
the application requires a forwarded ID token, configure the proxy session to
expire before that token so the next request starts a new login.

#### Best practices

- Consider {ref}`enabling BasicAuth <how_to_enable_basicauth>` if you want access to the backend workloads to be authenticated. Alternatively, [ForwardAuth](https://doc.traefik.io/traefik/reference/routing-configuration/http/middlewares/forwardauth/) can also be enabled as an experimental feature.
- Hash BasicAuth passwords with bcrypt. Traefik also accepts MD5 and SHA1 hashes, but these are considered weak.
- Only enable BasicAuth together with upstream TLS. BasicAuth credentials are sent with every request and are readable by anyone who can intercept unencrypted traffic.
