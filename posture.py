"""Inspect the bundled YAML files, without connecting to a cluster."""

from pathlib import Path

import yaml


def audit(root=Path(__file__).parent):
    def read(name):
        return yaml.safe_load((root / name).read_text(encoding="utf-8"))

    try:
        pod = read("infra/deployment.yaml")["spec"]["template"]["spec"]
        container = pod["containers"][0]
        policy = container["securityContext"]
        services = read("compose.yaml")["services"]
        hpa = read("infra/hpa.yaml")["spec"]
        return {
            "checks": {
                "Local port bindings": all(
                    s.get("ports")
                    and all(str(p).startswith("127.0.0.1:") for p in s["ports"])
                    for s in services.values()
                ),
                "Non-root pod": pod.get("securityContext", {}).get("runAsNonRoot")
                is True,
                "Token automount disabled": pod.get("automountServiceAccountToken")
                is False,
                "Read-only container filesystem": policy.get("readOnlyRootFilesystem")
                is True,
                "Privilege escalation disabled": policy.get("allowPrivilegeEscalation")
                is False,
                "Linux capabilities dropped": "ALL"
                in policy.get("capabilities", {}).get("drop", []),
                "Internal service": read("infra/service.yaml")["spec"].get(
                    "type", "ClusterIP"
                )
                == "ClusterIP",
            },
            "scaling": f"{hpa['minReplicas']}–{hpa['maxReplicas']} replicas · CPU target {hpa['metrics'][0]['resource']['target']['averageUtilization']}% of requests",
        }
    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
        IndexError,
        yaml.YAMLError,
    ):
        return {"checks": {}, "scaling": "Configuration unavailable"}
