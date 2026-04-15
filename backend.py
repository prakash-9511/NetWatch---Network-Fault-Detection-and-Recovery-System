"""
Network Fault Detection & Recovery System
Backend - GNS3 API + NetworkX + Netmiko + Pyshark
"""

import requests
import networkx as nx
import json
import time
import threading
import subprocess
import os
from datetime import datetime
from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_socketio import SocketIO, emit
import paramiko
import ping3

# ─────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────
GNS3_API    = "http://localhost:3080/v2"
PROJECT_ID  = "21115ab9-e699-4efc-b6a3-bd8d1d638005"   # http://localhost:3080/v2/projects
SSH_USER    = "admin"
SSH_PASS    = "admin"
POLL_INTERVAL = 5   # seconds between health checks

app = Flask(__name__)
CORS(app)
socketio = SocketIO(app, cors_allowed_origins="*", async_mode="threading")

# ─────────────────────────────────────────────
# GLOBAL STATE
# ─────────────────────────────────────────────
topology = {"nodes": {}, "links": [], "graph": nx.Graph()}
fault_log = []
monitoring_active = False
monitor_thread = None

# ─────────────────────────────────────────────
# GNS3 API HELPERS
# ─────────────────────────────────────────────

def gns3_get(path):
    try:
        r = requests.get(f"{GNS3_API}{path}", timeout=5)
        r.raise_for_status()
        return r.json()
    except Exception as e:
        return None

def gns3_post(path, data=None):
    try:
        r = requests.post(f"{GNS3_API}{path}", json=data or {}, timeout=5)
        return r.json()
    except Exception as e:
        return None

def gns3_connected():
    return gns3_get("/version") is not None

# ─────────────────────────────────────────────
# TOPOLOGY DISCOVERY
# ─────────────────────────────────────────────

def fetch_topology():
    global topology
    nodes_raw = gns3_get(f"/projects/{PROJECT_ID}/nodes") or []
    links_raw = gns3_get(f"/projects/{PROJECT_ID}/links") or []

    G = nx.Graph()
    nodes = {}

    for n in nodes_raw:
        nid  = n["node_id"]
        name = n.get("name", "unknown")
        ntype = n.get("node_type", "unknown")
        status = n.get("status", "stopped")
        x = n.get("x", 0)
        y = n.get("y", 0)
        console_host = n.get("console_host", "")
        console_port = n.get("console", 0)

        nodes[nid] = {
            "id": nid,
            "name": name,
            "type": ntype,
            "status": status,
            "x": x,
            "y": y,
            "console_host": console_host,
            "console_port": console_port,
            "ip": "",
            "alive": status == "started",
            "failed": False
        }
        G.add_node(nid, **nodes[nid])

    links = []
    for l in links_raw:
        lid = l["link_id"]
        endpoints = l.get("nodes", [])
        if len(endpoints) >= 2:
            a = endpoints[0]["node_id"]
            b = endpoints[1]["node_id"]
            link_status = l.get("capturing", False)
            links.append({
                "id": lid,
                "source": a,
                "target": b,
                "status": "up",
                "capturing": link_status
            })
            G.add_edge(a, b, link_id=lid, weight=1)

    topology["nodes"] = nodes
    topology["links"] = links
    topology["graph"] = G

    return {
        "nodes": list(nodes.values()),
        "links": links
    }

# ─────────────────────────────────────────────
# NODE MANAGEMENT
# ─────────────────────────────────────────────

def start_all_nodes():
    nodes_raw = gns3_get(f"/projects/{PROJECT_ID}/nodes") or []
    results = []
    for n in nodes_raw:
        nid = n["node_id"]
        res = gns3_post(f"/projects/{PROJECT_ID}/nodes/{nid}/start")
        results.append({"node": n.get("name"), "result": res})
    return results

def stop_node(node_id):
    return gns3_post(f"/projects/{PROJECT_ID}/nodes/{node_id}/stop")

def start_node(node_id):
    return gns3_post(f"/projects/{PROJECT_ID}/nodes/{node_id}/start")

# ─────────────────────────────────────────────
# FAULT DETECTION
# ─────────────────────────────────────────────

def ping_host(ip, count=1):
    try:
        result = ping3.ping(ip, timeout=2)
        return result is not None and result is not False
    except:
        return False

def check_gns3_node_status(node_id):
    node = gns3_get(f"/projects/{PROJECT_ID}/nodes/{node_id}")
    if node:
        return node.get("status") == "started"
    return False

def detect_faults():
    """Check all nodes and links for faults."""
    faults = []
    G = topology["graph"].copy()

    for nid, node in topology["nodes"].items():
        # Check via GNS3 API
        alive = check_gns3_node_status(nid)
        prev_alive = node.get("alive", True)

        if prev_alive and not alive:
            fault = {
                "id": f"fault_{int(time.time())}_{nid}",
                "type": "node_down",
                "node_id": nid,
                "node_name": node["name"],
                "timestamp": datetime.now().isoformat(),
                "severity": "critical" if node["type"] == "router" else "warning",
                "message": f"Node '{node['name']}' went DOWN",
                "resolved": False
            }
            faults.append(fault)
            fault_log.append(fault)
            topology["nodes"][nid]["failed"] = True
            topology["nodes"][nid]["alive"] = False

            # Remove from working graph
            if G.has_node(nid):
                G.remove_node(nid)

            # Emit to UI
            socketio.emit("fault_detected", fault)

        elif not prev_alive and alive:
            # Recovery
            recovery = {
                "id": f"recovery_{int(time.time())}_{nid}",
                "type": "node_recovered",
                "node_id": nid,
                "node_name": node["name"],
                "timestamp": datetime.now().isoformat(),
                "severity": "info",
                "message": f"Node '{node['name']}' came back UP",
                "resolved": True
            }
            fault_log.append(recovery)
            topology["nodes"][nid]["failed"] = False
            topology["nodes"][nid]["alive"] = True
            socketio.emit("node_recovered", recovery)

        topology["nodes"][nid]["alive"] = alive

    topology["graph"] = G
    return faults

# ─────────────────────────────────────────────
# PATH FINDING & REROUTING
# ─────────────────────────────────────────────

def find_all_paths(src_id, dst_id):
    G = topology["graph"]
    try:
        paths = list(nx.all_simple_paths(G, src_id, dst_id))
        result = []
        for p in paths:
            names = [topology["nodes"].get(n, {}).get("name", n) for n in p]
            result.append({
                "node_ids": p,
                "node_names": names,
                "hops": len(p) - 1,
                "cost": len(p) - 1
            })
        result.sort(key=lambda x: x["hops"])
        return result
    except nx.NetworkXNoPath:
        return []
    except Exception as e:
        return []

def find_shortest_path(src_id, dst_id):
    G = topology["graph"]
    try:
        path = nx.shortest_path(G, src_id, dst_id, weight="weight")
        names = [topology["nodes"].get(n, {}).get("name", n) for n in path]
        return {
            "node_ids": path,
            "node_names": names,
            "hops": len(path) - 1,
            "found": True
        }
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {"found": False, "node_ids": [], "node_names": [], "hops": 0}

def simulate_reroute(src_id, dst_id, failed_node_id=None):
    """Simulate rerouting around a failed node."""
    G = topology["graph"].copy()

    # Remove failed node if specified
    if failed_node_id and G.has_node(failed_node_id):
        G.remove_node(failed_node_id)

    try:
        path = nx.shortest_path(G, src_id, dst_id, weight="weight")
        names = [topology["nodes"].get(n, {}).get("name", n) for n in path]

        reroute_event = {
            "timestamp": datetime.now().isoformat(),
            "type": "reroute",
            "src": topology["nodes"].get(src_id, {}).get("name", src_id),
            "dst": topology["nodes"].get(dst_id, {}).get("name", dst_id),
            "avoided": topology["nodes"].get(failed_node_id, {}).get("name", "") if failed_node_id else "",
            "new_path": names,
            "hops": len(path) - 1
        }
        fault_log.append({**reroute_event, "id": f"reroute_{int(time.time())}", "severity": "info", "resolved": True})
        socketio.emit("reroute_applied", reroute_event)

        return {
            "success": True,
            "path": path,
            "path_names": names,
            "hops": len(path) - 1
        }
    except (nx.NetworkXNoPath, nx.NodeNotFound):
        return {"success": False, "path": [], "path_names": [], "hops": 0}

# ─────────────────────────────────────────────
# WIRESHARK / CAPTURE
# ─────────────────────────────────────────────

def start_link_capture(link_id):
    res = gns3_post(f"/projects/{PROJECT_ID}/links/{link_id}/start_capture")
    if res:
        socketio.emit("capture_started", {"link_id": link_id})
    return res

def stop_link_capture(link_id):
    res = gns3_post(f"/projects/{PROJECT_ID}/links/{link_id}/stop_capture")
    if res:
        socketio.emit("capture_stopped", {"link_id": link_id})
    return res

def open_wireshark(link_id):
    """Open Wireshark for a specific link via GNS3 API stream."""
    url = f"{GNS3_API}/projects/{PROJECT_ID}/links/{link_id}/pcap"
    try:
        subprocess.Popen([r"C:\Program Files\Wireshark\Wireshark.exe","-k", "-i", "-"],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"status": "opened"}
    except FileNotFoundError:
        return {"status": "error", "message": "Wireshark not found. Install it first."}

# ─────────────────────────────────────────────
# MONITORING LOOP
# ─────────────────────────────────────────────

def monitoring_loop():
    global monitoring_active
    while monitoring_active:
        try:
            faults = detect_faults()
            # Push topology update
            topo = {
                "nodes": list(topology["nodes"].values()),
                "links": topology["links"]
            }
            socketio.emit("topology_update", topo)
        except Exception as e:
            pass
        time.sleep(POLL_INTERVAL)

# ─────────────────────────────────────────────
# FLASK ROUTES
# ─────────────────────────────────────────────

@app.route("/api/status")
def api_status():
    return jsonify({
        "gns3_connected": gns3_connected(),
        "monitoring": monitoring_active,
        "node_count": len(topology["nodes"]),
        "fault_count": sum(1 for f in fault_log if not f.get("resolved"))
    })

@app.route("/api/topology")
def api_topology():
    topo = fetch_topology()
    return jsonify(topo)

@app.route("/api/nodes")
def api_nodes():
    return jsonify(list(topology["nodes"].values()))

@app.route("/api/faults")
def api_faults():
    return jsonify(fault_log[-50:])  # last 50 events

@app.route("/api/path", methods=["POST"])
def api_path():
    data = request.json
    src = data.get("src")
    dst = data.get("dst")
    result = find_shortest_path(src, dst)
    return jsonify(result)

@app.route("/api/all_paths", methods=["POST"])
def api_all_paths():
    data = request.json
    src = data.get("src")
    dst = data.get("dst")
    paths = find_all_paths(src, dst)
    return jsonify(paths)

@app.route("/api/reroute", methods=["POST"])
def api_reroute():
    data = request.json
    src = data.get("src")
    dst = data.get("dst")
    failed = data.get("failed_node")
    result = simulate_reroute(src, dst, failed)
    return jsonify(result)

@app.route("/api/simulate_fault", methods=["POST"])
def api_simulate_fault():
    data = request.json
    node_id = data.get("node_id")
    if node_id:
        stop_node(node_id)
        time.sleep(1)
        detect_faults()
        return jsonify({"status": "fault_simulated", "node_id": node_id})
    return jsonify({"error": "node_id required"}), 400

@app.route("/api/recover_node", methods=["POST"])
def api_recover_node():
    data = request.json
    node_id = data.get("node_id")
    if node_id:
        start_node(node_id)
        return jsonify({"status": "recovery_triggered", "node_id": node_id})
    return jsonify({"error": "node_id required"}), 400

@app.route("/api/start_monitoring", methods=["POST"])
def api_start_monitoring():
    global monitoring_active, monitor_thread
    if not monitoring_active:
        monitoring_active = True
        monitor_thread = threading.Thread(target=monitoring_loop, daemon=True)
        monitor_thread.start()
    return jsonify({"status": "monitoring_started"})

@app.route("/api/stop_monitoring", methods=["POST"])
def api_stop_monitoring():
    global monitoring_active
    monitoring_active = False
    return jsonify({"status": "monitoring_stopped"})

@app.route("/api/start_nodes", methods=["POST"])
def api_start_nodes():
    results = start_all_nodes()
    return jsonify(results)

@app.route("/api/capture/start", methods=["POST"])
def api_capture_start():
    data = request.json
    link_id = data.get("link_id")
    result = start_link_capture(link_id)
    return jsonify(result or {"status": "error"})

@app.route("/api/capture/stop", methods=["POST"])
def api_capture_stop():
    data = request.json
    link_id = data.get("link_id")
    result = stop_link_capture(link_id)
    return jsonify(result or {"status": "error"})

@app.route("/api/wireshark/open", methods=["POST"])
def api_wireshark():
    data = request.json
    link_id = data.get("link_id")
    result = open_wireshark(link_id)
    return jsonify(result)

# ─────────────────────────────────────────────
# SOCKET EVENTS
# ─────────────────────────────────────────────

@socketio.on("connect")
def on_connect():
    emit("connected", {"message": "Connected to Network Monitor"})
    # Send current topology on connect
    topo = {
        "nodes": list(topology["nodes"].values()),
        "links": topology["links"]
    }
    emit("topology_update", topo)

@socketio.on("request_topology")
def on_request_topology():
    topo = fetch_topology()
    emit("topology_update", topo)

# ─────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────

if __name__ == "__main__":
    print("=" * 50)
    print("  Network Fault Detection & Recovery System")
    print("=" * 50)
    print(f"  GNS3 API: {GNS3_API}")
    print(f"  Project : {PROJECT_ID}")
    print(f"  Server  : http://localhost:5000")
    print("=" * 50)

    if not gns3_connected():
        print("  ⚠ GNS3 not reachable. Start GNS3 first.")
    else:
        print("  ✓ GNS3 connected. Fetching topology...")
        fetch_topology()
        print(f"  ✓ Found {len(topology['nodes'])} nodes, {len(topology['links'])} links")

    socketio.run(app, host="0.0.0.0", port=5000, debug=False)
