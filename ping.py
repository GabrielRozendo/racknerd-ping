import argparse
import platform
import re
import statistics
import subprocess


TARGETS = [
    {"region": "Los Angeles DC-02", "ip": "204.13.154.3"},
    {"region": "Los Angeles DC-03", "ip": "107.174.51.158"},
    {"region": "San Jose, CA", "ip": "192.210.207.88"},
    {"region": "Seattle, WA", "ip": "192.3.253.2"},
    {"region": "Dallas, TX", "ip": "198.23.249.100"},
    {"region": "Chicago, IL", "ip": "198.23.228.15"},
    {"region": "New York", "ip": "192.3.81.8"},
    {"region": "Ashburn, VA", "ip": "192.3.254.158"},
    {"region": "Atlanta, GA", "ip": "107.173.164.160"},
    {"region": "Toronto, ON", "ip": "167.160.186.8"},
    {"region": "Strasbourg, FR", "ip": "45.95.173.2"},
    {"region": "Amsterdam, NL", "ip": "23.94.101.88"},
    {"region": "Dublin, IE", "ip": "23.95.225.2"},
]


def parse_ms(output: str):
    # Works for macOS/Linux single-reply lines (time=12.3 ms).
    matches = re.findall(r"time[=<]\s*([\d.]+)\s*ms",
                         output, flags=re.IGNORECASE)
    if matches:
        return [float(value) for value in matches]

    # macOS/BSD summary line:
    # round-trip min/avg/max/stddev = 148.597/148.597/148.597/0.000 ms
    unix_avg = re.search(
        r"(?:round-trip|rtt)\s+min/avg/max(?:/mdev|/stddev)?\s*=\s*[\d.]+/([\d.]+)/",
        output,
        flags=re.IGNORECASE,
    )
    if unix_avg:
        return [float(unix_avg.group(1))]

    # Windows summary line: Average = 12ms
    win_average = re.search(r"Average\s*=\s*(\d+)\s*ms",
                            output, flags=re.IGNORECASE)
    if win_average:
        return [float(win_average.group(1))]
    return []


def ping_once(ip: str, timeout_sec: int):
    system = platform.system().lower()
    if system == "windows":
        cmd = ["ping", "-n", "1", "-w", str(timeout_sec * 1000), ip]
    elif system == "darwin":
        # On macOS, -W expects timeout in milliseconds.
        cmd = ["ping", "-c", "1", "-W", str(timeout_sec * 1000), ip]
    else:
        # On Linux, -W expects timeout in seconds.
        cmd = ["ping", "-c", "1", "-W", str(timeout_sec), ip]

    process = subprocess.run(cmd, capture_output=True,
                             text=True, encoding="utf-8", errors="ignore")
    output = f"{process.stdout}\n{process.stderr}"
    samples = parse_ms(output)
    if not samples:
        return None
    return samples[0]


def main():
    parser = argparse.ArgumentParser(
        description="RackNerd region latency test by IP.")
    parser.add_argument(
        "-c",
        "--count",
        type=int,
        default=3,
        help="Number of ping requests per IP to calculate average (default: 3).",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=int,
        default=2,
        help="Timeout in seconds for each ping attempt (default: 2).",
    )
    args = parser.parse_args()

    if args.count < 1:
        raise SystemExit("Error: --count must be >= 1.")
    if args.timeout < 1:
        raise SystemExit("Error: --timeout must be >= 1.")

    results = []
    total_steps = len(TARGETS) * args.count
    completed_steps = 0

    for target in TARGETS:
        samples = []
        for attempt in range(1, args.count + 1):
            completed_steps += 1
            percent = (completed_steps / total_steps) * 100
            status_line = (
                f"{percent:5.1f}% | Testing {target['region']} ({target['ip']}) "
                f"[{attempt}/{args.count}]"
            )
            print(f"\r{status_line:<80}", end="\r", flush=True)
            ms = ping_once(target["ip"], args.timeout)
            if ms is not None:
                samples.append(ms)

        if samples:
            avg_ms = sum(samples) / len(samples)
            median_ms = statistics.median(samples)
            min_ms = min(samples)
            max_ms = max(samples)
        else:
            avg_ms = None
            median_ms = None
            min_ms = None
            max_ms = None

        results.append(
            {
                "region": target["region"],
                "ip": target["ip"],
                "avg_ms": avg_ms,
                "median_ms": median_ms,
                "min_ms": min_ms,
                "max_ms": max_ms,
            }
        )

    print("\r" + " " * 80 + "\r", end="", flush=True)

    results.sort(key=lambda item: item["avg_ms"]
                 if item["avg_ms"] is not None else float("inf"))

    print(
        f"\nResults (average of {args.count} ping(s) per IP, closest first):\n")
    print(
        f"{'Region':<22} {'IP':<15} {'Min':>8} {'Max':>8} {'Avg':>8} {'Median':>8}"
    )
    print("-" * 87)
    for item in results:
        if item["avg_ms"] is None or item["median_ms"] is None:
            min_v = max_v = avg_v = median_v = "failed"
        else:
            min_v = f"{item['min_ms']:.2f}"
            max_v = f"{item['max_ms']:.2f}"
            avg_v = f"{item['avg_ms']:.2f}"
            median_v = f"{item['median_ms']:.2f}"

        print(
            f"{item['region']:<22} {item['ip']:<15} "
            f"{min_v:>8} {max_v:>8} {avg_v:>8} {median_v:>8}"
        )


if __name__ == "__main__":
    main()
