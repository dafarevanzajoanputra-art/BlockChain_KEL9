
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.26;

import "@openzeppelin/contracts/token/ERC721/ERC721.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";

contract LandRegistration is ERC721, ReentrancyGuard {

    // ===================== AKTOR (WALLET) =====================

    address public admin;

    mapping(address => bool) public isPPAT;
    mapping(address => bool) public isBPN;

    modifier hanyaAdmin() {
        require(msg.sender == admin, "Hanya admin");
        _;
    }

    modifier hanyaPPAT() {
        require(isPPAT[msg.sender], "Aktor bukan PPAT");
        _;
    }

    modifier hanyaBPN() {
        require(isBPN[msg.sender], "Aktor bukan BPN");
        _;
    }

    function setPPAT(
        address _akun,
        bool _nilai
    ) public hanyaAdmin {
        require(_akun != address(0), "Wallet PPAT tidak valid");

        isPPAT[_akun] = _nilai;
        emit PPATDiatur(_akun, _nilai);
    }

    function setBPN(
        address _akun,
        bool _nilai
    ) public hanyaAdmin {
        require(_akun != address(0), "Wallet BPN tidak valid");

        isBPN[_akun] = _nilai;
        emit BPNDiatur(_akun, _nilai);
    }

    // ===================== DATA TANAH =====================

    struct Tanah {
        string idTanah;
        address pemilik;
        uint256 luas;
        bytes32 lokasiHash;
        string status;
        string nomorSertifikat;
        uint256 tokenId;
    }

    mapping(string => Tanah) public dataTanah;

    // Token ID dimulai dari 1.
    uint256 private nextTokenId = 1;

    // Penanda transfer NFT melalui jual beli resmi.
    bool private transferResmi;

    // ===================== EVENT =====================

    event TanahDidaftarkan(
        string idTanah,
        address pemilik,
        uint256 luas,
        bytes32 lokasiHash
    );

    event TanahDiverifikasi(
        string idTanah,
        address aktor
    );

    event SertifikatDicatat(
        string idTanah,
        string nomorSertifikat,
        address aktor,
        uint256 tokenId
    );

    event TanahDijual(
        string idTanah,
        address pemilikLama,
        address pembeliBaru
    );

    event PPATDiatur(
        address akun,
        bool nilai
    );

    event BPNDiatur(
        address akun,
        bool nilai
    );

    // ===================== CONSTRUCTOR =====================

    constructor()
        ERC721("Land Certificate", "LCT")
    {
        admin = msg.sender;
    }

    // ===================== 1. DAFTAR TANAH =====================
    // Dapat dipanggil oleh semua wallet.

    function AdaftarTanah(
        string memory _idTanah,
        address _pemilik,
        uint256 _luas,
        bytes32 _lokasiHash
    ) public hanyaPPAT{

        require(
            bytes(_idTanah).length > 0,
            "ID tanah kosong"
        );

        require(
            _pemilik != address(0),
            "Wallet pemilik kosong"
        );

        require(
            _luas > 0,
            "Luas harus lebih dari 0"
        );

        require(
            _lokasiHash != bytes32(0),
            "Hash lokasi kosong"
        );

        require(
            dataTanah[_idTanah].luas == 0,
            "Tanah sudah terdaftar"
        );

        dataTanah[_idTanah] = Tanah({
            idTanah: _idTanah,
            pemilik: _pemilik,
            luas: _luas,
            lokasiHash: _lokasiHash,
            status: "TERDAFTAR",
            nomorSertifikat: "",
            tokenId: 0
        });

        emit TanahDidaftarkan(
            _idTanah,
            _pemilik,
            _luas,
            _lokasiHash
        );
    }

    // ===================== 2. VERIFIKASI TANAH =====================
    // Khusus PPAT.

    function BverifikasiTanah(
        string memory _idTanah
    ) public hanyaPPAT {

        require(
            dataTanah[_idTanah].luas > 0,
            "Tanah tidak ditemukan"
        );

        require(
            keccak256(bytes(dataTanah[_idTanah].status)) ==
            keccak256(bytes("TERDAFTAR")),
            "Status tanah tidak sesuai"
        );

        dataTanah[_idTanah].status = "TERVERIFIKASI";

        emit TanahDiverifikasi(
            _idTanah,
            msg.sender
        );
    }

    // ===================== 3. CATAT SERTIFIKAT + MINT NFT =====================
    // Khusus BPN.

    function CcatatSertifikat(
        string memory _idTanah,
        string memory _nomorSertifikat
    )
        public
        hanyaBPN
        nonReentrant
        returns (uint256)
    {
        require(
            dataTanah[_idTanah].luas > 0,
            "Tanah tidak ditemukan"
        );

        require(
            keccak256(bytes(dataTanah[_idTanah].status)) ==
            keccak256(bytes("TERVERIFIKASI")),
            "Tanah belum diverifikasi"
        );

        require(
            bytes(_nomorSertifikat).length > 0,
            "Nomor sertifikat kosong"
        );

        // Membuat token ID baru.
        uint256 tokenId = nextTokenId;
        nextTokenId++;

        dataTanah[_idTanah].nomorSertifikat = _nomorSertifikat;
        dataTanah[_idTanah].tokenId = tokenId;
        dataTanah[_idTanah].status = "BERSERTIFIKAT";

        assert(nextTokenId > tokenId);
        assert(dataTanah[_idTanah].tokenId == tokenId);

        // NFT diberikan kepada wallet pemilik tanah.
        _safeMint(dataTanah[_idTanah].pemilik, tokenId);

        emit SertifikatDicatat(
            _idTanah,
            _nomorSertifikat,
            msg.sender,
            tokenId
        );

        return tokenId;
    }

    // ===================== 4. JUAL BELI TANAH =====================
    // Hanya pemilik saat ini.

    function DjualBeliTanah(
        string memory _idTanah,
        address _pembeliBaru
    ) public nonReentrant {

        require(
            dataTanah[_idTanah].luas > 0,
            "Tanah tidak ditemukan"
        );

        require(
            keccak256(bytes(dataTanah[_idTanah].status)) ==
            keccak256(bytes("BERSERTIFIKAT")),
            "Tanah belum bersertifikat"
        );

        require(
            dataTanah[_idTanah].pemilik == msg.sender,
            "Aktor bukan pemilik tanah"
        );

        require(
            _pembeliBaru != address(0),
            "Wallet pembeli kosong"
        );

        require(
            _pembeliBaru != msg.sender,
            "Pembeli sama dengan pemilik lama"
        );

        uint256 tokenId = dataTanah[_idTanah].tokenId;

        address pemilikLama = dataTanah[_idTanah].pemilik;

        require(
            ownerOf(tokenId) == pemilikLama,
            "Kepemilikan NFT tidak sesuai"
        );

        // Transfer NFT melalui proses resmi.
        transferResmi = true;

        _transfer(
            pemilikLama,
            _pembeliBaru,
            tokenId
        );

        transferResmi = false;

        // Memperbarui pemilik tanah.
        dataTanah[_idTanah].pemilik = _pembeliBaru;

        emit TanahDijual(
            _idTanah,
            pemilikLama,
            _pembeliBaru
        );
    }

    // ===================== PROTEKSI NFT =====================
    // Transfer antar-wallet hanya melalui jual beli resmi.

    function _update(
        address to,
        uint256 tokenId,
        address auth
    )
        internal
        override
        returns (address)
    {
        address from = _ownerOf(tokenId);

        require(
            from == address(0) || transferResmi,
            "Transfer harus lewat jual beli"
        );

        return super._update(to, tokenId, auth);
    }
}
