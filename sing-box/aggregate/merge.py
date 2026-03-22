import json
import urllib.request
from pathlib import Path

RULE_SET_VERSION = 4
SCRIPT_DIR = Path(__file__).resolve().parent
PROXY_SERVICE_FILE = SCRIPT_DIR / "proxy-services.json"

UPSTREAM = {
    "proxy": "https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/proxy-list.txt",
    "cn": "https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/direct-list.txt",
}


def fetch(url: str) -> list[str]:
    with urllib.request.urlopen(url, timeout=60) as response:
        return response.read().decode("utf-8").splitlines()


def parse_loyalsoldier(lines: list[str]) -> tuple[list[str], list[str], list[str]]:
    domain_suffixes: list[str] = []
    domains: list[str] = []
    keywords: list[str] = []

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("full:"):
            domains.append(line[5:])
        elif line.startswith("keyword:"):
            keywords.append(line[8:])
        elif line.startswith("domain:"):
            domain_suffixes.append(line[7:])
        elif line.startswith("regexp:"):
            continue
        else:
            domain_suffixes.append(line)

    return domain_suffixes, domains, keywords


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as file:
        return json.load(file)


def is_same_or_subdomain(domain: str, root: str) -> bool:
    return domain == root or domain.endswith(f".{root}")


def remove_child_suffixes(suffixes: list[str]) -> list[str]:
    suffix_set = set(suffixes)
    result = []
    for domain in suffix_set:
        parts = domain.split(".")
        is_redundant = any(".".join(parts[index:]) in suffix_set for index in range(1, len(parts)))
        if not is_redundant:
            result.append(domain)
    return sorted(result)


def remove_suffix_covered_domains(domains: list[str], suffixes: list[str]) -> list[str]:
    suffix_set = set(suffixes)
    result = []
    for domain in set(domains):
        parts = domain.split(".")
        covered = any(".".join(parts[index:]) in suffix_set for index in range(len(parts)))
        if not covered:
            result.append(domain)
    return sorted(result)


def build_source(
    domain_suffixes: list[str],
    domains: list[str],
    keywords: list[str],
    ip_cidrs: list[str] | None = None,
) -> dict:
    domain_suffixes = sorted(set(domain_suffixes))
    domains = sorted(set(domains))
    keywords = sorted(set(keywords))
    ip_cidrs = sorted(set(ip_cidrs)) if ip_cidrs else []

    domain_suffixes = remove_child_suffixes(domain_suffixes)
    domains = remove_suffix_covered_domains(domains, domain_suffixes)

    rule = {}
    if domain_suffixes:
        rule["domain_suffix"] = domain_suffixes
    if domains:
        rule["domain"] = domains
    if keywords:
        rule["domain_keyword"] = keywords
    if ip_cidrs:
        rule["ip_cidr"] = ip_cidrs

    rules = [rule] if rule else []
    return {"version": RULE_SET_VERSION, "rules": rules}


def write_rule_set(name: str, rule_set: dict) -> None:
    output_path = SCRIPT_DIR / f"{name}.json"
    with output_path.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(rule_set, file, indent=2, ensure_ascii=False)
        file.write("\n")


def collect_proxy_domains(
    upstream_suffixes: list[str],
    upstream_domains: list[str],
    service_names: list[str],
    services: dict,
) -> tuple[list[str], list[str], list[str]]:
    domain_suffixes: list[str] = []
    domains: list[str] = []
    ip_cidrs: list[str] = []

    for service_name in service_names:
        service = services[service_name]
        match_suffixes = service.get("match_domain_suffix", [])
        match_domains = set(service.get("match_domain", []))

        selected_suffixes = [
            suffix
            for suffix in upstream_suffixes
            if any(is_same_or_subdomain(suffix, root) for root in match_suffixes)
        ]
        selected_domains = [
            domain
            for domain in upstream_domains
            if domain in match_domains
            or any(is_same_or_subdomain(domain, root) for root in match_suffixes)
        ]

        domain_suffixes += selected_suffixes
        domain_suffixes += service.get("domain_suffix", [])
        domains += selected_domains
        domains += service.get("domain", [])
        ip_cidrs += service.get("ip_cidr", [])

        exclude_suffixes = service.get("exclude_domain_suffix", [])
        exclude_domains = set(service.get("exclude_domain", []))
        exclude_ip_cidrs = set(service.get("exclude_ip_cidr", []))

        if exclude_suffixes:
            domain_suffixes = [
                suffix
                for suffix in domain_suffixes
                if not any(is_same_or_subdomain(suffix, root) for root in exclude_suffixes)
            ]
            domains = [
                domain
                for domain in domains
                if not any(is_same_or_subdomain(domain, root) for root in exclude_suffixes)
            ]

        if exclude_domains:
            domains = [domain for domain in domains if domain not in exclude_domains]

        if exclude_ip_cidrs:
            ip_cidrs = [ip for ip in ip_cidrs if ip not in exclude_ip_cidrs]

    return domain_suffixes, domains, ip_cidrs


def build_cn_rule_set() -> None:
    upstream_suffixes, upstream_domains, upstream_keywords = parse_loyalsoldier(fetch(UPSTREAM["cn"]))
    rule_set = build_source(upstream_suffixes, upstream_domains, upstream_keywords)
    write_rule_set("cn", rule_set)


def build_proxy_rule_set() -> None:
    config = load_json(PROXY_SERVICE_FILE)
    services = config.get("services", {})
    proxy = config.get("proxy", {})
    include_services = proxy.get("include", [])

    if not include_services:
        raise ValueError(f"No proxy service groups configured in {PROXY_SERVICE_FILE}")

    missing_services = [name for name in include_services if name not in services]
    if missing_services:
        raise ValueError(f"Missing service definitions: {', '.join(missing_services)}")

    upstream_suffixes, upstream_domains, _ = parse_loyalsoldier(fetch(UPSTREAM["proxy"]))
    domain_suffixes, domains, ip_cidrs = collect_proxy_domains(
        upstream_suffixes,
        upstream_domains,
        include_services,
        services,
    )
    rule_set = build_source(domain_suffixes, domains, [], ip_cidrs)
    write_rule_set("proxy", rule_set)


def main() -> None:
    build_proxy_rule_set()
    build_cn_rule_set()
    print("merge + dedup complete")


if __name__ == "__main__":
    main()
