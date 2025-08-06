#!/usr/bin/env python3
import os, time, subprocess, requests
import psutil
from datetime import datetime
from rich import box
from rich.console import Console, Group
from rich.layout import Layout
from rich.panel import Panel
from rich.table import Table
from rich.live import Live
from rich.align import Align
from rich.text import Text

# === CUMFIGURATION ===
INTERFACE = None  # Auto-detect
ALERT_PPS = 7000 #> you can also change this / i made it 7000 as i am using freakhost
ALERT_MBPS = 25 #> same here ^
DISCORD_WEBHOOK = "put your discord webhook here"
PCAP_DIR = "quest_pcaps"  # Local folder
TCPDUMP_DURATION = 15  # you can change this accordingly 

console = Console()

# Auto-detect main network interface (fixed this as you had to enter manually before & ik you skids dont even know where to find the nwif)
if INTERFACE is None:
    for name, stats in psutil.net_if_stats().items():
        if stats.isup and name != "lo":
            INTERFACE = name
            break

#Create the fucking pcap folder if it dont exist
os.makedirs(PCAP_DIR, exist_ok=True)

def bytes_to_mbps(b): return (b * 8) / 1024 / 1024

def send_discord_alert(title, msg):
    try:
        requests.post(DISCORD_WEBHOOK, json={
            "embeds": [{
                "title": title,
                "description": msg,
                "color": 16711680
            }]
        }, timeout=3)
    except Exception:
        pass

def geoip(ip):
    try:
        r = requests.get(f"https://ipinfo.io/{ip}/json", timeout=2)
        d = r.json()
        return f"{d.get('city', '')}, {d.get('region', '')}, {d.get('country', '')}"
    except:
        return "Unknown"

def trigger_pcap(reason):
    fname = os.path.join(PCAP_DIR, f"dump_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{reason}.pcap")
    subprocess.Popen(["timeout", str(TCPDUMP_DURATION), "tcpdump", "-i", INTERFACE, "-w", fname])
    return fname

def live_connections():
    out = subprocess.getoutput("ss -nt state established")
    ips = set()
    for line in out.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 5:
            ip = parts[4].split(":")[0]
            if ip != "127.0.0.1":
                ips.add(ip)
    return list(ips)[:10]

def get_stats():
    a = psutil.net_io_counters(pernic=True)[INTERFACE]
    time.sleep(1)
    b = psutil.net_io_counters(pernic=True)[INTERFACE]
    pps = (b.packets_recv + b.packets_sent) - (a.packets_recv + a.packets_sent)
    mb_in = bytes_to_mbps(b.bytes_recv - a.bytes_recv)
    mb_out = bytes_to_mbps(b.bytes_sent - a.bytes_sent)
    return pps, mb_in, mb_out

def build_layout(pps, mb_in, mb_out, conns, alerts, last_pcap):
    layout = Layout()
    layout.split_column(
        Layout(name="header", size=3),
        Layout(name="main", ratio=1),
        Layout(name="footer", size=3)
    )
    layout["main"].split_row(
        Layout(name="stats", ratio=2),
        Layout(name="conns", ratio=1)
    )

    layout["header"].update(Panel(Text("LukaNET Network Monitor", justify="center", style="bold cyan"), style="bold")) #THIS SHIT WAS A PAIN IN THE ASS

    tbl = Table(box=box.SIMPLE)
    tbl.add_column("Metric", style="yellow")
    tbl.add_column("Value", justify="right")
    tbl.add_row("Interface", INTERFACE)
    tbl.add_row("PPS", f"{pps:,}")
    tbl.add_row("Inbound Mbps", f"{mb_in:.2f}")
    tbl.add_row("Outbound Mbps", f"{mb_out:.2f}")
    tbl.add_row("Alerts", str(len(alerts)))
    tbl.add_row("Last PCAP", last_pcap or "None")
    layout["stats"].update(Panel(tbl, title="Stats", border_style="green"))

    conn_tbl = Table(box=box.MINIMAL)
    conn_tbl.add_column("Recent IP", style="magenta")
    conn_tbl.add_column("Location", style="cyan")
    for ip in conns:
        conn_tbl.add_row(ip, geoip(ip))
    layout["conns"].update(Panel(conn_tbl, title="Live Connections", border_style="blue"))

    footer = Text(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} - Ctrl+C to quit", style="dim")
    layout["footer"].update(Align.center(footer))

    return layout

def main():
    os.system("clear")
    console.print(f"[bold green]Starting LukaNET Network Monitor on {INTERFACE}[/bold green]")
    alerts, last_pcap = [], None
    with Live(console=console, refresh_per_second=1) as live:
        while True:
            try:
                pps, mb_in, mb_out = get_stats()
                conns = live_connections()
                if pps > ALERT_PPS or mb_in > ALERT_MBPS:
                    reason = f"PPS={pps:,}, In={mb_in:.1f}Mbps"
                    alerts.append(reason)
                    last_pcap = trigger_pcap("alert")
                    send_discord_alert("ðŸš¨ Traffic Alert", reason)

                layout = build_layout(pps, mb_in, mb_out, conns, alerts[-5:], last_pcap)
                live.update(layout)
            except KeyboardInterrupt:
                console.print("\n[bold red]Monitor stopped.[/bold red]")
                break
            except Exception as e:
                console.print(f"[red]Error: {e}[/red]")
                time.sleep(1)

if __name__ == "__main__":
    main()
