"""Build the plain-language PeerLink network experiment report."""

from __future__ import annotations

import csv
import textwrap
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages


ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "experiments" / "results"
SUMMARY_CSV = RESULTS / "container-lab-summary.csv"
GATEWAY_CSV = RESULTS / "gateway-baseline-summary.csv"
OUTPUT_PDF = RESULTS / "PeerLink-Network-Experiments-Report.pdf"

NAVY = "#14213d"
BLUE = "#2878b5"
ORANGE = "#f28e2b"
GREEN = "#2a9d8f"
RED = "#d1495b"
LIGHT = "#f5f7fa"
GRAY = "#556070"


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def new_page(title: str, subtitle: str | None = None):
    figure = plt.figure(figsize=(8.27, 11.69), facecolor="white")
    figure.text(0.08, 0.94, title, fontsize=23, fontweight="bold", color=NAVY)
    if subtitle:
        figure.text(0.08, 0.905, subtitle, fontsize=10.5, color=GRAY)
    figure.add_artist(plt.Line2D([0.08, 0.92], [0.89, 0.89], color=BLUE, linewidth=2))
    return figure


def add_wrapped_text(figure, x, y, text, width=88, size=11, color="#222222", weight="normal", spacing=0.025):
    lines: list[str] = []
    for paragraph in text.split("\n"):
        if not paragraph:
            lines.append("")
        else:
            lines.extend(textwrap.wrap(paragraph, width=width))
    figure.text(x, y, "\n".join(lines), fontsize=size, color=color, fontweight=weight,
                va="top", linespacing=1.35)
    return y - max(1, len(lines)) * spacing


def add_bullets(figure, x, y, items, width=82, size=10.5):
    for item in items:
        wrapped = textwrap.wrap(item, width=width)
        figure.text(x, y, "•", fontsize=size + 1, color=BLUE, va="top")
        figure.text(x + 0.025, y, "\n".join(wrapped), fontsize=size, color="#222222",
                    va="top", linespacing=1.35)
        y -= (len(wrapped) * 0.026) + 0.018
    return y


def add_footer(figure, page_number: int):
    figure.text(0.08, 0.035, "PeerLink | Network experiments", fontsize=8.5, color=GRAY)
    figure.text(0.92, 0.035, str(page_number), fontsize=8.5, color=GRAY, ha="right")


def build_report():
    summary = read_rows(SUMMARY_CSV)
    gateway = read_rows(GATEWAY_CSV)
    scenarios = [row["scenario"] for row in summary]
    labels = [name.replace("_", " ").title() for name in scenarios]
    rtt = [float(row["average_rtt_ms"]) for row in summary]
    jitter = [float(row["average_jitter_ms"]) for row in summary]
    loss = [float(row["average_packet_loss_percent"]) for row in summary]
    throughput = [float(row["average_received_mbps"]) for row in summary]
    retransmits = [int(float(row["total_retransmits"])) for row in summary]

    with PdfPages(OUTPUT_PDF) as pdf:
        # Page 1: executive summary
        fig = new_page("PeerLink Network Experiments", "Muhammad Ibrahim Khalil | Report generated 15 December 2026")
        fig.text(0.08, 0.82, "What was completed", fontsize=16, fontweight="bold", color=NAVY)
        y = add_bullets(fig, 0.085, 0.78, [
            "A repeatable experiment framework was prepared for baseline, typical-internet, poor-mobile, and severe-network conditions.",
            "Python 3.13.17 and iperf3 3.22.1 were installed and verified. The project virtual environment and declared dependencies were installed.",
            "Two Linux containers were used as controlled endpoints. Delay, jitter, loss, and rate limits were applied in both directions with tc netem.",
            "Three ping and three iperf3 trials were recorded for each condition, producing 12 measured scenario rows plus raw command output.",
            "A separate real Wi-Fi baseline measured 90 pings from this computer to its default gateway.",
        ])
        fig.text(0.08, y - 0.01, "Headline findings", fontsize=16, fontweight="bold", color=NAVY)
        y = add_bullets(fig, 0.085, y - 0.055, [
            "Controlled average RTT rose from 0.164 ms at baseline to 560.376 ms in the severe profile.",
            "Controlled received TCP throughput fell from 3734.238 Mbit/s on the local virtual baseline to 0.186 Mbit/s in the severe profile.",
            "The real Wi-Fi gateway baseline returned all 90 replies with 0% loss and 1.767 ms overall average RTT.",
        ])
        fig.text(0.08, y - 0.005, "Important boundary", fontsize=16, fontweight="bold", color=RED)
        add_wrapped_text(fig, 0.08, y - 0.05,
                         "The controlled results demonstrate the experiment method and expected degradation trend. "
                         "They are not evidence of two physical PeerLink devices communicating over a LAN. "
                         "Physical-device application tests remain pending.", width=86, size=11)
        add_footer(fig, 1)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Page 2: method
        fig = new_page("Method and Evidence", "How the measurements were produced")
        fig.text(0.08, 0.83, "Controlled container lab", fontsize=16, fontweight="bold", color=NAVY)
        y = add_bullets(fig, 0.085, 0.79, [
            "Docker created one client and one server on an isolated Linux network.",
            "Both endpoints received the same tc netem profile on their outgoing interface, so round-trip delay includes impairment in both directions.",
            "Each profile ran three trials. Every trial used 20 ICMP requests and a 5-second single-stream TCP iperf3 transfer.",
            "Raw ping text, iperf3 JSON, and qdisc statistics were retained beside the parsed CSV results.",
        ])
        fig.text(0.08, y - 0.005, "Profiles", fontsize=16, fontweight="bold", color=NAVY)
        profile_text = (
            "Baseline: no artificial impairment\n"
            "Typical internet: 50 ms delay, 10 ms jitter, 0.5% random loss, 20 Mbit/s rate\n"
            "Poor mobile: 150 ms delay, 40 ms jitter, 3% random loss, 5 Mbit/s rate\n"
            "Severe: 300 ms delay, 100 ms jitter, 10% random loss, 1 Mbit/s rate"
        )
        y = add_wrapped_text(fig, 0.1, y - 0.05, profile_text, width=92, size=10.5, spacing=0.034)
        fig.text(0.08, y - 0.015, "Real gateway baseline", fontsize=16, fontweight="bold", color=NAVY)
        y = add_bullets(fig, 0.085, y - 0.06, [
            "The active Wi-Fi address was 192.168.18.66 and the default gateway was 192.168.18.1.",
            "Three runs of 30 pings were collected. This measures the local host-to-router path only.",
            "No second physical PeerLink peer or LAN iperf3 server was available during collection.",
        ])
        fig.text(0.08, y - 0.005, "Metric definitions", fontsize=16, fontweight="bold", color=NAVY)
        add_bullets(fig, 0.085, y - 0.055, [
            "RTT: average ping round-trip time in milliseconds.",
            "Jitter: average absolute difference between consecutive RTT samples.",
            "Loss: requested pings that received no reply, expressed as a percentage.",
            "Throughput: received TCP bits per second reported by iperf3, converted to Mbit/s.",
            "Retransmits: TCP retransmission count reported by iperf3 across the three runs.",
        ])
        add_footer(fig, 2)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Page 3: charts
        fig = new_page("Measured Trends", "Three controlled trials per scenario")
        grid = fig.add_gridspec(2, 2, left=0.10, right=0.92, bottom=0.10, top=0.84, hspace=0.42, wspace=0.32)
        colors = [GREEN, BLUE, ORANGE, RED]

        ax = fig.add_subplot(grid[0, 0])
        ax.bar(labels, rtt, color=colors)
        ax.set_title("Average RTT", fontweight="bold", color=NAVY)
        ax.set_ylabel("milliseconds")
        ax.tick_params(axis="x", rotation=25, labelsize=8)
        ax.grid(axis="y", alpha=0.25)

        ax = fig.add_subplot(grid[0, 1])
        ax.bar(labels, jitter, color=colors)
        ax.set_title("Mean absolute jitter", fontweight="bold", color=NAVY)
        ax.set_ylabel("milliseconds")
        ax.tick_params(axis="x", rotation=25, labelsize=8)
        ax.grid(axis="y", alpha=0.25)

        ax = fig.add_subplot(grid[1, 0])
        ax.bar(labels, loss, color=colors)
        ax.set_title("Observed ping loss", fontweight="bold", color=NAVY)
        ax.set_ylabel("percent")
        ax.tick_params(axis="x", rotation=25, labelsize=8)
        ax.grid(axis="y", alpha=0.25)

        ax = fig.add_subplot(grid[1, 1])
        ax.bar(labels, throughput, color=colors)
        ax.set_yscale("log")
        ax.set_title("Received TCP throughput", fontweight="bold", color=NAVY)
        ax.set_ylabel("Mbit/s, logarithmic scale")
        ax.tick_params(axis="x", rotation=25, labelsize=8)
        ax.grid(axis="y", alpha=0.25, which="both")

        add_footer(fig, 3)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Page 4: tables and interpretation
        fig = new_page("Results and Interpretation", "Measured values with scope-aware conclusions")
        ax = fig.add_axes([0.08, 0.56, 0.84, 0.27])
        ax.axis("off")
        table_data = [[labels[i], f"{rtt[i]:.3f}", f"{jitter[i]:.3f}", f"{loss[i]:.3f}",
                       f"{throughput[i]:.3f}", f"{retransmits[i]}"] for i in range(len(labels))]
        table = ax.table(cellText=table_data,
                         colLabels=["Scenario", "RTT ms", "Jitter ms", "Loss %", "Mbit/s", "Retransmits"],
                         loc="center", cellLoc="center", colLoc="center")
        table.auto_set_font_size(False)
        table.set_fontsize(8.5)
        table.scale(1, 1.65)
        for (row, _column), cell in table.get_celld().items():
            if row == 0:
                cell.set_facecolor(NAVY)
                cell.set_text_props(color="white", fontweight="bold")
            elif row % 2 == 0:
                cell.set_facecolor(LIGHT)

        fig.text(0.08, 0.50, "How to read these numbers", fontsize=16, fontweight="bold", color=NAVY)
        y = add_bullets(fig, 0.085, 0.46, [
            "RTT roughly reflects impairment on both outgoing directions: typical and poor-mobile averages are close to twice their configured one-way delays.",
            "Random loss varies in short samples. The severe profile observed 25% across 60 pings even though its configured probability was 10%; more repetitions would narrow uncertainty.",
            "Delay and loss reduce single-stream TCP performance because acknowledgements arrive later and dropped data must be retransmitted.",
            "The baseline retransmit count is unusually high because the virtual path attempted multi-gigabit throughput. It should not be compared directly with physical Wi-Fi capacity.",
        ])
        fig.text(0.08, y - 0.005, "Gateway baseline", fontsize=16, fontweight="bold", color=NAVY)
        gateway_text = ", ".join(
            f"run {row['run']}: {row['average_rtt_ms']} ms RTT, {row['loss_percent']}% loss"
            for row in gateway
        )
        add_wrapped_text(fig, 0.08, y - 0.05,
                         gateway_text + ". Across all runs: 90 replies from 90 requests, 0% loss, and 1.767 ms average RTT.",
                         width=88, size=10.5)
        add_footer(fig, 4)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

        # Page 5: reproducibility and remaining work
        fig = new_page("Reproduce and Extend the Work", "Commands, evidence locations, and remaining validation")
        fig.text(0.08, 0.83, "Key commands", fontsize=16, fontweight="bold", color=NAVY)
        command_text = (
            "Container lab:\n"
            "powershell -ExecutionPolicy Bypass -File experiments/scripts/run-container-lab.ps1\n\n"
            "Summarize container measurements:\n"
            "powershell -ExecutionPolicy Bypass -File experiments/scripts/summarize-container-lab.ps1\n\n"
            "Collect a physical target ping run:\n"
            "powershell -ExecutionPolicy Bypass -File experiments/scripts/run-ping.ps1 "
            "-Target <PEER_IP> -Scenario baseline -Run 1 -Count 30\n\n"
            "Collect physical iperf3 throughput:\n"
            "powershell -ExecutionPolicy Bypass -File experiments/scripts/run-iperf3.ps1 "
            "-Server <PEER_IP> -Scenario baseline -Run 1 -Seconds 30"
        )
        fig.text(0.09, 0.78, command_text, fontsize=8.8, family="monospace", color="#222222", va="top",
                 bbox=dict(boxstyle="round,pad=0.6", facecolor=LIGHT, edgecolor="#d5dbe5"))

        fig.text(0.08, 0.49, "Evidence locations", fontsize=16, fontweight="bold", color=NAVY)
        y = add_bullets(fig, 0.085, 0.45, [
            "experiments/<scenario>/ contains raw ping, iperf3 JSON, and qdisc records.",
            "experiments/results/container-lab-measurements.csv contains all controlled trial rows.",
            "experiments/results/container-lab-summary.csv contains scenario averages.",
            "experiments/results/gateway-baseline-summary.csv contains the three real gateway runs.",
        ])
        fig.text(0.08, y - 0.005, "Still required for final project claims", fontsize=16, fontweight="bold", color=RED)
        add_bullets(fig, 0.085, y - 0.055, [
            "Connect a second physical device to the same LAN, run PeerLink on both devices, and repeat each scenario three times with the same duration and payload.",
            "Collect physical ping, iperf3, chat, file-transfer, and later packet-capture evidence; update the team checklist only after that evidence is committed.",
        ])
        add_footer(fig, 5)
        pdf.savefig(fig, bbox_inches="tight")
        plt.close(fig)

    print(f"Report written to {OUTPUT_PDF}")


if __name__ == "__main__":
    build_report()
