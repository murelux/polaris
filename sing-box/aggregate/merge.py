import json
import ipaddress
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

RULE_SET_VERSION = 4  # sing-box headless rule-set source format version
AGGREGATE_DIR = Path(__file__).resolve().parent
SING_BOX_DIR = AGGREGATE_DIR.parent
CURATED_DIR = SING_BOX_DIR / "manual"
CN_CURATED_FILE = CURATED_DIR / "curated-cn.json"
PROXY_CURATED_FILE = CURATED_DIR / "curated-proxy.json"
DIRECT_CURATED_FILE = CURATED_DIR / "flow-direct.json"
CN_AUTOMATED_FILE = AGGREGATE_DIR / "automated-cn.json"
PROXY_AUTOMATED_FILE = AGGREGATE_DIR / "automated-proxy.json"
MERGED_CN_FILE = AGGREGATE_DIR / "merged-cn.json"
MERGED_PROXY_FILE = AGGREGATE_DIR / "merged-proxy.json"
MERGED_DIRECT_FILE = AGGREGATE_DIR / "merged-direct.json"
RULE_VALUE_FIELDS = ("domain_suffix", "domain", "domain_keyword", "ip_cidr")
RULE_MATCH_FIELDS = ("match_domain_suffix", "match_domain")
RULE_EXCLUSION_FIELDS = (
    "exclude_domain_suffix",
    "exclude_domain",
    "exclude_domain_keyword",
    "exclude_ip_cidr",
)
EXTRA_RULES_FIELD = "extra_rules"
PROXY_FLOW_ALLOWED_FIELDS = {*RULE_MATCH_FIELDS, *RULE_VALUE_FIELDS, *RULE_EXCLUSION_FIELDS}
FLOW_NAME_PATTERN = re.compile(r"^[a-z0-9][a-z0-9-]*$")

UPSTREAM = {
    "proxy": "https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/proxy-list.txt",
    "cn": "https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/direct-list.txt",
    "google_cn": "https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/google-cn.txt",
    "geoip_cn_dat": "https://github.com/v2fly/geoip/releases/latest/download/cn.dat",
}


def normalize_domain(value: str) -> str:
    return value.strip().lstrip(".").rstrip(".").lower()


def validate_ip_cidrs(path: Path, field_name: str, values: list[str]) -> None:
    for item in values:
        try:
            ipaddress.ip_network(item.strip(), strict=False)
        except ValueError as exc:
            raise ValueError(f"Invalid CIDR '{item}' in {path} field '{field_name}'") from exc


def fetch_bytes(url: str, retries: int = 3) -> bytes:
    last_exc: Exception | None = None
    for attempt in range(1, retries + 1):
        print(f"Fetching {url} (attempt {attempt}/{retries})...")
        try:
            with urllib.request.urlopen(url, timeout=60) as response:
                return response.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_exc = exc
            if attempt < retries:
                time.sleep(2 ** (attempt - 1))
    raise RuntimeError(f"Failed to fetch upstream URL after {retries} attempts: {url}") from last_exc


def fetch(url: str, retries: int = 3) -> list[str]:
    try:
        return fetch_bytes(url, retries=retries).decode("utf-8").splitlines()
    except UnicodeDecodeError as exc:
        raise RuntimeError(f"Failed to decode upstream URL as UTF-8: {url}") from exc


def parse_loyalsoldier(lines: list[str]) -> tuple[list[str], list[str], list[str]]:
    domain_suffixes: list[str] = []
    domains: list[str] = []
    keywords: list[str] = []

    for raw_line in lines:
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("full:"):
            domain = normalize_domain(line[5:])
            if domain:
                domains.append(domain)
        elif line.startswith("keyword:"):
            keyword = line[8:].strip().lower()
            if keyword:
                keywords.append(keyword)
        elif line.startswith("domain:"):
            suffix = normalize_domain(line[7:])
            if suffix:
                domain_suffixes.append(suffix)
        elif line.startswith("regexp:"):
            continue
        else:
            suffix = normalize_domain(line)
            if suffix:
                domain_suffixes.append(suffix)

    return domain_suffixes, domains, keywords


def load_json(path: Path) -> dict:
    with path.open(encoding="utf-8-sig") as file:
        return json.load(file)


def load_rule_set(path: Path) -> dict:
    rule_set = load_json(path)
    rules = rule_set.get("rules")
    version = rule_set.get("version", RULE_SET_VERSION)

    if version != RULE_SET_VERSION:
        raise ValueError(f"Unsupported rule-set version in {path}: {version}")
    if not isinstance(rules, list):
        raise ValueError(f"Invalid rule-set in {path}: missing rules array")
    validate_rule_set_rules(path, rules)

    return {"version": RULE_SET_VERSION, "rules": rules}


def validate_string_list(path: Path, field_name: str, value) -> None:
    if not isinstance(value, list) or any(not isinstance(item, str) for item in value):
        raise ValueError(f"Invalid '{field_name}' in {path}: expected a list of strings")


def validate_rule_set_rules(path: Path, rules: list[dict]) -> None:
    for index, rule in enumerate(rules, start=1):
        if not isinstance(rule, dict):
            raise ValueError(f"Invalid rule #{index} in {path}: expected an object")
        for field_name, value in rule.items():
            if field_name not in RULE_VALUE_FIELDS:
                raise ValueError(
                    f"Unsupported field '{field_name}' in {path} rule #{index}. "
                    f"Allowed fields: {', '.join(RULE_VALUE_FIELDS)}"
                )
            validate_string_list(path, field_name, value)
            if field_name == "ip_cidr":
                validate_ip_cidrs(path, field_name, value)


def validate_mapping_fields(path: Path, name: str, payload: dict, allowed_fields: set[str]) -> None:
    for field_name, value in payload.items():
        if field_name not in allowed_fields:
            raise ValueError(
                f"Unsupported field '{field_name}' in {path} entry '{name}'. "
                f"Allowed fields: {', '.join(sorted(allowed_fields))}"
            )
        validate_string_list(path, field_name, value)
        if field_name in {"ip_cidr", "exclude_ip_cidr"}:
            validate_ip_cidrs(path, field_name, value)


def validate_extra_rules(path: Path, owner_name: str, value) -> list[dict]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"Invalid {EXTRA_RULES_FIELD} in {path} {owner_name}: expected a list")
    for index, rule in enumerate(value, start=1):
        if not isinstance(rule, dict):
            raise ValueError(
                f"Invalid {EXTRA_RULES_FIELD} in {path} {owner_name} item #{index}: expected an object"
            )
    return value


def validate_proxy_config(path: Path, config: dict) -> dict:
    allowed_top_level_fields = {"flows"}
    unexpected_top_level_fields = sorted(set(config) - allowed_top_level_fields)
    if unexpected_top_level_fields:
        raise ValueError(
            f"Unsupported top-level field(s) in {path}: {', '.join(unexpected_top_level_fields)}. "
            f"Allowed fields: {', '.join(sorted(allowed_top_level_fields))}"
        )

    flows = config.get("flows")

    if not isinstance(flows, dict) or not flows:
        raise ValueError(f"Invalid {path}: 'flows' must be a non-empty object")

    for flow_name, flow in flows.items():
        if not FLOW_NAME_PATTERN.fullmatch(flow_name):
            raise ValueError(
                f"Invalid flow name '{flow_name}' in {path}. "
                "Use lowercase letters, digits, and hyphens only."
            )
        if not isinstance(flow, dict):
            raise ValueError(f"Invalid flow '{flow_name}' in {path}: expected an object")
        validate_extra_rules(path, f"flow '{flow_name}'", flow.get(EXTRA_RULES_FIELD))
        flow_fields = {field_name: value for field_name, value in flow.items() if field_name != EXTRA_RULES_FIELD}
        validate_mapping_fields(path, flow_name, flow_fields, PROXY_FLOW_ALLOWED_FIELDS)

    known_curated_files = {CN_CURATED_FILE.name, PROXY_CURATED_FILE.name}
    unexpected_curated_files = []
    for curated_path in CURATED_DIR.glob("curated-*.json"):
        if curated_path.name in known_curated_files:
            continue
        unexpected_curated_files.append(curated_path.name)

    if unexpected_curated_files:
        raise ValueError(
            f"Unexpected proxy override files in {CURATED_DIR}: {', '.join(sorted(unexpected_curated_files))}. "
            f"Proxy rules are now maintained only in {PROXY_CURATED_FILE.name}."
        )

    return flows


def first_rule(rule_set: dict, *, source_name: str) -> dict:
    rules = rule_set.get("rules", [])
    if not rules:
        raise ValueError(f"{source_name} is empty")
    return rules[0]


def is_same_or_subdomain(domain: str, root: str) -> bool:
    domain = normalize_domain(domain)
    root = normalize_domain(root)
    return bool(domain and root) and (domain == root or domain.endswith(f".{root}"))


def remove_child_suffixes(suffixes: list[str]) -> list[str]:
    suffix_set = {normalized for item in suffixes if (normalized := normalize_domain(item))}
    result = []
    for domain in suffix_set:
        parts = domain.split(".")
        is_redundant = any(".".join(parts[index:]) in suffix_set for index in range(1, len(parts)))
        if not is_redundant:
            result.append(domain)
    return sorted(result)


def remove_suffix_covered_domains(domains: list[str], suffixes: list[str]) -> list[str]:
    suffix_set = {normalized for item in suffixes if (normalized := normalize_domain(item))}
    result = []
    for domain in {normalized for item in domains if (normalized := normalize_domain(item))}:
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
    domain_suffixes = sorted({normalized for item in domain_suffixes if (normalized := normalize_domain(item))})
    domains = sorted({normalized for item in domains if (normalized := normalize_domain(item))})
    keywords = sorted({item.strip().lower() for item in keywords if item.strip()})
    ip_cidrs = sorted({str(ipaddress.ip_network(item.strip(), strict=False)) for item in (ip_cidrs or [])})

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


def merge_rule_sets(*rule_sets: dict) -> dict:
    rules: list[dict] = []
    for rule_set in rule_sets:
        rules.extend(rule_set.get("rules", []))
    return {"version": RULE_SET_VERSION, "rules": rules}


def build_passthrough_rule_set(extra_rules: list[dict]) -> dict:
    return {"version": RULE_SET_VERSION, "rules": extra_rules}


def write_rule_set(path: Path, rule_set: dict) -> None:
    print(f"Writing {path}...")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(rule_set, file, indent=2, ensure_ascii=False)
        file.write("\n")


def write_json_file(path: Path, payload: dict) -> None:
    print(f"Writing {path}...")
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(payload, file, indent=2, ensure_ascii=False)
        file.write("\n")


def read_proto_varint(data: bytes, offset: int) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        if offset >= len(data):
            raise ValueError("Unexpected end of protobuf data while reading varint")
        chunk = data[offset]
        offset += 1
        value |= (chunk & 0x7F) << shift
        if chunk < 0x80:
            return value, offset
        shift += 7
        if shift > 63:
            raise ValueError("Invalid protobuf varint: too many bytes")


def iter_proto_fields(data: bytes):
    offset = 0
    while offset < len(data):
        key, offset = read_proto_varint(data, offset)
        field_number = key >> 3
        wire_type = key & 0x07

        if wire_type == 0:
            value, offset = read_proto_varint(data, offset)
        elif wire_type == 1:
            end = offset + 8
            if end > len(data):
                raise ValueError("Unexpected end of protobuf data while reading 64-bit field")
            value = data[offset:end]
            offset = end
        elif wire_type == 2:
            size, offset = read_proto_varint(data, offset)
            end = offset + size
            if end > len(data):
                raise ValueError("Unexpected end of protobuf data while reading length-delimited field")
            value = data[offset:end]
            offset = end
        elif wire_type == 5:
            end = offset + 4
            if end > len(data):
                raise ValueError("Unexpected end of protobuf data while reading 32-bit field")
            value = data[offset:end]
            offset = end
        else:
            raise ValueError(f"Unsupported protobuf wire type: {wire_type}")

        yield field_number, wire_type, value


def parse_v2fly_cidr_message(data: bytes) -> str:
    ip_bytes = None
    prefix = None
    for field_number, wire_type, value in iter_proto_fields(data):
        if field_number == 1 and wire_type == 2:
            ip_bytes = value
        elif field_number == 2 and wire_type == 0:
            prefix = value

    if ip_bytes is None or prefix is None:
        raise ValueError("Invalid v2fly CIDR message: missing ip or prefix")

    return f"{ipaddress.ip_address(ip_bytes)}/{prefix}"


def parse_v2fly_geoip_message(data: bytes) -> tuple[str | None, list[str]]:
    country_code = None
    cidrs: list[str] = []
    for field_number, wire_type, value in iter_proto_fields(data):
        if field_number == 1 and wire_type == 2:
            country_code = value.decode("utf-8")
        elif field_number == 2 and wire_type == 2:
            cidrs.append(parse_v2fly_cidr_message(value))
    return country_code, cidrs


def fetch_v2fly_geoip_cn() -> list[str]:
    print(f"Decoding {UPSTREAM['geoip_cn_dat']} via v2fly/geoip protobuf format...")
    data = fetch_bytes(UPSTREAM["geoip_cn_dat"])
    cidrs: list[str] = []

    for field_number, wire_type, value in iter_proto_fields(data):
        if field_number != 1 or wire_type != 2:
            continue
        country_code, entry_cidrs = parse_v2fly_geoip_message(value)
        if country_code and country_code.casefold() == "cn":
            cidrs.extend(entry_cidrs)

    if not cidrs:
        raise ValueError(f"v2fly geoip cn.dat did not contain a 'cn' entry: {UPSTREAM['geoip_cn_dat']}")

    return sorted(set(cidrs))


def cleanup_stale_generated_files() -> None:
    keep_generated_files = {
        CN_AUTOMATED_FILE.name,
        PROXY_AUTOMATED_FILE.name,
        MERGED_CN_FILE.name,
        MERGED_PROXY_FILE.name,
        MERGED_DIRECT_FILE.name,
    }
    legacy_generated_files = {
        "cn.json",
        "proxy.json",
        "flow-cn.json",
        "flow-cn-merged.json",
        "cn-automated.json",
        "proxy-automated.json",
        "us-automated.json",
        "uk-automated.json",
        "jp-automated.json",
        "flow-proxy-us.json",
        "merged-proxy-us.json",
        "merged-proxy-uk.json",
        "merged-proxy-jp.json",
        "合成-cn.json",
        "合成-proxy-us.json",
    }

    for path in AGGREGATE_DIR.glob("*.json"):
        if path.name in keep_generated_files:
            continue
        if (
            path.name in legacy_generated_files
            or path.name.startswith("automated-")
            or path.name.startswith("merged-")
            or path.name.startswith("合成-")
            or path.name.endswith("-automated.json")
        ):
            path.unlink()


def create_rule_values() -> dict[str, list[str]]:
    return {field: [] for field in RULE_VALUE_FIELDS}


def extend_rule_values(target: dict[str, list[str]], source: dict) -> None:
    for field in RULE_VALUE_FIELDS:
        target[field].extend(source.get(field, []))


def apply_rule_value_exclusions(target: dict[str, list[str]], source: dict) -> None:
    exclude_suffixes = [normalized for item in source.get("exclude_domain_suffix", []) if (normalized := normalize_domain(item))]
    exclude_domains = {normalized for item in source.get("exclude_domain", []) if (normalized := normalize_domain(item))}
    exclude_keywords = {item.strip().lower() for item in source.get("exclude_domain_keyword", []) if item.strip()}
    exclude_ip_cidrs: dict[int, list] = {4: [], 6: []}
    for value in source.get("exclude_ip_cidr", []):
        network = ipaddress.ip_network(value.strip(), strict=False)
        exclude_ip_cidrs[network.version].append(network)

    if exclude_suffixes:
        target["domain_suffix"] = [
            suffix
            for suffix in target["domain_suffix"]
            if not any(is_same_or_subdomain(suffix, root) for root in exclude_suffixes)
        ]
        target["domain"] = [
            domain
            for domain in target["domain"]
            if not any(is_same_or_subdomain(domain, root) for root in exclude_suffixes)
        ]

    if exclude_domains:
        target["domain"] = [
            domain for domain in target["domain"] if normalize_domain(domain) not in exclude_domains
        ]

    if exclude_keywords:
        target["domain_keyword"] = [
            keyword for keyword in target["domain_keyword"] if keyword.strip().lower() not in exclude_keywords
        ]

    if exclude_ip_cidrs[4] or exclude_ip_cidrs[6]:
        filtered_ips = []
        for ip in target["ip_cidr"]:
            network = ipaddress.ip_network(ip.strip(), strict=False)
            if any(network.subnet_of(excl_net) for excl_net in exclude_ip_cidrs[network.version]):
                continue
            filtered_ips.append(ip)
        target["ip_cidr"] = filtered_ips


def subtract_rule_values(rule: dict, baseline: dict) -> dict:
    result = {}
    baseline_suffixes = baseline.get("domain_suffix", [])
    baseline_domains = set(baseline.get("domain", []))
    baseline_keywords = set(baseline.get("domain_keyword", []))
    baseline_ip_cidrs = {
        4: [],
        6: [],
    }
    for value in baseline.get("ip_cidr", []):
        network = ipaddress.ip_network(value, strict=False)
        baseline_ip_cidrs[network.version].append(network)

    domain_suffixes = [
        suffix
        for suffix in rule.get("domain_suffix", [])
        if not any(is_same_or_subdomain(suffix, root) for root in baseline_suffixes)
    ]
    if domain_suffixes:
        result["domain_suffix"] = domain_suffixes

    domains = []
    for domain in rule.get("domain", []):
        if domain in baseline_domains:
            continue
        if any(is_same_or_subdomain(domain, root) for root in baseline_suffixes):
            continue
        domains.append(domain)
    if domains:
        result["domain"] = domains

    keywords = [keyword for keyword in rule.get("domain_keyword", []) if keyword not in baseline_keywords]
    if keywords:
        result["domain_keyword"] = keywords

    ip_cidrs = []
    for value in rule.get("ip_cidr", []):
        network = ipaddress.ip_network(value, strict=False)
        if any(network.subnet_of(base_network) for base_network in baseline_ip_cidrs[network.version]):
            continue
        ip_cidrs.append(value)
    if ip_cidrs:
        result["ip_cidr"] = ip_cidrs

    return result


def subtract_rule_set(rule_set: dict, baseline_rule_set: dict) -> dict:
    baseline_rule = first_rule(baseline_rule_set, source_name="baseline rule-set")
    cleaned_rules = []
    for rule in rule_set.get("rules", []):
        cleaned_rule = subtract_rule_values(rule, baseline_rule)
        if cleaned_rule:
            cleaned_rules.append(cleaned_rule)
    return {"version": RULE_SET_VERSION, "rules": cleaned_rules}


def collect_proxy_rule_values(
    upstream_suffixes: list[str],
    upstream_domains: list[str],
    config: dict,
) -> dict[str, list[str]]:
    rule_values = create_rule_values()
    match_suffixes = config.get("match_domain_suffix", [])
    match_domains = set(config.get("match_domain", []))

    selected_suffixes = [
        suffix
        for suffix in upstream_suffixes
        if any(is_same_or_subdomain(suffix, root) for root in match_suffixes)
    ]
    selected_domains = [
        domain
        for domain in upstream_domains
        if domain in match_domains or any(is_same_or_subdomain(domain, root) for root in match_suffixes)
    ]

    rule_values["domain_suffix"].extend(selected_suffixes)
    rule_values["domain"].extend(selected_domains)
    extend_rule_values(rule_values, config)
    apply_rule_value_exclusions(rule_values, config)
    return rule_values


def build_cn_exclusions(proxy_flows: dict[str, dict]) -> dict[str, list[str]]:
    google_cn_suffixes, google_cn_domains, google_cn_keywords = parse_loyalsoldier(fetch(UPSTREAM["google_cn"]))
    exclusions: dict[str, list[str]] = {
        "exclude_domain_suffix": list(google_cn_suffixes),
        "exclude_domain": list(google_cn_domains),
        "exclude_domain_keyword": list(google_cn_keywords),
        "exclude_ip_cidr": [],
    }
    for rule_set in proxy_flows.values():
        for rule in rule_set.get("rules", []):
            exclusions["exclude_domain_suffix"].extend(rule.get("domain_suffix", []))
            exclusions["exclude_domain"].extend(rule.get("domain", []))
            exclusions["exclude_domain_keyword"].extend(rule.get("domain_keyword", []))
            exclusions["exclude_ip_cidr"].extend(rule.get("ip_cidr", []))
    return exclusions


def build_cn_automated_rule_set(cn_exclusions: dict[str, list[str]]) -> dict:
    upstream_suffixes, upstream_domains, upstream_keywords = parse_loyalsoldier(fetch(UPSTREAM["cn"]))
    rule_values = create_rule_values()
    rule_values["domain_suffix"].extend(upstream_suffixes)
    rule_values["domain"].extend(upstream_domains)
    rule_values["domain_keyword"].extend(upstream_keywords)
    apply_rule_value_exclusions(rule_values, cn_exclusions)

    rule_set = build_source(
        rule_values["domain_suffix"],
        rule_values["domain"],
        rule_values["domain_keyword"],
    )
    if not rule_set["rules"]:
        raise ValueError(f"CN automated rule-set resolved to an empty result from {UPSTREAM['cn']}")
    write_rule_set(CN_AUTOMATED_FILE, rule_set)
    return rule_set


def build_flow_cn_rule_set(cn_automated_rule_set: dict, cn_exclusions: dict[str, list[str]] | None = None) -> None:
    curated_payload = load_json(CN_CURATED_FILE)
    allowed_top_level_fields = {"version", "rules", EXTRA_RULES_FIELD, *RULE_EXCLUSION_FIELDS}
    unexpected_top_level_fields = sorted(set(curated_payload) - allowed_top_level_fields)
    if unexpected_top_level_fields:
        raise ValueError(
            f"Unsupported top-level field(s) in {CN_CURATED_FILE}: "
            f"{', '.join(unexpected_top_level_fields)}. "
            f"Allowed fields: {', '.join(sorted(allowed_top_level_fields))}"
        )
    exclusion_fields = {
        field_name: curated_payload[field_name]
        for field_name in RULE_EXCLUSION_FIELDS
        if field_name in curated_payload
    }
    if exclusion_fields:
        validate_mapping_fields(CN_CURATED_FILE, "top-level exclusions", exclusion_fields, set(RULE_EXCLUSION_FIELDS))
    curated_rule_set = load_rule_set(CN_CURATED_FILE)
    extra_rules = validate_extra_rules(CN_CURATED_FILE, "top-level config", curated_payload.get(EXTRA_RULES_FIELD))
    automated_rule = first_rule(cn_automated_rule_set, source_name="CN automated rule-set")
    geoip_cn_cidrs = fetch_v2fly_geoip_cn()
    cn_values = create_rule_values()
    extend_rule_values(cn_values, automated_rule)
    cn_values["ip_cidr"].extend(geoip_cn_cidrs)
    if exclusion_fields:
        apply_rule_value_exclusions(cn_values, exclusion_fields)
    cn_with_geoip_rule_set = build_source(
        cn_values["domain_suffix"],
        cn_values["domain"],
        cn_values["domain_keyword"],
        cn_values["ip_cidr"],
    )
    if cn_exclusions or exclusion_fields:
        filtered_curated_rules = []
        for rule in curated_rule_set.get("rules", []):
            curated_values = create_rule_values()
            extend_rule_values(curated_values, rule)
            if cn_exclusions:
                apply_rule_value_exclusions(curated_values, cn_exclusions)
            if exclusion_fields:
                apply_rule_value_exclusions(curated_values, exclusion_fields)
            filtered_set = build_source(
                curated_values["domain_suffix"],
                curated_values["domain"],
                curated_values["domain_keyword"],
                curated_values["ip_cidr"],
            )
            filtered_curated_rules.extend(filtered_set.get("rules", []))
        curated_rule_set = {"version": RULE_SET_VERSION, "rules": filtered_curated_rules}
    curated_rule_set = subtract_rule_set(curated_rule_set, cn_with_geoip_rule_set)
    extra_rule_set = build_passthrough_rule_set(extra_rules)
    flow_cn_rule_set = merge_rule_sets(curated_rule_set, extra_rule_set, cn_with_geoip_rule_set)
    write_rule_set(MERGED_CN_FILE, flow_cn_rule_set)


def build_flow_direct_rule_set() -> None:
    curated_payload = load_json(DIRECT_CURATED_FILE)
    allowed_top_level_fields = {"version", "rules", EXTRA_RULES_FIELD}
    unexpected_top_level_fields = sorted(set(curated_payload) - allowed_top_level_fields)
    if unexpected_top_level_fields:
        raise ValueError(
            f"Unsupported top-level field(s) in {DIRECT_CURATED_FILE}: "
            f"{', '.join(unexpected_top_level_fields)}. "
            f"Allowed fields: {', '.join(sorted(allowed_top_level_fields))}"
        )
    curated_rule_set = load_rule_set(DIRECT_CURATED_FILE)
    extra_rules = validate_extra_rules(
        DIRECT_CURATED_FILE, "top-level config", curated_payload.get(EXTRA_RULES_FIELD)
    )

    rule_values = create_rule_values()
    for rule in curated_rule_set.get("rules", []):
        extend_rule_values(rule_values, rule)

    normalized_rule_set = build_source(
        rule_values["domain_suffix"],
        rule_values["domain"],
        rule_values["domain_keyword"],
        rule_values["ip_cidr"],
    )
    if not normalized_rule_set["rules"] and not extra_rules:
        raise ValueError(f"Direct flow rule-set resolved to an empty result from {DIRECT_CURATED_FILE}")

    flow_direct_rule_set = merge_rule_sets(
        build_passthrough_rule_set(extra_rules),
        normalized_rule_set,
    )
    write_rule_set(MERGED_DIRECT_FILE, flow_direct_rule_set)


def build_proxy_rule_sets() -> tuple[list[str], dict[str, dict]]:
    config = load_json(PROXY_CURATED_FILE)
    flows = validate_proxy_config(PROXY_CURATED_FILE, config)

    upstream_suffixes, upstream_domains, _ = parse_loyalsoldier(fetch(UPSTREAM["proxy"]))
    automated_flows: dict[str, dict] = {}
    merged_flows: dict[str, dict] = {}
    output_names: list[str] = []

    for flow_name, flow in flows.items():
        # Each proxy flow now carries its own upstream match selectors and local additions.
        rule_values = collect_proxy_rule_values(upstream_suffixes, upstream_domains, flow)
        extra_rules = validate_extra_rules(PROXY_CURATED_FILE, f"flow '{flow_name}'", flow.get(EXTRA_RULES_FIELD))

        automated_rule_set = build_source(
            rule_values["domain_suffix"],
            rule_values["domain"],
            rule_values["domain_keyword"],
            rule_values["ip_cidr"],
        )
        if not automated_rule_set["rules"] and not extra_rules:
            raise ValueError(f"Proxy flow '{flow_name}' resolved to an empty rule-set")

        automated_flows[flow_name] = automated_rule_set
        merged_flows[flow_name] = merge_rule_sets(
            build_passthrough_rule_set(extra_rules),
            automated_rule_set,
        )
        output_names.append(flow_name)

    write_json_file(PROXY_AUTOMATED_FILE, {"flows": automated_flows})
    write_json_file(MERGED_PROXY_FILE, {"flows": merged_flows})
    cleanup_stale_generated_files()
    return output_names, merged_flows


def main() -> None:
    proxy_flow_names, merged_proxy_flows = build_proxy_rule_sets()
    cn_exclusions = build_cn_exclusions(merged_proxy_flows)
    cn_automated_rule_set = build_cn_automated_rule_set(cn_exclusions)
    build_flow_cn_rule_set(cn_automated_rule_set, cn_exclusions)
    build_flow_direct_rule_set()
    print("merge + dedup complete:", ", ".join(["cn", "direct", *proxy_flow_names]))


if __name__ == "__main__":
    main()
