# 🌐 Network Fault Detection and Recovery System

<div align="center">

![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=for-the-badge&logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?style=for-the-badge&logo=flask&logoColor=white)
![GNS3](https://img.shields.io/badge/GNS3-2.x-009900?style=for-the-badge&logo=cisco&logoColor=white)
![NetworkX](https://img.shields.io/badge/NetworkX-3.2-orange?style=for-the-badge)
![Wireshark](https://img.shields.io/badge/Wireshark-Integrated-1679A7?style=for-the-badge&logo=wireshark&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-yellow?style=for-the-badge)

**A real-time network fault detection and automatic path rerouting system built on GNS3 simulation, Python backend, and an interactive D3.js dashboard.**

[Features](#-features) · [Architecture](#-architecture) · [Quick Start](#-quick-start) · [Network Topology](#-network-topology) · [Screenshots](#-screenshots) · [API Reference](#-api-reference) · [Team](#-team)

</div>

---


## 🎯 About the Project

This project implements an **automated network fault detection and recovery system** for a simulated organisational network. When a router fails, the system:

1. **Detects** the failure within 5 seconds via GNS3 REST API polling
2. **Alerts** the dashboard in real time via WebSocket
3. **Computes** an alternate path using Dijkstra's algorithm on a NetworkX graph
4. **Visualises** the rerouted traffic on a live D3.js topology map
5. **Integrates** Wireshark for deep packet-level OSPF analysis

The network models a real organisation with HQ, Sales, HR, and Accounting departments running **FRRouting (FRR)** with **OSPF** as the dynamic routing protocol.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🔴 **Real-Time Fault Detection** | Polls GNS3 REST API every 5 seconds — detects node UP→DOWN transitions instantly |
| 🔄 **Automatic Rerouting** | NetworkX Dijkstra computes alternate path in milliseconds |
| 📡 **Live Topology Graph** | D3.js interactive graph with draggable nodes and animated packet flow |
| ⚡ **WebSocket Alerts** | Flask-SocketIO broadcasts fault events to dashboard in real time |
| 🦈 **Wireshark Integration** | One-click packet capture on any network link |
| 🎮 **Fault Simulation** | Inject and recover node failures directly from the dashboard |
| 🗺️ **Path Finder** | Find shortest path and all alternate paths between any two nodes |
| 📊 **Event Log** | Scrolling colour-coded log of all network events |

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     LAYER 3 — Dashboard UI                      │
│         D3.js Topology  ·  Socket.IO  ·  HTML/CSS/JS            │
│                    http://localhost:8080                         │
└──────────────────────────────┬──────────────────────────────────┘
                               │ WebSocket (real-time events)
                               │ REST (path queries, controls)
┌──────────────────────────────▼──────────────────────────────────┐
│                   LAYER 2 — Python Backend                      │
│     Flask · Flask-SocketIO · NetworkX · Requests · Eventlet    │
│                    http://localhost:5000                         │
│                                                                 │
│  ┌─────────────────┐   ┌──────────────┐   ┌─────────────────┐  │
│  │ Fault Detection │   │  NetworkX    │   │  GNS3 API       │  │
│  │ Polling Loop    │   │  Dijkstra    │   │  Integration    │  │
│  │ (every 5s)      │   │  Rerouting   │   │  Module         │  │
│  └─────────────────┘   └──────────────┘   └─────────────────┘  │
└──────────────────────────────┬──────────────────────────────────┘
                               │ REST API calls
                               │ http://localhost:3080/v2
┌──────────────────────────────▼──────────────────────────────────┐
│                  LAYER 1 — GNS3 Simulation                      │
│        7 FRR Routers  ·  1 Switch  ·  10 VPCS Devices          │
│                 OSPF Area 0  ·  FRRouting 8.x                   │
└─────────────────────────────────────────────────────────────────┘
```

---

**Devices:**

| Type | Count | Names |
|---|---|---|
| FRR Routers | 7 | HQ-Router, Sales, LinkA, LinkB, LinkC, HR, Accounting |
| L2 Switch | 1 | Switch1 |
| VPCS End Devices | 10 | Server, PC1–PC9 |

**Fault Demo Node:** `LinkC` — stopping this router demonstrates automatic rerouting via `LinkB → HR`

---

## 🛠️ Tech Stack

| Component | Technology | Version |
|---|---|---|
| Network Simulation | GNS3 | 2.x |
| Router OS | FRRouting (FRR) | 8.x |
| Routing Protocol | OSPF (Open Shortest Path First) | Area 0 |
| Backend Language | Python | 3.10+ |
| Web Framework | Flask + Flask-SocketIO | 3.0 / 5.3 |
| Graph / Pathfinding | NetworkX | 3.2 |
| Frontend Visualisation | D3.js | v7 |
| Packet Analysis | Wireshark | Any |


---

## 📦 Prerequisites

Before you begin, ensure you have:

- **GNS3** installed and running (`localhost:3080`) → [Download GNS3](https://www.gns3.com/software/download)
- **FRRouting appliance** imported in GNS3 → [GNS3 Marketplace](https://gns3.com/marketplace/appliances)
- **Python 3.10+** installed → [Download Python](https://www.python.org/downloads/)
- **Wireshark** installed and in system PATH → [Download Wireshark](https://www.wireshark.org/download.html)
- **Git** for cloning this repo

> ⚠️ **Important:** Disable the GNS3 VM option if you are not using VMware/VirtualBox.  
> Go to `Edit → Preferences → GNS3 VM → uncheck Enable GNS3 VM`

---

## 🚀 Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/yourusername/network-fault-detection.git
cd network-fault-detection
```

### 2. Create Virtual Environment & Install Dependencies

```bash
# Create venv
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (Mac/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure Your GNS3 Project ID

Open `backend.py` and update line 12:

```python
PROJECT_ID = "paste-your-gns3-project-uuid-here"
```

> 💡 Find your Project ID at: `http://localhost:3080/v2/projects`

### 4. Start the Backend

```bash
python backend.py
```

Expected output:
```
==================================================
  Network Fault Detection & Recovery System
==================================================
  GNS3 API : http://localhost:3080/v2
  Server   : http://localhost:5000
==================================================
  ✓ GNS3 connected. Fetching topology...
  ✓ Found 17 nodes, 18 links
```

### 5. Open the Dashboard

Open `index.html` in Chrome, or serve it:

```bash
python -m http.server 8080
# Then open: http://localhost:8080
```

In the dashboard, click **⚙ Settings** and set:
- Backend URL: `http://localhost:5000`

Click **↺ Refresh** — your network topology appears!

---

## ▶️ Running the System

```bash
# 1. Ensure GNS3 is open and all nodes are started
# 2. Activate venv
venv\Scripts\activate        # Windows
source venv/bin/activate     # Mac/Linux

# 3. Start backend
python backend.py

# 4. Open dashboard in Chrome
# Drag index.html into Chrome or run:
python -m http.server 8080

# 5. In dashboard: click Settings → set Backend URL → click Refresh
# 6. Click ▶ Start Monitor
```


## 🎬 Fault Demo Procedure

Follow these steps to demonstrate the full fault and recovery cycle:

```
Step 1  ── All 7 routers running in GNS3 (green dots on links)
Step 2  ── Dashboard: click Refresh → topology loads
Step 3  ── Dashboard: click ▶ Start Monitor
Step 4  ── GNS3: right-click HQ-Router ↔ LinkC link → Start Capture
            Wireshark filter: ospf  (observe Hello packets every 10s)
Step 5  ── Dashboard Path Finder: PC1 → PC7
            Normal route: Sales → HQ-Router → LinkC → HR
Step 6  ── GNS3: right-click LinkC → Stop  (inject fault)
Step 7  ── Dashboard: LinkC turns red, fault alert fires in Event Log
Step 8  ── Wireshark: OSPF Hellos stop → after 40s, LSA flood visible
Step 9  ── Dashboard Rerouting: Src=PC1, Dst=PC7, Avoid=LinkC
            New route: HQ-Router → LinkB → HR  (yellow animated path)
Step 10 ── VPCS PC1 console: ping 10.3.0.101  (still works via LinkB!)
Step 11 ── GNS3: right-click LinkC → Start  (recover)
Step 12 ── OSPF reconverges in ~40s → original path restores
Step 13 ── Dashboard: LinkC back to green ✓
```

---

## 📁 Project Structure

```
network-fault-detection/
│
├── backend.py              # Flask + SocketIO server — main backend
├── requirements.txt        # Python dependencies
├── index.html              # Dashboard UI (single page app)
│
├── docs/
│   ├── FinalReport.docx    # 19-page project report
│   ├── Synopsis.docx       # One-page synopsis
│   ├── Presentation.pptx   # 5-slide PPT
│   ├── ConfigGuide.docx    # FRR configuration guide
│   └── WorkDistribution.docx
│
└── README.md               # This file
```

---

## 📊 Performance Metrics

| Metric | Value |
|---|---|
| Fault detection latency | < 5 seconds |
| Reroute path computation | < 10 milliseconds |
| OSPF Dead Interval | 40 seconds |
| OSPF reconvergence after recovery | 40–60 seconds |
| WebSocket alert delivery | < 1 second |
| Polling interval | 5 seconds (configurable) |

---

## 🔍 Troubleshooting

<details>
<summary><b>GNS3 not connecting (backend shows "GNS3 not reachable")</b></summary>

- Ensure GNS3 is open and the local server is running
- Check `Edit → Preferences → Server → Local Server` — port should be `3080`
- Test in browser: `http://localhost:3080/v2/version`

</details>

<details>
<summary><b>Topology shows 0 nodes</b></summary>

- Check `PROJECT_ID` in `backend.py` matches your actual project
- Get the correct UUID from: `http://localhost:3080/v2/projects`
- Click ↺ Refresh in the dashboard after updating

</details>

<details>
<summary><b>OSPF neighbours not forming</b></summary>

- Wait 60 seconds after all routers boot before checking
- Run `show ip ospf neighbor` in vtysh — neighbours must show **Full** state
- Verify IPs on both ends of each link are in the same /24 subnet
- Check `show interface eth0` — interface must show **up/up**

</details>

<details>
<summary><b>Wireshark not opening from dashboard</b></summary>

- Ensure Wireshark is installed: `wireshark --version`
- Windows: add `C:\Program Files\Wireshark` to your system PATH
- Restart the backend after adding to PATH

</details>

<details>
<summary><b>FRR says "/etc/frr/frr.conf does not exist"</b></summary>

- This is **normal** on first boot — FRR starts with empty config
- Just type `vtysh` and configure normally
- Run `write` at the end to save to `/etc/frr/frr.conf`

</details>

<details>
<summary><b>Cannot stop GNS3 VM / "not connected to controller" error</b></summary>

- Go to `Edit → Preferences → GNS3 VM` → **uncheck Enable GNS3 VM**
- Go to `Edit → Preferences → Server` → set to **Local**
- Restart GNS3 completely

</details>

---

## 👥 Team & Work Distribution

| Member | Role | Responsibilities |
|---|---|---|
| **Person 1** | Network Architect | GNS3 topology, FRR router config, OSPF setup, VPCS config |
| **Person 2** | Backend Developer | Python Flask server, fault detection, NetworkX rerouting, REST API |
| **Person 3** | Frontend + Docs | D3.js dashboard, Wireshark integration, testing, report writing |

---


## 🙏 Acknowledgements

- [GNS3](https://www.gns3.com/) — Network simulation platform
- [FRRouting](https://frrouting.org/) — Free range routing suite
- [NetworkX](https://networkx.org/) — Graph algorithms library
- [Flask](https://flask.palletsprojects.com/) — Python web framework
- [D3.js](https://d3js.org/) — Data-driven document visualisation
- [Wireshark](https://www.wireshark.org/) — Network protocol analyser

---

