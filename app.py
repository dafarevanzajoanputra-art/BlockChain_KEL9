
import json
import os
from pathlib import Path
from datetime import datetime, timezone

import streamlit as st
from web3 import Web3


# =========================================================
# KONFIGURASI
# =========================================================

PROJECT_DIR = Path(__file__).resolve().parent

DEPLOYMENT_PATH = PROJECT_DIR / "deployment.json"
ABI_PATH = PROJECT_DIR / "abi" / "LandRegistration.json"

EXPECTED_CHAIN_ID = 11155111

# Hash transaksi deployment kontrak Sepolia yang sudah ada.
DEPLOYMENT_TX_HASH = (
    "0x537be1525f6ca4d96453fa3df251c1a1ef5b867a4c3a52909238894506030602"
)

# Ukuran awal pembacaan event.
INITIAL_CHUNK_SIZE = 2000


def get_config_value(key):
    """Membaca konfigurasi dari environment atau Streamlit Secrets."""

    value = os.getenv(key)

    if value:
        return value

    try:
        return st.secrets.get(key, "")
    except Exception:
        return ""


RPC_URL = get_config_value("SEPOLIA_RPC_URL")

# =========================================================
# KONFIGURASI STREAMLIT
# =========================================================

st.set_page_config(
    page_title="Land Registration Dashboard",
    page_icon="🏡",
    layout="wide"
)

st.title("🏡 Land Registration System")
st.caption(
    "Dashboard blockchain untuk registrasi, verifikasi, "
    "sertifikat, jual beli, dan riwayat kepemilikan tanah."
)


# =========================================================
# MEMBACA DEPLOYMENT
# =========================================================

try:
    with DEPLOYMENT_PATH.open("r", encoding="utf-8") as file:
        deployment = json.load(file)

    if deployment.get("network") != "sepolia":
        raise ValueError("Deployment bukan menggunakan jaringan Sepolia.")

    if int(deployment["chainId"]) != EXPECTED_CHAIN_ID:
        raise ValueError("Chain ID deployment tidak sesuai dengan Sepolia.")

    CONTRACT_ADDRESS = Web3.to_checksum_address(
        deployment["address"]
    )

except Exception as error:
    st.error(f"Gagal membaca deployment.json: {error}")
    st.stop()


# =========================================================
# MEMBACA ABI
# =========================================================

try:
    with ABI_PATH.open("r", encoding="utf-8") as file:
        artifact = json.load(file)

    # Mendukung ABI berupa array langsung maupun artifact Hardhat.
    if isinstance(artifact, list):
        ABI = artifact
    else:
        ABI = artifact["abi"]

except Exception as error:
    st.error(f"Gagal membaca ABI kontrak: {error}")
    st.stop()


# =========================================================
# KONEKSI SEPOLIA
# =========================================================

if not RPC_URL:
    st.error("RPC Sepolia belum dikonfigurasi.")

    st.info(
        "Tambahkan SEPOLIA_RPC_URL pada Streamlit Secrets "
        "atau environment variable."
    )

    st.stop()


@st.cache_resource
def connect_blockchain(rpc_url):
    return Web3(
        Web3.HTTPProvider(
            rpc_url,
            request_kwargs={"timeout": 30}
        )
    )


w3 = connect_blockchain(RPC_URL)

if not w3.is_connected():
    st.error("Tidak dapat terhubung ke RPC Sepolia.")
    st.stop()


if w3.eth.chain_id != EXPECTED_CHAIN_ID:
    st.error(
        f"Jaringan tidak sesuai. Chain ID terdeteksi: "
        f"{w3.eth.chain_id}"
    )
    st.stop()


contract = w3.eth.contract(
    address=CONTRACT_ADDRESS,
    abi=ABI
)


if not w3.eth.get_code(CONTRACT_ADDRESS):
    st.error("Smart contract tidak ditemukan pada jaringan Sepolia.")
    st.stop()


# =========================================================
# DASHBOARD INFORMASI BLOCKCHAIN
# =========================================================

col1, col2, col3 = st.columns(3)

with col1:
    st.success("Sepolia: Terhubung")

with col2:
    st.metric("Chain ID", w3.eth.chain_id)

with col3:
    st.metric("Block Terbaru", w3.eth.block_number)

st.write("**Alamat Smart Contract**")
st.code(CONTRACT_ADDRESS)

st.write("**Jaringan**")
st.code("Ethereum Sepolia")


# =========================================================
# MENENTUKAN BLOCK DEPLOYMENT
# =========================================================

@st.cache_data(ttl=3600)
def get_deployment_block(rpc_url, tx_hash):
    provider = Web3(
        Web3.HTTPProvider(
            rpc_url,
            request_kwargs={"timeout": 30}
        )
    )

    receipt = provider.eth.get_transaction_receipt(tx_hash)

    if receipt is None:
        raise ValueError("Receipt deployment tidak ditemukan.")

    return receipt["blockNumber"]


try:
    deployment_block = get_deployment_block(
        RPC_URL,
        DEPLOYMENT_TX_HASH
    )

except Exception as error:
    st.error(
        f"Gagal mendapatkan block deployment kontrak: {error}"
    )
    st.stop()


st.caption(
    f"Contract deployment block: {deployment_block}"
)


# =========================================================
# MEMBACA EVENT BLOCKCHAIN SECARA BERTAHAP
# =========================================================

def read_event_logs(event, start_block, end_block):
    """
    Membaca event secara bertahap agar tidak meminta
    seluruh log blockchain dalam satu request.
    """

    all_logs = []
    current_block = start_block
    chunk_size = INITIAL_CHUNK_SIZE

    while current_block <= end_block:

        last_block = min(
            current_block + chunk_size - 1,
            end_block
        )

        try:
            logs = event.get_logs(
                from_block=current_block,
                to_block=last_block
            )

            all_logs.extend(logs)

            current_block = last_block + 1

        except Exception as error:

            # Jika RPC membatasi rentang log, perkecil chunk.
            if chunk_size > 100:
                chunk_size = max(100, chunk_size // 2)
                continue

            raise RuntimeError(
                f"Gagal membaca event pada block "
                f"{current_block}-{last_block}: {error}"
            )

    return all_logs


# =========================================================
# OWNERSHIP HISTORY
# =========================================================

def get_land_history(contract, web3, land_id):
    """
    Mengambil riwayat kepemilikan tanah dari event blockchain.

    Event:
    - TanahDidaftarkan
    - TanahDijual
    """

    latest_block = web3.eth.block_number

    registrations = read_event_logs(
        contract.events.TanahDidaftarkan,
        deployment_block,
        latest_block
    )

    sales = read_event_logs(
        contract.events.TanahDijual,
        deployment_block,
        latest_block
    )

    history = []

    block_cache = {}

    # -----------------------------------------------------
    # EVENT PENDAFTARAN TANAH
    # -----------------------------------------------------

    for event in registrations:

        args = event["args"]

        if args["idTanah"] != land_id:
            continue

        block_number = event["blockNumber"]

        if block_number not in block_cache:
            block_cache[block_number] = web3.eth.get_block(
                block_number
            )

        block = block_cache[block_number]

        history.append({
            "block": block_number,
            "log_index": event["logIndex"],
            "Aktivitas": "Pendaftaran Tanah",
            "Pemilik Sebelumnya": "-",
            "Pemilik Baru": args["pemilik"],
            "Waktu": datetime.fromtimestamp(
                block["timestamp"],
                tz=timezone.utc
            ).strftime("%d-%m-%Y %H:%M:%S UTC"),
            "Transaction Hash": event["transactionHash"].hex()
        })

    # -----------------------------------------------------
    # EVENT JUAL BELI TANAH
    # -----------------------------------------------------

    for event in sales:

        args = event["args"]

        if args["idTanah"] != land_id:
            continue

        block_number = event["blockNumber"]

        if block_number not in block_cache:
            block_cache[block_number] = web3.eth.get_block(
                block_number
            )

        block = block_cache[block_number]

        history.append({
            "block": block_number,
            "log_index": event["logIndex"],
            "Aktivitas": "Peralihan Kepemilikan",
            "Pemilik Sebelumnya": args["pemilikLama"],
            "Pemilik Baru": args["pembeliBaru"],
            "Waktu": datetime.fromtimestamp(
                block["timestamp"],
                tz=timezone.utc
            ).strftime("%d-%m-%Y %H:%M:%S UTC"),
            "Transaction Hash": event["transactionHash"].hex()
        })

    # -----------------------------------------------------
    # PENGURUTAN RIWAYAT
    # -----------------------------------------------------

    history.sort(
        key=lambda item: (
            item["block"],
            item["log_index"]
        )
    )

    # Menghilangkan kolom internal.
    for item in history:
        item.pop("block")
        item.pop("log_index")

    return history


# =========================================================
# HALAMAN OWNERSHIP HISTORY
# =========================================================

st.divider()

st.subheader("📜 Ownership History")

st.caption(
    "Telusuri riwayat perpindahan kepemilikan tanah "
    "berdasarkan catatan transaksi pada blockchain Sepolia."
)

st.info(
    "Riwayat kepemilikan diperoleh dari event smart contract, "
    "bukan dari database lokal."
)

land_id_search = st.text_input(
    "Masukkan ID Tanah",
    placeholder="Contoh: TNH001",
    key="history_land_id"
)

if st.button("Cari Riwayat Kepemilikan", type="primary"):

    land_id = land_id_search.strip()

    if not land_id:
        st.warning("Masukkan ID tanah terlebih dahulu.")

    else:
        try:
            with st.spinner("Membaca riwayat dari blockchain Sepolia..."):

                history_data = get_land_history(
                    contract,
                    w3,
                    land_id
                )

            if history_data:

                st.success(
                    f"Ditemukan {len(history_data)} catatan riwayat."
                )

                st.dataframe(
                    history_data,
                    use_container_width=True,
                    hide_index=True
                )

            else:
                st.info(
                    "Belum ditemukan riwayat untuk ID tanah tersebut."
                )

        except Exception as error:
            st.error(
                f"Gagal membaca riwayat kepemilikan: {error}"
            )


# =========================================================
# INFORMASI SISTEM
# =========================================================

st.divider()

st.subheader("Informasi Sistem")

st.markdown(
    """
    **Jaringan:** Ethereum Sepolia

    **Sumber data:** Smart Contract LandRegistration

    **Riwayat kepemilikan:** Event `TanahDidaftarkan`
    dan `TanahDijual`

    **Frontend DApp:** Dihosting secara terpisah melalui Vercel.
    """
)

st.caption(
    "Seluruh informasi riwayat bersumber dari catatan transaksi "
    "yang tersedia pada blockchain Sepolia."
)
