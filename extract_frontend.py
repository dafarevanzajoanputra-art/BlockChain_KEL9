import ast
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent

APP_FILE = ROOT / "app.py"
ABI_FILE = ROOT / "abi" / "LandRegistration.json"
DEPLOYMENT_FILE = ROOT / "deployment.json"
OUTPUT_FILE = ROOT / "frontend" / "index.html"

# Membaca source app.py
source = APP_FILE.read_text(encoding="utf-8")
tree = ast.parse(source)

# Mengambil HTML_TEMPLATE dari app.py
html_template = None

for node in tree.body:
    if isinstance(node, ast.Assign):
        for target in node.targets:
            if isinstance(target, ast.Name) and target.id == "HTML_TEMPLATE":
                html_template = ast.literal_eval(node.value)
                break

if html_template is None:
    raise RuntimeError("HTML_TEMPLATE tidak ditemukan di app.py")

# Membaca ABI
abi_data = json.loads(ABI_FILE.read_text(encoding="utf-8"))

# Membaca deployment
deployment = json.loads(DEPLOYMENT_FILE.read_text(encoding="utf-8"))

if int(deployment["chainId"]) != 11155111:
    raise ValueError("deployment.json bukan konfigurasi Sepolia")

if deployment["network"].lower() != "sepolia":
    raise ValueError("Network deployment bukan Sepolia")

abi = abi_data["abi"]
address = deployment["address"]

# Memasukkan ABI dan alamat kontrak
html = html_template.replace(
    "__ABI__",
    json.dumps(abi, separators=(",", ":"))
)

html = html.replace("__ADDRESS__", address)

# Mengubah validasi jaringan Hardhat menjadi Sepolia
html = html.replace("31337n", "11155111n")
html = html.replace("31337", "11155111")
html = html.replace("Hardhat Local", "Sepolia")

# Menyimpan frontend
OUTPUT_FILE.write_text(html, encoding="utf-8")

print("Frontend berhasil diekstrak!")
print("Lokasi:", OUTPUT_FILE)
print("Network: Sepolia")
print("Chain ID: 11155111")
print("Contract:", address)
print("ABI entries:", len(abi))
