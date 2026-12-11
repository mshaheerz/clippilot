"""Phone access for the web panel: which addresses to listen on and who may connect.

- Home Wi-Fi: this PC's LAN address (192.168.x.x and similar).
- Anywhere: Tailscale (free VPN app on the PC and the phone); its address is 100.x.y.z and it also has
  a MagicDNS name like desktop-abc.tail1234.ts.net.
Only private addresses (LAN, Tailscale, link-local) may connect; the panel still asks for the PIN.
Windows Firewall needs one inbound rule for the port (made by `allow_firewall`, needs admin once).
Standard library only."""
import ipaddress
import json
import os
import shutil
import socket
import subprocess
import sys
import time

IS_WIN = sys.platform == "win32"
RULE_NAME = "ClipPilot panel (phone)"
TAILSCALE_NET = ipaddress.ip_network("100.64.0.0/10")
_PRIVATE = [ipaddress.ip_network(n) for n in (
    "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "100.64.0.0/10", "169.254.0.0/16",
    "127.0.0.0/8", "fd7a:115c:a1e0::/48", "fe80::/10", "fc00::/7", "::1/128")]
_NOWIN = {"creationflags": 0x08000000} if IS_WIN else {}  # CREATE_NO_WINDOW
_cache = {}


def _cached(key, ttl, fn):
    hit = _cache.get(key)
    if hit and hit[0] > time.time():
        return hit[1]
    val = fn()
    _cache[key] = (time.time() + ttl, val)
    return val


def forget_cache():
    _cache.clear()


def lan_ip():
    """This PC's address on the local network (no packet is sent). Never a Tailscale address."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        ip = s.getsockname()[0]
    except OSError:
        ip = ""
    finally:
        s.close()
    if not ip or ip.startswith("127.") or _in_tailscale(ip):
        return ""
    return ip


def _in_tailscale(ip):
    try:
        return ipaddress.ip_address(ip) in TAILSCALE_NET
    except ValueError:
        return False


def client_allowed(ip):
    """True for addresses on the home network or the Tailscale network (never the open internet)."""
    try:
        a = ipaddress.ip_address(ip)
    except ValueError:
        return False
    if getattr(a, "ipv4_mapped", None):
        a = a.ipv4_mapped
    return any(a in n for n in _PRIVATE if n.version == a.version)


def _tailscale_exe():
    exe = shutil.which("tailscale")
    if exe:
        return exe
    if IS_WIN:
        for base in (os.environ.get("ProgramFiles", r"C:\Program Files"), os.environ.get("ProgramFiles(x86)", "")):
            p = os.path.join(base, "Tailscale", "tailscale.exe") if base else ""
            if p and os.path.exists(p):
                return p
    return ""


def _tailscale_now():
    """{'installed', 'running', 'ip', 'dns'} from the Tailscale app (or a 100.x address on this PC)."""
    info = {"installed": False, "running": False, "ip": "", "dns": ""}
    exe = _tailscale_exe()
    if exe:
        info["installed"] = True
        try:
            out = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=6, **_NOWIN).stdout
            st = json.loads(out or "{}")
            me = st.get("Self") or {}
            info["running"] = st.get("BackendState") == "Running"
            ips = [x for x in me.get("TailscaleIPs") or [] if _in_tailscale(x)]
            info["ip"] = ips[0] if ips and info["running"] else ""
            info["dns"] = (me.get("DNSName") or "").rstrip(".").lower() if info["running"] else ""
        except (OSError, ValueError, subprocess.SubprocessError):
            pass
    if not info["ip"]:  # no CLI answer: look for a 100.64/10 address on this PC
        try:
            for fam, *_x, addr in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
                if _in_tailscale(addr[0]):
                    info.update(ip=addr[0], running=True, installed=True)
                    break
        except OSError:
            pass
    return info


def tailscale():
    return _cached("ts", 20, _tailscale_now)


def firewall_ok(port):
    """None = not Windows / can't tell, True = our inbound rule exists, False = missing."""
    if not IS_WIN:
        return None

    def check():
        ps = (f"$r = Get-NetFirewallRule -DisplayName '{RULE_NAME}' -ErrorAction SilentlyContinue | "
              "Where-Object { $_.Enabled -eq 'True' -and $_.Action -eq 'Allow' }; "
              f"if ($r -and (($r | Get-NetFirewallPortFilter).LocalPort -contains '{int(port)}')) {{ 'yes' }} else {{ 'no' }}")
        try:
            out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                                 timeout=20, **_NOWIN).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return None
        return {"yes": True, "no": False}.get(out.splitlines()[-1] if out else "")
    return _cached(f"fw{port}", 60, check)


def firewall_command(port):
    """The PowerShell command (run as administrator) that lets phones in: this port, home network
    and Tailscale addresses only."""
    return (f"Remove-NetFirewallRule -DisplayName '{RULE_NAME}' -ErrorAction SilentlyContinue; "
            f"New-NetFirewallRule -DisplayName '{RULE_NAME}' -Direction Inbound -Protocol TCP -LocalPort {int(port)} "
            "-RemoteAddress LocalSubnet,100.64.0.0/10 -Profile Private,Public -Action Allow")


def allow_firewall(port):
    """Ask Windows (UAC prompt on the PC) to add the rule. Returns '' or an error."""
    if not IS_WIN:
        return "Only needed on Windows."
    cmd = firewall_command(port).replace("'", "''")
    ps = f"Start-Process powershell -Verb RunAs -WindowStyle Hidden -ArgumentList '-NoProfile','-Command','{cmd}'"
    try:
        subprocess.Popen(["powershell", "-NoProfile", "-Command", ps], **_NOWIN)
    except OSError as e:
        return f"Couldn't start PowerShell: {e}"
    _cache.pop(f"fw{port}", None)
    return ""
