---
myst:
  html_meta:
    "description lang=en": "Learn how to troubleshoot reachability issues in your Traefik charm deployment."
---

(how_to_troubleshoot_reachability)=

# How to troubleshoot reachability

After integrating Traefik to your charm, you may encounter reachability errors such as:

- Internal server error
- 502 Bad Gateway
- 404 page not found


These errors usually mean that Traefik cannot reach your workload, or cannot serve it at the URL
you expect. If Traefik has no external address at all, see
{ref}`how_to_troubleshoot_gateway_address_unavailable` first.

This guide goes through the most common causes, in this order:

1. {ref}`The workload is correctly exposed <reachability_exposed>`
2. {ref}`The ingress path prefix is handled correctly <reachability_prefix>`
3. {ref}`The workload's certificate has the correct SAN DNS <reachability_san>`
4. {ref}`Traefik trusts the CA that signed the workload's certificate <reachability_ca>`

Steps 3 and 4 apply only if your workload serves HTTPS. If none of these causes explains the
failure, {ref}`inspect Traefik's log <reachability_logs>`. If your charm is under development, see
{ref}`how_to_integrate` for how to make your workload reachable behind Traefik. If none of these
steps help, see {ref}`reachability_getting_help`.

(reachability_exposed)=

## Workload is correctly exposed

`juju ssh` into the charm container and run `ss -tulpn`. Find your app's port in the list and make sure it is not bound to a particular IP, e.g. 

```
Local Address:Port
            *:3200
            *:9096
```

Also make sure Kubernetes has your ports listed as ClusterIP, for example:

```{terminal}
kubectl -n welcome-k8s get svc         

NAME    TYPE        CLUSTER-IP       EXTERNAL-IP   PORT(S)                                                   AGE
tempo   ClusterIP   10.152.183.237   <none>        3200/TCP,4317/TCP,4318/TCP,9411/TCP,14268/TCP,14250/TCP   30m
```

If the workload listens only on `127.0.0.1`, or its port is missing from the Kubernetes service,
Traefik cannot reach it. This is a problem in the charm that provides the workload, not in
Traefik: report it to the charm's maintainers, and see {ref}`how_to_integrate` if you maintain it.

(reachability_prefix)=

## Ingress path prefix is handled correctly

By default, Traefik uses deterministic paths to all proxied endpoints, such as `http://<traefik ip>/model_name-app_name`.

A `404 page not found` or broken links and assets usually mean that the workload doesn't know
about this prefix. To check whether the workload serves under the prefix, request it from inside
the pod, bypassing Traefik. Use the charm container, which usually has `curl` (the workload
container often doesn't) and shares `localhost` with the workload:

```bash
juju ssh <app>/0 bash
curl -i http://localhost:<workload port>/<model_name>-<app_name>/
```

Compare the result with the request without the prefix:

```bash
curl -i http://localhost:<workload port>/
```

- If the request with the prefix succeeds, the workload serves under the prefix. The problem is
  elsewhere: continue with the next causes.
- If only the request without the prefix succeeds, the workload doesn't know about the prefix. This
  is expected when the charm sets `strip_prefix`, because Traefik removes the prefix before
  forwarding. If requests through Traefik still return a `404`, either configure the workload to
  serve under the prefix, or have the charm ask Traefik to strip it.

If you don't maintain the charm, report the problem to its maintainers. If you do, either
configure the workload with the prefix or set the `strip_prefix` argument of the ingress
library. See {ref}`how_to_integrate`.

(reachability_san)=

## Workload's certificate has the correct SAN DNS

To avoid using `insecureSkipVerify` in Traefik configuration, the URL specified in the Traefik configuration must match the DNS in the certificate.

Shell into the Traefik workload container to confirm:

```{terminal}
juju ssh --container traefik trfk/0 bash

root@trfk-0:/# cat /opt/traefik/juju/juju_ingress_ingress_48_am.yaml | grep url
        - url: https://am-0.am-endpoints.welcome-k8s.svc.cluster.local:9093
root@trfk-0:/# echo | openssl s_client -showcerts -connect am-0.am-endpoints.welcome-k8s.svc.cluster.local:9093 | openssl x509 -text | grep DNS
                DNS:am-0.am-endpoints.welcome-k8s.svc.cluster.local
```

If the SAN doesn't match, the workload's certificate must be re-issued with the right name. Check
that the workload's charm requests a certificate for the hostname Traefik uses, and that the
certificate provider is integrated with it. Ask the charm's maintainers if it doesn't.

(reachability_ca)=

## Traefik trusts the CA that signed the workload's certificate

To avoid using `insecureSkipVerify` in Traefik configuration, Traefik must trust the CA that signed the proxied app's certificate.

Traefik trusts the certificate authorities (CA) in the container's system certificate store, which the
charm updates with the CA certificates it receives. Shell into the Traefik workload container and check that the certificate presented
by the workload verifies against it:

```{terminal}
juju ssh --container traefik trfk/0 bash

root@trfk-0:/# grep url /opt/traefik/juju/juju_ingress_ingress_48_am.yaml
        - url: https://am-0.am-endpoints.welcome-k8s.svc.cluster.local:9093
root@trfk-0:/# echo | openssl s_client -connect am-0.am-endpoints.welcome-k8s.svc.cluster.local:9093 \
    2>&1 | grep Verification
Verification: OK
```

If the output is `Verification error: unable to verify the first certificate` or
`Verification error: unable to get local issuer certificate`, Traefik doesn't trust the CA. Other
errors, for example `Name or service not known` or `connection refused`, indicate a different
problem: DNS or connectivity. Check the Traefik log before changing the certificate integration. If Traefik doesn't trust the CA, integrate it with the same certificate
provider as the workload, or provide the CA to Traefik with the `receive-ca-cert` relation. See
{ref}`explanation_tls` if you need background on how Traefik handles TLS.

(reachability_logs)=

## Inspect Traefik's log

Make sure Traefik is running.

```{terminal}
juju ssh --container traefik trfk/0 /charm/bin/pebble changes traefik

ID   Status  Spawn               Ready               Summary
1    Done    today at 13:20 UTC  today at 13:20 UTC  Replan service "traefik"
```

```{terminal}
juju ssh --container traefik trfk/0 /charm/bin/pebble tasks 1        

Status  Spawn               Ready               Summary
Done    today at 13:20 UTC  today at 13:20 UTC  Start service "traefik"
```

Look at the Traefik log as you add or remove relations:

```
kubectl -n welcome-k8s logs pods/trfk-0 -c traefik -f
```

The log points you back to one of the causes above. Look for errors such as:

- `502 Bad Gateway` caused by `connect: connection refused` or `no route to host`: Traefik cannot
  connect to the workload. See {ref}`reachability_exposed`.
- `500 Internal Server Error` caused by `x509: certificate is valid for ..., not ...`: the
  certificate doesn't match the name Traefik uses. See {ref}`reachability_san`.
- `500 Internal Server Error` caused by `x509: certificate signed by unknown authority`: Traefik
  doesn't trust the CA. See {ref}`reachability_ca`.

(reachability_getting_help)=

## Getting help

If the problem persists,
[file an issue](https://github.com/canonical/traefik-k8s-operator/issues) or ask for help on the
[Matrix chat](https://matrix.to/#/#charmhub-charmdev:ubuntu.com). Include the output of
`juju status`, the relevant Traefik logs and the contents of the Traefik configuration file for
your workload (`/opt/traefik/juju/juju_ingress_*.yaml`).
