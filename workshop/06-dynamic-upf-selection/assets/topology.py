#!/usr/bin/env python3
"""Helm 3 post-renderer for the pinned Workshop 2 charts. No cluster access."""
import copy
import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
UPF = "free5gc-helm-free5gc-upf-upf"
GNB = "fru-freeranue-gnb"


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError("Chart changed near " + old)
    return text.replace(old, new)


def smf(data):
    # Preserve leading zeros in 3GPP identifiers inside the embedded YAML.
    cfg = data["smfcfg.yaml"]
    for start, end in (("  snssaiInfos:\n", "  plmnList:\n"),
                       ("      UPF:\n", "    links:\n")):
        offset = cfg.index(start)
        block = cfg[offset:cfg.index(end, offset)]
        clone = block.replace("sd: 010203", "sd: 112233")
        if "UPF_SERVICE_NAME" in clone:
            clone = clone.replace("      UPF:\n", "      Edge:\n")
            clone = clone.replace("UPF_SERVICE_NAME", "EDGE_ADDRESS").replace("10.60.", "10.61.")
        else:
            clone = clone[len(start):]
        cfg = once(cfg, block, block + clone)
    data["smfcfg.yaml"] = once(cfg, "        B: UPF\n",
                              "        B: UPF\n      - A: gNB1\n        B: Edge\n")
    data["uerouting.yaml"] = data["uerouting.yaml"].split("ueRoutingInfo:")[0] + "ueRoutingInfo: {}\n"
    line = 'sed -i "s/UPF_SERVICE_NAME/$UPF_IP/g" /tmp/smfcfg.yaml'
    data["wrapper.sh"] = once(data["wrapper.sh"], line, line + r'''
EDGE_IP=$(getent hosts w6-edge-service | awk 'NR==1 {print $1}')
test -n "$EDGE_IP" && test "$EDGE_IP" != "$UPF_IP" && test "$UPF_IP" != UPF_SERVICE_NAME || exit 1
sed -i "s/EDGE_ADDRESS/$EDGE_IP/g" /tmp/smfcfg.yaml
echo "Workshop 6 Central=$UPF_IP Edge=$EDGE_IP"''')


def twin(item, core):
    edge = copy.deepcopy(item)
    if core:
        edge = json.loads(json.dumps(edge).replace(UPF, "w6-edge"))
        label, value = "nf", "edge"
    else:
        edge["metadata"]["name"] = "w6-edge-" + item["metadata"]["name"]
        label, value = "component", "edge-gnb"
    edge["metadata"]["labels"][label] = value
    if edge["kind"] == "Deployment":
        pod = edge["spec"]["template"]
        edge["spec"]["selector"]["matchLabels"][label] = value
        pod["metadata"]["labels"][label] = value
        if core:
            pod["spec"]["nodeSelector"]["lab-site"] = "edge-a"
        else:
            pod["spec"]["volumes"][0]["configMap"]["name"] = "w6-edge-gnb-configmap"
    elif edge["kind"] == "Service":
        edge["spec"]["selector"][label] = value
    elif core:
        data = edge["data"]
        data["upfcfg.yaml"] = once(data["upfcfg.yaml"], "10.60.0.0/16", "10.61.0.0/16")
    else:
        data = edge["data"]
        data["gnb.yaml"] = once(once(data["gnb.yaml"], '"000314"', '"000315"'),
                                '"010203"', '"112233"')
        data["wrapper.sh"] = once(data["wrapper.sh"], UPF + "-service", "w6-edge-service")
    return edge


def render(docs):
    by_name = {d["metadata"]["name"]: d for d in docs if d["kind"] != "ServiceAccount"}
    core = UPF in by_name
    if core:
        smf(by_name["free5gc-helm-free5gc-smf-configmap"]["data"])
        names = (UPF + "-configmap", UPF + "-service", UPF)
    else:
        names = ("gnb-configmap", "gnb-service", GNB)
    return docs + [twin(by_name[n], core) for n in names]


def receiver():
    doc = yaml.safe_load((ROOT / "02-5g-core-on-eks/assets/receiver.yaml").read_text())
    sidecar = yaml.safe_load((ROOT / "04-agentic-5g-with-bedrock-agentcore/assets/festival-shaper.yaml")
                             .read_text())["spec"]["template"]["spec"]["containers"][0]
    doc["spec"]["template"]["spec"]["containers"].append(sidecar)
    return [doc]


def inspect(directory):
    """Verify the two rendered profiles before Helm installs either release."""
    index = {}
    for chart in ("core6", "radio6"):
        for doc in yaml.safe_load_all((directory / (chart + ".yaml")).read_text()):
            if doc:
                index[doc["kind"], doc["metadata"]["name"]] = doc
    data = index["ConfigMap", "free5gc-helm-free5gc-smf-configmap"]["data"]
    cfg = yaml.load(data["smfcfg.yaml"], Loader=yaml.BaseLoader)["configuration"]
    topology = cfg["userplaneInformation"]
    supported = [s["sNssai"]["sd"] for s in cfg["snssaiInfos"]]
    for name, upf, gnb, prefix, site, sd, pool in (
        ("UPF", UPF, GNB, "", "central", "010203", "10.60.0.0/16"),
        ("Edge", "w6-edge", "w6-edge-" + GNB, "w6-edge-", "edge-a", "112233", "10.61.0.0/16"),
    ):
        info = topology["upNodes"][name]["sNssaiUpfInfos"][0]
        dnn = info["dnnUpfInfoList"][0]
        wrapper = index["ConfigMap", prefix + "gnb-configmap"]["data"]
        user_plane = index["ConfigMap", upf + "-configmap"]["data"]
        node = index["Deployment", upf]["spec"]["template"]["spec"]["nodeSelector"]
        if not (sd in supported and info["sNssai"]["sd"] == sd and dnn["dnn"] == "internet"
                and dnn["pools"][0]["cidr"] == pool and pool in user_plane["upfcfg.yaml"]
                and {"A": "gNB1", "B": name} in topology["links"] and node["lab-site"] == site
                and sd in wrapper["gnb.yaml"] and upf + "-service" in wrapper["wrapper.sh"]):
            raise ValueError("Check the rendered path for " + site)
        for service, target in ((upf + "-service", upf), (prefix + "gnb-service", gnb)):
            selector = index["Service", service]["spec"]["selector"]
            matches = [n for (kind, n), doc in index.items() if kind == "Deployment"
                       and selector.items() <= doc["spec"]["template"]["metadata"]["labels"].items()]
            if matches != [target]:
                raise ValueError("Ambiguous selection for " + service)
        print(site, sd, pool, gnb, "->", upf)


if __name__ == "__main__":
    if sys.argv[1:2] == ["check"]:
        inspect(Path(sys.argv[2]))
        sys.exit(0)
    docs = receiver() if sys.argv[1:] == ["receiver"] else render(
        [d for d in yaml.safe_load_all(sys.stdin) if d])
    yaml.safe_dump_all(docs, sys.stdout, explicit_start=True, sort_keys=False)
